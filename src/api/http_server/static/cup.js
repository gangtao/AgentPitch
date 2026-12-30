// Agent Pitch — Cup Section Module
// Implements 3 sub-views: List, Detail, New
// Route pattern: #/cup | #/cup/new | #/cup/<cup_id>

import { configHelp, configOptions, findTeam, fits, keptTeams, loadConfigs, loadLibrary, playsHtml, problemOf, shirtOf, suggestTeams, datedName, teamGroups, teamOptions } from './entrants.js';
import { showDeleteConfirmModal, dismissOpenDeleteConfirmModal } from './modals.js';
import { esc, listRow, notFound, loadingRows, statusPill } from './list-row.js';

// ── State ───────────────────────────────────────────────────────
let currentSubView = 'list';  // 'list' | 'detail' | 'new'
let currentCupId = null;
let cupListData = [];
let currentCupData = null;
let isLoading = false;
let sseSource = null;  // EventSource for live cup updates
let _cupMatchStartTimes = {};  // matchId → epoch ms when match started (browser-side)
let _cupElapsedInterval = null;

// ── Sub-view Routing ────────────────────────────────────────────

/**
 * Parse a route object into a sub-view name and optional cup ID.
 * @param {{ section: string, subsection: string }} route
 * @returns {{ subView: 'list'|'detail'|'new', cupId: string|null }}
 */
function parseRoute(route) {
  const { section, subsection } = route;
  if (section !== 'cup') return { subView: 'list', cupId: null };
  if (!subsection) return { subView: 'list', cupId: null };
  if (subsection === 'new') return { subView: 'new', cupId: null };
  return { subView: 'detail', cupId: subsection };
}

/**
 * Navigate to a cup sub-view by updating the hash.
 * @param {'list'|'detail'|'new'} subView
 * @param {string|null} cupId
 */
function cupNavigateSubView(subView, cupId = null) {
  if (subView === 'detail' && cupId) {
    window.location.hash = `#/cup/${cupId}`;
  } else if (subView === 'new') {
    window.location.hash = '#/cup/new';
  } else {
    window.location.hash = '#/cup';
  }
}

// ── Right-cap back button ───────────────────────────────────────

function mountCupBackButton(label, targetHash) {
  const rightCap = document.getElementById('right-cap');
  if (!rightCap) return;
  if (rightCap.querySelector('.cup-back-btn')) return;

  const btn = document.createElement('button');
  btn.className = 'btn-link cup-back-btn';
  btn.textContent = label;
  btn.onclick = () => { window.location.hash = targetHash; };

  rightCap.innerHTML = '';
  rightCap.appendChild(btn);
}

function unmountCupBackButton() {
  const rightCap = document.getElementById('right-cap');
  const btn = rightCap && rightCap.querySelector('.cup-back-btn');
  if (btn) btn.remove();
}

// ── Sub-view visibility helpers ─────────────────────────────────

function showOnlySubView(activeId) {
  const ids = ['cup-list-view', 'cup-detail-view', 'cup-new-view'];
  ids.forEach(id => {
    const el = document.getElementById(id);
    if (!el) return;
    if (id === activeId) {
      el.removeAttribute('hidden');
    } else {
      el.setAttribute('hidden', '');
    }
  });
}

// ── Utility ─────────────────────────────────────────────────────

function updateSubtitle(subtitle) {
  window.dispatchEvent(new CustomEvent('shell:subtitleChanged', {
    detail: { subtitle }
  }));
}

function escapeHtml(str) {
  return String(str || '').replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[c]);
}

// ── List Sub-view ───────────────────────────────────────────────

/**
 * Render and load the list sub-view.
 */
function renderCupListSubView() {
  currentSubView = 'list';
  currentCupId = null;

  closeSseSource();
  showOnlySubView('cup-list-view');
  updateSubtitle(tr('page.cup'));
  unmountCupBackButton();

  loadCupList();
}

async function loadCupList() {
  if (isLoading) return;
  isLoading = true;

  renderListLoading();

  try {
    const response = await fetch('/api/cups');
    if (!response.ok) throw new Error(`Server returned ${response.status}`);
    cupListData = await response.json();
    renderCupList();
  } catch (error) {
    console.error('[cup.js] Failed to load cup list:', error);
    renderListError();
  } finally {
    isLoading = false;
  }
}

function renderListLoading() {
  const listEl = document.getElementById('cup-list');
  const countEl = document.getElementById('cup-count');
  const newBtn = document.getElementById('cup-new-btn');

  if (countEl) countEl.textContent = tr('common.loading');
  if (newBtn) newBtn.disabled = true;

  if (!listEl) return;
  listEl.innerHTML = `
    ${loadingRows(3)}
  `;
}

function renderListError() {
  const listEl = document.getElementById('cup-list');
  const countEl = document.getElementById('cup-count');
  const newBtn = document.getElementById('cup-new-btn');

  if (countEl) countEl.textContent = tr('common.error');
  if (newBtn) newBtn.disabled = false;

  if (!listEl) return;
  listEl.innerHTML = `
    <div class="cup-list-error">
      <div class="cup-error-message">${tr('cup.list_failed')}</div>
      <button class="btn btn-sm" onclick="window.cupRetryList()">${tr('common.retry')}</button>
    </div>
  `;
}

function renderCupList() {
  const listEl = document.getElementById('cup-list');
  const countEl = document.getElementById('cup-count');
  const newBtn = document.getElementById('cup-new-btn');

  if (countEl) countEl.textContent = tr('count.cup', { n: cupListData.length });
  if (newBtn) newBtn.disabled = false;

  if (!listEl) return;

  if (cupListData.length === 0) {
    listEl.innerHTML = `
      <div class="list-empty-state">
        <div class="empty-heading">${tr('cup.none')}</div>
        <div class="empty-subtext">${tr('cup.none_hint')}</div>
        <button class="btn btn-primary" onclick="window.cupNavigateSubView('new')">${tr('cup.new')}</button>
      </div>
    `;
    return;
  }

  listEl.innerHTML = cupListData.map(renderCupRow).join('');
}

function renderCupRow({ cup_id: id, name, status, config_name: config, bracket_size: size, created_iso: when, winner }) {
  return listRow({
    id, tag: 'data-cup-id',
    title: winner ? tr('cup.won_by', { name: `<b>${esc(Lang.text(name) || id)}</b>`, team: esc(Lang.team(winner)) }) : `<b>${esc(Lang.text(name) || id)}</b>`,
    detail: `${tr('count.team', { n: size || 0 })} · ${esc(config || '—')}`,
    when, status, label: tr('cup.one', { name: name || id }),
    open: `window.cupOpenDetail('${id}')`,
    actions: [{ name: tr('common.view'), run: `window.cupOpenDetail('${id}')` }, { name: tr('common.delete'), danger: true, run: `window.cupDeleteCup('${id}')` }],
  });
}

// ── Detail Sub-view ─────────────────────────────────────────────

/**
 * Render the cup detail sub-view for the given cup ID.
 * @param {string} cupId
 */
function renderCupDetailSubView(cupId) {
  currentSubView = 'detail';
  currentCupId = cupId;

  closeSseSource();
  showOnlySubView('cup-detail-view');
  updateSubtitle(`${tr('page.cup')} · ${tr('page.detail')}`);
  mountCupBackButton(tr('common.back'), '#/cup');

  loadCupDetail(cupId);
}

async function loadCupDetail(cupId) {
  clearDetailPanels();

  try {
    const response = await fetch(`/api/cups/${encodeURIComponent(cupId)}`);
    if (!response.ok) {
      if (response.status === 404) {
        renderCupNotFound(cupId);
        return;
      }
      throw new Error(`Server returned ${response.status}`);
    }

    currentCupData = await response.json();
    await loadLibrary().catch((error) => console.error('[cup.js] shirts:', error));
    updateSubtitle(`${tr('page.cup')} · ${Lang.text(currentCupData.name) || tr('page.detail')}`);
    renderDetailPanels(currentCupData);

    // Open SSE for active cups only if not already connected
    if (['running', 'pending'].includes(currentCupData.status) && !sseSource) {
      openSseSource(cupId);
    }

  } catch (error) {
    console.error('[cup.js] Failed to load cup detail:', error);
    renderDetailError(cupId);
  }
}

function clearDetailPanels() {
  const headerEl = document.getElementById('cup-detail-header');
  const bracketEl = document.getElementById('cup-bracket-container');
  const bannerEl = document.getElementById('cup-result-banner');

  if (headerEl) headerEl.innerHTML = `<div class="dimer">${tr('common.loading')}</div>`;
  if (bracketEl) bracketEl.innerHTML = '';
  if (bannerEl) { bannerEl.setAttribute('hidden', ''); bannerEl.innerHTML = ''; }
}

function renderCupNotFound(cupId) {
  const headerEl = document.getElementById('cup-detail-header');
  if (headerEl) {
    headerEl.innerHTML = notFound(tr('cup.missing'), '#/cup');
  }
}

function renderDetailError(cupId) {
  const headerEl = document.getElementById('cup-detail-header');
  if (headerEl) {
    headerEl.innerHTML = `
      <div class="cup-not-found">
        <div class="cup-error-message">${tr('cup.failed')}</div>
        <button class="btn btn-sm" onclick="window.cupRetryDetail('${cupId}')">${tr('common.retry')}</button>
        <button class="btn btn-sm" onclick="window.cupNavigateSubView('list')">${tr('common.back')}</button>
      </div>
    `;
  }
}

function renderDetailPanels(cup) {
  renderCupHeader(cup);
  renderCupBracket(cup);
  renderResultBanner(cup);
  _syncRunningMatchTimers(cup);
  if (cup.status === 'running') {
    _startElapsedTimer();
  } else {
    _stopElapsedTimer();
  }
}

// Seed _cupMatchStartTimes for any matches already running when the page loads.
// Uses Date.now() as an approximation — elapsed will count from page load, not match start.
function _syncRunningMatchTimers(cup) {
  (cup.rounds || []).forEach(round => {
    (round.matches || []).forEach(match => {
      if (match.status === 'running' && match.match_id) {
        if (!_cupMatchStartTimes[match.match_id]) {
          _cupMatchStartTimes[match.match_id] = Date.now();
        }
      }
    });
  });
}

function _startElapsedTimer() {
  if (_cupElapsedInterval) return;
  _cupElapsedInterval = setInterval(() => {
    document.querySelectorAll('.cup-elapsed[data-match-start]').forEach(span => {
      const start = parseInt(span.dataset.matchStart, 10);
      if (!start) return;
      const elapsed = Math.floor((Date.now() - start) / 1000);
      const m = Math.floor(elapsed / 60);
      const s = elapsed % 60;
      span.textContent = `${m}:${s.toString().padStart(2, '0')}`;
    });
  }, 1000);
}

function _stopElapsedTimer() {
  if (_cupElapsedInterval) {
    clearInterval(_cupElapsedInterval);
    _cupElapsedInterval = null;
  }
}

function renderCupHeader(cup) {
  const el = document.getElementById('cup-detail-header');
  if (!el) return;

  const name = escapeHtml(Lang.text(cup.name) || cup.cup_id);
  const configName = escapeHtml(cup.config_name || '—');
  const bracketSize = cup.bracket_size ? tr('count.team', { n: cup.bracket_size }) : '—';
  const badgeHtml = statusPill(cup.status);

  el.innerHTML = `
    <div class="cup-detail-header-inner">
      <span class="cup-detail-name">${name}</span>
      <span class="cup-header-sep">·</span>
      ${badgeHtml}
      <span class="cup-header-sep">·</span>
      <span class="cup-header-meta">${bracketSize}</span>
      <span class="cup-header-sep">·</span>
      <span class="cup-header-meta">${tr('arena.config', { name: configName })}</span>
    </div>
    <div class="cup-detail-actions">
      <button class="btn btn-sm btn-danger"
              onclick="window.cupDeleteCup('${escapeHtml(cup.cup_id)}')"
              aria-label="${tr('cup.delete_one', { name: escapeHtml(cup.cup_id) })}">
        ${tr('cup.delete_button')}
      </button>
    </div>
  `;
}

/**
 * Build the bracket visualization from cup data.
 * @param {object} cup
 */
function renderCupBracket(cup) {
  const containerEl = document.getElementById('cup-bracket-container');
  if (!containerEl) return;

  const rounds = cup.rounds || [];
  if (rounds.length === 0) {
    containerEl.innerHTML = `<div class="dimer" style="padding:16px">${tr('cup.no_rounds')}</div>`;
    return;
  }

  // Who plays from which slot
  const slotNames = {}, shirts = {};
  (cup.teams || []).forEach(t => { shirts[t.slot] = shirtOf(t.team); slotNames[t.slot] = Lang.team(t.name) || t.strategy_name || tr('cup.slot', { n: t.slot }); });

  const roundsHtml = rounds.map((round, roundIdx) => {
    const roundLabel = getRoundLabel(round.round_number, rounds.length);
    const matchesHtml = renderBracketRound(round, roundIdx, slotNames, shirts);

    return `
      <div class="bracket-round" data-round="${round.round_number}">
        <div class="bracket-round-label">${roundLabel}</div>
        <div class="bracket-matches">
          ${matchesHtml}
        </div>
      </div>
    `;
  }).join('');

  containerEl.innerHTML = `
    <div class="cup-bracket" data-rounds="${rounds.length}">
      ${roundsHtml}
    </div>
  `;
}

function getRoundLabel(roundNumber, totalRounds) {
  const roundsFromEnd = totalRounds - roundNumber;
  if (roundsFromEnd === 0) return tr('cup.final');
  if (roundsFromEnd === 1) return tr('cup.semi');
  if (roundsFromEnd === 2) return tr('cup.quarter');
  return tr('cup.round', { n: roundNumber });
}

function renderBracketRound(round, roundIdx, slotNames, shirts) {
  const matches = round.matches || [];
  if (matches.length === 0) {
    return `<div class="bracket-match" data-status="pending"><div class="bracket-team dimer">${tr('cup.open')}</div><div class="bracket-team dimer">${tr('cup.open')}</div></div>`;
  }

  // Two and two: the winners of a pair meet in the next round, and lines lead there (cup.css).
  const cells = matches.map((match, i) => `<div class="bracket-cell">${renderBracketMatch(match, `R${round.round_number}M${i + 1}`, slotNames, shirts)}</div>`);
  return cells.map((cell, i) => (i % 2 ? '' : `<div class="bracket-pair${cells[i + 1] ? '' : ' is-last'}">${cell}${cells[i + 1] || ''}</div>`)).join('');
}

function renderBracketMatch(match, slotKey, slotNames, shirts) {
  slotNames = slotNames || {};
  const status = match.status || 'pending';

  // Resolve team names from slot numbers using the cup.teams lookup
  const slotA = match.team_a_slot;
  const slotB = match.team_b_slot;
  const team1Name = slotA != null ? escapeHtml(slotNames[slotA] || tr('cup.slot', { n: slotA })) : tr('cup.open');
  const team2Name = slotB != null ? escapeHtml(slotNames[slotB] || tr('cup.slot', { n: slotB })) : tr('cup.open');

  // Scores from final_score.team_a / final_score.team_b
  const finalScore = match.final_score || null;
  const score1 = finalScore != null ? finalScore.team_a : null;
  const score2 = finalScore != null ? finalScore.team_b : null;

  // Winner from winner_slot; tiebreak from tiebreak field
  const winnerSlot = match.winner_slot != null ? match.winner_slot : null;
  const decided = match.shootout
    ? `<div class="bracket-decided">${tr('matches.on_penalties', { score: `${match.shootout.team_a}–${match.shootout.team_b}` })}</div>`
    : match.decided_by === 'extra_time' ? `<div class="bracket-decided">${tr('cup.extra_time')}</div>` : '';
  const matchId = match.match_id || null;

  const team1IsWinner = winnerSlot != null && winnerSlot === slotA;
  const team2IsWinner = winnerSlot != null && winnerSlot === slotB;
  const team1Class = team1IsWinner ? 'bracket-team winner' : 'bracket-team';
  const team2Class = team2IsWinner ? 'bracket-team winner' : 'bracket-team';

  const score1Html = score1 != null ? ` <span class="score">${score1}</span>` : '';
  const score2Html = score2 != null ? ` <span class="score">${score2}</span>` : '';

  let matchInfoHtml = '';
  if (matchId && (status === 'running' || status === 'complete')) {
    const linkLabel = status === 'running' ? tr('arena.watch') : tr('cup.replay');
    const statusLabel = status === 'running' ? `<span class="cup-match-status running">${tr('run.running')}</span>` : '';      // a result needs no word
    const startTs = _cupMatchStartTimes[matchId];
    const elapsedHtml = (status === 'running' && startTs)
      ? `<span class="cup-elapsed" data-match-start="${startTs}">0:00</span>`
      : '';
    matchInfoHtml = `
      <div class="bracket-match-link">
        ${statusLabel}${elapsedHtml}
        <a href="#/matches/${escapeHtml(matchId)}" class="cup-live-link">${linkLabel}</a>
      </div>
    `;
  }

  return `
    <div class="bracket-match" data-slot="${slotKey}" data-status="${status}">
      <div class="${team1Class}">${shirts[slotA] || shirtOf()}<span class="bracket-name">${team1Name}</span>${score1Html}</div>
      <div class="${team2Class}">${shirts[slotB] || shirtOf()}<span class="bracket-name">${team2Name}</span>${score2Html}</div>
      ${decided}
      ${matchInfoHtml}
    </div>
  `;
}

function renderResultBanner(cup) {
  const bannerEl = document.getElementById('cup-result-banner');
  if (!bannerEl) return;

  if (cup.status === 'errored') {
    bannerEl.removeAttribute('hidden');
    bannerEl.innerHTML = `
      <div class="cup-error-banner">
        <span class="cup-error-banner-icon">✕</span>
        <div>
          <strong>${tr('cup.stopped')}</strong>
          <div class="cup-error-banner-detail">${escapeHtml(cup.error || tr('run.no_reason'))}</div>
        </div>
      </div>
    `;
    return;
  }

  if (cup.status !== 'complete') {
    bannerEl.setAttribute('hidden', '');
    bannerEl.innerHTML = '';
    return;
  }

  bannerEl.removeAttribute('hidden');

  const winner = cup.winner ? escapeHtml(Lang.team(cup.winner)) : '—', champion = (cup.teams || []).find((t) => t.name === cup.winner);
  bannerEl.innerHTML = `
    <div class="cup-result-banner-inner">
      ${shirtOf(champion?.team)}<span>${tr('cup.winner', { team: winner })}</span>
    </div>
  `;
}

// ── New Cup Sub-view ────────────────────────────────────────────

/**
 * Render the New cup sub-view.
 */
function renderCupNewSubView() {
  currentSubView = 'new';
  currentCupId = null;

  closeSseSource();
  showOnlySubView('cup-new-view');
  updateSubtitle(`${tr('page.cup')} · ${tr('page.new')}`);
  mountCupBackButton(tr('common.back'), '#/cup');

  // Wire cancel button
  const cancelBtn = document.getElementById('cup-cancel-btn');
  if (cancelBtn) cancelBtn.onclick = () => cupNavigateSubView('list');

  // Populate pickers
  loadCupPickers();

  // Restore form state
  restoreCupNewForm();

  // Wire form events
  setupCupNewFormEvents();
}

let cupConfigs = [];
let wantedTeams = [];   // by place; one that has too few or too many players for the config waits for another config

async function loadCupPickers() {
  const kept = (() => { try { return JSON.parse(localStorage.getItem('ap_cup_lastForm')) || {}; } catch { return {}; } })();
  try {
    [cupConfigs] = await Promise.all([loadConfigs(), loadLibrary()]);
  } catch (error) {
    console.error('[cup.js] Failed to load teams and configs:', error);
    document.getElementById('cup-team-slots').textContent = tr('play.load_failed');
    return;
  }
  wantedTeams = keptTeams(kept.entrants);
  document.getElementById('cup-config-select').innerHTML = configOptions(cupConfigs, kept.config_name);
  renderTeamSlots(parseInt(document.getElementById('cup-bracket-size')?.value || '4', 10));
}

/** One list of teams per place in the bracket, and what the chosen team plays. */
function renderTeamSlots(count) {
  const container = document.getElementById('cup-team-slots');
  if (!container) return;
  const config = cupConfigs.find(({ name }) => name === document.getElementById('cup-config-select').value);
  const players = config?.summary.players;
  const shown = suggestTeams(count, players, wantedTeams);       // so that one can start at once
  document.getElementById('cup-config-help').textContent = configHelp(config);
  container.innerHTML = Array.from({ length: count }, (_, i) => `
    <div class="cup-team-slot">
      <label class="cup-team-slot-label" for="cup-team-slot-${i}">${i + 1}</label>
      <select id="cup-team-slot-${i}" class="sel cup-team-select" data-slot="${i}">${teamOptions(shown[i], players)}</select>
      <div class="cup-team-plays"></div>
    </div>`).join('');
  const showPlays = () => container.querySelectorAll('.cup-team-slot').forEach((slot) => {
    slot.querySelector('.cup-team-plays').innerHTML = playsHtml(slot.querySelector('select').value);
  });
  showPlays();

  // Draw the places from the teams of a pack
  const draw = document.getElementById('cup-draw');
  const packs = teamGroups().map(({ pack, teams }) => ({ pack, teams: teams.filter((t) => fits(t, players) && !problemOf(t.tactics)) }))
    .filter((g) => g.pack && g.teams.length >= count);
  draw.innerHTML = packs.map((g) => `<button type="button" class="btn btn-sm" data-pack="${escapeHtml(g.pack)}">${tr('cup.draw', { n: count, pack: escapeHtml(Lang.text(g.pack)) })}</button>`).join('');
  draw.hidden = packs.length === 0;
  draw.onclick = (event) => {
    const group = packs.find((g) => g.pack === event.target.dataset.pack);
    if (!group) return;
    const urn = group.teams.map((t) => t.slug);
    container.querySelectorAll('.cup-team-select').forEach((sel) => {
      const [slug] = urn.splice(Math.floor(Math.random() * urn.length), 1);
      sel.value = wantedTeams[sel.dataset.slot] = slug;
    });
    showPlays();
    persistCupNewForm();
  };

  // Wire change events for persistence
  container.querySelectorAll('.cup-team-select').forEach(sel => {
    sel.onchange = () => { wantedTeams[sel.dataset.slot] = sel.value; showPlays(); persistCupNewForm(); };
  });
}

function restoreCupNewForm() {
  try {
    const saved = JSON.parse(localStorage.getItem('ap_cup_lastForm') || '{}');

    const nameEl = document.getElementById('cup-name-input');
    if (nameEl && !nameEl.value) nameEl.value = saved.name || datedName(tr('nav.cup'));

    const bracketEl = document.getElementById('cup-bracket-size');
    if (bracketEl && saved.bracket_size) {
      bracketEl.value = String(saved.bracket_size);
    }
  } catch {
    // ignore corrupt localStorage
  }
}

let _cupPersistTimer = null;
function persistCupNewForm() {
  clearTimeout(_cupPersistTimer);
  _cupPersistTimer = setTimeout(() => {
    try {
      const nameEl = document.getElementById('cup-name-input');
      const configEl = document.getElementById('cup-config-select');
      const bracketEl = document.getElementById('cup-bracket-size');

      const size = bracketEl ? parseInt(bracketEl.value, 10) : 4;
      const teams = [];
      for (let i = 0; i < size; i++) {
        const slotEl = document.getElementById(`cup-team-slot-${i}`);
        teams.push(slotEl ? slotEl.value : '');
      }

      const data = {
        name: nameEl ? nameEl.value : '',
        config_name: configEl ? configEl.value : '',
        bracket_size: size,
        entrants: teams,
      };
      localStorage.setItem('ap_cup_lastForm', JSON.stringify(data));
    } catch { /* quota exceeded or private mode */ }
  }, 500);
}

function setupCupNewFormEvents() {
  const nameEl = document.getElementById('cup-name-input');
  if (nameEl) nameEl.oninput = persistCupNewForm;

  const configEl = document.getElementById('cup-config-select');
  if (configEl) {
    configEl.onchange = () => {
      renderTeamSlots(parseInt(document.getElementById('cup-bracket-size')?.value || '4', 10));
      persistCupNewForm();
    };
  }

  const bracketEl = document.getElementById('cup-bracket-size');
  if (bracketEl) {
    bracketEl.onchange = () => {
      const size = parseInt(bracketEl.value, 10);
      renderTeamSlots(size);
      persistCupNewForm();
    };
  }

  const formEl = document.getElementById('cup-new-form');
  if (formEl) {
    formEl.onsubmit = (e) => {
      e.preventDefault();
      handleCupCreate();
    };
  }
}

async function handleCupCreate() {
  const nameEl = document.getElementById('cup-name-input');
  const configEl = document.getElementById('cup-config-select');
  const bracketEl = document.getElementById('cup-bracket-size');
  const submitBtn = document.getElementById('cup-submit-btn');
  const errorEl = document.getElementById('cup-form-error');
  const formEl = document.getElementById('cup-new-form');

  const name = nameEl ? nameEl.value.trim() : '';
  const configName = configEl ? configEl.value.trim() : '';
  const bracketSize = bracketEl ? parseInt(bracketEl.value, 10) : 4;

  const teams = [];
  for (let i = 0; i < bracketSize; i++) {
    const slotEl = document.getElementById(`cup-team-slot-${i}`);
    teams.push(slotEl ? slotEl.value.trim() : '');
  }

  // Validate
  if (errorEl) { errorEl.setAttribute('hidden', ''); errorEl.textContent = ''; }

  if (!name) {
    if (errorEl) { errorEl.removeAttribute('hidden'); errorEl.textContent = tr('cup.name_required'); }
    if (nameEl) nameEl.focus();
    return;
  }

  if (!configName) {
    if (errorEl) { errorEl.removeAttribute('hidden'); errorEl.textContent = tr('play.choose_config_first'); }
    if (configEl) configEl.setAttribute('aria-invalid', 'true');
    return;
  }
  if (configEl) configEl.removeAttribute('aria-invalid');

  const emptySlots = teams.filter(t => !t);
  if (emptySlots.length > 0) {
    if (errorEl) { errorEl.removeAttribute('hidden'); errorEl.textContent = tr('cup.choose_all', { n: bracketSize }); }
    return;
  }
  const unable = teams.map(findTeam).find((t) => problemOf(t.tactics));
  if (unable) {
    if (errorEl) { errorEl.removeAttribute('hidden'); errorEl.textContent = tr('play.team_cannot', { team: unable.name, problem: problemOf(unable.tactics) }); }
    return;
  }

  // Submit
  if (submitBtn) { submitBtn.disabled = true; submitBtn.textContent = tr('common.creating'); }
  if (formEl) {
    Array.from(formEl.elements).forEach(el => { el.disabled = true; });
  }

  try {
    const body = {
      name,
      config_name: configName,
      bracket_size: bracketSize,
      entrants: teams.map((team) => ({ team })),
    };

    const response = await fetch('/api/cups', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });

    if (!response.ok) {
      const err = await response.json().catch(() => ({}));
      throw new Error(Lang.message(err) || tr('common.server_returned', { code: response.status }));
    }

    const result = await response.json();
    const newCupId = result.cup_id;

    // Clear saved form on success
    try { localStorage.removeItem('ap_cup_lastForm'); } catch {}

    // Navigate to detail
    cupNavigateSubView('detail', newCupId);

  } catch (error) {
    console.error('[cup.js] Failed to create cup:', error);
    if (errorEl) {
      errorEl.removeAttribute('hidden');
      errorEl.textContent = tr('cup.create_failed', { error: error.message });
    }
    // Re-enable form
    if (submitBtn) { submitBtn.disabled = false; submitBtn.textContent = tr('cup.create'); }
    if (formEl) {
      Array.from(formEl.elements).forEach(el => { el.disabled = false; });
    }
  }
}

// ── SSE for live cup updates ────────────────────────────────────

function openSseSource(cupId) {
  closeSseSource();
  try {
    sseSource = new EventSource(`/api/cups/${encodeURIComponent(cupId)}/stream`);

    sseSource.addEventListener('cup-round-started', () => {
      if (currentCupId === cupId) loadCupDetail(cupId);
    });

    sseSource.addEventListener('cup-match-started', (e) => {
      try {
        const d = JSON.parse(e.data || '{}');
        if (d.match_id) _cupMatchStartTimes[d.match_id] = Date.now();
      } catch {}
      if (currentCupId === cupId) loadCupDetail(cupId);
    });

    sseSource.addEventListener('cup-match-completed', () => {
      if (currentCupId === cupId) loadCupDetail(cupId);
    });

    sseSource.addEventListener('cup-round-completed', () => {
      if (currentCupId === cupId) loadCupDetail(cupId);
    });

    sseSource.addEventListener('cup-completed', () => {
      _stopElapsedTimer();
      closeSseSource();
      if (currentCupId === cupId) loadCupDetail(cupId);
    });

    sseSource.addEventListener('cup-errored', () => {
      _stopElapsedTimer();
      closeSseSource();
      if (currentCupId === cupId) loadCupDetail(cupId);
    });

    sseSource.onerror = () => {
      console.warn('[cup.js] SSE connection closed or errored');
    };

  } catch (error) {
    console.error('[cup.js] Failed to open SSE source:', error);
  }
}

function closeSseSource() {
  if (sseSource) {
    sseSource.close();
    sseSource = null;
  }
}

// ── Delete cup ──────────────────────────────────────────────────

function cupDeleteCup(cupId) {
  showDeleteConfirmModal({
    title: tr('cup.delete'),
    body: tr('cup.delete_body'),
    onConfirm: async (ctx) => {
      ctx.setBusy(tr('common.deleting'));
      try {
        const response = await fetch(`/api/cups/${encodeURIComponent(cupId)}`, { method: 'DELETE' });
        if (!response.ok && response.status !== 204) {
          ctx.setError(tr('common.delete_failed'));
          console.error(`[cup.js] DELETE /api/cups/${cupId} → ${response.status}`);
          return;
        }
        ctx.close();
        if (currentSubView === 'list') loadCupList(); else cupNavigateSubView('list');
      } catch (error) {
        ctx.setError(tr('common.delete_failed'));
        console.error('[cup.js] Delete cup error:', error);
      }
    }
  });
}

// ── Main Section API ────────────────────────────────────────────

/**
 * Called by shell.js router when section=cup.
 * @param {{ section: string, subsection: string }} route
 */
function cupHandleRoute(route = {}) {

  const { subView, cupId } = parseRoute(route);

  if (subView === 'list') {
    renderCupListSubView();
  } else if (subView === 'detail') {
    renderCupDetailSubView(cupId);
  } else if (subView === 'new') {
    renderCupNewSubView();
  }
}

/**
 * Called when the Cup section is hidden (navigating away).
 */
function cupOnSectionHidden() {
  _stopElapsedTimer();
  _cupMatchStartTimes = {};
  closeSseSource();
  unmountCupBackButton();
  dismissOpenDeleteConfirmModal();
}

// ── Export Section Object (matches shell.js router contract) ────
window.cupSection = {
  activate: cupHandleRoute,
  deactivate: cupOnSectionHidden,
};

// ── Window Globals (all cup-prefixed) ───────────────────────────
window.cupHandleRoute = cupHandleRoute;
window.cupNavigateSubView = cupNavigateSubView;
window.cupOpenDetail = (cupId) => cupNavigateSubView('detail', cupId);
window.cupDeleteCup = cupDeleteCup;
window.cupRetryList = loadCupList;
window.cupRetryDetail = loadCupDetail;

// Listen for config updates to refresh the picker
if (window.appBus) {
  window.appBus.addEventListener('config:matchConfigSaved', () => {
    if (currentSubView === 'new') loadConfigsForCupPicker();
  });
  window.appBus.addEventListener('config:matchConfigDeleted', () => {
    if (currentSubView === 'new') loadConfigsForCupPicker();
  });
}

