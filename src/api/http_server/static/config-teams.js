// Agent Pitch — Config Teams Tab Module
// Implements list / editor / new sub-views for /api/config/teams.
// Visual chrome is provided by design-system.css (.list-row, .ipt, .sel,
// .btn, .form-section, .section-title, .field-label) — this file does
// not introduce its own colors / fonts / borders, only layout glue.

let rootElement = null;
let currentSubView = 'list';
let currentSlug = null;
let savedFormData = {};
let currentFormData = {};

const apiBase = () => (window.shell ? window.shell.getApiBase() : `${window.location.protocol}//${window.location.host}`);

// ── Sub-view routing ────────────────────────────────────────────
function parseTeamsSubRoute() {
  const hash = window.location.hash.slice(1);
  const parts = hash.split('/').filter(p => p);
  if (parts[0] !== 'config' || parts[1] !== 'teams') return { subView: 'list', slug: null };
  if (parts.length === 2) return { subView: 'list', slug: null };
  if (parts[2] === 'new') return { subView: 'new', slug: null };
  return { subView: 'editor', slug: parts[2] };
}

function navigateToSubView(subView, slug = null) {
  const route = slug ? `#/config/teams/${slug}` : (subView === 'new' ? '#/config/teams/new' : '#/config/teams');
  if (window.location.hash !== route) {
    window.location.hash = route;
  }
  renderSubView(subView, slug);
}

function renderSubView(subView, slug = null) {
  currentSubView = subView;
  currentSlug = slug;
  if (!rootElement) return;
  if (subView === 'list') {
    removeBackButton();
    renderListSubView();
  } else if (subView === 'editor' && slug) {
    addBackButton();
    renderEditorSubView(slug);
  } else if (subView === 'new') {
    addBackButton();
    renderNewSubView();
  }
}

// ── Top-strip "Back to list" button ─────────────────────────────
// Mirrors config-match.js: mounts a .btn-link into the App Shell's #right-cap
// while in editor / new sub-views so the back affordance lives in the same
// spot across all Config sub-pages.
function addBackButton() {
  const rightCap = document.getElementById('right-cap');
  if (!rightCap) return;
  if (rightCap.querySelector('.config-teams-back-btn')) return;

  const backBtn = document.createElement('button');
  backBtn.className = 'btn-link config-teams-back-btn';
  backBtn.textContent = 'Back to list';
  backBtn.onclick = () => navigateToSubView('list');

  rightCap.innerHTML = '';
  rightCap.appendChild(backBtn);
}

function removeBackButton() {
  const rightCap = document.getElementById('right-cap');
  const backBtn = rightCap && rightCap.querySelector('.config-teams-back-btn');
  if (backBtn) backBtn.remove();
}

// ── List sub-view ───────────────────────────────────────────────
// Mirrors config-match.js list layout: .list-action-bar with a primary
// CTA + count on the right; .list-body containing .list-row entries with
// .list-row-content + trailing .list-row-actions buttons.
async function renderListSubView() {
  rootElement.innerHTML = `
    <div class="teams-list-view">
      <div class="list-action-bar">
        <button class="btn btn-primary" id="new-team-btn">+ New team</button>
        <div class="list-count" id="teams-list-count">…</div>
      </div>
      <div class="list-body" id="teams-list-body">
        <div class="list-row skeleton">
          <div class="list-row-content">
            <div class="list-row-line-1">Loading teams…</div>
          </div>
        </div>
      </div>
    </div>
  `;
  document.getElementById('new-team-btn').onclick = () => navigateToSubView('new');
  await refreshList();
}

async function refreshList() {
  const body = document.getElementById('teams-list-body');
  const count = document.getElementById('teams-list-count');
  let data;
  try {
    const res = await fetch(`${apiBase()}/api/config/teams`);
    if (!res.ok) throw new Error(res.statusText);
    data = await res.json();
  } catch (e) {
    if (body) body.innerHTML = `
      <div class="list-error">
        <div class="error-message">Failed to load teams: ${e.message}</div>
        <button class="btn" onclick="window.configTeamsTab.refresh()">Retry</button>
      </div>`;
    if (count) count.textContent = 'Error';
    return;
  }
  const teams = data.teams || {};
  const entries = Object.entries(teams);
  if (count) {
    count.textContent = `${entries.length} ${entries.length === 1 ? 'team' : 'teams'}`;
  }
  if (entries.length === 0) {
    if (body) body.innerHTML = `
      <div class="list-empty-state">
        <div class="empty-heading">no teams yet</div>
        <div class="empty-subtext">create your first team to get started</div>
        <button class="btn btn-primary btn-lg" id="new-team-btn-empty">+ New team</button>
      </div>`;
    const emptyBtn = document.getElementById('new-team-btn-empty');
    if (emptyBtn) emptyBtn.onclick = () => navigateToSubView('new');
    return;
  }
  body.innerHTML = entries.map(([slug, t]) => {
    const playerCount = (t.players || []).length;
    const displayName = t.name || slug;
    return `
      <div class="list-row" data-slug="${slug}">
        <div class="list-row-content"
             role="button"
             tabindex="0"
             aria-label="Edit team ${slug}">
          <div class="list-row-line-1">${displayName}</div>
          <div class="list-row-line-2">${slug} · ${playerCount} ${playerCount === 1 ? 'player' : 'players'}</div>
        </div>
        <div class="list-row-actions">
          <button class="btn btn-sm" data-action="edit">Edit</button>
          <button class="btn btn-sm btn-danger" data-action="delete">Del</button>
        </div>
      </div>
    `;
  }).join('');
  body.querySelectorAll('.list-row').forEach(row => {
    const slug = row.dataset.slug;
    const content = row.querySelector('.list-row-content');
    if (content) {
      content.addEventListener('click', () => navigateToSubView('editor', slug));
      content.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          navigateToSubView('editor', slug);
        }
      });
    }
    row.querySelector('[data-action="edit"]').onclick = (e) => {
      e.stopPropagation();
      navigateToSubView('editor', slug);
    };
    row.querySelector('[data-action="delete"]').onclick = (e) => {
      e.stopPropagation();
      handleDelete(slug);
    };
  });
}

async function handleDelete(slug) {
  if (!confirm(`Delete team "${slug}"?`)) return;
  const res = await fetch(`${apiBase()}/api/config/teams/${slug}`, { method: 'DELETE' });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const err = await res.json();
      detail = err.detail || detail;
    } catch (_) { /* ignore */ }
    alert(`Delete failed: ${detail}`);
    return;
  }
  await refreshList();
}

// ── Editor / New sub-views ──────────────────────────────────────
async function renderEditorSubView(slug) {
  let data;
  try {
    const res = await fetch(`${apiBase()}/api/config/teams/${slug}`);
    if (!res.ok) throw new Error(res.statusText);
    data = await res.json();
  } catch (e) {
    rootElement.innerHTML = `
      <div class="teams-editor-view">
        <div class="match-form-column">
          <div class="banner err">
            <span class="b-mark">ERR</span>
            <span>Team not found: ${slug} (${e.message})</span>
          </div>
        </div>
      </div>`;
    return;
  }
  savedFormData = data;
  currentFormData = JSON.parse(JSON.stringify(data));
  renderEditorForm(slug, /*isNew=*/false);
}

function renderNewSubView() {
  savedFormData = {
    team_id: '',
    name: '',
    players: [
      { role: 'GK', save: 16, name: 'Player 1' },
      { role: 'DEF', name: 'Player 2' },
      { role: 'DEF', name: 'Player 3' },
      { role: 'MID', name: 'Player 4' },
      { role: 'FWD', name: 'Player 5' },
    ],
  };
  currentFormData = JSON.parse(JSON.stringify(savedFormData));
  renderEditorForm(null, /*isNew=*/true);
}

function renderEditorForm(slug, isNew) {
  const tid = currentFormData.team_id ?? '';
  const tname = currentFormData.name ?? '';
  const idDisabled = isNew ? '' : 'disabled';
  const title = isNew ? 'New team' : (tname || slug);
  const wrapperClass = isNew ? 'teams-new-view' : 'teams-editor-view';

  rootElement.innerHTML = `
    <div class="${wrapperClass}">
      <div class="editor-header">
        <h2 class="config-title">${title}</h2>
      </div>

      <div class="match-form-column">
        <section class="form-section">
          <div class="section-header">
            <span class="section-title">── TEAM ──</span>
          </div>

          <div class="form-field-row">
            <label class="field-label" for="team-id-input">TEAM ID</label>
            <input
              id="team-id-input"
              type="text"
              class="ipt"
              value="${tid}"
              ${idDisabled}
              pattern="^[a-z0-9_-]+$"
              maxlength="64"
              placeholder="lowercase_slug"
              spellcheck="false"
              autocapitalize="none"
              autocorrect="off"
              style="grid-column: 2 / -1; width: 100%;"
            />
          </div>

          <div class="form-field-row">
            <label class="field-label" for="team-name-input">DISPLAY NAME</label>
            <input
              id="team-name-input"
              type="text"
              class="ipt"
              value="${tname}"
              maxlength="64"
              placeholder="Team display name"
              style="grid-column: 2 / -1; width: 100%;"
            />
          </div>

          ${['color', 'away_color'].map((key) => `
          <div class="form-field-row">
            <label class="field-label" for="team-${key}-input">${key === 'color' ? 'HOME COLOR' : 'AWAY COLOR'}</label>
            <input
              id="team-${key}-input"
              type="text"
              class="ipt"
              value="${currentFormData[key] ?? ''}"
              pattern="#[0-9a-fA-F]{6}"
              maxlength="7"
              placeholder="#rrggbb (optional)"
              spellcheck="false"
              style="border-left: 14px solid ${COLOR_RE.test(currentFormData[key] || '') ? currentFormData[key] : 'transparent'};"
            />
            <span class="unit-label">${key === 'color' ? 'shirt in the match viewer' : 'worn when the home colors clash'}</span>
          </div>`).join('')}
        </section>
      </div>

      <section class="form-section team-section">
        <div class="section-header">
          <span class="section-title">── ROSTER ──</span>
        </div>
        <div class="roster-panel">
          <div class="players-header-row">
            <span>Name</span>
            <span class="hdr-attr">#</span>
            <span>Role</span>
            <span class="hdr-attr" title="Speed">SPD</span>
            <span class="hdr-attr" title="Skill">SKL</span>
            <span class="hdr-attr" title="Strength">STR</span>
            <span class="hdr-attr" title="Save (GK only)">SAV</span>
            <span class="hdr-attr" title="Discipline">DIS</span>
            <span class="hdr-attr" title="Dribbling">DRB</span>
            <span class="hdr-attr" title="Passing (blank = skill)">PAS</span>
            <span class="hdr-attr" title="Shooting (blank = skill)">SHO</span>
            <span class="hdr-attr" title="Stamina (blank = 10)">STA</span>
            <span class="hdr-attr" title="Height in cm (blank = average for the role)">CM</span>
            <span class="hdr-attr" title="Jumping (blank = strength)">JMP</span>
            <span class="hdr-attr" title="Heading (blank = skill)">HEA</span>
            <span></span>
          </div>
          <div id="players-table"></div>
          <div class="roster-footer">
            <button class="btn btn-sm" id="add-player-btn">+ Add player</button>
          </div>
          <div class="section-header"><span class="section-title">── BENCH (SUBSTITUTES) ──</span></div>
          <div id="bench-table"></div>
          <div class="roster-footer">
            <button class="btn btn-sm" id="add-bench-btn">+ Add substitute</button>
          </div>
        </div>
      </section>
    </div>
  `;

  document.getElementById('team-id-input').oninput = (e) => {
    currentFormData.team_id = e.target.value;
    markDirty();
  };
  document.getElementById('team-name-input').oninput = (e) => {
    currentFormData.name = e.target.value;
    markDirty();
  };
  for (const key of ['color', 'away_color']) {
    document.getElementById(`team-${key}-input`).oninput = (e) => {
      const value = e.target.value.trim();
      if (value) currentFormData[key] = value; else delete currentFormData[key];
      e.target.style.borderLeftColor = COLOR_RE.test(value) ? value : 'transparent';
      markDirty();
    };
  }
  document.getElementById('add-player-btn').onclick = () => {
    if (currentFormData.players.length >= 11) {
      alert('Maximum 11 players per team');
      return;
    }
    currentFormData.players.push({ role: 'DEF', name: `Player ${currentFormData.players.length + 1}` });
    renderPlayersTable();
    markDirty();
  };
  document.getElementById('add-bench-btn').onclick = () => {
    const bench = currentFormData.bench || (currentFormData.bench = []);
    if (bench.length >= MAX_BENCH) {
      alert(`Maximum ${MAX_BENCH} substitutes per team`);
      return;
    }
    const n = currentFormData.players.length + bench.length + 1;
    bench.push({ role: 'MID', name: `Player ${n}` });
    renderPlayersTable();
    markDirty();
  };
  renderPlayersTable();
}

const MAX_BENCH = 15;
// Second line of every player: [key, label, hint]. Blank = derived from the other attributes.
const MENTAL = [
  ['vision', 'Vision', 'Sees passes into space and through balls (blank = passing)'],
  ['decisions', 'Decisions', 'Picks the right one of his options (blank = skill)'],
  ['composure', 'Composure', 'Stays accurate under pressure (blank = between skill and discipline)'],
  ['anticipation', 'Anticipation', 'Reacts early to passes and loose balls (blank = skill)'],
  ['off_ball', 'Off the ball', 'Runs, support and timing without the ball (blank = skill)'],
  ['positioning', 'Positioning', 'Marking and cover (blank = discipline)'],
  ['flair', 'Flair', 'Now and then does something nobody expects, and it comes off (blank = dribbling)'],
];

// Mirrors ROLE_HEIGHT_CM in src/foundation/player_attribute.py.
const ROLE_HEIGHT_CM = { GK: 188, DEF: 184, MID: 179, FWD: 181 };
const COLOR_RE = /^#[0-9a-fA-F]{6}$/;

// Starters and substitutes share one row editor; they differ in where the
// rows live and in the minimum size.
function renderPlayersTable() {
  _renderRows('players-table', currentFormData.players, 5);
  _renderRows('bench-table', currentFormData.bench || [], 0);
}

function _renderRows(tableId, players, minimum) {
  const tbl = document.getElementById(tableId);
  if (!tbl) return;

  const attrHtml = (p, key, min, max, placeholder = '') => {
    const v = p[key];
    const value = (v === undefined || v === null) ? '' : v;
    return `<input class="ipt ipt-cell p-attr p-${key}" type="number" min="${min}" max="${max}" placeholder="${placeholder}" value="${value}">`;
  };

  tbl.innerHTML = players.map((p, i) => {
    const isGK = p.role === 'GK';
    const saveCell = isGK
      ? `<input class="ipt ipt-cell p-attr p-save" type="number" min="0" max="20" placeholder="0" value="${p.save ?? ''}">`
      : `<input class="ipt ipt-cell p-attr p-save" type="number" min="0" max="20" placeholder="—" value="" disabled>`;
    const delDisabled = players.length <= minimum ? 'disabled' : '';
    return `
      <div class="player-row" data-i="${i}">
        <input class="ipt p-name" placeholder="Name" value="${(p.name ?? '').replace(/"/g, '&quot;')}" maxlength="64">
        <input class="ipt ipt-cell p-num" type="number" min="0" max="99" placeholder="#" value="${p.number ?? ''}">
        <select class="sel sel-cell p-role">
          ${['GK','DEF','MID','FWD'].map(r => `<option value="${r}" ${p.role===r?'selected':''}>${r}</option>`).join('')}
        </select>
        ${attrHtml(p, 'speed', 1, 20)}
        ${attrHtml(p, 'skill', 1, 20)}
        ${attrHtml(p, 'strength', 1, 20)}
        ${saveCell}
        ${attrHtml(p, 'discipline', 1, 20)}
        ${attrHtml(p, 'dribbling', 1, 20)}
        ${attrHtml(p, 'passing', 1, 20, '—')}
        ${attrHtml(p, 'shooting', 1, 20, '—')}
        ${attrHtml(p, 'stamina', 1, 20, '10')}
        ${attrHtml(p, 'height_cm', 150, 215, ROLE_HEIGHT_CM[p.role])}
        ${attrHtml(p, 'jumping', 1, 20, '—')}
        ${attrHtml(p, 'heading', 1, 20, '—')}
        <button class="btn btn-icon btn-danger p-del" ${delDisabled} aria-label="Remove player">×</button>
        <div class="player-mental">
          ${MENTAL.map(([key, label, hint]) => `<label title="${hint}">${label}${attrHtml(p, key, 1, 20, '—')}</label>`).join('')}
        </div>
      </div>
    `;
  }).join('');

  // Wire up per-row handlers
  tbl.querySelectorAll('.player-row').forEach(row => {
    const i = +row.dataset.i;
    row.querySelector('.p-name').oninput = (e) => {
      players[i].name = e.target.value;
      markDirty();
    };
    row.querySelector('.p-num').oninput = (e) => {
      const v = e.target.value === '' ? null : +e.target.value;
      if (v === null) delete players[i].number;
      else players[i].number = v;
      markDirty();
    };
    row.querySelector('.p-role').onchange = (e) => {
      players[i].role = e.target.value;
      if (e.target.value === 'GK') {
        if (players[i].save === undefined) {
          players[i].save = 16;
        }
      } else {
        delete players[i].save;
      }
      renderPlayersTable();  // re-render to flip the save cell enabled/disabled
      markDirty();
    };

    const wireAttr = (key, isInt = true) => {
      const el = row.querySelector(`.p-${key}`);
      if (!el) return;
      el.oninput = (e) => {
        const raw = e.target.value;
        if (raw === '') {
          delete players[i][key];
        } else {
          players[i][key] = isInt ? parseInt(raw, 10) : parseFloat(raw);
        }
        markDirty();
      };
    };
    wireAttr('speed');
    wireAttr('skill');
    wireAttr('strength');
    wireAttr('save');
    wireAttr('discipline');
    wireAttr('dribbling');
    wireAttr('passing');
    wireAttr('shooting');
    wireAttr('stamina');
    wireAttr('height_cm');
    wireAttr('jumping');
    wireAttr('heading');
    MENTAL.forEach(([key]) => wireAttr(key));

    row.querySelector('.p-del').onclick = () => {
      if (players.length <= minimum) {
        alert(`Minimum ${minimum} players per team`);
        return;
      }
      players.splice(i, 1);
      renderPlayersTable();
      markDirty();
    };
  });
}

// ── Dirty / valid state ─────────────────────────────────────────
function markDirty() {
  const dirty = JSON.stringify(savedFormData) !== JSON.stringify(currentFormData);
  window.dispatchEvent(new CustomEvent('config:tabDirtyChanged', {
    detail: { tab: 'teams', dirty, valid: validateForm() }
  }));
}

function validateForm() {
  if (!currentFormData.team_id || !/^[a-z0-9_-]+$/.test(currentFormData.team_id)) return false;
  if (!currentFormData.name || currentFormData.name.length > 64) return false;
  if (!currentFormData.players || currentFormData.players.length < 5 || currentFormData.players.length > 11) return false;
  if ((currentFormData.bench || []).length > MAX_BENCH) return false;
  if (['color', 'away_color'].some((k) => currentFormData[k] && !COLOR_RE.test(currentFormData[k]))) return false;
  const gkCount = currentFormData.players.filter(p => p.role === 'GK').length;
  if (gkCount !== 1) return false;
  return true;
}

// ── Save / discard / reset ──────────────────────────────────────
async function save() {
  if (!validateForm()) {
    alert('Form invalid: check team_id (lowercase letters/digits/_-), name (1-64 chars), 5-11 players, exactly one GK, colors as #rrggbb.');
    return;
  }
  const slug = currentFormData.team_id;
  // Strip empty fields per player so role defaults apply server-side
  const cleanPlayer = (p) => {
      const out = { role: p.role };
      if (p.name) out.name = p.name;
      if (p.number !== undefined && p.number !== null && p.number !== '') out.number = +p.number;
      if (p.role === 'GK' && p.save !== undefined) out.save = p.save;
      if (p.speed !== undefined) out.speed = +p.speed;
      if (p.skill !== undefined) out.skill = +p.skill;
      if (p.strength !== undefined) out.strength = +p.strength;
      if (p.discipline !== undefined) out.discipline = +p.discipline;
      if (p.dribbling !== undefined) out.dribbling = +p.dribbling;
      if (p.passing !== undefined) out.passing = +p.passing;
      if (p.shooting !== undefined) out.shooting = +p.shooting;
      if (p.stamina !== undefined) out.stamina = +p.stamina;
      if (p.height_cm !== undefined) out.height_cm = +p.height_cm;
      if (p.jumping !== undefined) out.jumping = +p.jumping;
      if (p.heading !== undefined) out.heading = +p.heading;
      for (const [key] of MENTAL) if (p[key] !== undefined) out[key] = +p[key];
      // Not editable here, but must survive a save.
      if (p.offensive !== undefined) out.offensive = +p.offensive;
      if (p.penalty !== undefined) out.penalty = +p.penalty;
      return out;
  };
  const body = {
    team_id: currentFormData.team_id,
    name: currentFormData.name,
    players: currentFormData.players.map(cleanPlayer),
  };
  if (currentFormData.color) body.color = currentFormData.color;
  if (currentFormData.away_color) body.away_color = currentFormData.away_color;
  if ((currentFormData.bench || []).length > 0) body.bench = currentFormData.bench.map(cleanPlayer);
  const res = await fetch(`${apiBase()}/api/config/teams/${slug}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const err = await res.json();
      detail = err.detail || detail;
    } catch (_) { /* ignore */ }
    alert(`Save failed: ${detail}`);
    return;
  }
  savedFormData = JSON.parse(JSON.stringify(currentFormData));
  window.dispatchEvent(new CustomEvent('config:tabDirtyChanged', {
    detail: { tab: 'teams', dirty: false, valid: true }
  }));
  // After a successful save from "new", switch to editor view of the saved slug
  if (currentSubView === 'new') {
    navigateToSubView('editor', slug);
  }
}

function discard() {
  currentFormData = JSON.parse(JSON.stringify(savedFormData));
  renderEditorForm(currentFormData.team_id, currentSubView === 'new');
  window.dispatchEvent(new CustomEvent('config:tabDirtyChanged', {
    detail: { tab: 'teams', dirty: false, valid: validateForm() }
  }));
}

function reset() {
  // Teams have no "factory defaults" concept (each team is user content).
  // Reset to a clean new-team template.
  if (currentSubView === 'list') return;
  if (!confirm('Clear all fields in the current team form?')) return;
  renderNewSubView();
  markDirty();
}

// ── Mount ───────────────────────────────────────────────────────
function mount(root, _data) {
  rootElement = root;
  const route = parseTeamsSubRoute();
  renderSubView(route.subView, route.slug);
}

function unmount() {
  // Tear down the right-cap back button so it doesn't linger when the
  // user switches to a different config tab.
  removeBackButton();
  rootElement = null;
}

window.configTeamsTab = { mount, unmount, save, discard, reset, refresh: refreshList };
console.log('[config-teams] module loaded');
