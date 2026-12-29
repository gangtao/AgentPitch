// Agent Pitch — App Shell JavaScript
// Implements hash router, nav pin toggle, connection monitoring, and section dispatch
// Coordinates with section-specific modules (matches.js, strategies.js, etc.)

// ── State ───────────────────────────────────────────────────────
let currentSection = null;
let navPinned = true;      // icons with names
let navChosen = false;     // the reader used the button; until then a replay gets the room
let connectionLostCount = 0;
let healthCheckInterval = null;
let tooltipTimer = null;

// ── DOM Elements ────────────────────────────────────────────────
const bodyGrid = document.querySelector('.body-grid');
const pinToggle = document.getElementById('pin-toggle');
const navItems = document.querySelectorAll('.nav-item');
const workspaceButtons = document.querySelectorAll('.workspace-switch button');
const sectionBody = document.getElementById('section-body');
const sectionTitle = document.getElementById('section-title');
const shellSubtitle = document.getElementById('shell-subtitle');
const rightCap = document.getElementById('right-cap');
const statusBar = document.getElementById('status-bar');
const connectionLostBanner = document.getElementById('connection-lost-banner');
const tooltip = document.getElementById('nav-tooltip');
const sbVersion = document.getElementById('sb-version');
const languageSelect = document.getElementById('language-select');
let versionUpdated = false;

// ── Pages ───────────────────────────────────────────────────────
// Two workspaces, like design time and run time of a program (issue #237).
// Design produces teams and strategies; Play only uses them.
// `section` names the module (window.<section>Section) and its #section- element.
const PAGES = [
  { id: 'matches', workspace: 'play', section: 'matches', title: 'page.matches' },
  { id: 'arena', workspace: 'play', section: 'arena', title: 'page.arena' },
  { id: 'cup', workspace: 'play', section: 'cup', title: 'page.cup' },
  { id: 'league', workspace: 'play', section: 'league', title: 'page.league' },
  { id: 'teams', workspace: 'design', section: 'config', subsection: 'teams', title: 'page.teams' },
  { id: 'strategies', workspace: 'design', section: 'strategies', title: 'page.strategies' },
  { id: 'guide', workspace: 'design', section: 'guide', title: 'page.guide' },
  { id: 'models', workspace: 'design', section: 'config', subsection: 'llm', title: 'page.models' },
  { id: 'config', workspace: 'play', section: 'config', title: 'page.setup' },
];
const HOME = { play: '#/matches', design: '#/config/teams' };

const pageOf = (section, subsection) => PAGES.find((page) =>
  page.section === section && (!page.subsection || page.subsection === subsection));

/** The page a workspace showed last, so that switching back and forth keeps your place. */
function lastPage(workspace) {
  try { return localStorage.getItem(`ap_last_${workspace}`) || HOME[workspace]; } catch { return HOME[workspace]; }
}

// ── Router ──────────────────────────────────────────────────────
function parseRoute() {
  const hash = window.location.hash.slice(1); // Remove #
  if (!hash || hash === '/') return { section: 'matches' };

  const parts = hash.split('/').filter(p => p);
  const section = parts[0] || 'matches';
  const subsection = parts[1] || null;

  return { section, subsection };
}

function activateSection(section, subsection = null) {
  const page = pageOf(section, subsection);
  if (section !== currentSection) {
    window[`${currentSection}Section`]?.deactivate?.();
    rightCap.textContent = '';
  }
  currentSection = section;

  const title = tr(page ? page.title : 'page.not_found');
  sectionTitle.textContent = shellSubtitle.textContent = title;
  document.title = `Agent Pitch — ${title}`;
  if (page) {
    try { localStorage.setItem(`ap_last_${page.workspace}`, window.location.hash); } catch { /* private mode */ }
  }
  {
    const workspace = page ? page.workspace : 'play';
    for (const button of workspaceButtons) {
      const active = button.dataset.workspace === workspace;
      button.classList.toggle('active', active);
      button.setAttribute('aria-pressed', String(active));
    }
    for (const item of navItems) {
      item.hidden = item.dataset.workspace !== workspace;
      const active = item.id === `nav-${page?.id}`;
      item.classList.toggle('active', active);
      if (active) item.setAttribute('aria-current', 'page');
      else item.removeAttribute('aria-current');
    }
  }

  if (!navChosen) {
    navPinned = !(section === 'matches' && subsection && subsection !== 'new');
    updateNavPinState();
  }
  loadSectionContent(section, subsection);
  window.dispatchEvent(new CustomEvent('app:sectionChanged', { detail: { section, subsection } }));
}

function loadSectionContent(section, subsection = null) {
  for (const el of document.querySelectorAll('#section-body > [id^="section-"]')) {
    el.hidden = el.id !== `section-${section}`;
  }
  const module = window[`${section}Section`];
  if (!module) {
    // A mistyped address, or a script that did not load.
    sectionBody.dataset.problem = tr('shell.no_page', { name: section });
    return;
  }
  delete sectionBody.dataset.problem;
  try {
    module.activate({ section, subsection });
  } catch (error) {
    console.error('Failed to load section:', section, error);
    sectionBody.dataset.problem = tr('shell.page_failed');
  }
}

// ── Nav Pin Toggle ──────────────────────────────────────────────
function updateNavPinState() {
  if (navPinned) {
    bodyGrid.classList.add('nav-pinned');
    pinToggle.setAttribute('aria-label', tr('nav.unpin'));
    pinToggle.setAttribute('aria-pressed', 'true');
  } else {
    bodyGrid.classList.remove('nav-pinned');
    pinToggle.setAttribute('aria-label', tr('nav.pin'));
    pinToggle.setAttribute('aria-pressed', 'false');
  }
}

function toggleNavPin() {
  navPinned = !navPinned;
  navChosen = true;
  updateNavPinState();
  try { localStorage.setItem('ap_nav_pinned', String(navPinned)); } catch { /* private mode */ }

  window.dispatchEvent(new CustomEvent('app:navPinChanged', {
    detail: { pinned: navPinned }
  }));
}

// ── Tooltip ─────────────────────────────────────────────────────
function showTooltip(navItem, text) {
  if (navPinned) return; // No tooltip when pinned

  // Render offscreen first so we can measure actual rendered size.
  tooltip.textContent = text;
  tooltip.style.left = '-9999px';
  tooltip.style.top = '0';
  tooltip.hidden = false;

  const navRect = navItem.getBoundingClientRect();
  const tipRect = tooltip.getBoundingClientRect();

  // Position to the right of nav item by default
  let left = navRect.right + 8;
  // Auto-flip to LEFT side when right side would clip viewport
  if (left + tipRect.width > window.innerWidth) {
    left = navRect.left - tipRect.width - 8;
  }
  const top = navRect.top + navRect.height / 2 - tipRect.height / 2;

  tooltip.style.left = `${left}px`;
  tooltip.style.top = `${top}px`;
}

function hideTooltip() {
  tooltip.hidden = true;
}

// ── Health Check & Connection Monitoring ───────────────────────
async function checkHealth() {
  try {
    const response = await fetch(`${getApiBase()}/api/health`);
    if (response.ok) {
      connectionRestored();
      if (!versionUpdated) {
        try {
          const data = await response.json();
          if (data.version) {
            sbVersion.textContent = `Agent Pitch ${data.version.split('+')[0]}`;
            sbVersion.title = data.version;
            versionUpdated = true;
          }
        } catch (_) {
          // JSON parse failed — leave the default text
        }
      }
    } else {
      connectionLost();
    }
  } catch (error) {
    connectionLost();
  }
}

function connectionLost() {
  connectionLostCount++;

  if (connectionLostCount >= 3) {
    // Show banner after 3 consecutive failures
    if (connectionLostBanner.hidden) {
      statusBar.hidden = true;
      connectionLostBanner.hidden = false;

      window.dispatchEvent(new CustomEvent('app:connectionLost', {
        detail: { lastSuccess: new Date().toISOString() }
      }));
    }
  }
}

function connectionRestored() {
  if (connectionLostCount > 0) {
    connectionLostCount = 0;

    if (!connectionLostBanner.hidden) {
      statusBar.hidden = false;
      connectionLostBanner.hidden = true;

      window.dispatchEvent(new CustomEvent('app:connectionRestored', {
        detail: {}
      }));
    }
  }
}

function getApiBase() {
  return `${window.location.protocol}//${window.location.host}`;
}

// ── Event Handlers ──────────────────────────────────────────────
function setupEventHandlers() {
  // Pin toggle
  pinToggle.addEventListener('click', toggleNavPin);

  // Nav items
  navItems.forEach(item => {
    item.addEventListener('click', () => {
      window.location.hash = `#/${item.dataset.route}`;
    });

    // Tooltip on hover (collapsed mode only). Source of truth for the
    // displayed label is the nav button's aria-label — same text screen
    // readers hear, no separate hardcoded mapping to drift.
    item.addEventListener('mouseenter', () => {
      if (tooltipTimer) clearTimeout(tooltipTimer);

      tooltipTimer = setTimeout(() => {
        if (!navPinned) {
          showTooltip(item, item.getAttribute('aria-label'));
        }
      }, 300);
    });

    item.addEventListener('mouseleave', () => {
      if (tooltipTimer) {
        clearTimeout(tooltipTimer);
        tooltipTimer = null;
      }
      hideTooltip();
    });

    item.addEventListener('focus', () => {
      // Show tooltip immediately on focus (no 300ms delay for keyboard users)
      if (!navPinned) {
        showTooltip(item, item.getAttribute('aria-label'));
      }
    });

    item.addEventListener('blur', () => {
      hideTooltip();
    });
  });

  languageSelect.innerHTML = Lang.all().map(([code, name]) => `<option value="${code}"${code === Lang.code ? ' selected' : ''}>${name}</option>`).join('');
  languageSelect.addEventListener('change', () => {
    const leave = () => { Lang.choose(languageSelect.value); window.location.reload(); };
    if (!window.configSection?.hasUnsaved()) return leave();
    window.configSection.confirmLeave(leave);
    const wanted = languageSelect.value;      // the list says what is shown until the reader has answered
    languageSelect.value = Lang.code;
    return wanted;
  });

  for (const button of workspaceButtons) {
    button.addEventListener('click', () => { window.location.hash = lastPage(button.dataset.workspace); });
  }

  // Hash change
  let shownHash = window.location.hash;
  window.addEventListener('hashchange', () => {
    const wanted = window.location.hash;
    if (wanted !== shownHash && window.configSection?.hasUnsaved()) {
      // Back to the address of the open page until the reader has answered.
      history.replaceState(null, '', shownHash);
      window.configSection.confirmLeave(() => { window.location.hash = wanted; });
      return;
    }
    shownHash = wanted;
    const route = parseRoute();
    activateSection(route.section, route.subsection);
  });

  // Listen for subtitle changes from sections
  window.addEventListener('shell:subtitleChanged', (event) => {
    if (event.detail && event.detail.subtitle) {
      shellSubtitle.textContent = event.detail.subtitle;
    }
  });

  // Keyboard shortcuts
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      hideTooltip();
    }
  });
}

// ── Initialization ──────────────────────────────────────────────
function initializeShell() {
  // Load nav pin state from localStorage
  try {
    const stored = localStorage.getItem('ap_nav_pinned');
    if (stored !== null) {
      navChosen = true;
      navPinned = stored === 'true';
    }
  } catch (e) {
    console.warn('Could not load nav pin state from localStorage');
  }

  updateNavPinState();

  // Set up periodic health checks (every 5 seconds)
  healthCheckInterval = setInterval(checkHealth, 5000);

  // Initial health check
  checkHealth();

  // Parse initial route or default to matches
  const route = parseRoute();
  if (!route.section || route.section === 'matches') {
    // Default to matches
    if (!window.location.hash || window.location.hash === '#/') {
      window.location.hash = '#/matches';
    }
  }

  activateSection(route.section, route.subsection);
}

// ── Cleanup ─────────────────────────────────────────────────────
function cleanup() {
  if (healthCheckInterval) {
    clearInterval(healthCheckInterval);
  }

  if (tooltipTimer) {
    clearTimeout(tooltipTimer);
  }
}

// ── Exports for section modules ────────────────────────────────
window.shell = {
  updateSubtitle: (subtitle) => {
    window.dispatchEvent(new CustomEvent('shell:subtitleChanged', {
      detail: { subtitle }
    }));
  },
  updateRightCap: (content) => {
    rightCap.innerHTML = content;
  },
  getApiBase
};

// ── Bootstrap ───────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  setupEventHandlers();
  initializeShell();
});

window.addEventListener('beforeunload', cleanup);