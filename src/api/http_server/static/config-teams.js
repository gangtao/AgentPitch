// Agent Pitch — Config Teams Tab Module
// Implements list / editor / new sub-views for /api/config/teams.
// Visual chrome is provided by design-system.css (.list-row, .ipt, .sel,
// .btn, .form-section, .section-title, .field-label) — this file does
// not introduce its own colors / fonts / borders, only layout glue.

import { count as plural, esc, listRow, notFound } from './list-row.js';
import { showDeleteConfirmModal } from './modals.js';
import { ATTRIBUTES, mountSquad } from './squad-editor.js';
import { tacticsText } from './entrants.js';
import { setPicks } from './tactics-picks.js';

let installed = [];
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
  // The shell of the app opens what the address says; the same address again only draws it anew.
  if (window.location.hash === route) renderSubView(subView, slug);
  else window.location.hash = route;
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
        <div class="teams-actions">
          <button class="btn btn-primary" id="new-team-btn">+ New team</button>
          <button class="btn" id="import-pack-btn" title="Teams with their tactics in one file, made by somebody else">Import a pack</button>
          <input type="file" id="import-pack-file" hidden aria-label="Tactics pack">
        </div>
        <div class="list-count" id="teams-list-count">…</div>
      </div>
      <div id="pack-message" class="pack-message" role="status" hidden></div>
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
  const file = document.getElementById('import-pack-file');
  document.getElementById('import-pack-btn').onclick = () => file.click();
  file.onchange = async () => {
    const [chosen] = file.files;
    file.value = '';        // the same file can be chosen again
    if (chosen) await importPack(chosen);
  };
  await refreshList();
}

// ── Tactics packs (issue #281) ──────────────────────────────────
function packMessage(html, kind = '') {
  const box = document.getElementById('pack-message');
  if (!box) return null;
  box.className = `pack-message ${kind}`;
  box.innerHTML = html;
  box.hidden = !html;
  return box;
}

const named = (items) => items.map((i) => `${i.kind} ${i.name}`).join(', ');

/** Send the file; ask first when it would replace something of the user's. */
async function importPack(file, onConflict = '') {
  packMessage(`Importing ${esc(file.name)}…`);
  let response, result;
  try {
    response = await fetch(`${apiBase()}/api/packs${onConflict ? `?on_conflict=${onConflict}` : ''}`, {
      method: 'POST', headers: { 'Content-Type': 'application/zip' }, body: file,
    });
    result = await response.json();
  } catch (error) {
    packMessage(`Could not import ${esc(file.name)}: ${esc(error.message)}`, 'err');
    return;
  }
  if (response.status === 409 && result.conflicts) {
    const box = packMessage(`
      <p>These are already in your library. Nothing has been imported yet.</p>
      <ul>${result.conflicts.slice(0, 12).map((c) => `<li>${esc(c.kind)} <b>${esc(c.name)}</b>, ${esc(c.why)}</li>`).join('')}
        ${result.conflicts.length > 12 ? `<li>and ${result.conflicts.length - 12} more</li>` : ''}</ul>
      <div class="pack-choices">
        <button class="btn btn-primary" data-how="keep">Keep mine, import the rest</button>
        <button class="btn" data-how="replace">Replace them</button>
        <button class="btn btn-ghost" data-how="">Cancel</button>
      </div>`, 'ask');
    box.querySelectorAll('button').forEach((b) => { b.onclick = () => (b.dataset.how ? importPack(file, b.dataset.how) : packMessage('')); });
    return;
  }
  if (!response.ok) {
    packMessage(`Could not import ${esc(file.name)}: ${esc(typeof result.detail === 'string' ? result.detail : response.statusText)}`, 'err');
    return;
  }
  const extra = [result.kept.length ? `Kept yours: ${named(result.kept)}.` : '', result.removed.length ? `No longer in the pack, removed: ${named(result.removed)}.` : ''].filter(Boolean).join(' ');
  packMessage(`<b>${esc(result.pack.name)}</b> ${esc(result.pack.version)}: ${plural(result.teams.length, 'team')} ready to play. ${esc(extra)} <a href="#/matches/new" class="btn-link">New match</a>`);
  await refreshList();
}

async function removePack(id, name) {
  if (!confirm(`Remove the pack "${name}" with its teams and tactics? What you have changed stays.`)) return;
  const response = await fetch(`${apiBase()}/api/packs/${encodeURIComponent(id)}`, { method: 'DELETE' });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) packMessage(`Could not remove ${esc(name)}: ${esc(result.detail || response.statusText)}`, 'err');
  else packMessage(`${esc(name)} removed.${result.kept.length ? ` Kept, because you changed them or they are needed: ${esc(named(result.kept))}.` : ''}`);
  await refreshList();
}

const packRows = (packs) => packs.map((p) => listRow({
  id: p.id, tag: 'data-pack', title: `${esc(p.name)} <span class="pack-tag">${esc(p.kind)}</span>`, label: `Pack ${p.name}`,
  detail: [`version ${esc(p.version)}`, plural(p.teams.length, 'team'), esc(p.season || ''), p.author ? `by ${esc(p.author)}` : '',
    p.changed.length ? `changed by you: ${esc(named(p.changed))}` : ''].filter(Boolean).join(' · '),
  open: `window.configTeamsTab.showPack('${p.id}')`,
  actions: [{ name: 'Remove', danger: true, run: `window.configTeamsTab.removePack('${p.id}')` }],
})).join('');

async function refreshList() {
  const body = document.getElementById('teams-list-body');
  const count = document.getElementById('teams-list-count');
  let data;
  try {
    const res = await fetch(`${apiBase()}/api/config/teams`);
    if (!res.ok) throw new Error(res.statusText);
    data = await res.json();
    const packs = await fetch(`${apiBase()}/api/packs`);
    data.packs = packs.ok ? (await packs.json()).packs : [];
  } catch (e) {
    if (body) body.innerHTML = `
      <div class="list-error">
        <div class="error-message">Could not load the teams: ${esc(e.message)}</div>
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
  installed = data.packs;
  names = Object.fromEntries(entries.map(([slug, t]) => [slug, t.name || slug]));
  const byName = entries.sort(([a, x], [b, y]) => (x.name || a).localeCompare(y.name || b));
  const from = (slug) => data.packs.filter((p) => p.teams.includes(slug)).map((p) => p.name).join(', ');
  body.innerHTML = (data.packs.length ? `<h3 class="list-group">Packs</h3>${packRows(data.packs)}<h3 class="list-group">Teams</h3>` : '') + byName.map(([slug, t]) => listRow({
    id: slug, tag: 'data-slug', title: esc(t.name || slug),
    detail: [esc(from(slug)), esc(tacticsText(data.tactics[slug])), plural((t.players || []).length, 'player'), t.bench?.length ? plural(t.bench.length, 'substitute') : ''].filter(Boolean).join(' · '),
    label: `Team ${t.name || slug}`, open: `window.configTeamsTab.edit('${slug}')`,
    actions: [{ name: 'Edit', run: `window.configTeamsTab.edit('${slug}')` }, { name: 'Duplicate', run: `window.configTeamsTab.duplicate('${slug}')` }, { name: 'Delete', danger: true, run: `window.configTeamsTab.remove('${slug}')` }],
  })).join('');
}

let names = {};   // slug to name of the teams in the list

/** The same players and strategy as a second team, for example to try another tactic with them. */
async function duplicate(slug) {
  const say = (text) => (currentSubView === 'list' ? packMessage(esc(text), 'err') : window.configFeedback(text, 'error'));
  if (window.configSection?.hasUnsaved()) return say('Save or discard your changes first, then duplicate the team.');
  let copy;
  try {
    const res = await fetch(`${apiBase()}/api/config/teams/${slug}/copy`, { method: 'POST' });
    copy = await res.json();
    if (!res.ok) throw new Error(errorText(copy.detail) || res.statusText);
  } catch (error) {
    return say(`Not duplicated: ${error.message}`);
  }
  justCopied = copy.slug;
  return navigateToSubView('editor', copy.slug);
}

let justCopied = '';   // a copy that was made a moment ago: its page says what to do with it

function handleDelete(slug) {
  showDeleteConfirmModal({
    title: `Delete ${names[slug] || slug}?`,
    body: 'The team and its players are removed for good. Its strategy and its matches stay.',
    onConfirm: async (ctx) => {
      ctx.setBusy('Deleting…');
      const res = await fetch(`${apiBase()}/api/config/teams/${slug}`, { method: 'DELETE' });
      if (!res.ok) {
        const { detail } = await res.json().catch(() => ({}));
        ctx.close();
        packMessage(`${esc(names[slug] || slug)} was not deleted: ${esc(errorText(detail) || res.statusText)}`, 'err');
        return;
      }
      ctx.close();
      await refreshList();
    },
  });
}

/** The reasons of a refused request: a text, or a list of {msg}. */
const errorText = (detail) => (Array.isArray(detail) ? detail.map((d) => d.msg).join('; ') : detail);

// ── Editor / New sub-views ──────────────────────────────────────
async function renderEditorSubView(slug) {
  let data;
  try {
    const res = await fetch(`${apiBase()}/api/config/teams/${slug}`);
    if (!res.ok) throw new Error(res.statusText);
    data = await res.json();
  } catch (e) {
    console.error('[config-teams] loading a team:', e);
    rootElement.innerHTML = notFound(`There is no team "${slug}"`, '#/config/teams');
    document.getElementById('config-action-row').hidden = true;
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
        <h2 class="config-title">${esc(title)}</h2>
        ${isNew ? '' : '<button class="btn" id="team-duplicate" title="A second team with the same players and strategy">Duplicate</button>'}
      </div>
      ${!isNew && slug === justCopied ? '<p class="team-copied" role="status">This is the copy. Give it another name if you like, and the strategy you want to try with these players.</p>' : ''}

      <div class="team-fields">
        <label class="team-field">Name
          <input id="team-name-input" type="text" class="ipt" value="${attr(tname)}" maxlength="64" placeholder="Team name">
        </label>
        <label class="team-field">Team ID
          <input id="team-id-input" type="text" class="ipt" value="${attr(tid)}" ${idDisabled} pattern="^[a-z0-9_-]+$" maxlength="64"
            placeholder="made from the name" spellcheck="false" autocapitalize="none" autocorrect="off"
            title="Lower-case letters, digits, _ and -. It names the file and cannot be changed later.">
        </label>
        ${COLORS.map(([key, label, hint]) => `
        <div class="team-field" title="${hint}"><label for="team-${key}-input">${label}</label>
          <span class="team-color">
            <input type="color" id="team-${key}-picker" aria-label="${label}, picker" value="${COLOR_RE.test(currentFormData[key] || '') ? currentFormData[key] : '#5b6872'}">
            <input id="team-${key}-input" type="text" class="ipt" value="${attr(currentFormData[key] ?? '')}" maxlength="7" placeholder="#rrggbb" spellcheck="false">
          </span>
        </div>`).join('')}
      </div>

      <div class="team-tactics">
        <label class="team-field" for="team-strategy-select">Strategy this team plays
          <select id="team-strategy-select" class="sel"></select>
        </label>
        <button class="btn" id="team-open-strategy">Open the strategy</button>
        <button class="btn" id="team-write-strategy" title="The model gets the squad: roles and attributes of every player">Write tactics for this team</button>
      </div>

      <section class="form-section team-section">
        <div id="squad-editor"></div>
      </section>
    </div>
  `;

  const idInput = document.getElementById('team-id-input');
  let ownId = !isNew || !!tid;     // typed by the user; until then the name makes it
  idInput.oninput = () => {
    ownId = !!idInput.value;
    currentFormData.team_id = idInput.value;
    markDirty();
  };
  document.getElementById('team-name-input').oninput = (e) => {
    currentFormData.name = e.target.value;
    if (!ownId) currentFormData.team_id = idInput.value = idFrom(e.target.value);
    markDirty();
  };
  if (!isNew) document.getElementById('team-duplicate').onclick = () => duplicate(slug);
  justCopied = '';
  mountTactics(slug);
  for (const [key] of COLORS) {
    const text = document.getElementById(`team-${key}-input`);
    const picker = document.getElementById(`team-${key}-picker`);
    const set = (value) => {
      if (value) currentFormData[key] = value; else delete currentFormData[key];
      squad.repaint();
      markDirty();
    };
    text.oninput = () => {
      const value = text.value.trim();
      if (COLOR_RE.test(value)) picker.value = value;
      set(value);
    };
    picker.oninput = () => { text.value = picker.value; set(picker.value); };
  }
  squad = mountSquad(document.getElementById('squad-editor'), currentFormData, {
    minPlayers: 5, maxPlayers: 11, maxBench: MAX_BENCH, onChange: markDirty,
  });
}

/** The strategy the team plays (issue #239). */
async function mountTactics(slug) {
  const select = document.getElementById('team-strategy-select');
  const open = document.getElementById('team-open-strategy');
  const write = document.getElementById('team-write-strategy');
  write.disabled = !slug;           // a team needs a saved squad first
  const update = () => { open.disabled = !select.value; };
  select.onchange = () => {
    if (select.value) currentFormData.strategy = select.value; else delete currentFormData.strategy;
    update();
    markDirty();
  };
  open.onclick = () => { window.location.hash = `#/strategies/${select.value}`; };
  write.onclick = () => { setPicks({ team: slug }); window.location.hash = '#/strategies/new'; };
  let names = [];
  try {
    names = (await (await fetch(`${apiBase()}/api/strategies`)).json()).map((s) => s.name).sort((a, b) => a.localeCompare(b));
  } catch (error) { console.error('[config-teams] strategies:', error); }
  // A new team starts with the base tactic, so that it can play at once.
  if (!slug && !currentFormData.team_id && !currentFormData.strategy && names.includes('baseline')) {
    savedFormData.strategy = currentFormData.strategy = 'baseline';
  }
  const own = currentFormData.strategy || '';
  const missing = own && !names.includes(own);
  if (missing) names.unshift(own);
  // Without a name in the file, a strategy called like the team counts as its own.
  select.innerHTML = `<option value="">${names.includes(slug) ? `${esc(slug)}, because it is called like the team` : 'None yet: the team cannot play'}</option>`
    + names.map((name) => `<option value="${esc(name)}"${name === own ? ' selected' : ''}>${esc(name)}${missing && name === own ? ' (does not exist)' : ''}</option>`).join('');
  update();
}

const MAX_BENCH = 15;
const COLORS = [
  ['color', 'Home shirt', 'Shirt colour in the match viewer'],
  ['away_color', 'Away shirt', 'Worn when the home colours of both teams clash'],
];
const attr = (s) => String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;');
const COLOR_RE = /^#[0-9a-fA-F]{6}$/;
let squad = null;

/** "FC Übersee 04" to "fc_ubersee_04". */
const idFrom = (name) => name.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
  .replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 64);

// ── Dirty / valid state ─────────────────────────────────────────
function markDirty() {
  const dirty = JSON.stringify(savedFormData) !== JSON.stringify(currentFormData);
  window.dispatchEvent(new CustomEvent('config:tabDirtyChanged', {
    detail: { tab: 'teams', dirty, valid: !problem(), why: problem() }
  }));
}

/** What is missing before the team can be saved, or ''. */
function problem() {
  const { team_id: id, name, players = [], bench = [] } = currentFormData;
  if (!name?.trim()) return 'Give the team a name.';
  if (!/^[a-z0-9_-]+$/.test(id || '')) return 'The team ID can have small letters, digits, _ and -.';
  if (players.length < 5 || players.length > 11) return `A team starts with 5 to 11 players, this one has ${players.length}.`;
  if (bench.length > MAX_BENCH) return `At most ${MAX_BENCH} substitutes.`;
  if (COLORS.some(([key]) => currentFormData[key] && !COLOR_RE.test(currentFormData[key]))) return 'A shirt colour looks like #1d7a4c.';
  const keepers = players.filter((p) => p.role === 'GK').length;
  if (keepers !== 1) return keepers ? 'Only one goalkeeper can start.' : 'One of the starting players must be the goalkeeper.';
  return '';
}

// ── Save / discard / reset ──────────────────────────────────────
async function save() {
  if (problem()) return;
  const slug = currentFormData.team_id;
  // Strip empty fields per player so role defaults apply server-side
  const cleanPlayer = (p) => {
      const out = { role: p.role };
      if (p.name) out.name = p.name;
      if (p.number !== undefined && p.number !== null && p.number !== '') out.number = +p.number;
      for (const key of ATTRIBUTES) {
        if (p[key] !== undefined && p[key] !== null && (key !== 'save' || p.role === 'GK')) out[key] = +p[key];
      }
      return out;
  };
  const body = {
    team_id: currentFormData.team_id,
    name: currentFormData.name,
    players: currentFormData.players.map(cleanPlayer),
  };
  if (currentFormData.color) body.color = currentFormData.color;
  if (currentFormData.away_color) body.away_color = currentFormData.away_color;
  if (currentFormData.strategy) body.strategy = currentFormData.strategy;
  if ((currentFormData.bench || []).length > 0) body.bench = currentFormData.bench.map(cleanPlayer);
  const res = await fetch(`${apiBase()}/api/config/teams/${slug}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const { detail } = await res.json().catch(() => ({}));
    window.configFeedback(`Not saved: ${errorText(detail) || res.statusText}`, 'error');
    return;
  }
  savedFormData = JSON.parse(JSON.stringify(currentFormData));
  window.dispatchEvent(new CustomEvent('config:tabDirtyChanged', {
    detail: { tab: 'teams', dirty: false, valid: true }
  }));
  window.configFeedback(`${currentFormData.name} saved`);
  // After a successful save from "new", switch to editor view of the saved slug
  if (currentSubView === 'new') {
    navigateToSubView('editor', slug);
  }
}

function discard() {
  currentFormData = JSON.parse(JSON.stringify(savedFormData));
  renderEditorForm(currentFormData.team_id, currentSubView === 'new');
  window.dispatchEvent(new CustomEvent('config:tabDirtyChanged', {
    detail: { tab: 'teams', dirty: false, valid: !problem() }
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

window.configTeamsTab = {
  removePack: (id) => removePack(id, installed.find((p) => p.id === id)?.name || id),
  showPack: (id) => {
    const pack = installed.find((p) => p.id === id);
    if (pack) packMessage(`<b>${esc(pack.name)}</b> ${esc(pack.version)}${pack.description ? `<br>${esc(pack.description)}` : ''}<br>Teams: ${esc(pack.teams.join(', '))}`);
  },
  edit: (slug) => navigateToSubView('editor', slug), remove: handleDelete, duplicate, mount, unmount, save, discard, reset, refresh: refreshList,
};
