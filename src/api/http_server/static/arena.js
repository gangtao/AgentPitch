// arena.js: series of matches between two teams.
// Routes: #/arena (list), #/arena/new (form), #/arena/<series_id> (one series)
//
// A series compares two teams and only plays: their strategies stay the same from the first match to the
// last (issue #236). Every match has its own seed.

import { showDeleteConfirmModal, dismissOpenDeleteConfirmModal } from './modals.js';
import { esc, listRow, notFound, loadingRows, strategyName } from './list-row.js';
import { shirtOf, configHelp, configOptions, loadConfigs, loadLibrary, sidePickers, sideProblem } from './entrants.js';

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
const sideName = (s, side) => Lang.team(s.names?.[side]) || s.strategies?.[side] || s.models?.[side] || 'unknown';

function show(view, subtitle, back) {

  for (const name of ['list', 'detail', 'new']) $(`arena-${name}-view`).hidden = name !== view;
  window.shell?.updateSubtitle(subtitle);
  document.querySelector('#right-cap .arena-back-btn')?.remove();
  if (back) {
    window.shell?.updateRightCap(`<button class="btn-link arena-back-btn" onclick="location.hash='#/arena'">${tr('common.back')}</button>`);
  }
}

// ── List ────────────────────────────────────────────────────────

async function openList() {
  show('list', tr('page.arena'));
  const list = $('arena-list');
  list.innerHTML = loadingRows(3);
  $('arena-count').textContent = tr('common.loading');
  try {
    const [response] = await Promise.all([fetch('/api/arena'), shirtsKnown()]);
    if (!response.ok) throw new Error(`Server returned ${response.status}`);
    summaries = await response.json();
  } catch (error) {
    console.error('[arena] list:', error);
    $('arena-count').textContent = tr('common.error');
    list.innerHTML = `<div class="arena-list-error"><div class="arena-error-message">${tr('arena.failed')}</div>
      <button class="btn btn-sm" onclick="arenaRetryList()">${tr('common.retry')}</button></div>`;
    return;
  }
  $('arena-count').textContent = tr('count.series', { n: summaries.length });
  list.innerHTML = summaries.length ? summaries.map(row).join('') : `
    <div class="list-empty-state">
      <div class="empty-heading">${tr('arena.none')}</div>
      <div class="empty-subtext">${tr('arena.none_hint')}</div>
      <button class="btn btn-primary" onclick="location.hash='#/arena/new'">${tr('arena.new')}</button>
    </div>`;
}

const shirtsKnown = () => loadLibrary().catch((error) => console.error('[arena.js] shirts:', error));

/** Both teams with their shirts and what stands between them. */
const tieHtml = (s, score, won) => `<span class="tie"><span class="side a">${won === 'team_a' ? `<b>${esc(sideName(s, 'team_a'))}</b>` : esc(sideName(s, 'team_a'))}</span>${shirtOf(s.teams?.team_a)}<span class="score">${score.team_a}–${score.team_b}</span>${shirtOf(s.teams?.team_b)}<span class="side">${won === 'team_b' ? `<b>${esc(sideName(s, 'team_b'))}</b>` : esc(sideName(s, 'team_b'))}</span></span>`;

function row(s) {
  const score = totalScore(s);
  const names = SIDES.map((side) => sideName(s, side));
  return listRow({
    id: s.series_id, tag: 'data-series-id',
    title: tieHtml(s, score),
    detail: [tr('count.match', { n: matchesIn(s) }), score.ties ? tr('count.drawn', { n: score.ties }) : '', esc(s.config_name || '—'),
      s.status === 'errored' && s.error ? esc(s.error) : ''].filter(Boolean).join(' · '),
    when: s.started_iso, status: s.status, label: tr('matches.against', { a: names[0], b: names[1] }),
    open: `location.hash='#/arena/${s.series_id}'`,
    actions: [{ name: tr('common.view'), run: `location.hash='#/arena/${s.series_id}'` },
      { name: tr('common.delete'), danger: true, run: `arenaDeleteSeries('${s.series_id}')` }],
  });
}

function deleteSeries(id) {
  const score = totalScore(summaries.find((s) => s.series_id === id) || {});
  const played = score.team_a + score.team_b + score.ties;
  showDeleteConfirmModal({
    title: tr('arena.delete'),
    body: tr('arena.delete_body'),
    option: played ? tr('arena.delete_matches', { n: played }) : '',
    onConfirm: async (ctx) => {
      ctx.setBusy(tr('common.deleting'));
      try {
        const response = await fetch(`/api/arena/${encodeURIComponent(id)}${ctx.option() ? '?cascade=true' : ''}`, { method: 'DELETE' });
        if (!response.ok) throw new Error(`Server returned ${response.status}`);
        ctx.close();
        openList();
      } catch (error) {
        console.error('[arena] delete:', error);
        ctx.setError(tr('common.delete_failed'));
      }
    },
  });
}

// ── One series ──────────────────────────────────────────────────

async function openSeries(id) {
  show('detail', `${tr('page.arena')} · ${tr('page.detail')}`, true);
  closeStream();
  seriesId = id;
  $('arena-series-header').innerHTML = `<div class="dimer">${tr('common.loading')}</div>`;
  for (const part of ['arena-progression-bar', 'arena-matches-list', 'arena-config-footer']) $(part).innerHTML = '';
  $('arena-live-section').hidden = $('arena-result-banner').hidden = true;
  await loadSeries();
  if (series?.status === 'running' && seriesId === id) openStream(id);
}

async function loadSeries() {
  const id = seriesId;
  let problem = '';
  try {
    const [response] = await Promise.all([fetch(`/api/arena/${encodeURIComponent(id)}`), shirtsKnown()]);
    if (response.ok) {
      series = await response.json();
      window.shell?.updateSubtitle(`${tr('page.arena')} · ${tr('matches.versus', { a: sideName(series, 'team_a'), b: sideName(series, 'team_b') })}`);
    } else if (response.status === 404) problem = 'none';
    else problem = tr('common.server_returned', { code: response.status });
  } catch {
    problem = tr('arena.failed');
  }
  if (seriesId !== id) return;
  if (problem) {
    series = null;
    $('arena-series-header').innerHTML = problem === 'none' ? notFound(tr('arena.missing'), '#/arena') : `<div class="arena-not-found"><div class="arena-error-message">${esc(problem)}</div>
      <button class="btn btn-sm" onclick="arenaRetryDetail()">${tr('common.retry')}</button></div>`;
    return;
  }
  renderSeries();
}

function renderSeries() {
  const total = matchesIn(series);
  const score = totalScore(series);
  const played = (series.matches || []).filter((m) => m.final_score);
  const names = SIDES.map((side) => esc(sideName(series, side)));

  $('arena-series-header').innerHTML = `
    <div class="arena-series-header-inner">
      <span class="arena-header-score">${tieHtml(series, score)}</span>
      <span class="arena-header-status dimer">${series.status === 'running' ? tr('arena.match_of', { n: Math.min(played.length + 1, total), total })
        : [tr('arena.played', { n: played.length }), score.ties ? tr('count.drawn', { n: score.ties }) : ''].filter(Boolean).join(', ')}</span>
    </div>`;

  const segments = Array.from({ length: total }, (_, i) => {
    const match = played[i];
    if (match) return `<div class="arena-progress-seg" data-state="${esc(match.result)}">${match.result === 'tie' ? '' : shirtOf(series.teams?.[match.result])}${match.final_score.team_a}–${match.final_score.team_b}</div>`;
    if (series.status === 'running' && i === played.length) {
      return `<div class="arena-progress-seg" data-state="running"><span class="arena-running-dot">●</span> <span class="arena-elapsed">${tr('arena.playing')}</span></div>`;
    }
    return `<div class="arena-progress-seg" data-state="pending">${series.status === 'running' ? tr('arena.to_play') : tr('arena.not_played')}</div>`;
  });
  $('arena-progression-bar').innerHTML = `
    <div class="arena-progression-label">${tr('arena.results')}</div>
    <div class="arena-progression-segments">${segments.join('')}</div>`;

  $('arena-live-section').hidden = !(series.status === 'running' && running?.matchId);
  if (running?.matchId) {
    $('arena-live-status').innerHTML = `${tr('arena.being_played', { n: running.number })} <a class="arena-live-match-link" href="#/matches/${esc(running.matchId)}">${tr('arena.watch_live')}</a>`;
  }

  const banner = $('arena-result-banner');
  banner.hidden = series.status === 'running';
  if (series.status === 'errored') {
    banner.innerHTML = `<div class="arena-error-banner"><span class="arena-error-banner-icon">✕</span><div><strong>${tr('arena.stopped')}</strong>
      <div class="arena-error-banner-detail">${esc(series.error || tr('run.no_reason'))}</div></div></div>`;
  } else if (!banner.hidden) {
    const winner = score.team_a === score.team_b ? '' : names[score.team_a > score.team_b ? 0 : 1];
    const goals = SIDES.map((side) => played.reduce((sum, m) => sum + m.final_score[side], 0));
    banner.innerHTML = `
      <div class="arena-banner-headline">${winner ? tr('arena.winner', { team: winner }) : tr('arena.level')}</div>
      <div class="arena-banner-sequence">${tr('arena.goals', { score: `${goals[0]}–${goals[1]}` })}</div>`;
  }

  $('arena-matches-list').innerHTML = played.length ? played.map((m) => listRow({
    id: m.match_id,
    title: tieHtml(series, m.final_score, m.result),
    detail: `${tr('arena.match_n', { n: m.match_number })} · ` + (m.result === 'tie' ? tr('arena.draw') : tr('arena.won', { team: esc(sideName(series, m.result)) })),
    label: tr('arena.match_n', { n: m.match_number }), open: `location.hash='#/matches/${m.match_id}'`,
    actions: [{ name: tr('arena.watch'), run: `location.hash='#/matches/${m.match_id}'` }],
  })).join('') : `<div class="dimer arena-no-matches">${tr('arena.no_matches')}</div>`;

  const seeds = played.map((m) => m.seed).filter((seed) => seed !== undefined);
  // What they played then; a team may have got another strategy since.
  const playedWith = SIDES.map((side) => series.strategies?.[side]).filter(Boolean);
  $('arena-config-footer').innerHTML = [playedWith.length === 2 ? tr('arena.strategies', { a: esc(strategyName(playedWith[0])), b: esc(strategyName(playedWith[1])) }) : '',
    tr('arena.config', { name: esc(series.config_name || '—') }), seeds.length ? tr('arena.seeds', { seeds: seeds.join(', ') }) : ''].filter(Boolean).join(' · ');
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

let sides = null;
const savedForm = () => { try { return JSON.parse(localStorage.getItem(FORM_KEY)) || {}; } catch { return {}; } };

function readForm() {
  return {
    format: document.querySelector('input[name="series-format"]:checked')?.value || '3-match',
    config_name: $('arena-config-select').value,
    ...sides?.read(),
    seed: $('arena-seed').value.trim(),
  };
}

function keepForm() {
  try { localStorage.setItem(FORM_KEY, JSON.stringify(readForm())); } catch { /* private mode */ }
}

async function openForm() {
  show('new', `${tr('page.arena')} · ${tr('page.new')}`, true);
  const saved = savedForm();
  formError('');
  for (const input of document.querySelectorAll('input[name="series-format"]')) input.checked = input.value === (saved.format || '3-match');
  $('arena-seed').value = saved.seed || '';
  const form = $('arena-new-form');
  form.onchange = () => { formError(''); keepForm(); };
  form.onsubmit = (event) => { event.preventDefault(); startSeries(); };
  $('arena-cancel-btn').onclick = () => { location.hash = '#/arena'; };
  try {
    const [configs] = await Promise.all([loadConfigs(), loadLibrary()]);
    const select = $('arena-config-select');
    select.innerHTML = configOptions(configs, saved.config_name);
    sides = sidePickers({ a: $('arena-side-a'), b: $('arena-side-b') }, saved, () => { formError(''); keepForm(); });
    const config = () => {
      const chosen = configs.find(({ name }) => name === select.value);
      $('arena-config-help').textContent = configHelp(chosen);
      sides.setPlayers(chosen?.summary.players);
    };
    select.onchange = config;
    config();
  } catch (error) {
    console.error('[arena] form:', error);
    formError(tr('play.load_failed'));
  }
}

function formError(text) {
  $('arena-form-error').hidden = !text;
  $('arena-form-error').textContent = text;
}

async function startSeries() {
  const { seed, a, b, ...body } = readForm();
  if (!a || !b) return undefined;   // teams are still loading
  const wrong = sideProblem('a', a) || sideProblem('b', b) || (!body.config_name && tr('play.choose_config_first'));
  if (wrong) return formError(wrong);
  Object.assign(body, { team_a: a.team, team_b: b.team });
  if (seed) body.seed_override = Number(seed);
  if (seed && !(Number.isInteger(body.seed_override) && body.seed_override >= 0)) return formError(tr('play.seed_wrong'));
  formError('');
  const button = $('arena-start-btn');
  button.disabled = true;
  try {
    const response = await fetch('/api/arena', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(Lang.message(result) || tr('common.server_returned', { code: response.status }));
    }
    location.hash = `#/arena/${result.series_id}`;
  } catch (error) {
    formError(tr('arena.start_failed', { error: error.message }));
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
