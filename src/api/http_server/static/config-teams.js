// Agent Pitch — Config Teams Tab Module
// Implements list / editor / new sub-views for /api/config/teams.
// Visual chrome is provided by design-system.css (.list-row, .ipt, .sel,
// .btn, .form-section, .section-title, .field-label) — this file does
// not introduce its own colors / fonts / borders, only layout glue.

import { esc, listRow, notFound, strategyName, shirt } from './list-row.js';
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

// ── Top-strip tr('common.back') button ─────────────────────────────
// Mirrors config-match.js: mounts a .btn-link into the App Shell's #right-cap
// while in editor / new sub-views so the back affordance lives in the same
// spot across all Config sub-pages.
function addBackButton() {
  const rightCap = document.getElementById('right-cap');
  if (!rightCap) return;
  if (rightCap.querySelector('.config-teams-back-btn')) return;

  const backBtn = document.createElement('button');
  backBtn.className = 'btn-link config-teams-back-btn';
  backBtn.textContent = tr('common.back');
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
          <button class="btn btn-primary" id="new-team-btn">${tr('teams.new')}</button>
          <button class="btn" id="import-pack-btn" title="${tr('teams.import_help')}">${tr('teams.import')}</button>
          <input type="file" id="import-pack-file" hidden aria-label="${tr('teams.pack_file')}">
        </div>
        <div class="list-count" id="teams-list-count">…</div>
      </div>
      <div id="pack-message" class="pack-message" role="status" hidden></div>
      <div class="list-body" id="teams-list-body">
        <div class="list-row skeleton">
          <div class="list-row-content">
            <div class="list-row-line-1">${tr('teams.loading')}</div>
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

const kindOf = (item) => tr({ team: 'pack.kind.team', strategy: 'pack.kind.strategy' }[item.kind] || 'pack.kind.config');
const named = (items) => items.map((i) => tr('pack.item', { kind: kindOf(i), name: i.name })).join(tr('list.comma'));

/** Send the file; ask first when it would replace something of the user's. */
async function importPack(file, onConflict = '') {
  packMessage(tr('pack.importing', { file: esc(file.name) }));
  let response, result;
  try {
    response = await fetch(`${apiBase()}/api/packs${onConflict ? `?on_conflict=${onConflict}` : ''}`, {
      method: 'POST', headers: { 'Content-Type': 'application/zip' }, body: file,
    });
    result = await response.json();
  } catch (error) {
    packMessage(tr('pack.import_failed', { file: esc(file.name), error: esc(error.message) }), 'err');
    return;
  }
  if (response.status === 409 && result.conflicts) {
    const box = packMessage(`
      <p>${tr('pack.conflicts')}</p>
      <ul>${result.conflicts.slice(0, 12).map((c) => `<li>${tr('pack.conflict', { what: tr('pack.item', { kind: kindOf(c), name: `<b>${esc(c.name)}</b>` }), why: esc(Lang.message(c.said)) })}</li>`).join('')}
        ${result.conflicts.length > 12 ? `<li>${tr('pack.more', { n: result.conflicts.length - 12 })}</li>` : ''}</ul>
      <div class="pack-choices">
        <button class="btn btn-primary" data-how="keep">${tr('pack.keep')}</button>
        <button class="btn" data-how="replace">${tr('pack.replace')}</button>
        <button class="btn btn-ghost" data-how="">${tr('common.cancel')}</button>
      </div>`, 'ask');
    box.querySelectorAll('button').forEach((b) => { b.onclick = () => (b.dataset.how ? importPack(file, b.dataset.how) : packMessage('')); });
    return;
  }
  if (!response.ok) {
    packMessage(tr('pack.import_failed', { file: esc(file.name), error: esc(Lang.message(result) || response.statusText) }), 'err');
    return;
  }
  const extra = [result.kept.length ? tr('pack.kept', { names: named(result.kept) }) : '', result.removed.length ? tr('pack.dropped', { names: named(result.removed) }) : ''].filter(Boolean).join(' ');
  await loadNames();
  packMessage(`${tr('pack.imported', { pack: `<b>${esc(Lang.text(result.pack.name))}</b>`, version: esc(result.pack.version), n: result.teams.length })} ${esc(extra)} <a href="#/matches/new" class="btn-link">${tr('pack.new_match')}</a>`);
  await refreshList();
}

/** The translated names that packs bring (static/lang.js) change with them. */
async function loadNames() {
  try { Lang.setNames(await (await fetch(`${apiBase()}/api/packs/names`)).json()); } catch (error) { console.error('[config-teams] names:', error); }
}

async function removePack(id, name) {
  if (!confirm(tr('pack.remove', { name }))) return;
  const response = await fetch(`${apiBase()}/api/packs/${encodeURIComponent(id)}`, { method: 'DELETE' });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) packMessage(tr('pack.remove_failed', { name: esc(name), error: esc(Lang.message(result) || response.statusText) }), 'err');
  else packMessage(tr(result.kept.length ? 'pack.removed_but' : 'pack.removed', { name: esc(name), names: esc(named(result.kept)) }));
  await loadNames();
  await refreshList();
}

const packRows = (packs) => packs.map((p) => listRow({
  id: p.id, tag: 'data-pack', title: `${esc(Lang.text(p.name))} <span class="pack-tag">${esc(Lang.or(`pack.type.${p.kind}`, p.kind))}</span>`, label: tr('pack.one', { name: Lang.text(p.name) }),
  detail: [tr('pack.version', { version: esc(p.version) }), tr('count.team', { n: p.teams.length }), esc(Lang.text(p.season || '')), p.author ? tr('pack.author', { name: esc(Lang.text(p.author)) }) : '',
    p.changed.length ? tr('pack.changed', { names: esc(named(p.changed)) }) : ''].filter(Boolean).join(' · '),
  open: `window.configTeamsTab.showPack('${p.id}')`,
  actions: [{ name: tr('common.remove'), danger: true, run: `window.configTeamsTab.removePack('${p.id}')` }],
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
        <div class="error-message">${tr('teams.failed', { error: esc(e.message) })}</div>
        <button class="btn" onclick="window.configTeamsTab.refresh()">${tr('common.retry')}</button>
      </div>`;
    if (count) count.textContent = tr('common.error');
    return;
  }
  const teams = data.teams || {};
  const entries = Object.entries(teams);
  if (count) {
    count.textContent = tr('count.team', { n: entries.length });
  }
  if (entries.length === 0) {
    if (body) body.innerHTML = `
      <div class="list-empty-state">
        <div class="empty-heading">${tr('teams.none')}</div>
        <div class="empty-subtext">${tr('teams.none_hint')}</div>
        <button class="btn btn-primary btn-lg" id="new-team-btn-empty">${tr('teams.new')}</button>
      </div>`;
    const emptyBtn = document.getElementById('new-team-btn-empty');
    if (emptyBtn) emptyBtn.onclick = () => navigateToSubView('new');
    return;
  }
  installed = data.packs;
  names = Object.fromEntries(entries.map(([slug, t]) => [slug, Lang.team(t.name) || slug]));
  const byName = entries.sort(([a], [b]) => names[a].localeCompare(names[b], Lang.locale()));
  const from = (slug) => data.packs.filter((p) => p.teams.includes(slug)).map((p) => Lang.text(p.name)).join(', ');
  body.innerHTML = (data.packs.length ? `<h3 class="list-group">${tr('teams.packs')}</h3>${packRows(data.packs)}<h3 class="list-group">${tr('nav.teams')}</h3>` : '') + byName.map(([slug, t]) => listRow({
    id: slug, tag: 'data-slug', title: `${shirt(t.color)}${esc(names[slug])}`,
    detail: [esc(from(slug)), esc(tacticsText(data.tactics[slug])), tr('count.player', { n: (t.players || []).length }), t.bench?.length ? tr('count.substitute', { n: t.bench.length }) : ''].filter(Boolean).join(' · '),
    label: tr('teams.one', { name: names[slug] }), open: `window.configTeamsTab.edit('${slug}')`,
    actions: [{ name: tr('common.edit'), run: `window.configTeamsTab.edit('${slug}')` }, { name: tr('teams.duplicate'), run: `window.configTeamsTab.duplicate('${slug}')` }, { name: tr('common.delete'), danger: true, run: `window.configTeamsTab.remove('${slug}')` }],
  })).join('');
}

let names = {};   // slug to name of the teams in the list

/** The same players and strategy as a second team, for example to try another tactic with them. */
async function duplicate(slug) {
  const say = (text) => (currentSubView === 'list' ? packMessage(esc(text), 'err') : window.configFeedback(text, 'error'));
  if (window.configSection?.hasUnsaved()) return say(tr('teams.duplicate_first'));
  let copy;
  try {
    const res = await fetch(`${apiBase()}/api/config/teams/${slug}/copy`, { method: 'POST' });
    copy = await res.json();
    if (!res.ok) throw new Error(Lang.message(copy) || res.statusText);
  } catch (error) {
    return say(tr('teams.duplicate_failed', { error: error.message }));
  }
  justCopied = copy.slug;
  return navigateToSubView('editor', copy.slug);
}

let justCopied = '';   // a copy that was made a moment ago: its page says what to do with it

function handleDelete(slug) {
  showDeleteConfirmModal({
    title: tr('teams.delete', { name: names[slug] || slug }),
    body: tr('teams.delete_body'),
    onConfirm: async (ctx) => {
      ctx.setBusy(tr('common.deleting'));
      const res = await fetch(`${apiBase()}/api/config/teams/${slug}`, { method: 'DELETE' });
      if (!res.ok) {
        const said = await res.json().catch(() => ({}));
        ctx.close();
        packMessage(tr('teams.delete_failed', { name: esc(names[slug] || slug), error: esc(Lang.message(said) || res.statusText) }), 'err');
        return;
      }
      ctx.close();
      await refreshList();
    },
  });
}

// ── Editor / New sub-views ──────────────────────────────────────
async function renderEditorSubView(slug) {
  let data;
  try {
    const res = await fetch(`${apiBase()}/api/config/teams/${slug}`);
    if (!res.ok) throw new Error(res.statusText);
    data = await res.json();
  } catch (e) {
    console.error('[config-teams] loading a team:', e);
    rootElement.innerHTML = notFound(tr('teams.missing', { name: slug }), '#/config/teams');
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
      { role: 'GK', save: 16, name: tr('squad.player_n', { n: 1 }) },
      { role: 'DEF', name: tr('squad.player_n', { n: 2 }) },
      { role: 'DEF', name: tr('squad.player_n', { n: 3 }) },
      { role: 'MID', name: tr('squad.player_n', { n: 4 }) },
      { role: 'FWD', name: tr('squad.player_n', { n: 5 }) },
    ],
  };
  currentFormData = JSON.parse(JSON.stringify(savedFormData));
  renderEditorForm(null, /*isNew=*/true);
}

function renderEditorForm(slug, isNew) {
  const tid = currentFormData.team_id ?? '';
  const tname = currentFormData.name ?? '';
  const idDisabled = isNew ? '' : 'disabled';
  const title = isNew ? tr('teams.new_title') : (Lang.team(tname) || slug);
  const wrapperClass = isNew ? 'teams-new-view' : 'teams-editor-view';
  if (!isNew) window.shell?.updateSubtitle(`${tr('page.teams')} · ${title}`);

  rootElement.innerHTML = `
    <div class="${wrapperClass}">
      <div class="editor-header">
        <h2 class="config-title">${esc(title)}</h2>
        ${isNew ? '' : `<button class="btn" id="team-duplicate" title="${tr('teams.duplicate_help')}">${tr('teams.duplicate')}</button>`}
      </div>
      ${!isNew && slug === justCopied ? `<p class="team-copied" role="status">${tr('teams.copied')}</p>` : ''}

      <div class="team-fields">
        <label class="team-field">${tr('strategies.name')}
          <input id="team-name-input" type="text" class="ipt" value="${attr(tname)}" maxlength="64" placeholder="${tr('teams.name')}">
        </label>
        <label class="team-field">${tr('teams.id')}
          <input id="team-id-input" type="text" class="ipt" value="${attr(tid)}" ${idDisabled} pattern="^[a-z0-9_-]+$" maxlength="64"
            placeholder="${tr('teams.id_auto')}" spellcheck="false" autocapitalize="none" autocorrect="off"
            title="${tr('teams.id_help')}">
        </label>
        ${COLORS.map(([key, label, hint]) => `
        <div class="team-field" title="${hint}"><label for="team-${key}-input">${label}</label>
          <span class="team-color">
            <input type="color" id="team-${key}-picker" aria-label="${tr('teams.picker', { name: label })}" value="${COLOR_RE.test(currentFormData[key] || '') ? currentFormData[key] : '#5b6872'}">
            <input id="team-${key}-input" type="text" class="ipt" value="${attr(currentFormData[key] ?? '')}" maxlength="7" placeholder="#rrggbb" spellcheck="false">
          </span>
        </div>`).join('')}
      </div>

      <div class="team-tactics">
        <label class="team-field" for="team-strategy-select">${tr('teams.strategy')}
          <select id="team-strategy-select" class="sel"></select>
        </label>
        <button class="btn" id="team-open-strategy">${tr('teams.open')}</button>
        <button class="btn" id="team-write-strategy" title="${tr('teams.write_help')}">${tr('teams.write')}</button>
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
  const shown = (name) => esc(missing && name === own ? tr('teams.strategy_gone', { name }) : strategyName(name));
  select.innerHTML = `<option value="">${names.includes(slug) ? tr('teams.same_name', { name: esc(strategyName(slug)) }) : tr('teams.no_strategy')}</option>`
    + names.map((name) => `<option value="${esc(name)}"${name === own ? ' selected' : ''}>${shown(name)}</option>`).join('');
  update();
}

const MAX_BENCH = 15;
const COLORS = [
  ['color', tr('teams.home_shirt'), tr('teams.home_shirt_help')],
  ['away_color', tr('teams.away_shirt'), tr('teams.away_shirt_help')],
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
  if (!name?.trim()) return tr('teams.give_name');
  if (!/^[a-z0-9_-]+$/.test(id || '')) return tr('teams.id_characters');
  if (players.length < 5 || players.length > 11) return tr('teams.size', { n: players.length });
  if (bench.length > MAX_BENCH) return tr('teams.bench_size', { n: MAX_BENCH });
  if (COLORS.some(([key]) => currentFormData[key] && !COLOR_RE.test(currentFormData[key]))) return tr('teams.color');
  const keepers = players.filter((p) => p.role === 'GK').length;
  if (keepers !== 1) return keepers ? tr('teams.one_keeper') : tr('teams.keeper');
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
      if (p.look && Object.keys(p.look).length) out.look = p.look;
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
    const said = await res.json().catch(() => ({}));
    window.configFeedback(tr('setup.not_saved', { error: Lang.message(said) || res.statusText }), 'error');
    return;
  }
  savedFormData = JSON.parse(JSON.stringify(currentFormData));
  window.dispatchEvent(new CustomEvent('config:tabDirtyChanged', {
    detail: { tab: 'teams', dirty: false, valid: true }
  }));
  window.configFeedback(tr('teams.saved', { name: currentFormData.name }));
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
  if (!confirm(tr('teams.clear'))) return;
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
  removePack: (id) => removePack(id, Lang.text(installed.find((p) => p.id === id)?.name) || id),
  showPack: (id) => {
    const pack = installed.find((p) => p.id === id);
    if (pack) packMessage(`<b>${esc(Lang.text(pack.name))}</b> ${esc(pack.version)}${pack.description ? `<br>${esc(Lang.text(pack.description))}` : ''}<br>${tr('pack.teams', { names: esc(pack.teams.map((slug) => names[slug] || slug).join(tr('list.comma'))) })}`);
  },
  edit: (slug) => navigateToSubView('editor', slug), remove: handleDelete, duplicate, mount, unmount, save, discard, reset, refresh: refreshList,
};
