// Agent Pitch — League Section Module
// Implements 3 sub-views: List, Detail, New
// Route pattern: #/league | #/league/new | #/league/<league_id>

import { configHelp, configOptions, fits, keptTeams, loadConfigs, loadLibrary, playsHtml, problemOf, shirtOf, sized, suggestTeams, datedName, teamGroups } from './entrants.js';
import { listRow, notFound, loadingRows, statusPill } from './list-row.js';
import { showDeleteConfirmModal } from './modals.js';

// ── State ───────────────────────────────────────────────────────
let currentSubView = 'list';
let currentLeagueId = null;
let leagueListData = [];
let currentLeagueData = null;
let sseSource = null;

// ── Sub-view Routing ────────────────────────────────────────────

function parseRoute(route) {
  const { section, subsection } = route;
  if (section !== 'league') return { subView: 'list', leagueId: null };
  if (!subsection) return { subView: 'list', leagueId: null };
  if (subsection === 'new') return { subView: 'new', leagueId: null };
  return { subView: 'detail', leagueId: subsection };
}

function leagueNavigateSubView(subView, leagueId = null) {
  if (subView === 'detail' && leagueId) {
    window.location.hash = `#/league/${leagueId}`;
  } else if (subView === 'new') {
    window.location.hash = '#/league/new';
  } else {
    window.location.hash = '#/league';
  }
}

// ── Right-cap back button ───────────────────────────────────────

function mountLeagueBackButton(label, targetHash) {
  const rightCap = document.getElementById('right-cap');
  if (!rightCap) return;
  if (rightCap.querySelector('.league-back-btn')) return;
  const btn = document.createElement('button');
  btn.className = 'btn-link league-back-btn';
  btn.textContent = label;
  btn.onclick = () => { window.location.hash = targetHash; };
  rightCap.innerHTML = '';
  rightCap.appendChild(btn);
}

function unmountLeagueBackButton() {
  const rightCap = document.getElementById('right-cap');
  const btn = rightCap && rightCap.querySelector('.league-back-btn');
  if (btn) btn.remove();
}

// ── Sub-view visibility ─────────────────────────────────────────

function showOnlySubView(activeId) {
  ['league-list-view', 'league-detail-view', 'league-new-view'].forEach(id => {
    const el = document.getElementById(id);
    if (!el) return;
    id === activeId ? el.removeAttribute('hidden') : el.setAttribute('hidden', '');
  });
}

function updateSubtitle(text) {
  window.dispatchEvent(new CustomEvent('shell:subtitleChanged', {
    detail: { subtitle: text }
  }));
}

function escapeHtml(s) {
  return String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

// ── SSE ─────────────────────────────────────────────────────────

function closeSseSource() {
  if (sseSource) { sseSource.close(); sseSource = null; }
}

function openSseSource(leagueId) {
  closeSseSource();
  sseSource = new EventSource(`/api/leagues/${encodeURIComponent(leagueId)}/stream`);

  sseSource.addEventListener('league-match-completed', (e) => {
    try {
      const data = JSON.parse(e.data);
      updateMatchRow(data);
    } catch {}
  });

  sseSource.addEventListener('league-matchday-started', (e) => {
    try {
      const data = JSON.parse(e.data);
      updateMatchdayStatus(data.matchday_number, 'running');
    } catch {}
  });

  sseSource.addEventListener('league-match-started', (e) => {
    try {
      const data = JSON.parse(e.data);
      updateMatchRowStatus(data.match_slot, data.match_id, 'running');
    } catch {}
  });

  sseSource.addEventListener('league-matchday-completed', (e) => {
    try {
      const data = JSON.parse(e.data);
      updateMatchdayStatus(data.matchday_number, 'complete');
      if (currentLeagueData && data.standings) {
        currentLeagueData.standings = data.standings;
        renderStandings(currentLeagueData.standings);
      }
    } catch {}
  });

  sseSource.addEventListener('league-completed', (e) => {
    closeSseSource();
    loadLeagueDetail(leagueId);
  });

  sseSource.addEventListener('league-errored', () => {
    closeSseSource();
    loadLeagueDetail(leagueId);
  });
}

function updateMatchRow(data) {
  const { match_slot, result, score } = data;
  const rowEl = document.querySelector(`[data-match-slot="${escapeHtml(match_slot)}"]`);
  if (!rowEl) return;
  const scoreEl = rowEl.querySelector('.league-match-score');
  const linkEl = rowEl.querySelector('.league-match-link');
  if (scoreEl) scoreEl.textContent = score ? `${score.team_a}–${score.team_b}` : '—';
  rowEl.dataset.result = result || '';
  if (linkEl) linkEl.textContent = tr('cup.replay');
  rowEl.dataset.status = 'complete';
}

function updateMatchRowStatus(matchSlot, matchId, status) {
  const rowEl = document.querySelector(`[data-match-slot="${escapeHtml(matchSlot)}"]`);
  if (!rowEl) return;
  rowEl.dataset.status = status;
  if (matchId) {
    const linkEl = rowEl.querySelector('.league-match-link');
    if (linkEl) {
      linkEl.textContent = tr('arena.watch');
      linkEl.setAttribute('href', `#/matches/${encodeURIComponent(matchId)}`);
    }
  }
}

const MATCHDAY = { pending: tr('league.day.pending'), running: tr('league.day.running'), complete: tr('league.day.complete') };

function updateMatchdayStatus(matchdayNumber, status) {
  const el = document.querySelector(`[data-matchday="${matchdayNumber}"]`);
  if (!el) return;
  el.dataset.status = status;
  const statusEl = el.querySelector('.league-matchday-status');
  if (statusEl) statusEl.textContent = MATCHDAY[status] || status;
}

// ── List Sub-view ────────────────────────────────────────────────

function renderLeagueListSubView() {
  currentSubView = 'list';
  currentLeagueId = null;
  closeSseSource();
  showOnlySubView('league-list-view');
  updateSubtitle(tr('page.league'));
  unmountLeagueBackButton();
  loadLeagueList();
}

async function loadLeagueList() {
  const listEl = document.getElementById('league-list');
  const countEl = document.getElementById('league-count');
  if (listEl) listEl.innerHTML = '' + loadingRows(3) + '';

  try {
    const response = await fetch('/api/leagues');
    if (!response.ok) throw new Error(`${response.status}`);
    leagueListData = await response.json();
  } catch (err) {
    if (listEl) listEl.innerHTML = `<div class="league-list-error"><div class="league-error-message">${tr('league.list_failed')}</div></div>`;
    return;
  }

  if (countEl) countEl.textContent = tr('count.league', { n: leagueListData.length });

  if (!listEl) return;
  if (leagueListData.length === 0) {
    listEl.innerHTML = `
      <div class="list-empty-state">
        <div class="empty-heading">${tr('league.none')}</div>
        <div class="empty-subtext">${tr('league.none_hint')}</div>
        <button class="btn btn-primary" onclick="window.leagueNavigateSubView('new')">${tr('league.new')}</button>
      </div>`;
    return;
  }
  listEl.innerHTML = leagueListData.map(renderLeagueRow).join('');
}

function renderLeagueRow({ league_id: id, name, status, team_count: teams, num_rounds: rounds, created_iso: when, champion }) {
  return listRow({
    id, tag: 'data-league-id',
    title: champion ? tr('cup.won_by', { name: `<b>${escapeHtml(Lang.text(name) || id)}</b>`, team: escapeHtml(Lang.team(champion)) }) : `<b>${escapeHtml(Lang.text(name) || id)}</b>`,
    detail: `${tr('count.team', { n: teams })} · ${tr(rounds === 2 ? 'league.twice_short' : 'league.once_short')}`,
    when, status, label: tr('league.one', { name: name || id }),
    open: `window.leagueOpenDetail('${id}')`,
    actions: [{ name: tr('common.view'), run: `window.leagueOpenDetail('${id}')` }, { name: tr('common.delete'), danger: true, run: `window.leagueDelete('${id}')` }],
  });
}

// ── Detail Sub-view ──────────────────────────────────────────────

function renderLeagueDetailSubView(leagueId) {
  currentSubView = 'detail';
  currentLeagueId = leagueId;
  closeSseSource();
  showOnlySubView('league-detail-view');
  updateSubtitle(`${tr('page.league')} · ${tr('page.detail')}`);
  mountLeagueBackButton(tr('common.back'), '#/league');
  loadLeagueDetail(leagueId);
}

async function loadLeagueDetail(leagueId) {
  const headerEl = document.getElementById('league-detail-header');
  if (headerEl) headerEl.innerHTML = `<div class="dimer">${tr('common.loading')}</div>`;

  try {
    const response = await fetch(`/api/leagues/${encodeURIComponent(leagueId)}`);
    if (!response.ok) {
      if (response.status === 404) {
        if (headerEl) headerEl.innerHTML = notFound(tr('league.missing'), '#/league');
        return;
      }
      throw new Error(`${response.status}`);
    }
    currentLeagueData = await response.json();
    await loadLibrary().catch((error) => console.error('[league.js] shirts:', error));
    updateSubtitle(`${tr('page.league')} · ${Lang.text(currentLeagueData.name) || tr('page.detail')}`);
    renderLeagueDetail(currentLeagueData);
    if (['running', 'pending'].includes(currentLeagueData.status) && !sseSource) {
      openSseSource(leagueId);
    }
  } catch (err) {
    if (headerEl) headerEl.innerHTML = `<div class="league-error-message">${tr('league.failed')}</div>`;
  }
}

function renderLeagueDetail(league) {
  renderLeagueHeader(league);
  renderStandings(league.standings || [], Object.fromEntries((league.teams || []).map((t) => [t.slot, shirtOf(t.team)])));
  renderMatchdays(league);
  renderLeagueResultBanner(league);
}

function renderLeagueHeader(league) {
  const headerEl = document.getElementById('league-detail-header');
  if (!headerEl) return;
  const totalMatchdays = (league.matchdays || []).length;
  const completedMatchdays = (league.matchdays || []).filter(md => md.status === 'complete').length;
  const progressText = league.status === 'complete'
    ? ''
    : tr('league.progress', { n: completedMatchdays + 1, total: totalMatchdays });
  headerEl.innerHTML = `
    <div class="league-detail-title">${escapeHtml(Lang.text(league.name) || league.league_id)}</div>
    <div class="league-detail-meta">
      ${statusPill(league.status)}
      <span class="dimer">${escapeHtml(league.config_name)} · ${tr('count.team', { n: (league.teams || []).length })} · ${tr(league.num_rounds === 2 ? 'league.twice_short' : 'league.once_short')}</span>
      <span class="dimer">${escapeHtml(progressText)}</span>
    </div>
  `;
}

function renderLeagueResultBanner(league) {
  const bannerEl = document.getElementById('league-result-banner');
  if (!bannerEl) return;
  if (league.status === 'complete' && league.champion) {
    bannerEl.innerHTML = `<span class="league-champion-text">${tr('league.champion', { team: escapeHtml(Lang.team(league.champion)) })}</span>`.replace(/^/, shirtOf((league.teams || []).find((t) => t.name === league.champion)?.team));
    bannerEl.removeAttribute('hidden');
  } else {
    bannerEl.setAttribute('hidden', '');
  }
}

function renderStandings(standings, shirts) {
  const container = document.getElementById('league-standings-container');
  if (!container) return;
  if (!standings || standings.length === 0) {
    container.innerHTML = `<div class="dimer">${tr('league.no_table')}</div>`;
    return;
  }
  const rows = standings.map(s => `
    <tr class="league-standing-row ${s.rank === 1 ? 'league-leader' : ''}">
      <td class="league-rank">${s.rank}</td>
      <td class="league-team-name">${shirts[s.slot] || shirtOf()}${escapeHtml(Lang.team(s.name) || s.strategy_name)}</td>
      <td>${s.played}</td>
      <td>${s.won}</td>
      <td>${s.drawn}</td>
      <td>${s.lost}</td>
      <td>${s.goals_for}</td>
      <td>${s.goals_against}</td>
      <td>${s.goal_diff > 0 ? '+' : ''}${s.goal_diff}</td>
      <td class="league-pts"><strong>${s.points}</strong></td>
    </tr>
  `).join('');
  container.innerHTML = `
    <h3 class="league-section-heading">${tr('league.table')}</h3>
    <table class="league-standings-table">
      <thead>
        <tr>
          <th>#</th><th>${tr('league.column.team')}</th><th>${tr('league.column.played')}</th><th>${tr('league.column.won')}</th><th>${tr('league.column.drawn')}</th><th>${tr('league.column.lost')}</th>
          <th>${tr('league.column.for')}</th><th>${tr('league.column.against')}</th><th>${tr('league.column.difference')}</th><th>${tr('league.column.points')}</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table>
  `;
}

function renderMatchdays(league) {
  const container = document.getElementById('league-matchdays-container');
  if (!container) return;
  const matchdays = league.matchdays || [];
  const slotToName = {}, shirts = {};
  (league.teams || []).forEach(t => { shirts[t.slot] = shirtOf(t.team); slotToName[t.slot] = Lang.team(t.name) || t.strategy_name; });

  const runningIdx = matchdays.findIndex(md => md.status === 'running');
  const firstPendingIdx = matchdays.findIndex(md => md.status === 'pending');
  const expandIdx = runningIdx >= 0 ? runningIdx : firstPendingIdx >= 0 ? firstPendingIdx : matchdays.length - 1;

  const sections = matchdays.map((md, idx) => {
    // A short league that is over shows everything.
    const isOpen = idx === expandIdx || league.status === 'complete' && matchdays.length <= 6;
    const matchRows = (md.matches || []).map(m => {
      const nameA = escapeHtml(slotToName[m.team_a_slot] || tr('cup.slot', { n: m.team_a_slot }));
      const nameB = escapeHtml(slotToName[m.team_b_slot] || tr('cup.slot', { n: m.team_b_slot }));
      const score = m.final_score ? `${m.final_score.team_a}–${m.final_score.team_b}` : '—';
      const linkLabel = m.status === 'running' ? tr('arena.watch') : m.status === 'complete' ? tr('cup.replay') : '';
      const linkHtml = (m.match_id && linkLabel)
        ? `<a href="#/matches/${encodeURIComponent(m.match_id)}" class="league-match-link">${linkLabel}</a>`
        : `<span class="league-match-link"></span>`;
      return `
        <div class="league-match-row" data-match-slot="${escapeHtml(m.match_slot)}" data-status="${m.status}" data-result="${m.result || ''}">
          <span class="league-match-team is-a">${nameA}</span>${shirts[m.team_a_slot] || shirtOf()}
          <span class="league-match-score">${score}</span>
          ${shirts[m.team_b_slot] || shirtOf()}<span class="league-match-team is-b">${nameB}</span>
          ${linkHtml}
        </div>
      `;
    }).join('');
    const playing = new Set((md.matches || []).flatMap((m) => [m.team_a_slot, m.team_b_slot]));
    const resting = (league.teams || []).filter((t) => !playing.has(t.slot)).map((t) => slotToName[t.slot]);
    const restRow = resting.length ? `<div class="league-rest">${tr('league.rest', { n: resting.length, teams: escapeHtml(resting.join(tr('list.comma'))) })}</div>` : '';
    return `
      <details class="league-matchday" data-matchday="${md.matchday_number}" data-status="${md.status}" ${isOpen ? 'open' : ''}>
        <summary class="league-matchday-summary">
          ${tr('league.matchday', { n: md.matchday_number })}
          <span class="league-matchday-status">${MATCHDAY[md.status] || md.status}</span>
        </summary>
        <div class="league-matchday-matches">${matchRows}${restRow}</div>
      </details>
    `;
  }).join('');

  container.innerHTML = `<h3 class="league-section-heading">${tr('league.matchdays')}</h3>${sections}`;
}

// ── New League Sub-view ──────────────────────────────────────────

function renderLeagueNewSubView() {
  currentSubView = 'new';
  closeSseSource();
  showOnlySubView('league-new-view');
  updateSubtitle(`${tr('page.league')} · ${tr('page.new')}`);
  mountLeagueBackButton(tr('common.back'), '#/league');
  initLeagueNewForm();
}

const FORM_KEY = 'ap_league_lastForm';   // the form stays while one changes a team in Design
const keptForm = () => { try { return JSON.parse(localStorage.getItem(FORM_KEY)) || {}; } catch { return {}; } };

function keepForm() {
  try {
    localStorage.setItem(FORM_KEY, JSON.stringify({
      name: document.getElementById('league-name-input').value,
      config_name: document.getElementById('league-config-select').value,
      num_rounds: document.querySelector('input[name="league-rounds"]:checked')?.value || '1',
      teams: Array.from(document.querySelectorAll('input[name="league-team"]:checked')).map((el) => el.value),
    }));
  } catch { /* private mode */ }
}

/** The teams that start with so many players; `wanted` is the set of the chosen ones. */
function showLeagueTeams(pickerEl, players, wanted) {
  const box = (t) => `
    <div class="league-team">
      <label class="league-team-checkbox"><input type="checkbox" name="league-team" value="${escapeHtml(t.slug)}"${problemOf(t.tactics) ? ' disabled' : wanted.has(t.slug) ? ' checked' : ''}>${shirtOf(t.slug)}${escapeHtml(players ? t.name : sized(t))}</label>
      ${playsHtml(t.slug)}
    </div>`;
  const groups = teamGroups().map(({ pack, teams }) => ({ pack, teams: teams.filter((t) => fits(t, players)) })).filter(({ teams }) => teams.length);
  pickerEl.innerHTML = groups.map(({ pack, teams }) => `
    <h4>${escapeHtml(pack ? Lang.text(pack) : tr('play.your_teams'))}${pack && teams.length > 1 ? ` <button type="button" class="btn-link" data-pack="${escapeHtml(pack)}">${tr('league.choose_all', { n: teams.length })}</button>` : ''}</h4>
    ${teams.map(box).join('')}`).join('');
  const boxes = pickerEl.querySelectorAll('input[name="league-team"]');
  boxes.forEach((el) => {
    el.onchange = () => { if (el.checked) wanted.add(el.value); else wanted.delete(el.value); updateTeamCount(); };
  });
  // The teams of a pack, and nobody else
  pickerEl.querySelectorAll('button[data-pack]').forEach((button) => {
    button.onclick = () => {
      const slugs = groups.find((g) => g.pack === button.dataset.pack).teams.map((t) => t.slug);
      wanted.clear();
      boxes.forEach((el) => { el.checked = !el.disabled && slugs.includes(el.value); if (el.checked) wanted.add(el.value); });
      updateTeamCount();
      keepForm();
    };
  });
  updateTeamCount();
}

async function initLeagueNewForm() {
  const kept = keptForm();
  document.getElementById('league-name-input').value = kept.name || datedName(tr('nav.league'));
  for (const radio of document.querySelectorAll('input[name="league-rounds"]')) radio.checked = radio.value === (kept.num_rounds || '1');
  const configSelect = document.getElementById('league-config-select');
  const pickerEl = document.getElementById('league-team-picker');
  let configs;
  try {
    [configs] = await Promise.all([loadConfigs(), loadLibrary()]);
    configSelect.innerHTML = configOptions(configs, kept.config_name);
    const first = configs.find(({ name }) => name === configSelect.value)?.summary.players;
    const wanted = new Set(kept.teams ? keptTeams(kept.teams) : suggestTeams(4, first).filter(Boolean));   // also those that do not have the players for this config
    const show = () => {
      const config = configs.find(({ name }) => name === configSelect.value);
      document.getElementById('league-config-help').textContent = configHelp(config);
      showLeagueTeams(pickerEl, config?.summary.players, wanted);
    };
    configSelect.onchange = show;
    show();
  } catch (error) {
    console.error('[league.js] Failed to load teams and configs:', error);
    pickerEl.textContent = tr('play.load_failed');
  }

  // Form submission
  const form = document.getElementById('league-new-form');
  if (form) {
    form.onchange = keepForm;
    form.onsubmit = async (e) => {
      e.preventDefault();
      await submitLeagueForm();
    };
  }

  // Cancel button
  const cancelBtn = document.getElementById('league-cancel-btn');
  if (cancelBtn) cancelBtn.onclick = () => leagueNavigateSubView('list');
}

function updateTeamCount() {
  const checked = document.querySelectorAll('input[name="league-team"]:checked');
  const label = document.getElementById('league-team-count-label');
  if (label) {
    const n = checked.length;
    label.textContent = tr('league.selected', { n });
  }
}

async function submitLeagueForm() {
  const nameInput = document.getElementById('league-name-input');
  const configSelect = document.getElementById('league-config-select');
  const roundsRadio = document.querySelector('input[name="league-rounds"]:checked');
  const selectedTeams = Array.from(document.querySelectorAll('input[name="league-team"]:checked')).map(el => el.value);
  const errorEl = document.getElementById('league-form-error');

  if (errorEl) errorEl.setAttribute('hidden', '');

  const name = nameInput ? nameInput.value.trim() : '';
  const configName = configSelect ? configSelect.value : '';
  const numRounds = roundsRadio ? parseInt(roundsRadio.value, 10) : 1;

  if (!name) { showLeagueFormError(tr('league.name_required')); return; }
  if (!configName) { showLeagueFormError(tr('play.choose_config_first')); return; }
  if (selectedTeams.length < 2) { showLeagueFormError(tr('league.at_least')); return; }
  if (selectedTeams.length > 32) { showLeagueFormError(tr('league.at_most')); return; }

  const submitBtn = document.getElementById('league-submit-btn');
  if (submitBtn) { submitBtn.disabled = true; submitBtn.textContent = tr('common.creating'); }

  try {
    const response = await fetch('/api/leagues', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name,
        config_name: configName,
        num_rounds: numRounds,
        entrants: selectedTeams.map((team) => ({ team })),
      }),
    });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      const detail = Lang.message(body) || tr('common.server_returned', { code: response.status });
      showLeagueFormError(detail);
      return;
    }
    const { league_id } = await response.json();
    try { localStorage.removeItem(FORM_KEY); } catch { /* private mode */ }
    leagueNavigateSubView('detail', league_id);
  } catch (err) {
    showLeagueFormError(tr('league.no_server'));
  } finally {
    if (submitBtn) { submitBtn.disabled = false; submitBtn.textContent = tr('league.create'); }
  }
}

function showLeagueFormError(msg) {
  const errorEl = document.getElementById('league-form-error');
  if (!errorEl) return;
  errorEl.textContent = msg;
  errorEl.removeAttribute('hidden');
}

// ── Route Handler (called by shell.js) ──────────────────────────

function leagueHandleRoute(route = {}) {
  const { subView, leagueId } = parseRoute(route);
  if (subView === 'detail' && leagueId) {
    renderLeagueDetailSubView(leagueId);
  } else if (subView === 'new') {
    renderLeagueNewSubView();
  } else {
    renderLeagueListSubView();
  }
}

function leagueDelete(leagueId) {
  showDeleteConfirmModal({
    title: tr('league.delete'),
    body: tr('league.delete_body'),
    onConfirm: async (ctx) => {
      ctx.setBusy(tr('common.deleting'));
      const response = await fetch(`/api/leagues/${encodeURIComponent(leagueId)}`, { method: 'DELETE' });
      if (!response.ok) { ctx.setError(tr('league.delete_failed')); return; }
      ctx.close();
      if (currentSubView === 'list') loadLeagueList(); else leagueNavigateSubView('list');
    },
  });
}

function leagueOnSectionEnter(route) {
  leagueHandleRoute(route);
}

function leagueOnSectionLeave() {
  closeSseSource();
  unmountLeagueBackButton();
}

// ── Export Section Object (matches shell.js router contract) ────
window.leagueSection = {
  activate: leagueHandleRoute,
  deactivate: leagueOnSectionLeave,
};

// ── Public API (window exports) ──────────────────────────────────

window.leagueHandleRoute    = leagueHandleRoute;
window.leagueOnSectionEnter = leagueOnSectionEnter;
window.leagueOnSectionLeave = leagueOnSectionLeave;
window.leagueNavigateSubView = leagueNavigateSubView;
window.leagueOpenDetail = (id) => leagueNavigateSubView('detail', id);
window.leagueRetryList  = loadLeagueList;
window.leagueDelete     = leagueDelete;

