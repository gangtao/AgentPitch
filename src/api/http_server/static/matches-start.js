// matches-start.js: the form for a new match (#/matches/new).

import { esc } from './list-row.js';
import { TRY_HELP, loadLibrary, sidePicker, sideProblem, usualConfig } from './entrants.js';

const FORM_KEY = 'ap_match_lastForm';
let root = null;
let configs = [];
let sides = {};

const $ = (id) => root?.querySelector(`#${id}`);
const saved = () => { try { return JSON.parse(localStorage.getItem(FORM_KEY)) || {}; } catch { return {}; } };

function readForm() {
  return {
    config_name: $('config-select').value,
    match_id: $('match-id-input').value.trim(),
    seed: $('seed-input').value.trim(),
    a: sides.a.read(),
    b: sides.b.read(),
  };
}

function keepForm() {
  try { localStorage.setItem(FORM_KEY, JSON.stringify(readForm())); } catch { /* private mode */ }
}

function problem({ config_name: config, match_id: id, seed, a, b }) {
  return sideProblem('the home team', a) || sideProblem('the away team', b)
    || (!config && 'Choose a match config.')
    || (!/^[A-Za-z0-9_-]{1,128}$/.test(id) && 'The match ID can have letters, digits, - and _.')
    || (seed && !(/^\d+$/.test(seed) && Number(seed) <= 2147483647) && 'The seed is a whole number, 0 or higher.') || '';
}

function render() {
  const form = saved();
  const lastConfig = usualConfig(configs.map(({ name }) => name), form.config_name);
  root.innerHTML = `
    <form class="form-page" id="start-form" novalidate>
      <div class="form-column">
        <div class="form-section" id="side-a"></div>
        <div class="form-section" id="side-b"></div>
        <div class="form-section field-help"><div>${TRY_HELP}</div></div>
        <div class="form-section">
          <label class="section-label" for="config-select">MATCH CONFIG</label>
          <div class="config-picker-group">
            <select class="sel" id="config-select">
              <option value="">Choose a config</option>
              ${configs.map(({ name }) => `<option value="${esc(name)}"${name === lastConfig ? ' selected' : ''}>${esc(name)}</option>`).join('')}
            </select>
            <a href="#/config/match" class="btn-link">Edit configs</a>
          </div>
          <div class="field-help" id="config-help"></div>
        </div>
        <div class="form-section">
          <label class="section-label" for="seed-input">SEED (OPTIONAL)</label>
          <input type="number" class="ipt" id="seed-input" value="${esc(form.seed || '')}" min="0" step="1" placeholder="from the config">
          <div class="field-help">The same seed and teams give the same match again.</div>
        </div>
        <div class="form-section">
          <label class="section-label" for="match-id-input">MATCH ID</label>
          <input type="text" class="ipt" id="match-id-input" value="${esc(form.match_id || `match_${Date.now()}`)}" maxlength="128" spellcheck="false" autocapitalize="none" autocorrect="off">
        </div>
        <div class="form-error" id="start-error" role="alert" hidden></div>
        <div class="action-row">
          <button type="button" class="btn btn-ghost" id="cancel-btn">Cancel</button>
          <button type="submit" class="btn btn-primary" id="start-match-btn">Start match</button>
        </div>
      </div>
    </form>`;
  const changed = () => { showError(''); keepForm(); };
  sides = {
    a: sidePicker($('side-a'), 'HOME', form.a, changed),
    b: sidePicker($('side-b'), 'AWAY', form.b, changed),
  };
  const config = () => {
    const chosen = configs.find(({ name }) => name === $('config-select').value);
    const { teams, duration_min: minutes, field_w: width, field_h: height } = chosen?.summary || {};
    sides.a.teamIfEmpty(teams?.team_a);
    sides.b.teamIfEmpty(teams?.team_b);
    $('config-help').textContent = chosen && minutes ? `${minutes} simulated ${minutes === 1 ? 'minute' : 'minutes'} for 90, pitch ${width} × ${height} m` : '';
  };
  config();
  $('start-form').onchange = (event) => { if (event.target.id === 'config-select') config(); changed(); };
  $('start-form').onsubmit = start;
  $('cancel-btn').onclick = () => { window.location.hash = '#/matches'; };
}

function showError(text) {
  $('start-error').hidden = !text;
  $('start-error').textContent = text;
}

async function start(event) {
  event.preventDefault();
  const form = readForm();
  const wrong = problem(form);
  if (wrong) return showError(wrong);
  showError('');
  $('start-match-btn').disabled = true;
  try {
    const response = await fetch('/api/matches', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        config_name: form.config_name, match_id: form.match_id, seed_override: form.seed ? Number(form.seed) : null,
        team_a: form.a.team, team_b: form.b.team,
      }),
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(Array.isArray(result.detail) ? result.detail.map((d) => d.msg).join('; ') : result.detail || `Server returned ${response.status}`);
    }
    // Keep teams and config for the next match; the ID is used up.
    try { localStorage.setItem(FORM_KEY, JSON.stringify({ ...form, match_id: '' })); } catch { /* private mode */ }
    window.location.hash = `#/matches/${result.match_id || form.match_id}`;
  } catch (error) {
    showError(`Could not start the match: ${error.message}`);
    $('start-match-btn').disabled = false;
  }
}

const leave = (event) => { if (event.key === 'Escape') window.location.hash = '#/matches'; };

window.matchesStartView = {
  async mount(element) {
    root = element;
    window.shell?.updateRightCap('<button class="btn-link matches-start-back-btn" onclick="location.hash=\'#/matches\'">Back to list</button>');
    document.addEventListener('keydown', leave);
    try {
      const [list] = await Promise.all([fetch('/api/config/match').then((r) => (r.ok ? r.json() : Promise.reject(new Error(`Server returned ${r.status}`)))), loadLibrary()]);
      configs = list;
      if (root === element) render();
    } catch (error) {
      console.error('[matches-start]', error);
      element.innerHTML = '<div class="section-placeholder">Could not load teams and configs. Is the server running?</div>';
    }
  },
  unmount() {
    document.removeEventListener('keydown', leave);
    document.querySelector('.matches-start-back-btn')?.remove();
    root = null;
  },
};
