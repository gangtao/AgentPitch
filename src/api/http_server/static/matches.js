// Agent Pitch — Matches Section Module
// Phase 3a: List + Replay sub-views with full routing
// Manages List view of past matches, tr('matches.new') (placeholder), and Replay integration

import { showDeleteConfirmModal, dismissOpenDeleteConfirmModal } from './modals.js';
import { esc, listRow, loadingRows, strategyName, shirt } from './list-row.js';

function escapeHtml(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

// ── State ───────────────────────────────────────────────────────
let currentSubView = 'list';  // 'list' | 'replay' | 'new'
let currentMatchId = null;
let matchesData = [];
let runningData = [];   // matches that are being played now
let refreshTimer = null;
let shownRows = '';
let isLoading = false;

// ── Sub-view Routing ────────────────────────────────────────────
function parseRoute(route) {
  // Expected format: { section: 'matches', subsection: '' | '<match_id>' | 'new' }
  const { section, subsection } = route;

  if (section !== 'matches') return { subView: 'list', matchId: null };

  if (!subsection) {
    return { subView: 'list', matchId: null };
  } else if (subsection === 'new') {
    return { subView: 'new', matchId: null };
  } else {
    return { subView: 'replay', matchId: subsection };
  }
}

function navigateToSubView(subView, matchId = null) {
  const route = matchId
    ? `#/matches/${matchId}`
    : `#/matches${subView === 'new' ? '/new' : ''}`;

  window.location.hash = route;
}

// ── List Sub-view Implementation ────────────────────────────────
function renderListSubView() {
  currentSubView = 'list';
  currentMatchId = null;

  if (window.matchStats) window.matchStats.clear();
  window._pollGen = (window._pollGen || 0) + 1;   // stop loading or waiting for the match shown before

  // Hide live viewer DOM + Start sub-view, show list view container
  hideAllLiveViewerDOM();
  hideStartSubViewContainer();
  showListViewContainer();

  // Update subtitle
  updateSubtitle(tr('page.matches'));

  // Load and render matches
  loadMatches();
}

function hideAllLiveViewerDOM() {
  // Hide the live viewer components that are normally visible
  const liveViewerElements = [
    'field-canvas',
    'play-pause',
    'scrub-track',
    'tick-display',
    'speed-pill',
    'event-log-sidebar',
    'stats-toggle',
    'match-stats-panel',
  ];

  liveViewerElements.forEach(id => {
    const el = document.getElementById(id);
    if (el) {
      el.style.display = 'none';
    }
  });

  showStatusOfViewer(false);
  const body = document.querySelector('#section-matches .body');
  if (body) body.style.display = 'none';
}

// What the status bar says about the match on the screen: its name, who has the ball, the tick.
function showStatusOfViewer(on) {
  document.querySelectorAll('.sb-viewer').forEach((el) => { el.hidden = !on; });
}

function showAllLiveViewerDOM() {
  // Show the live viewer components
  const liveViewerElements = [
    'field-canvas',
    'play-pause',
    'scrub-track',
    'tick-display',
    'speed-pill',
    'event-log-sidebar'
  ];

  liveViewerElements.forEach(id => {
    const el = document.getElementById(id);
    if (el) {
      el.style.display = '';
    }
  });

  showStatusOfViewer(true);
  const body = document.querySelector('#section-matches .body');
  if (body) body.style.display = '';
}

function showListViewContainer() {
  let listView = document.getElementById('matches-list-view');

  if (!listView) {
    listView = document.createElement('div');
    listView.id = 'matches-list-view';

    // Insert at the top of #section-matches
    const matchesSection = document.getElementById('section-matches');
    if (matchesSection && matchesSection.firstChild) {
      matchesSection.insertBefore(listView, matchesSection.firstChild);
    } else if (matchesSection) {
      matchesSection.appendChild(listView);
    }
  }

  listView.style.display = '';
}

function hideListViewContainer() {
  const listView = document.getElementById('matches-list-view');
  if (listView) {
    listView.style.display = 'none';
  }
}

function hideStartSubViewContainer() {
  const startContainer = document.getElementById('start-subview-container');
  if (startContainer) {
    startContainer.style.display = 'none';
    if (window.matchesStartView && typeof window.matchesStartView.unmount === 'function') {
      window.matchesStartView.unmount();
    }
  }
}

const listIsShown = () => currentSubView === 'list' && !document.getElementById('section-matches').hidden;

async function loadMatches({ quiet = false } = {}) {
  if (isLoading) return;

  isLoading = true;

  try {
    if (!quiet) renderLoadingState();

    const response = await fetch('/api/matches');
    if (!response.ok) {
      throw new Error(`Server returned ${response.status}`);
    }

    matchesData = await response.json();
    const playing = await fetch('/api/matches/running');
    runningData = playing.ok ? await playing.json() : [];
    if (currentSubView !== 'list') return;
    const seen = JSON.stringify([runningData.map((m) => m.match_id), matchesData.map((m) => m.match_id)]);
    if (!quiet || seen !== shownRows) renderMatchesList();
    shownRows = seen;
    // A match that is being played moves to the others when it is over.
    clearTimeout(refreshTimer);
    if (runningData.length) refreshTimer = setTimeout(() => { if (listIsShown()) loadMatches({ quiet: true }); }, 5000);

  } catch (error) {
    console.error('[matches.js] Failed to load matches:', error);
    renderErrorState();
  } finally {
    isLoading = false;
  }
}

function renderLoadingState() {
  const listView = document.getElementById('matches-list-view');
  if (!listView) return;

  listView.innerHTML = `
    <div class="list-action-bar">
      <button class="btn btn-primary" disabled>${tr('matches.new')}</button>
      <div class="list-count">${tr('common.loading')}</div>
    </div>
    <div class="list-body matches-list">
      ${loadingRows(4)}
    </div>
  `;
}

function renderErrorState() {
  const listView = document.getElementById('matches-list-view');
  if (!listView) return;

  listView.innerHTML = `
    <div class="list-action-bar">
      <button class="btn btn-primary" onclick="navigateMatchesSubView('new')">${tr('matches.new')}</button>
      <div class="list-count">${tr('common.error')}</div>
    </div>
    <div class="list-error">
      <div class="error-message">${tr('matches.failed')}</div>
      <button class="btn" onclick="loadMatches()">${tr('common.retry')}</button>
    </div>
  `;
}

function renderMatchesList() {
  const listView = document.getElementById('matches-list-view');
  if (!listView) return;

  if (matchesData.length + runningData.length === 0) {
    renderEmptyState();
    return;
  }

  const matchCount = matchesData.length;
  const rowsHTML = runningData.map(renderRunningRow).join('') + matchesData.map(renderMatchRow).join('');

  listView.innerHTML = `
    <div class="list-action-bar">
      <button class="btn btn-primary" onclick="navigateMatchesSubView('new')">${tr('matches.new')}</button>
      <div class="list-count">${tr('count.match', { n: matchCount })}</div>
    </div>
    <div class="list-body matches-list">
      ${rowsHTML}
    </div>
  `;

  setupMatchRowEventHandlers();
}

function renderEmptyState() {
  const listView = document.getElementById('matches-list-view');
  if (!listView) return;

  listView.innerHTML = `
    <div class="list-empty-state">
      <div class="empty-heading">${tr('matches.none')}</div>
      <ol class="first-steps">${[1, 2, 3].map((n) => `<li>${tr(`matches.first_${n}`, { link: `<a href="#/config/teams">${tr('matches.first_link')}</a>` })}</li>`).join('')}</ol>
      <button class="btn btn-primary btn-lg" onclick="navigateMatchesSubView('new')">${tr('matches.new')}</button>
    </div>
  `;
}

// What a team played with: the strategy's name, plus the model that wrote it.
function strategyLabel(name, model) {
  if (!name || name === 'unknown') return model === 'unknown' ? '' : model;
  if (!model || ['unknown', 'baseline', 'manual/hand-written'].includes(model) || model.startsWith('pack/') || model.endsWith(name)) return strategyName(name);
  return `${strategyName(name)} (${model})`;
}

// Matches of a competition are named after it: cup-<id>-R1M2, league-<id>-D3M1, series-<id>-m2.
function competition(id, name) {
  let m = /^cup-.*-R(\d+)M(\d+)$/.exec(id);
  if (m) return tr('matches.of_cup', { name: Lang.text(name) || tr('nav.cup'), round: m[1], match: m[2] });
  m = /^league-.*-D(\d+)M(\d+)$/.exec(id);
  if (m) return tr('matches.of_league', { name: Lang.text(name) || tr('nav.league'), day: m[1], match: m[2] });
  m = /^series-.*-m(\d+)$/i.exec(id);
  return m ? tr('matches.of_series', { match: m[1] }) : '';
}

function renderRunningRow({ match_id: id, team_names: names, duration_minutes: minutes }) {
  const [a, b] = [Lang.team(names?.team_a) || tr('common.home'), Lang.team(names?.team_b) || tr('common.away')];
  return listRow({
    id, tag: 'data-match-id', title: `<span class="tie"><span class="side a">${esc(a)}</span><i></i><span class="score">–</span><i></i><span class="side">${esc(b)}</span></span>`,
    detail: [minutes ? tr('matches.minutes', { n: minutes }) : ''].filter(Boolean).join(' · '),
    status: 'running', label: tr('matches.being_played', { a, b }),
    open: `openMatchReplay('${id}')`,
    actions: [{ name: tr('matches.watch'), run: `openMatchReplay('${id}')` }],
  });
}

function renderMatchRow(match) {
  const { match_id: id, final_score: score, models = {}, strategies = {}, team_names: names = {}, shootout } = match;
  const contest = match.contest;
  const event = competition(id, contest?.name);
  const played = ['team_a', 'team_b'].map((t) => strategyLabel(strategies[t], models[t]));
  const [a, b] = ['team_a', 'team_b'].map((t, i) => Lang.team(contest?.[t] || names[t]) || tr(['common.home', 'common.away'][i]));
  const winner = shootout ? shootout.winner : score.team_a > score.team_b ? 'team_a' : score.team_b > score.team_a ? 'team_b' : null;
  const side = (name, team) => (winner === team ? `<b>${esc(name)}</b>` : esc(name));
  const pens = shootout ? ` <span class="dim">(${tr('matches.on_penalties', { score: `${shootout.team_a}–${shootout.team_b}` })})</span>` : '';
  const detail = [
    event ? esc(event) : '',
    !(played[0] || played[1]) || (a === played[0] && b === played[1]) ? '' : esc(tr('matches.versus', { a: played[0] || '?', b: played[1] || '?' })),
    tr('matches.minutes', { n: Math.max(1, Math.round(match.duration_sec / 60)) }),
  ].filter(Boolean).join(' · ');
  return listRow({
    id, tag: 'data-match-id',
    title: `<span class="tie"><span class="side a">${side(a, 'team_a')}</span>${shirt(match.team_colors?.team_a)}<span class="score">${score.team_a}–${score.team_b}</span>${shirt(match.team_colors?.team_b)}<span class="side">${side(b, 'team_b')}${pens}</span></span>`,
    detail, when: match.date_iso,
    label: `${a} ${score.team_a}, ${b} ${score.team_b}`,
    open: `openMatchReplay('${id}')`,
    actions: [{ name: tr('matches.watch'), run: `openMatchReplay('${id}')` }, { name: tr('common.delete'), danger: true, run: `openDeleteConfirm('${id}')` }],
  });
}

function setupMatchRowEventHandlers() {
  // Event handlers are set up via onclick attributes in renderMatchRow
  // No additional setup needed for Phase 3a
}

// ── Replay Sub-view Implementation ──────────────────────────────
function renderReplaySubView(matchId) {
  currentSubView = 'replay';
  currentMatchId = matchId;

  // Hide list view + Start sub-view, show live viewer DOM
  hideListViewContainer();
  hideStartSubViewContainer();
  showAllLiveViewerDOM();

  if (window.matchStats) window.matchStats.load(matchId);

  // Update subtitle with match ID
  // Subtitle stays "MATCHES" on replay — the name of the match and its seed
  // are in the status bar, no need to duplicate up top.
  updateSubtitle(tr('page.matches'));

  // Add back button to right cap (if live viewer allows)
  addReplayBackButton();

  // Tell app.js to re-fetch for THIS match (its bootstrap only ran once at
  // page load; without this call the viewer keeps showing whichever match
  // was active at initial load).
  if (typeof window.reloadLiveViewer === 'function') {
    window.reloadLiveViewer();
  } else {
    console.error(`[matches.js] reloadLiveViewer NOT DEFINED — app.js didn't expose it. Stale cached app.js?`);
  }
}

function addReplayBackButton() {
  const rightCap = document.getElementById('right-cap');
  if (!rightCap) return;

  // Check if back button already exists
  if (rightCap.querySelector('.replay-back-btn')) return;

  const backBtn = document.createElement('button');
  backBtn.className = 'btn-link replay-back-btn';
  backBtn.textContent = tr('common.back');
  backBtn.onclick = () => navigateToSubView('list');

  // Clear existing content and add back button
  rightCap.innerHTML = '';
  rightCap.appendChild(backBtn);
}

function removeReplayBackButton() {
  const rightCap = document.getElementById('right-cap');
  if (rightCap) {
    const backBtn = rightCap.querySelector('.replay-back-btn');
    if (backBtn) {
      backBtn.remove();
    }
  }
}

// ── New Sub-view (Phase 3b implementation) ──────────────────────
function renderNewSubView() {
  currentSubView = 'new';
  currentMatchId = null;

  if (window.matchStats) window.matchStats.clear();

  // Hide live viewer DOM and list view
  hideAllLiveViewerDOM();
  hideListViewContainer();

  updateSubtitle(`${tr('page.matches')} · ${tr('page.new')}`);

  const matchesSection = document.getElementById('section-matches');
  if (!matchesSection) return;

  // Create or reuse a sibling container for the Start sub-view.
  // Do NOT wipe matchesSection.innerHTML — that would destroy the live-viewer
  // DOM (chyron/canvas/scrub/events) which Replay needs.
  let container = document.getElementById('start-subview-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'start-subview-container';
    container.className = 'start-subview-container';
    matchesSection.appendChild(container);
  }
  // Use empty string so the CSS rule (display: flex) wins; explicit 'block'
  // would shrink the container vertically inside its flex-column parent.
  container.style.display = '';

  // Diagnostic fallback: if the Start module isn't loaded, render a visible
  // error so the page never appears blank.
  if (window.matchesStartView && typeof window.matchesStartView.mount === 'function') {
    try {
      window.matchesStartView.mount(container);
    } catch (err) {
      console.error('[matches.js] matchesStartView.mount threw:', err);
      container.innerHTML = `
        <div style="padding:40px;color:#f2c14b;font-family:monospace;">
          <pre>${esc(err && err.stack || err)}</pre>
        </div>`;
    }
  } else {
    console.error('[matches.js] window.matchesStartView is undefined — script tag missing?');
    container.innerHTML = `
      <div style="padding:40px;color:#f2c14b;font-family:monospace;">
        ${tr('shell.page_failed')}
      </div>`;
  }
}

// ── Match Actions ───────────────────────────────────────────────
function openMatchReplay(matchId) {
  navigateToSubView('replay', matchId);
}

function openDeleteConfirm(matchId) {
  showDeleteConfirmModal({
    title: tr('matches.delete'),
    body: tr('matches.delete_body', { id: matchId }),
    onConfirm: async (ctx) => {
      ctx.setBusy(tr('common.deleting'));
      const response = await fetch(`/api/matches/${matchId}`, { method: 'DELETE' });
      if (!response.ok) {
        ctx.setError(tr('common.delete_failed'));
        console.error(`[matches.js] DELETE /api/matches/${matchId} → ${response.status}`);
        return;
      }
      ctx.close();
      await loadMatches();
    },
  });
}

// ── Utility Functions ───────────────────────────────────────────
function updateSubtitle(subtitle) {
  window.dispatchEvent(new CustomEvent('shell:subtitleChanged', {
    detail: { subtitle }
  }));
}

// ── Main Section API ────────────────────────────────────────────
function activate(route = {}) {

  // Parse route and render appropriate sub-view
  const { subView, matchId } = parseRoute(route);

  if (subView === 'list') {
    removeReplayBackButton();
    renderListSubView();
  } else if (subView === 'replay') {
    renderReplaySubView(matchId);
  } else if (subView === 'new') {
    removeReplayBackButton();
    renderNewSubView();
  }
}

function deactivate() {
  // Hide the matches section
  const matchesSection = document.getElementById('section-matches');
  if (matchesSection) {
    matchesSection.setAttribute('hidden', '');
  }

  // Clean up any modals
  dismissOpenDeleteConfirmModal();
  removeReplayBackButton();
  showStatusOfViewer(false);
}

// ── Export Section Object ───────────────────────────────────────
window.matchesSection = {
  activate,
  deactivate
};

// Expose handlers that inline onclick="..." attributes call. Without these,
// `<script type="module">` keeps the functions in module scope and clicks
// silently fail because window.<name> is undefined.
window.navigateMatchesSubView = navigateToSubView;
window.loadMatches = loadMatches;
window.openMatchReplay = openMatchReplay;
window.openDeleteConfirm = openDeleteConfirm;
// closeDeleteModal / confirmDeleteMatch removed 2026-04-25 — the shared
// modals.js helper wires its own event listeners; no inline onclick refs
// remain to need a window-global.

