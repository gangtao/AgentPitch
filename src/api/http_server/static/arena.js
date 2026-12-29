// arena.js: series of matches between two teams.
// Routes: #/arena (list), #/arena/new (form), #/arena/<series_id> (one series)
//
// A series compares two teams and only plays: their strategies stay the same from the first match to the
// last (issue #236). Every match has its own seed.

import { showDeleteConfirmModal, dismissOpenDeleteConfirmModal } from './modals.js';
import { count, esc, listRow, notFound, loadingRows } from './list-row.js';
import { loadLibrary, sidePicker, sideProblem, usualConfig } from './entrants.js';

const FORM_KEY = 'ap_arena_lastForm';
const $ = (id) => document.getElementById(id);
const SIDES = ['team_a', 'team_b'];


let series = null;            // the series on the detail page
let seriesId = null;
let summaries = [];           // rows of the list
let stream = null;            // EventSource of a running series
let running = null;           // { number, matchId, since } of the match being played
let ticker = null;

const matchesIn = (s) => (s.format === '5-match' ? 5 : 3);
const totalScore = (s) => ({ team_a: 0, team_b: 0, ties: 0, ...s.score });

/** Who played. Older series only know the strategy, or the model that wrote it. */
const sideName = (s, side) => s.names?.[side] || s.strategies?.[side] || s.models?.[side] || 'unknown';

function show(view, subtitle, back) {

  for (const name of ['list', 'detail', 'new']) $(`arena-${name}-view`).hidden = name !== view;
  window.shell?.updateSubtitle(subtitle);
  document.querySelector('#right-cap .arena-back-btn')?.remove();
  if (back) {
    window.shell?.updateRightCap('<button class="btn-link arena-back-btn" onclick="location.hash=\'#/arena\'">Back to list</button>');
  }
}

// ── List ────────────────────────────────────────────────────────

async function openList() {
  show('list', 'ARENA');
  const list = $('arena-list');
  list.innerHTML = loadingRows(3);
  $('arena-count').textContent = 'Loading…';
  try {
    const response = await fetch('/api/arena');
    if (!response.ok) throw new Error(`Server returned ${response.status}`);
    summaries = await response.json();
  } catch (error) {
    console.error('[arena] list:', error);
    $('arena-count').textContent = 'Error';
    list.innerHTML = `<div class="arena-list-error"><div class="arena-error-message">Could not load the series. Is the server running?</div>
      <button class="btn btn-sm" onclick="arenaRetryList()">Retry</button></div>`;
    return;
  }
  $('arena-count').textContent = `${summaries.length} series`;
  list.innerHTML = summaries.length ? summaries.map(row).join('') : `
    <div class="list-empty-state">
      <div class="empty-heading">No series yet</div>
      <div class="empty-subtext">Which of two teams is stronger? They play each other 3 or 5 times</div>
      <button class="btn btn-primary" onclick="location.hash='#/arena/new'">+ New series</button>
    </div>`;
}

function row(s) {
  const score = totalScore(s);
  const names = SIDES.map((side) => sideName(s, side));
  return listRow({
    id: s.series_id, tag: 'data-series-id',
    title: `${esc(names[0])} <span class="score">${score.team_a}–${score.team_b}</span> ${esc(names[1])}`,
    detail: [`${matchesIn(s)} matches${score.ties ? `, ${score.ties} drawn` : ''}`, esc(s.config_name || '—'),
      s.status === 'errored' && s.error ? esc(s.error) : ''].filter(Boolean).join(' · '),
    when: s.started_iso, status: s.status, label: `Series ${names[0]} against ${names[1]}`,
    open: `location.hash='#/arena/${s.series_id}'`,
    actions: [{ name: 'View', run: `location.hash='#/arena/${s.series_id}'` },
      { name: 'Delete', danger: true, run: `arenaDeleteSeries('${s.series_id}')` }],
  });
}

function deleteSeries(id) {
  const score = totalScore(summaries.find((s) => s.series_id === id) || {});
  const played = score.team_a + score.team_b + score.ties;
  showDeleteConfirmModal({
    title: 'Delete this series?',
    body: 'The result of the series is removed for good.',
    option: played ? `Delete its ${count(played, 'match', 'matches')} as well` : '',
    onConfirm: async (ctx) => {
      ctx.setBusy('Deleting…');
      try {
        const response = await fetch(`/api/arena/${encodeURIComponent(id)}${ctx.option() ? '?cascade=true' : ''}`, { method: 'DELETE' });
        if (!response.ok) throw new Error(`Server returned ${response.status}`);
        ctx.close();
        openList();
      } catch (error) {
        console.error('[arena] delete:', error);
        ctx.setError('Delete Failed');
      }
    },
  });
}

// ── One series ──────────────────────────────────────────────────

async function openSeries(id) {
  show('detail', 'ARENA · SERIES', true);
  closeStream();
  seriesId = id;
  $('arena-series-header').innerHTML = '<div class="dimer">Loading…</div>';
  for (const part of ['arena-progression-bar', 'arena-matches-list', 'arena-config-footer']) $(part).innerHTML = '';
  $('arena-live-section').hidden = $('arena-result-banner').hidden = true;
  await loadSeries();
  if (series?.status === 'running' && seriesId === id) openStream(id);
}

async function loadSeries() {
  const id = seriesId;
  let problem = '';
  try {
    const response = await fetch(`/api/arena/${encodeURIComponent(id)}`);
    if (response.ok) series = await response.json();
    else if (response.status === 404) problem = 'none';
    else problem = `Server returned ${response.status}`;
  } catch {
    problem = 'Could not load the series. Is the server running?';
  }
  if (seriesId !== id) return;
  if (problem) {
    series = null;
    $('arena-series-header').innerHTML = problem === 'none' ? notFound('There is no such series', '#/arena') : `<div class="arena-not-found"><div class="arena-error-message">${esc(problem)}</div>
      <button class="btn btn-sm" onclick="arenaRetryDetail()">Retry</button></div>`;
    return;
  }
  renderSeries();
}

function renderSeries() {
  const total = matchesIn(series);
  const score = totalScore(series);
  const played = (series.matches || []).filter((m) => m.final_score);
  const names = SIDES.map((side) => `<span class="team-${side.at(-1)}-text">${esc(sideName(series, side))}</span>`);

  $('arena-series-header').innerHTML = `
    <div class="arena-series-header-inner">
      <span class="arena-header-score">${names[0]} <b>${score.team_a} — ${score.team_b}</b> ${names[1]}</span>
      <span class="arena-header-status dimer">${series.status === 'running' ? `match ${Math.min(played.length + 1, total)} of ${total}`
        : `${count(played.length, 'match', 'matches')} played${score.ties ? `, ${score.ties} drawn` : ''}`}</span>
    </div>`;

  const segments = Array.from({ length: total }, (_, i) => {
    const match = played[i];
    if (match) return `<div class="arena-progress-seg" data-state="${esc(match.result)}">${match.final_score.team_a}–${match.final_score.team_b}</div>`;
    if (series.status === 'running' && i === played.length) {
      return '<div class="arena-progress-seg" data-state="running"><span class="arena-running-dot">●</span> <span class="arena-elapsed">playing</span></div>';
    }
    return `<div class="arena-progress-seg" data-state="pending">${series.status === 'running' ? 'to play' : 'not played'}</div>`;
  });
  $('arena-progression-bar').innerHTML = `
    <div class="arena-progression-label">Results</div>
    <div class="arena-progression-segments">${segments.join('')}</div>`;

  $('arena-live-section').hidden = !(series.status === 'running' && running?.matchId);
  if (running?.matchId) {
    $('arena-live-status').innerHTML = `Match ${running.number} is being played. <a class="arena-live-match-link" href="#/matches/${esc(running.matchId)}">Watch it live</a>`;
  }

  const banner = $('arena-result-banner');
  banner.hidden = series.status === 'running';
  if (series.status === 'errored') {
    banner.innerHTML = `<div class="arena-error-banner"><span class="arena-error-banner-icon">✕</span><div><strong>The series stopped</strong>
      <div class="arena-error-banner-detail">${esc(series.error || 'No reason was recorded. The server log has the details.')}</div></div></div>`;
  } else if (!banner.hidden) {
    const winner = score.team_a === score.team_b ? '' : names[score.team_a > score.team_b ? 0 : 1];
    const goals = SIDES.map((side) => played.reduce((sum, m) => sum + m.final_score[side], 0));
    banner.innerHTML = `
      <div class="arena-banner-headline">${winner ? `${winner} wins the series` : 'The series is level'}</div>
      <div class="arena-banner-sequence">Goals over all matches: ${goals[0]}–${goals[1]}</div>`;
  }

  $('arena-matches-list').innerHTML = played.length ? played.map((m) => listRow({
    id: m.match_id,
    title: `Match ${m.match_number} <span class="score">${m.final_score.team_a}–${m.final_score.team_b}</span>`,
    detail: m.result === 'tie' ? 'Draw' : `${esc(sideName(series, m.result))} won`,
    label: `Match ${m.match_number}`, open: `location.hash='#/matches/${m.match_id}'`,
    actions: [{ name: 'Watch', run: `location.hash='#/matches/${m.match_id}'` }],
  })).join('') : '<div class="dimer arena-no-matches">No match has finished yet.</div>';

  const seeds = played.map((m) => m.seed).filter((seed) => seed !== undefined);
  // What they played then; a team may have got another strategy since.
  const playedWith = SIDES.map((side) => series.strategies?.[side]).filter(Boolean);
  $('arena-config-footer').innerHTML = `${playedWith.length === 2 ? `Strategies: ${playedWith.map(esc).join(' and ')} · ` : ''}Match config: ${esc(series.config_name || '—')}${seeds.length ? ` · Seeds: ${seeds.join(', ')}` : ''}`;
}

function openStream(id) {
  stream = new EventSource(`/api/arena/${encodeURIComponent(id)}/stream`);
  const on = (name, handle) => stream.addEventListener(name, (event) => {
    if (seriesId !== id) return;
    let data = {};
    try { data = JSON.parse(event.data); } catch { /* the event name is enough */ }
    handle(data);
    loadSeries();
  });
  on('match-started', (data) => { running = { number: data.match_number, matchId: data.match_id, since: Date.parse(data.started_at) || Date.now() }; });
  on('match-completed', () => { running = null; });
  on('series-completed', closeStream);
  on('series-errored', closeStream);
  ticker = setInterval(() => {
    const seconds = running ? Math.max(0, Math.floor((Date.now() - running.since) / 1000)) : 0;
    const el = document.querySelector('#arena-progression-bar .arena-elapsed');
    if (el && running) el.textContent = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
  }, 1000);
}

function closeStream() {
  stream?.close();
  clearInterval(ticker);
  stream = running = null;
}

// ── New series ──────────────────────────────────────────────────

let sides = {};
const savedForm = () => { try { return JSON.parse(localStorage.getItem(FORM_KEY)) || {}; } catch { return {}; } };

function readForm() {
  return {
    format: document.querySelector('input[name="series-format"]:checked')?.value || '3-match',
    config_name: $('arena-config-select').value,
    a: sides.a?.read(),
    b: sides.b?.read(),
    seed: $('arena-seed').value.trim(),
  };
}

function keepForm() {
  try { localStorage.setItem(FORM_KEY, JSON.stringify(readForm())); } catch { /* private mode */ }
}

async function openForm() {
  show('new', 'ARENA · NEW', true);
  const saved = savedForm();
  formError('');
  for (const input of document.querySelectorAll('input[name="series-format"]')) input.checked = input.value === (saved.format || '3-match');
  $('arena-seed').value = saved.seed || '';
  const form = $('arena-new-form');
  form.onchange = () => { formError(''); keepForm(); };
  form.onsubmit = (event) => { event.preventDefault(); startSeries(); };
  $('arena-cancel-btn').onclick = () => { location.hash = '#/arena'; };
  try {
    const [response] = await Promise.all([fetch('/api/config/match'), loadLibrary()]);
    if (!response.ok) throw new Error(`Server returned ${response.status}`);
    const configs = await response.json();
    const select = $('arena-config-select');
    const last = usualConfig(configs.map(({ name }) => name), saved.config_name);
    select.innerHTML = '<option value="">Choose a config</option>'
      + configs.map(({ name }) => `<option value="${esc(name)}"${name === last ? ' selected' : ''}>${esc(name)}</option>`).join('');
    const changed = () => { formError(''); keepForm(); };
    sides = { a: sidePicker($('arena-side-a'), 'HOME', saved.a, changed), b: sidePicker($('arena-side-b'), 'AWAY', saved.b, changed) };
    const config = () => {
      const teams = configs.find(({ name }) => name === select.value)?.summary.teams;
      sides.a.teamIfEmpty(teams?.team_a);
      sides.b.teamIfEmpty(teams?.team_b);
    };
    select.onchange = config;
    config();
  } catch (error) {
    console.error('[arena] form:', error);
    formError('Could not load teams and configs. Is the server running?');
  }
}

function formError(text) {
  $('arena-form-error').hidden = !text;
  $('arena-form-error').textContent = text;
}

async function startSeries() {
  const { seed, a, b, ...body } = readForm();
  if (!a || !b) return undefined;   // teams are still loading
  const wrong = sideProblem('the home team', a) || sideProblem('the away team', b) || (!body.config_name && 'Choose a match config.');
  if (wrong) return formError(wrong);
  Object.assign(body, { team_a: a.team, team_b: b.team });
  if (seed) body.seed_override = Number(seed);
  if (seed && !(Number.isInteger(body.seed_override) && body.seed_override >= 0)) return formError('The seed is a whole number, 0 or higher.');
  formError('');
  const button = $('arena-start-btn');
  button.disabled = true;
  try {
    const response = await fetch('/api/arena', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
      const detail = Array.isArray(result.detail) ? result.detail.map((d) => d.msg).join('; ') : result.detail;
      throw new Error(detail || `Server returned ${response.status}`);
    }
    location.hash = `#/arena/${result.series_id}`;
  } catch (error) {
    formError(`Could not start the series: ${error.message}`);
  } finally {
    button.disabled = false;
  }
}

// ── Section API for the shell ───────────────────────────────────

window.arenaSection = {
  activate({ subsection }) {
    closeStream();
    seriesId = null;
    if (!subsection) openList();
    else if (subsection === 'new') openForm();
    else openSeries(subsection);
  },
  deactivate() {
    closeStream();
    seriesId = null;
    document.querySelector('#right-cap .arena-back-btn')?.remove();
    dismissOpenDeleteConfirmModal();
  },
};
window.arenaDeleteSeries = deleteSeries;
window.arenaRetryList = openList;
window.arenaRetryDetail = () => openSeries(seriesId);
