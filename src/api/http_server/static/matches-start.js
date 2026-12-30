// matches-start.js: the form for a new match (#/matches/new).

import { esc } from './list-row.js';
import { TRY_HELP, configHelp, configOptions, loadConfigs, loadLibrary, sidePickers, sideProblem } from './entrants.js';

const FORM_KEY = 'ap_match_lastForm';
let root = null;
let configs = [];
let sides = null;

const $ = (id) => root?.querySelector(`#${id}`);
const saved = () => { try { return JSON.parse(localStorage.getItem(FORM_KEY)) || {}; } catch { return {}; } };

function readForm() {
  return {
    config_name: $('config-select').value,
    match_id: $('match-id-input').value.trim(),
    seed: $('seed-input').value.trim(),
    ...sides.read(),
  };
}

function keepForm() {
  try { localStorage.setItem(FORM_KEY, JSON.stringify(readForm())); } catch { /* private mode */ }
}

function problem({ config_name: config, match_id: id, seed, a, b }) {
  return sideProblem('a', a) || sideProblem('b', b)
    || (!config && tr('play.choose_config_first'))
    || (!/^[A-Za-z0-9_-]{1,128}$/.test(id) && tr('play.id_characters'))
    || (seed && !(/^\d+$/.test(seed) && Number(seed) <= 2147483647) && tr('play.seed_wrong')) || '';
}

function render() {
  const form = saved();
  root.innerHTML = `
    <form class="form-page" id="start-form" novalidate>
      <div class="form-column">
        <div class="fixture">
          <div class="form-section" id="side-a"></div>
          <button type="button" class="btn fixture-swap" id="swap-btn" title="${tr('play.swap')}" aria-label="${tr('play.swap')}">⇄</button>
          <div class="form-section" id="side-b"></div>
        </div>
        <div class="form-section">
          <label class="section-label" for="config-select">${tr('play.config')}</label>
          <div class="config-picker-group">
            <select class="sel" id="config-select">
              ${configOptions(configs, form.config_name)}
            </select>
            <a href="#/config/match" class="btn-link">${tr('play.edit_configs')}</a>
          </div>
          <div class="field-help" id="config-help"></div>
        </div>
        <div class="form-section field-help"><div>${TRY_HELP}</div></div>
        <details class="form-more" id="more"${form.seed ? ' open' : ''}>
          <summary>${tr('play.more')}</summary>
          <div class="form-section">
            <label class="section-label" for="seed-input">${tr('play.seed')}</label>
            <input type="number" class="ipt" id="seed-input" value="${esc(form.seed || '')}" min="0" step="1" placeholder="${tr('play.from_config')}">
            <div class="field-help">${tr('play.seed_help')}</div>
          </div>
          <div class="form-section">
            <label class="section-label" for="match-id-input">${tr('play.match_id')}</label>
            <input type="text" class="ipt" id="match-id-input" value="${esc(form.match_id || `match_${Date.now()}`)}" maxlength="128" spellcheck="false" autocapitalize="none" autocorrect="off">
          </div>
        </details>
        <div class="form-error" id="start-error" role="alert" hidden></div>
        <div class="action-row">
          <button type="button" class="btn btn-ghost" id="cancel-btn">${tr('common.cancel')}</button>
          <button type="submit" class="btn btn-primary" id="start-match-btn">${tr('play.start')}</button>
        </div>
      </div>
    </form>`;
  const changed = () => { showError(''); keepForm(); };
  sides = sidePickers({ a: $('side-a'), b: $('side-b') }, form, changed);
  const config = () => {
    const chosen = configs.find(({ name }) => name === $('config-select').value);
    $('config-help').textContent = configHelp(chosen);
    sides.setPlayers(chosen?.summary.players);
  };
  config();
  $('start-form').onchange = (event) => { if (event.target.id === 'config-select') config(); changed(); };
  $('start-form').onsubmit = start;
  $('swap-btn').onclick = () => sides.swap();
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
  if (wrong) {
    // What is wrong may stand in the part that is closed.
    if (!sideProblem('a', form.a) && !sideProblem('b', form.b)) $('more').open = true;
    return showError(wrong);
  }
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
      throw new Error(Lang.message(result) || tr('common.server_returned', { code: response.status }));
    }
    // Keep teams and config for the next match; the ID is used up.
    try { localStorage.setItem(FORM_KEY, JSON.stringify({ ...form, match_id: '' })); } catch { /* private mode */ }
    window.location.hash = `#/matches/${result.match_id || form.match_id}`;
  } catch (error) {
    showError(tr('play.start_failed', { error: error.message }));
    $('start-match-btn').disabled = false;
  }
}

const leave = (event) => { if (event.key === 'Escape') window.location.hash = '#/matches'; };

window.matchesStartView = {
  async mount(element) {
    root = element;
    window.shell?.updateRightCap(`<button class="btn-link matches-start-back-btn" onclick="location.hash='#/matches'">${tr('common.back')}</button>`);
    document.addEventListener('keydown', leave);
    try {
      const [list] = await Promise.all([loadConfigs(), loadLibrary()]);
      configs = list;
      if (root === element) render();
    } catch (error) {
      console.error('[matches-start]', error);
      element.innerHTML = `<div class="section-placeholder">${tr('play.load_failed')}</div>`;
    }
  },
  unmount() {
    document.removeEventListener('keydown', leave);
    document.querySelector('.matches-start-back-btn')?.remove();
    root = null;
  },
};
