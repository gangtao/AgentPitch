// Agent Pitch — Matches Section Module
// Phase 3a: List + Replay sub-views with full routing
// Manages List view of past matches, "+ Start a new match" (placeholder), and Replay integration

import { showDeleteConfirmModal, dismissOpenDeleteConfirmModal } from './modals.js';
import { count, esc, listRow, loadingRows } from './list-row.js';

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

  // Hide live viewer DOM + Start sub-view, show list view container
  hideAllLiveViewerDOM();
  hideStartSubViewContainer();
  showListViewContainer();

  // Update subtitle
  updateSubtitle('MATCHES');

  // Load and render matches
  loadMatches();
}

function hideAllLiveViewerDOM() {
  // Hide the live viewer components that are normally visible
  const liveViewerElements = [
    'field-canvas',
    'goal-flash',
    'goal-chyron',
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

  // Also hide the chyron and body containers
  const chyron = document.querySelector('#section-matches .chyron');
  const body = document.querySelector('#section-matches .body');

  if (chyron) chyron.style.display = 'none';
  if (body) body.style.display = 'none';
}

function showAllLiveViewerDOM() {
  // Show the live viewer components
  const liveViewerElements = [
    'field-canvas',
    'goal-flash',
    'goal-chyron',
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

  // Show the chyron and body containers
  const chyron = document.querySelector('#section-matches .chyron');
  const body = document.querySelector('#section-matches .body');

  if (chyron) chyron.style.display = '';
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

async function loadMatches() {
  if (isLoading) return;

  isLoading = true;

  try {
    renderLoadingState();

    const response = await fetch('/api/matches');
    if (!response.ok) {
      throw new Error(`Server returned ${response.status}`);
    }

    matchesData = await response.json();
    renderMatchesList();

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
      <button class="btn btn-primary" disabled>+ Start a new match</button>
      <div class="list-count">Loading...</div>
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
      <button class="btn btn-primary" onclick="navigateMatchesSubView('new')">+ Start a new match</button>
      <div class="list-count">Error</div>
    </div>
    <div class="list-error">
      <div class="error-message">Could not load matches — server unreachable</div>
      <button class="btn" onclick="loadMatches()">Retry</button>
    </div>
  `;
}

function renderMatchesList() {
  const listView = document.getElementById('matches-list-view');
  if (!listView) return;

  if (matchesData.length === 0) {
    renderEmptyState();
    return;
  }

  const matchCount = matchesData.length;
  const rowsHTML = matchesData.map(renderMatchRow).join('');

  listView.innerHTML = `
    <div class="list-action-bar">
      <button class="btn btn-primary" onclick="navigateMatchesSubView('new')">+ Start a new match</button>
      <div class="list-count">${count(matchCount, 'match', 'matches')}</div>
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
      <div class="empty-heading">no matches yet</div>
      <div class="empty-subtext">start your first one to see it here</div>
      <button class="btn btn-primary btn-lg" onclick="navigateMatchesSubView('new')">+ Start a new match</button>
    </div>
  `;
}

// What a team played with: the strategy's name, plus the model that wrote it.
function strategyLabel(name, model) {
  if (!name || name === 'unknown') return model === 'unknown' ? '' : model;
  if (!model || ['unknown', 'baseline', 'manual/hand-written'].includes(model) || model.endsWith(name)) return name;
  return `${name} (${model})`;
}

// Matches of a competition are named after it: cup-<id>-R1M2, league-<id>-D3M1, series-<id>-m2.
function competition(id) {
  let m = /^cup-.*-R(\d+)M(\d+)$/.exec(id);
  if (m) return `Cup, round ${m[1]}, match ${m[2]}`;
  m = /^league-.*-D(\d+)M(\d+)$/.exec(id);
  if (m) return `League, matchday ${m[1]}, match ${m[2]}`;
  m = /^series-.*-m(\d+)$/i.exec(id);
  return m ? `Arena series, match ${m[1]}` : '';
}

function renderMatchRow(match) {
  const { match_id: id, final_score: score, models = {}, strategies = {}, team_names: names = {}, shootout } = match;
  const event = competition(id);
  const played = ['team_a', 'team_b'].map((t) => strategyLabel(strategies[t], models[t]));
  // In a cup or league the strategies are the contestants, whatever shirts they wear.
  const contest = /^(cup|league)-/.test(id) && played[0] && played[1];
  const [a, b] = contest ? played : [names.team_a || 'Team A', names.team_b || 'Team B'];
  const winner = shootout ? shootout.winner : score.team_a > score.team_b ? 'team_a' : score.team_b > score.team_a ? 'team_b' : null;
  const side = (name, team) => (winner === team ? `<b>${esc(name)}</b>` : esc(name));
  const pens = shootout ? ` <span class="dim">(${shootout.team_a}–${shootout.team_b} on penalties)</span>` : '';
  const detail = [
    event || esc(match.config_name),
    contest || !(played[0] || played[1]) ? '' : esc(`${played[0] || '?'} vs ${played[1] || '?'}`),
    `seed ${esc(match.seed)}`,
    `${Math.max(1, Math.round(match.duration_sec / 60))} min simulated`,
  ].filter(Boolean).join(' · ');
  return listRow({
    id, tag: 'data-match-id',
    title: `${side(a, 'team_a')} <span class="score">${score.team_a}–${score.team_b}</span> ${side(b, 'team_b')}${pens}`,
    detail, when: match.date_iso,
    label: `${a} ${score.team_a}, ${b} ${score.team_b}`,
    open: `openMatchReplay('${id}')`,
    actions: [{ name: 'View', run: `openMatchReplay('${id}')` }, { name: 'Delete', danger: true, run: `openDeleteConfirm('${id}')` }],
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
  // Subtitle stays "MATCHES" on replay — the per-match identity (match_id +
  // seed) lives in the chyron's brand block, no need to duplicate up top.
  updateSubtitle('MATCHES');

  // Add back button to right cap (if live viewer allows)
  addReplayBackButton();

  // Tell app.js to re-fetch for THIS match (its bootstrap only ran once at
  // page load; without this call the viewer keeps showing whichever match
  // was active at initial load).
  console.log(`[matches.js] renderReplaySubView called for: ${matchId}`);
  console.log(`[matches.js] window.reloadLiveViewer is: ${typeof window.reloadLiveViewer}`);
  if (typeof window.reloadLiveViewer === 'function') {
    console.log(`[matches.js] calling window.reloadLiveViewer()...`);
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
  backBtn.textContent = 'Back to list';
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

  updateSubtitle('MATCHES · NEW');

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
          <h3>Start sub-view crashed</h3>
          <pre>${String(err && err.stack || err)}</pre>
        </div>`;
    }
  } else {
    console.error('[matches.js] window.matchesStartView is undefined — script tag missing?');
    container.innerHTML = `
      <div style="padding:40px;color:#f2c14b;font-family:monospace;">
        Start sub-view module not loaded.
        Check that <code>&lt;script&gt;</code> tag for matches-start.js is in index.html.
      </div>`;
  }
}

// ── Match Actions ───────────────────────────────────────────────
function openMatchReplay(matchId) {
  navigateToSubView('replay', matchId);
}

function openDeleteConfirm(matchId) {
  showDeleteConfirmModal({
    title: 'Delete this match?',
    body: `The replay and statistics of ${matchId} are removed for good.`,
    onConfirm: async (ctx) => {
      ctx.setBusy('Deleting…');
      const response = await fetch(`/api/matches/${matchId}`, { method: 'DELETE' });
      if (!response.ok) {
        ctx.setError('Delete Failed');
        console.error(`[matches.js] DELETE /api/matches/${matchId} → ${response.status}`);
        return;
      }
      ctx.close();
      await loadMatches();
      console.log(`[matches.js] Successfully deleted match: ${matchId}`);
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
  console.log('[matches.js] Activating with route:', route);

  // Show matches section, hide other sections
  const sectionsToHide = ['section-strategies', 'section-arena', 'section-config', 'section-cup', 'section-league'];
  const matchesSection = document.getElementById('section-matches');

  if (matchesSection) {
    matchesSection.removeAttribute('hidden');
  }

  sectionsToHide.forEach(sectionId => {
    const sectionEl = document.getElementById(sectionId);
    if (sectionEl) {
      sectionEl.setAttribute('hidden', '');
    }
  });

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

  console.log('[matches.js] Deactivated matches section');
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

// ── Event Feed collapse toggle ──────────────────────────────────
(function initEventFeedToggle() {
  const STORAGE_KEY = 'ap:event-feed-collapsed';
  const sidebar = document.getElementById('event-log-sidebar');
  const body = document.querySelector('#section-matches .body');
  const btn = document.getElementById('event-feed-toggle');
  if (!sidebar || !body || !btn) return;

  function setCollapsed(collapsed) {
    sidebar.classList.toggle('collapsed', collapsed);
    body.classList.toggle('event-feed-collapsed', collapsed);
    btn.setAttribute('aria-expanded', String(!collapsed));
    btn.title = collapsed ? 'Expand event feed' : 'Collapse event feed';
    btn.setAttribute('aria-label', collapsed ? 'Expand event feed' : 'Collapse event feed');
    try { localStorage.setItem(STORAGE_KEY, collapsed ? '1' : '0'); } catch (_) {}
  }

  btn.addEventListener('click', () => setCollapsed(!sidebar.classList.contains('collapsed')));

  // Restore persisted state
  try {
    if (localStorage.getItem(STORAGE_KEY) === '1') setCollapsed(true);
  } catch (_) {}
})();

console.log('[matches.js] Matches section module loaded (Phase 3a)');