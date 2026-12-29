// Agent Pitch — Config Match Tab Module
// Implements the Match tab with List / Editor / New sub-views
// Phase 3e scope: Match tab implementation

import { showDeleteConfirmModal } from './modals.js';
import { esc, listRow, notFound } from './list-row.js';

// ── State ───────────────────────────────────────────────────────
let rootElement = null;
let savedValues = {};
let currentSubView = 'list';  // 'list' | 'editor' | 'new'
let currentConfigName = null;  // For editor sub-view
let currentFormData = {};
// Set by setupEditorEventHandlers / setupNewEventHandlers; consumed by save()
// to dispatch to the right code path. null = New form (no name yet).
let currentEditingConfigName = null;
let savedForm = '';   // the form as it was loaded, to see whether anything has changed

// ── Sub-view Management ─────────────────────────────────────────
function parseMatchSubRoute() {
  const hash = window.location.hash.slice(1); // Remove #
  const parts = hash.split('/').filter(p => p);

  // Expect format: /config/match or /config/match/name or /config/match/new
  if (parts.length >= 2 && parts[0] === 'config' && parts[1] === 'match') {
    if (parts.length === 2) {
      return { subView: 'list', name: null };
    } else if (parts[2] === 'new') {
      return { subView: 'new', name: null };
    } else {
      return { subView: 'editor', name: parts[2] };
    }
  }

  return { subView: 'list', name: null };
}

function navigateToSubView(subView, name = null) {
  const route = name
    ? `#/config/match/${name}`
    : `#/config/match${subView === 'new' ? '/new' : ''}`;

  // The shell of the app opens what the address says; the same address again only draws it anew.
  if (window.location.hash === route) renderSubView(subView, name);
  else window.location.hash = route;
}

function renderSubView(subView, name = null) {
  currentSubView = subView;
  currentConfigName = name;

  if (!rootElement) return;

  if (subView === 'list') {
    removeBackButton();
    renderListSubView();
  } else if (subView === 'editor' && name) {
    addBackButton();
    renderEditorSubView(name);
  } else if (subView === 'new') {
    addBackButton();
    renderNewSubView();
  }
}

// ── Top-strip "Back to list" button ─────────────────────────────
// Mounts a `.btn-link` button into the App Shell's #right-cap when the user
// is in the editor / new sub-view. Mirrors the matches.js Replay back-button
// pattern so the back affordance lives in one consistent spot across the app
// (top-right of the header, not inline above the form).
function addBackButton() {
  const rightCap = document.getElementById('right-cap');
  if (!rightCap) return;
  if (rightCap.querySelector('.config-match-back-btn')) return;

  const backBtn = document.createElement('button');
  backBtn.className = 'btn-link config-match-back-btn';
  backBtn.textContent = 'Back to list';
  backBtn.onclick = () => navigateToSubView('list');

  rightCap.innerHTML = '';
  rightCap.appendChild(backBtn);
}

function removeBackButton() {
  const rightCap = document.getElementById('right-cap');
  const backBtn = rightCap && rightCap.querySelector('.config-match-back-btn');
  if (backBtn) backBtn.remove();
}

// ── List Sub-view ───────────────────────────────────────────────
async function renderListSubView() {
  if (!rootElement) return;

  try {
    const configs = await fetchMatchConfigs();

    const configRowsHTML = configs.map(({ name, summary, modified_iso: when }) => listRow({
      id: name, tag: 'data-config', title: esc(name), detail: esc(createSummaryString(summary)), when,
      label: `Match config ${name}`, open: `window.configMatchTab.openEditor('${name}')`,
      actions: [{ name: 'Edit', run: `window.configMatchTab.openEditor('${name}')` }, { name: 'Delete', danger: true, run: `window.configMatchTab.askDelete('${name}')` }],
    })).join('');

    const emptyStateHTML = configs.length === 0 ? `
      <div class="list-empty-state">
        <div class="empty-heading">no match configs yet</div>
        <div class="empty-subtext">create your first configuration to get started</div>
        <button class="btn btn-primary btn-lg" id="new-config-btn-empty">+ New config</button>
      </div>
    ` : '';

    rootElement.innerHTML = `
      <div class="match-list-view">
        <div class="list-action-bar">
          <button class="btn btn-primary new-config-btn" id="new-config-btn">+ New config</button>
          <div class="list-count">${configs.length} ${configs.length === 1 ? 'config' : 'configs'}</div>
        </div>

        <div class="list-body" id="config-list">
          ${configRowsHTML}
          ${emptyStateHTML}
        </div>
      </div>
    `;

    setupListEventHandlers();

  } catch (error) {
    console.error('[config-match] Failed to load match configs:', error);
    rootElement.innerHTML = `
      <div class="match-list-view">
        <div class="list-action-bar">
          <button class="btn btn-primary" disabled>+ New config</button>
          <div class="list-count">Error</div>
        </div>
        <div class="list-error">
          <div class="error-message">Failed to load match configurations</div>
          <button class="btn" onclick="window.configMatchTab.mount(this.closest('.config-tab-body'), {})">Retry</button>
        </div>
      </div>
    `;
  }
}

function setupListEventHandlers() {
  if (!rootElement) return;

  // "+ New config" buttons (action bar + empty state)
  ['#new-config-btn', '#new-config-btn-empty'].forEach(sel => {
    const btn = rootElement.querySelector(sel);
    if (btn) btn.addEventListener('click', () => navigateToSubView('new'));
  });
}

function createSummaryString(summary) {
  // Team-vs-team count: "11v11" (or asymmetric like "5v6"). Falls back to the
  // legacy players_per_team field for older API responses that lack player_count.
  const countA = summary.player_count?.team_a ?? summary.players_per_team ?? '?';
  const countB = summary.player_count?.team_b ?? summary.players_per_team ?? '?';
  const matchup = `${countA}v${countB}`;

  // Formations rendered with hyphens preserved, joined by "vs" so the team
  // boundary is unambiguous (avoids "2-1-1-2-1-1" which reads as one formation).
  const formA = summary.formation?.team_a || '?';
  const formB = summary.formation?.team_b || '?';
  const formations = `${formA} vs ${formB}`;

  return `${matchup} · ${formations} · ${summary.duration_min} min · ${summary.field_w} × ${summary.field_h} m`;
}

// ── Editor Sub-view ─────────────────────────────────────────────
async function renderEditorSubView(configName) {
  if (!rootElement) return;

  try {
    const config = await fetchMatchConfig(configName);
    // Drop simulation.* and output.* — UI doesn't show them (both are
    // runtime concerns supplied at match-start time). Keeping them in
    // currentFormData would dirty-mark the form on every render and ship
    // stale values back on save.
    const { simulation: _s, output: _o, ...clean } = config;
    currentFormData = clean;
    savedForm = JSON.stringify(clean);

    rootElement.innerHTML = `
      <div class="match-editor-view">
        <div class="editor-header">
          <h2 class="config-title">
            ${configName}
            <a href="#" class="save-as-link" id="save-as-link" title="Save under a different name">Save as…</a>
          </h2>
        </div>

        <div class="editor-form" id="editor-form">
          ${renderConfigForm(config)}
        </div>
      </div>
    `;

    setupEditorEventHandlers(configName);
    // Populate team-slug dropdowns from /api/config/teams (async, non-blocking).
    _populateTeamPickers();

  } catch (error) {
    console.error('[config-match] Failed to load config for editing:', error);
    rootElement.innerHTML = notFound(`There is no match config "${configName}"`, '#/config/match');
    document.getElementById('config-action-row').hidden = true;
  }
}

function setupEditorEventHandlers(configName) {
  if (!rootElement) return;

  // Save / Discard / Cancel are handled by the GLOBAL action row + breadcrumb
  // (config-shell.js calls window.configMatchTab.save() on the global Save).
  // Save-as remains a per-config action — exposed inline next to the title.
  const saveAsLink = rootElement.querySelector('#save-as-link');
  if (saveAsLink) {
    saveAsLink.addEventListener('click', (e) => {
      e.preventDefault();
      showSaveAsModal(currentFormData);
    });
  }

  // Track the currently-edited config name so save() / discard() know what to act on
  currentEditingConfigName = configName;

  setupFormEventHandlers();

  // Tell the global action row this tab is now editable (Save enabled).
  _emitDirtyState();
}

// ── New Sub-view ────────────────────────────────────────────────
function renderNewSubView() {
  if (!rootElement) return;

  // Pre-fill with sensible defaults
  const defaultConfig = createDefaultConfig();
  currentFormData = { ...defaultConfig };

  rootElement.innerHTML = `
    <div class="match-new-view">
      <div class="editor-header">
        <h2 class="config-title">New match config</h2>
      </div>

      <div class="config-name-section">
        <label class="field-label" for="config-name-input">NAME</label>
        <input
          type="text"
          id="config-name-input"
          class="ipt"
          placeholder="match_config_name"
          pattern="[A-Za-z0-9_-]{1,64}"
          maxlength="64"
          spellcheck="false"
          autocapitalize="none"
          autocorrect="off"
        />
        <div class="field-error" id="name-error"></div>
      </div>

      <div class="editor-form" id="editor-form">
        ${renderConfigForm(defaultConfig)}
      </div>
    </div>
  `;

  // Mark this as a "New" form (no existing config name yet)
  currentEditingConfigName = null;

  setupNewEventHandlers();
  // Populate team-slug dropdowns from /api/config/teams (async, non-blocking).
  _populateTeamPickers();
}

function setupNewEventHandlers() {
  if (!rootElement) return;

  // Save / Cancel are handled by the GLOBAL action row + breadcrumb
  // (config-shell.js calls window.configMatchTab.save() on the global Save).
  // Validate name input as the user types so the global Save can know whether
  // this New form is submittable; emit config:tabDirtyChanged to gate the button.
  const nameInput = rootElement.querySelector('#config-name-input');
  if (nameInput) {
    nameInput.addEventListener('input', () => {
      validateNameInput(nameInput);
      _emitDirtyState();
    });
  }

  setupFormEventHandlers();

  // New form is "dirty + invalid" until a valid name is entered, so the global
  // Save button stays disabled.
  _emitDirtyState();
}

function validateNameInput(input) {
  const value = input.value.trim();
  const isValid = validateConfigName(value);

  const errorElement = rootElement.querySelector('#name-error');

  if (!isValid && value) {
    input.classList.add('field-error-state');
    errorElement.textContent = '⚠ Use letters, numbers, hyphens, underscores only (1-64 chars)';
    errorElement.style.display = 'block';
  } else {
    input.classList.remove('field-error-state');
    errorElement.textContent = '';
    errorElement.style.display = 'none';
  }
}

function validateConfigName(name) {
  return /^[A-Za-z0-9_-]{1,64}$/.test(name);
}

// id, field, label, unit, min, max, step
const MATCH_FIELDS = [
  ['duration', 'duration_minutes', 'DURATION', 'simulated minutes; 18 = real totals, 45 = real running too', 1, 60, 1],
  ['seed', 'seed', 'SEED', 'the same seed gives the same match', 0, 2147483647, 1],
  ['tick-rate', 'tick_rate', 'TICK RATE', 'ticks per second', 1, 60, 1],
  ['field-width', 'field_width', 'PITCH LENGTH', 'm', 50, 200, 0.1],
  ['field-height', 'field_height', 'PITCH WIDTH', 'm', 30, 120, 0.1],
];

// ── Form Rendering ──────────────────────────────────────────────
function renderConfigForm(config) {
  return `
    <div class="config-form">
      <!-- Simple form fields stay in the narrow 720px column for legibility. -->
      <div class="match-form-column">
        <section class="form-section">
          <div class="section-header"><span class="section-title">MATCH</span></div>
          <div class="form-grid">
            ${MATCH_FIELDS.map(([id, key, label, unit, min, max, step]) => `
            <div class="form-field-row">
              <label class="field-label" for="${id}">${label}</label>
              <input type="number" id="${id}" class="ipt ipt-num" value="${config.match[key]}" min="${min}" max="${max}" step="${step}" data-field="match.${key}" />
              <span class="unit-label">${unit}</span>
            </div>`).join('')}
            <!-- match_id is per-run, supplied at match-start time (Matches'
                 Start sub-view), not stored in saved configs. -->
          </div>
        </section>

        <!-- Simulation parameters intentionally omitted: they always come from
             the global Game tab (Config → Game) at match-start time. The CLI
             overlays them onto MatchConfig at match-start so saved match
             configs no longer carry their own copy. -->

        <!-- Team selection: pick a team slug for each side. Rosters are
             managed in the Teams tab (Config → Teams) — this editor only
             stores references. Field markup mirrors the MATCH PARAMETERS
             rows above: .form-field-row > .field-label + .sel control. -->
        <section class="form-section">
          <div class="section-header">
            <span class="section-title">TEAMS</span>
          </div>
          <div class="form-field-row">
            <label class="field-label" for="match-team-a">HOME</label>
            <select id="match-team-a" class="sel" style="grid-column: 2 / -1;"></select>
          </div>
          <div class="form-field-row">
            <label class="field-label" for="match-team-b">AWAY</label>
            <select id="match-team-b" class="sel" style="grid-column: 2 / -1;"></select>
          </div>
          <p class="config-hint" style="font-size: 11px; color: var(--ink-dimer); margin: 12px 0 0;">
            A match can be started with any other two teams. You make them in <a href="#/config/teams" style="color: var(--a);">Teams</a>.
          </p>
        </section>
      </div>
    </div>
  `;
}

// Fetches the list of available teams and populates the two <select>s.
// Called after the editor / new sub-view renders so the dropdowns can pick
// up the slugs from /api/config/teams. Seeds the current selections from
// currentFormData and wires change handlers so edits flow back into state.
async function _populateTeamPickers() {
  const apiBase = window.shell ? window.shell.getApiBase() : `${window.location.protocol}//${window.location.host}`;
  let opts = '<option value="">Choose a team</option>';
  try {
    const res = await fetch(`${apiBase}/api/config/teams`);
    if (res.ok) {
      const data = await res.json();
      opts += Object.entries(data.teams || {}).map(([slug, t]) => [slug, t?.name || slug])
        .sort(([, a], [, b]) => a.localeCompare(b)).map(([slug, name]) => `<option value="${esc(slug)}">${esc(name)}</option>`).join('');
    }
  } catch (_) { /* leave with the empty placeholder option */ }

  const sa = document.getElementById('match-team-a');
  const sb = document.getElementById('match-team-b');
  if (sa) sa.innerHTML = opts;
  if (sb) sb.innerHTML = opts;
  // Seed selections from current form state
  if (sa) sa.value = currentFormData.team_a || '';
  if (sb) sb.value = currentFormData.team_b || '';
  if (sa) sa.addEventListener('change', (e) => {
    currentFormData.team_a = e.target.value;
    _emitDirtyState();
  });
  if (sb) sb.addEventListener('change', (e) => {
    currentFormData.team_b = e.target.value;
    _emitDirtyState();
  });
}

function createDefaultConfig() {
  return {
    match: {
      seed: 42,
      tick_rate: 10,
      duration_minutes: 18,
      field_width: 100.0,
      field_height: 60.0,
      // match_id intentionally absent — supplied at match-start time
    },
    // simulation.* and output.* intentionally omitted — both are runtime
    // concerns supplied at match-start time:
    //   simulation → overlaid from global Game tab via --global-defaults
    //   output     → overridden by --log-dir (API always passes it)
    // The PUT handler auto-fills output with a sensible default so the
    // saved YAML stays loadable by the engine.
    //
    // team_a / team_b are plain slug strings referencing entries in
    // /api/config/teams. Empty defaults force the user to pick before save.
    team_a: "",
    team_b: ""
  };
}

function setupFormEventHandlers() {
  if (!rootElement) return;

  // Match-parameter input change handlers. Inputs with a data-field attribute
  // (e.g. "match.seed") flow back into currentFormData via setNestedValue.
  rootElement.querySelectorAll('input[data-field]').forEach(input => {
    input.addEventListener('input', () => {
      handleFieldChange(input);
    });
  });
}

function handleFieldChange(input) {
  const fieldPath = input.dataset.field;
  const value = input.type === 'number' ? parseFloat(input.value) : input.value;

  setNestedValue(currentFormData, fieldPath, value);
  _emitDirtyState();
}

function setNestedValue(obj, path, value) {
  const keys = path.split('.');
  let current = obj;

  for (let i = 0; i < keys.length - 1; i++) {
    const key = keys[i];
    if (!(key in current)) {
      current[key] = {};
    }
    current = current[key];
  }

  current[keys[keys.length - 1]] = value;
}

/** The reasons of a refused request: a text, or a list of {msg}. */
const errorText = (detail) => (Array.isArray(detail) ? detail.map((d) => d.msg).join('; ') : detail);

// ── API Functions ───────────────────────────────────────────────
async function fetchMatchConfigs() {
  try {
    const apiBase = window.shell ? window.shell.getApiBase() : `${window.location.protocol}//${window.location.host}`;
    const response = await fetch(`${apiBase}/api/config/match`);

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    return await response.json();
  } catch (error) {
    console.error('[config-match] Failed to fetch match configs:', error);
    throw error;
  }
}

async function fetchMatchConfig(name) {
  try {
    const apiBase = window.shell ? window.shell.getApiBase() : `${window.location.protocol}//${window.location.host}`;
    const response = await fetch(`${apiBase}/api/config/match/${encodeURIComponent(name)}`);

    if (!response.ok) {
      if (response.status === 404) {
        throw new Error(`Configuration '${name}' not found`);
      }
      throw new Error(`HTTP ${response.status}`);
    }

    return await response.json();
  } catch (error) {
    console.error('[config-match] Failed to fetch match config:', error);
    throw error;
  }
}

async function saveConfig(name, data) {
  try {
    const apiBase = window.shell ? window.shell.getApiBase() : `${window.location.protocol}//${window.location.host}`;
    const response = await fetch(`${apiBase}/api/config/match/${encodeURIComponent(name)}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(data)
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorText(errorData.detail) || `Server returned ${response.status}`);
    }

    const result = await response.json();

    // Fire event
    window.dispatchEvent(new CustomEvent('config:matchConfigSaved', {
      detail: { name, source: 'editor' }
    }));

    // Navigate back to list
    navigateToSubView('list');

  } catch (error) {
    console.error('[config-match] Failed to save config:', error);
    window.configFeedback(`Not saved: ${error.message}`, 'error');
  }
}

async function saveNewConfig(name, data) {
  try {
    const apiBase = window.shell ? window.shell.getApiBase() : `${window.location.protocol}//${window.location.host}`;
    const response = await fetch(`${apiBase}/api/config/match/${encodeURIComponent(name)}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(data)
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorText(errorData.detail) || `Server returned ${response.status}`);
    }

    const result = await response.json();

    // Fire event
    window.dispatchEvent(new CustomEvent('config:matchConfigSaved', {
      detail: { name, source: 'new' }
    }));

    // Navigate to editor for the new config
    navigateToSubView('editor', name);

  } catch (error) {
    console.error('[config-match] Failed to save new config:', error);
    window.configFeedback(`Not saved: ${error.message}`, 'error');
  }
}

function askDelete(name) {
  showDeleteConfirmModal({
    title: `Delete the match config ${name}?`,
    body: 'Matches that were played with it stay.',
    onConfirm: async (ctx) => {
      ctx.setBusy('Deleting…');
      const response = await fetch(`/api/config/match/${encodeURIComponent(name)}`, { method: 'DELETE' });
      if (!response.ok) { ctx.setError('Delete failed'); return; }
      ctx.close();
      window.dispatchEvent(new CustomEvent('config:matchConfigDeleted', { detail: { name } }));
      if (currentSubView === 'list') renderListSubView();
    },
  });
}

function showSaveAsModal(configData) {
  const modal = document.createElement('dialog');
  modal.className = 'confirm-modal save-as-modal';
  modal.innerHTML = `
    <div class="modal-content">
      <h3 class="modal-title">Save configuration as…</h3>
      <label class="field-label" for="save-as-name-input">NAME</label>
      <input type="text" id="save-as-name-input" class="ipt" placeholder="new_config_name" pattern="[A-Za-z0-9_-]{1,64}" maxlength="64" />
      <div class="field-error" id="save-as-error"></div>
      <div class="modal-actions">
        <button class="btn" id="modal-cancel-btn">Cancel</button>
        <button class="btn btn-primary" id="modal-save-btn" disabled>Save</button>
      </div>
    </div>
  `;

  document.body.appendChild(modal);

  const cancelBtn = modal.querySelector('#modal-cancel-btn');
  const saveBtn = modal.querySelector('#modal-save-btn');
  const nameInput = modal.querySelector('#save-as-name-input');
  const errorElement = modal.querySelector('#save-as-error');

  nameInput.addEventListener('input', () => {
    const value = nameInput.value.trim();
    const isValid = validateConfigName(value);

    saveBtn.disabled = !isValid || !value || !!_problem(value);

    if (value && !isValid) {
      errorElement.textContent = '⚠ Use letters, numbers, hyphens, underscores only (1-64 chars)';
      errorElement.style.display = 'block';
    } else {
      errorElement.textContent = '';
      errorElement.style.display = 'none';
    }
  });

  cancelBtn.addEventListener('click', () => {
    modal.close();
    modal.remove();
  });

  saveBtn.addEventListener('click', () => {
    const newName = nameInput.value.trim();
    if (newName && validateConfigName(newName)) {
      // Same payload shape as the global Save — slug strings, not nested teams.
      saveNewConfig(newName, _buildSavePayload());
      modal.close();
      modal.remove();
    }
  });

  modal.addEventListener('close', () => {
    modal.remove();
  });

  nameInput.focus();
  modal.showModal();
}

// ── Public API ──────────────────────────────────────────────────
function mount(element, initialValues = {}) {
  rootElement = element;
  savedValues = { ...initialValues };

  // Parse current route to determine sub-view
  const route = parseMatchSubRoute();
  renderSubView(route.subView, route.name);

  console.log('[config-match] Mounted with sub-view:', route.subView, route.name);
}

function unmount() {
  // Tear down the right-cap back button — it's parented to the App Shell,
  // so without an explicit cleanup it would linger when the user switches
  // to a different config tab (LLM / Storage / Game) or section entirely.
  removeBackButton();

  rootElement = null;
  savedValues = {};
  currentFormData = {};
  currentSubView = 'list';
  currentConfigName = null;

  console.log('[config-match] Unmounted');
}

function getDirty() {
  // Editor / New sub-views are always considered dirty enough to enable Save
  // (the user wants to commit edits or create a new file). List has nothing to save.
  return currentSubView === 'editor' || currentSubView === 'new';
}

function getValues() {
  return currentFormData;
}

function reset() {
  // Reset to defaults works only on Editor / New (List has nothing to reset).
  if (currentSubView === 'editor' || currentSubView === 'new') {
    const defaults = createDefaultConfig();
    currentFormData = { ...defaults };
    // Re-render the form section with default values
    const formContainer = rootElement?.querySelector('#editor-form');
    if (formContainer) {
      formContainer.innerHTML = renderConfigForm(defaults);
      setupFormEventHandlers();
      _populateTeamPickers();
    }
    _emitDirtyState();
  }
}

// Build the PUT body for /api/config/match/{name}. MatchConfigPayload expects
// team_a / team_b as plain slug strings (post-E3); simulation / output are
// optional and only included when present in the in-memory form state.
function _buildSavePayload() {
  const body = {
    match: currentFormData.match || {},
    team_a: currentFormData.team_a || '',
    team_b: currentFormData.team_b || '',
  };
  if (currentFormData.simulation) body.simulation = currentFormData.simulation;
  if (currentFormData.output) body.output = currentFormData.output;
  return body;
}

// ── Save (called by global action row via window.configMatchTab.save()) ────
async function save() {
  if (_problem()) return;
  const payload = _buildSavePayload();

  if (currentSubView === 'editor' && currentEditingConfigName) {
    await saveConfig(currentEditingConfigName, payload);
  } else if (currentSubView === 'new') {
    const nameInput = rootElement?.querySelector('#config-name-input');
    const configName = nameInput?.value?.trim();
    if (configName && validateConfigName(configName)) {
      await saveNewConfig(configName, payload);
    } else {
      console.warn('[config-match] Cannot save New form: invalid name');
    }
  }
}

// ── Discard (called by global action row via window.configMatchTab.discard())
function discard() {
  // Re-mount the current sub-view to revert to last-saved values
  if (currentSubView === 'editor' && currentEditingConfigName) {
    renderEditorSubView(currentEditingConfigName);
  } else if (currentSubView === 'new') {
    renderNewSubView();
  }
}

// ── What the buttons at the bottom may do ─────────────────────
/** What is missing before the form can be saved, or ''. */
function _problem(name = currentSubView === 'new' ? rootElement?.querySelector('#config-name-input')?.value.trim() || '' : 'x') {
  if (!name) return 'Give it a name.';
  if (!validateConfigName(name)) return 'The name can have letters, digits, - and _.';
  for (const [, key, label, , min, max] of MATCH_FIELDS) {
    const value = currentFormData.match?.[key];
    if (!Number.isFinite(value) || value < min || value > max) {
      return `${label[0]}${label.slice(1).toLowerCase()}: a number from ${min} to ${max}.`;
    }
  }
  if (!currentFormData.team_a || !currentFormData.team_b) return 'Choose a home and an away team.';
  return '';
}

function _emitDirtyState() {
  const editing = currentSubView === 'editor' || currentSubView === 'new';
  const changed = currentSubView === 'new' || JSON.stringify(currentFormData) !== savedForm;
  const why = editing ? _problem() : '';
  window.dispatchEvent(new CustomEvent('config:tabDirtyChanged', {
    detail: { tab: 'match', dirty: editing && changed, valid: !why, why }
  }));
}

// ── Module Exports ──────────────────────────────────────────────
window.configMatchTab = {
  mount,
  unmount,
  getDirty,
  getValues,
  reset,
  save,
  discard,
  // Used by the inline handlers of the list rows
  openEditor: (name) => navigateToSubView('editor', name),
  askDelete,
};

console.log('[config-match] Config Match tab module loaded');