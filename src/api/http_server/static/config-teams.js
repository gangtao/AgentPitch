// config-teams.js: Design → Teams. Opens the pages that show packs, clubs and players (team-pages.js) and edits teams on them.
//
// A team is changed on its own page: `draft` holds what has not been saved, and everything on the page is drawn from it.
// What is typed goes through the forms of squad-editor.js and tactic-form.js, and the server checks it.

import { esc, listRow, notFound, strategyName, shirt } from './list-row.js';
import { showDeleteConfirmModal } from './modals.js';
import { ATTRIBUTES, mountSquad } from './squad-editor.js';
import { choosePlace, loadCatalog, mountTacticForm, redrawTactic, written } from './tactic-form.js';
import { tacticsText } from './entrants.js';
import { setPicks } from './tactics-picks.js';
import { allClubs, clubOf, misplaced, playedBy, search, usualRatings } from './team-data.js';
import { benchOf, pitch, wireSwaps } from './team-pitch.js';
import { TABS, bar, clubHead, clubPath, comparePage, crumbs, hits, overviewTab, packName, packPage, placeName, playerHead, playerPage, playersPage, roleName, squadTab, tabs, tacticsTab, to } from './team-pages.js';

const MAX_BENCH = 15;
let root = null;
let data = null;         // what the server knows: { teams, strategies, packs, catalog }
let clubs = new Map();
let usual = {};
let draft = null;        // the team that is edited: { slug (null: a new one), saved, team, tactics: name → { name, source, saved, data, problem } }
let squad = null;        // the squad editor on the page
let turn = 0;            // the latest page that was asked for
let flash = null;        // a message that outlives the next drawing of its page: [html, kind]
let afterwards = null;   // what to do once the page is drawn
let shown = { address: '', slug: '' };   // the page that is open
let justCopied = '';     // a copy that was made a moment ago: its page says what to do with it
const scrolled = {};     // address → how far down it was

const apiBase = () => (window.shell ? window.shell.getApiBase() : `${window.location.protocol}//${window.location.host}`);
const clone = (value) => JSON.parse(JSON.stringify(value));

const ui = {
  sort: {}, group: 'all', squad: 'list', view: 'strength', every: false, filter: { role: '', pack: '' },
  compare: (() => { try { return JSON.parse(sessionStorage.getItem('ap_compare')); } catch { return null; } })() || { players: [], clubs: [] },
};
function keepComparison() { try { sessionStorage.setItem('ap_compare', JSON.stringify(ui.compare)); } catch { /* private mode */ } }

async function ask(path, options) {
  const response = await fetch(`${apiBase()}${path}`, options);
  const answer = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(Lang.message(answer) || response.statusText);
  return answer;
}
const json = (body) => ({ headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
const post = (path, body) => ask(path, { method: 'POST', ...json(body) });
const put = (path, body) => ask(path, { method: 'PUT', ...json(body) });

// ── Addresses ───────────────────────────────────────────────────
/** #/config/teams, /new, /:players, /:compare/clubs, /pack:<id>, /<team>, /<team>/squad, /<team>/tactics/<place>, /<team>/player/<n>, /<team>/edit */
function parse(hash) {
  const [section, page, name, tab = 'overview', item] = hash.replace(/^#/, '').split('/').filter(Boolean);
  if (section !== 'config' || page !== 'teams' || !name) return { page: section === 'config' && page === 'teams' ? 'list' : '' };
  if (name === 'new') return { page: 'new' };
  if (name === ':players') return { page: 'players' };
  if (name === ':compare') return { page: 'compare', what: tab === 'clubs' ? 'clubs' : 'players' };
  if (name.startsWith('pack:')) return { page: 'pack', id: name.slice(5) };
  return { page: 'club', slug: name, tab, item };
}
const where = () => parse(window.location.hash);
function go(address) { if (window.location.hash === address) render(); else window.location.hash = address; }

// ── Data ────────────────────────────────────────────────────────
async function load() {
  if (data) return;
  const [known, catalog] = await Promise.all([ask('/api/browse'), loadCatalog()]);
  Lang.know(Object.fromEntries(Object.entries(known.strategies).filter(([, t]) => t?.name).map(([name, t]) => [name, String(t.name)])));
  data = { ...known, catalog };
  clubs = allClubs(data);
  usual = usualRatings(clubs);
}

/** Draw the page again with what the server has now. */
async function refresh() { data = null; await render(); }

/** The translated names that packs bring (static/lang.js) change with them. */
async function loadNames() {
  try { Lang.setNames(await ask('/api/packs/names')); } catch (error) { console.error('[config-teams] names:', error); }
}

const narrow = () => root.clientWidth < 760;
/** On a phone: bring what stands below the pitch to the top. */
function belowPitch() {
  const page = root.querySelector('.club-right');
  if (page && narrow()) root.scrollTop += page.getBoundingClientRect().top - root.getBoundingClientRect().top;
}

/** The pages reach the edges like lists, and there is something to save only while a team is edited. */
function frame() {
  root.classList.add('is-list');
  document.getElementById('config-action-row').hidden = !draft;
}

// ── Opening a page ──────────────────────────────────────────────
async function render() {
  const mine = ++turn, at = where(), address = window.location.hash, before = shown, down = root.scrollTop;
  scrolled[before.address] = down;
  if (draft && !(at.page === 'club' && at.slug === draft.slug) && !(at.page === 'new' && !draft.slug)) draft = null;
  if (at.page === 'club' && at.tab === 'edit') {          // a link that leads straight to the form
    await load().catch(() => {});
    if (mine !== turn) return;
    if (clubs.has(at.slug)) edit(at.slug);
    window.location.replace(`${to.list}/${at.slug}`);       // the address of the page itself; it is opened by that
    return;
  }
  if (!data) root.innerHTML = `<p class="team-note team-page">${tr('teams.loading')}</p>`;
  try {
    await load();
  } catch (error) {
    if (mine !== turn || !root) return;
    root.innerHTML = `<div class="list-error"><div class="error-message">${tr('teams.failed', { error: esc(error.message) })}</div><button class="btn" id="teams-retry">${tr('common.retry')}</button></div>`;
    root.querySelector('#teams-retry').onclick = refresh;
    return;
  }
  if (mine !== turn || !root) return;
  squad = null;
  document.getElementById('right-cap').textContent = '';
  const here = { data, clubs, usual, ui, tab: 'overview', editing: !!draft };
  if (at.page === 'list') drawList(here);
  else if (at.page === 'new') drawNew(here);
  else if (at.page === 'players') root.innerHTML = playersPage(here);
  else if (at.page === 'compare') root.innerHTML = comparePage(here, at.what);
  else if (at.page === 'pack') {
    const pack = data.packs.find((p) => p.id === at.id);
    root.innerHTML = pack ? packPage(here, pack) : notFound(tr('browse.no_pack', { name: at.id }), to.list);
  } else if (clubs.has(at.slug)) drawClub(here, at);
  else root.innerHTML = notFound(tr('teams.missing', { name: at.slug }), to.list);
  frame();
  if (flash) packMessage(...flash);
  flash = null;
  shown = { address, slug: at.slug };
  root.scrollTop = before.address === address ? down : at.page === 'club' ? 0 : scrolled[address] || 0;
  // On a phone the pitch stands above the page: another tab or player of the same club starts below it.
  if (before.address !== address && at.slug && before.slug === at.slug) belowPitch();
  tell();
  afterwards?.();
  afterwards = null;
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
/** What people call it; a file name only for what is not here. */
const itemName = (item) => (item.kind === 'team' ? clubs.get(item.name)?.label || item.name : item.kind === 'strategy' ? strategyName(item.name) : item.name);
const named = (items) => items.map((i) => tr('pack.item', { kind: kindOf(i), name: itemName(i) })).join(tr('list.comma'));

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
      <ul>${result.conflicts.slice(0, 12).map((c) => `<li>${tr('pack.conflict', { what: tr('pack.item', { kind: kindOf(c), name: `<b>${esc(itemName(c))}</b>` }), why: esc(Lang.message(c.said)) })}</li>`).join('')}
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
  flash = [`${tr('pack.imported', { pack: `<a href="${to.pack(result.pack.id)}"><b>${esc(Lang.text(result.pack.name))}</b></a>`, version: esc(result.pack.version), n: result.teams.length })} ${esc(extra)} <a href="#/matches/new" class="btn-link">${tr('pack.new_match')}</a>`];
  await refresh();
}

async function removePack(id) {
  const name = packName(data.packs.find((p) => p.id === id));
  if (!confirm(tr('pack.remove', { name }))) return;
  try {
    const { kept } = await ask(`/api/packs/${encodeURIComponent(id)}`, { method: 'DELETE' });
    flash = [tr(kept.length ? 'pack.removed_but' : 'pack.removed', { name: esc(name), names: esc(named(kept)) })];
  } catch (error) {
    packMessage(tr('pack.remove_failed', { name: esc(name), error: esc(error.message) }), 'err');
    return;
  }
  await loadNames();
  data = null;
  go(to.list);
}

/** Give a team of a pack back as the pack brought it. */
async function restore(slug) {
  const club = clubs.get(slug), pack = data.packs.find((p) => p.id === club.pack);
  if (!confirm(tr('browse.restore_ask', { name: club.label, pack: packName(pack) }))) return;
  try {
    await ask(`/api/packs/${pack.id}/teams/${slug}/restore`, { method: 'POST' });
  } catch (error) {
    packMessage(esc(error.message), 'err');
    return;
  }
  await loadNames();
  flash = [esc(tr('browse.restored', { name: Lang.team(club.name), pack: packName(pack) }))];
  await refresh();
}

// ── The list: packs, then the user's own teams ──────────────────
const packRows = () => data.packs.map((p) => listRow({
  id: p.id, tag: 'data-pack', title: `${esc(packName(p))} <span class="pack-tag">${esc(Lang.or(`pack.type.${p.kind}`, p.kind))}</span><span class="pack-shirts" aria-hidden="true">${p.teams.slice(0, 24).map((slug) => shirt(clubs.get(slug)?.color)).join('')}</span>`, label: tr('pack.one', { name: packName(p) }),
  detail: [tr('count.team', { n: p.teams.length }), esc(Lang.text(p.season || '')), tr('pack.version', { version: esc(p.version) }), p.author ? tr('pack.author', { name: esc(Lang.text(p.author)) }) : '',
    p.changed.length ? tr('pack.changed', { names: esc(named(p.changed)) }) : ''].filter(Boolean).join(' · '),
  open: `window.location.hash='${to.pack(p.id)}'`,
  actions: [{ name: tr('common.remove'), danger: true, run: `window.configTeamsTab.removePack('${p.id}')` }],
})).join('');

function drawList(here) {
  const own = [...clubs.values()].filter((c) => !c.pack).sort((a, b) => a.label.localeCompare(b.label, Lang.locale()));
  const rows = own.map((c) => listRow({
    id: c.id, tag: 'data-slug', title: `${shirt(c.color)}${esc(c.label)}`, label: tr('teams.one', { name: c.label }), open: `window.location.hash='${to.club(c)}'`,
    detail: [esc(tacticsText({ strategy: c.kind === 'none' ? null : c.strategy, source: c.kind === 'none' ? 'missing' : 'team', formation: c.formation, title: data.strategies[c.strategy]?.name })), tr('count.player', { n: data.teams[c.id].players.length }), data.teams[c.id].bench?.length ? tr('count.substitute', { n: data.teams[c.id].bench.length }) : ''].filter(Boolean).join(' · '),
    actions: [{ name: tr('common.edit'), run: `window.configTeamsTab.edit('${c.id}')` }, { name: tr('teams.duplicate'), run: `window.configTeamsTab.duplicate('${c.id}')` }, { name: tr('common.delete'), danger: true, run: `window.configTeamsTab.remove('${c.id}')` }],
  })).join('');
  const nobody = `<div class="list-empty-state"><div class="empty-heading">${tr('teams.none')}</div><div class="empty-subtext">${tr('teams.none_hint')}</div></div>`;
  root.innerHTML = `${bar(here, `<div class="teams-actions"><button class="btn btn-primary" id="new-team-btn">${tr('teams.new')}</button>
      <button class="btn" id="import-pack-btn" title="${tr('teams.import_help')}">${tr('teams.import')}</button><input type="file" id="import-pack-file" hidden aria-label="${tr('teams.pack_file')}"></div>`)}
    <div id="pack-message" class="pack-message" role="status" hidden></div>
    <div id="teams-list-body">${data.packs.length ? `<h3 class="list-group">${tr('teams.packs')}</h3>${packRows()}<h3 class="list-group">${tr('browse.own')}</h3>` : ''}${rows || (data.packs.length ? `<p class="team-note list-note">${tr('browse.no_own')}</p>` : nobody)}</div>`;
  root.querySelector('#new-team-btn').onclick = () => go(`${to.list}/new`);
  const file = root.querySelector('#import-pack-file');
  root.querySelector('#import-pack-btn').onclick = () => file.click();
  file.onchange = async () => {
    const [chosen] = file.files;
    file.value = '';        // the same file can be chosen again
    if (chosen) await importPack(chosen);
  };
}

/** The same players and strategy as a second team, for example to try another tactic with them. */
async function duplicate(slug) {
  if (window.configSection?.hasUnsaved()) return window.configFeedback(tr('teams.duplicate_first'), 'error');
  try {
    justCopied = (await ask(`/api/config/teams/${slug}/copy`, { method: 'POST' })).slug;
  } catch (error) {
    return packMessage(esc(tr('teams.duplicate_failed', { error: error.message })), 'err');
  }
  await loadNames();                // the copy has the translated players too
  data = null;
  return go(`${to.list}/${justCopied}/edit`);
}

function handleDelete(slug) {
  const club = clubs.get(slug);
  showDeleteConfirmModal({
    title: tr('teams.delete', { name: club.label }),
    body: tr(club.pack ? 'browse.delete_body' : 'teams.delete_body'),
    onConfirm: async (ctx) => {
      ctx.setBusy(tr('common.deleting'));
      try {
        await ask(`/api/config/teams/${slug}`, { method: 'DELETE' });
      } catch (error) {
        ctx.close();
        packMessage(tr('teams.delete_failed', { name: esc(club.label), error: esc(error.message) }), 'err');
        return;
      }
      ctx.close();
      data = null;
      go(club.pack ? to.pack(club.pack) : to.list);
    },
  });
}

// ── A club ──────────────────────────────────────────────────────
/** The club as it would be after saving. */
const drafted = () => clubOf(draft.slug, draft.team, data, { tactic: tacticNow()?.data, knownAs: draft.saved.name });

function drawClub(here, at) {
  const club = draft ? drafted() : clubs.get(at.slug), man = at.tab === 'player' ? club.squad[at.item] : null;
  const tab = TABS.includes(at.tab) ? at.tab : man ? 'player' : 'overview', button = (act, name, kind = '', help = '') => `<button type="button" class="btn ${kind}" data-act="${act}" title="${help}">${tr(name)}</button>`;
  here.tab = tab === 'player' ? 'squad' : tab;
  const right = draft ? '<div id="club-form"></div>' : man ? playerPage(here, man) : { overview: overviewTab, squad: squadTab, tactics: tacticsTab }[tab](here, club);
  root.innerHTML = `${bar(here, clubPath(here, club, man ? [[man.label]] : []))}<div id="pack-message" class="pack-message" role="status" hidden></div>
    <div class="team-page">
      <div id="club-head">${headOf(here, club)}</div>
      <div class="club${draft ? ' is-editing' : ''}">
        <div class="club-left" id="club-left"><div id="club-pitch"></div>${draft ? `<p class="club-say" id="club-say" role="status">${tr('browse.swap_help')}</p><p class="club-say warn" id="club-misplaced"></p><div id="club-bench"></div>` : ''}</div>
        <div class="club-right">${tabs(club, tab === 'player' ? 'squad' : tab, draft ? { overview: tr('browse.tab.team') } : {})}<div class="club-body">${right}</div></div>
      </div></div>`;
  drawPitch(club, tab, man);
  if (draft) openForm(here, club, tab, man, at.item);

  function headOf() {
    const buttons = draft ? button('done', 'browse.done') : `${button('compare-club', 'browse.compare')}${button('duplicate', 'teams.duplicate', '', tr('teams.duplicate_help'))}${button('delete', 'common.delete', 'btn-danger')}${button('edit', 'common.edit', 'btn-primary')}`;
    return clubHead(here, club, { buttons, state: draft ? `<span class="club-state" id="club-state"></span>` : '' });
  }
}

/** The eleven beside the page; what stands under the names follows the page. */
function drawPitch(club, tab, man) {
  const code = (p) => (p.slot ? Lang.or(`tactic.place.${p.slot}`, p.slot) : '');
  const under = { squad: code, player: code, tactics: roleName }[tab] || (() => '');
  const options = { link: to.player, on: man, editing: !!draft }, focused = document.activeElement?.closest?.('#club-left [data-man]')?.dataset.man;
  document.getElementById('club-pitch').innerHTML = pitch(club, { ...options, under });
  if (draft) document.getElementById('club-bench').innerHTML = benchOf(club, options);
  const lost = draft ? misplaced(club) : [];
  if (draft) document.getElementById('club-misplaced').textContent = lost.length ? tr('browse.misplaced', { names: lost.map((p) => p.label).join(tr('list.comma')) }) : '';
  if (focused) document.querySelector(`[data-man="${focused}"]`)?.focus({ preventScroll: true });
}

// ── Editing ─────────────────────────────────────────────────────
function edit(slug) {
  draft = { slug, saved: clone(data.teams[slug]), team: clone(data.teams[slug]), tactics: {} };
}

const tacticNow = () => draft.tactics[playedBy(draft.slug, draft.team, data.strategies)];
/** Teams that play this strategy, without the one on the page. */
const othersWith = (name) => [...clubs.values()].filter((c) => c.strategy === name && c.id !== draft.slug);

/** The strategy of the draft, ready to be edited. Its text comes from the server, once. */
async function loadTactic() {
  const name = playedBy(draft.slug, draft.team, data.strategies), into = draft.tactics;
  if (!into[name] && data.strategies[name]) {
    const { source } = await ask(`/api/strategies/${name}`);
    into[name] ??= { name, source, saved: source, data: clone(data.strategies[name]), problem: '' };
  }
  return into[name];
}

/** A tactic of its own for this team: a copy of what it plays, or a plain one. */
async function ownTactic() {
  const from = tacticNow()?.data || { style: 'balanced', ...(draft.team.players.length === 11 && { formation: '4-3-3' }) };
  const free = (base) => { let name = base, n = 2; while (name in data.strategies || draft.tactics[name]) name = `${base}_${n++}`; return name; };
  const name = free(draft.slug), tactic = { ...clone(from), name: draft.team.name };
  const { source } = await post('/api/tactics/check', { tactic });
  draft.tactics[name] = { name, source, saved: null, data: tactic, problem: '' };
  draft.team.strategy = name;
  render();
}

function openForm(here, club, tab, man, item) {
  const box = document.getElementById('club-form'), mine = turn;
  const again = () => { const now = drafted(); document.getElementById('club-head').querySelector('h1').textContent = now.label; drawPitch(now, tab, man && now.squad[man.index]); tell(); return now; };
  const limits = { minPlayers: 5, maxPlayers: 11, maxBench: MAX_BENCH, knownAs: () => draft.saved.name };
  wireSwaps(document.getElementById('club-left'), {
    nameOf: (index) => drafted().squad[index].label, swap: (a, b) => swap(a, b, man), say: (text) => { document.getElementById('club-say').textContent = text || tr('browse.swap_help'); },
  });
  // The pitch follows the tactic; its text is there as soon as the server has sent it.
  loadTactic().then((tactic) => {
    if (mine !== turn || !draft) return;
    if (tab === 'tactics') openTactic(box, tactic, item, again);
    else again();
  }).catch((error) => { if (mine === turn) window.configFeedback(tr('browse.tactic_failed', { error: error.message }), 'error'); });

  if (tab === 'overview') {
    box.innerHTML = `${draft.slug === justCopied ? `<p class="team-copied" role="status">${tr('teams.copied')}</p>` : ''}${fieldsHtml()}`;
    justCopied = '';
    wireFields(again);
  } else if (tab === 'squad') {
    squad = mountSquad(box, draft.team, { ...limits, only: 'list', onChange: again, onSelect: ({ list, i }) => go(to.player({ club, index: i + (list === 'bench' ? draft.team.players.length : 0) })) });
  } else if (tab === 'player') {
    const starts = !man.bench, others = (bench) => club.squad.filter((p) => p !== man && p.bench === bench).map((p) => `<option value="${p.index}">${esc(p.label)}, ${esc(bench ? tr(`squad.role.${p.role}`) : placeName(p))}</option>`).join('');
    box.innerHTML = `<div id="player-head">${playerHead(man)}</div>
      <div class="team-row"><label class="player-swap">${tr('browse.swap_with')} <select class="sel" id="player-swap"><option value="">–</option><optgroup label="${tr('squad.starting')}">${others(false)}</optgroup>${others(true) && `<optgroup label="${tr('squad.bench')}">${others(true)}</optgroup>`}</select></label>
      ${starts && man.slot ? `<a class="btn btn-sm" href="${esc(to.club(club, 'tactics'))}/${man.slot}">${tr('browse.his_job')}</a>` : ''}</div><div id="player-form"></div>`;
    box.querySelector('#player-swap').onchange = (event) => swap(man.index, Number(event.target.value), man);
    squad = mountSquad(box.querySelector('#player-form'), draft.team, { ...limits, only: 'player', selected: { list: starts ? 'players' : 'bench', i: starts ? man.index : man.index - draft.team.players.length },
      onChange: () => { const now = again().squad[man.index]; if (now) document.getElementById('player-head').innerHTML = playerHead(now); }, onSelect: () => go(to.club(club, 'squad')) });
  }
}

function openTactic(box, tactic, place, again) {
  if (!tactic) {
    const code = tacticNow() === undefined && playedBy(draft.slug, draft.team, data.strategies) in data.strategies;
    box.innerHTML = `<p class="team-lead">${tr(code ? 'browse.code' : 'browse.no_strategy')}</p><div class="team-row"><button type="button" class="btn btn-primary" id="own-tactic">${tr('browse.describe')}</button>${code ? `<a class="btn" href="#/strategies/${esc(draft.team.strategy || draft.slug)}">${tr('teams.open')}</a>` : ''}</div>`;
    box.querySelector('#own-tactic').onclick = ownTactic;
    return;
  }
  const others = othersWith(tactic.name);
  if (others.length && !tactic.forAll) {
    const names = others.slice(0, 6).map((c) => c.label).join(tr('list.comma'));
    box.innerHTML = `<p class="team-lead">${esc(tr('browse.shared', { names, n: others.length }))}</p><p class="team-note">${tr('browse.shared_help')}</p>
      <div class="team-row"><button type="button" class="btn btn-primary" id="own-tactic">${tr('browse.own_copy')}</button><button type="button" class="btn" id="for-all">${tr('browse.for_all')}</button></div>`;
    box.querySelector('#own-tactic').onclick = ownTactic;
    box.querySelector('#for-all').onclick = () => { tactic.forAll = true; render(); };
    return;
  }
  const text = document.createElement('textarea');
  text.value = tactic.source;
  box.className = 'club-tactic';
  mountTacticForm(box, text, tactic.name, {
    place: drafted().squad.some((p) => p.slot === place) ? place : null,
    who: (slot) => drafted().squad.find((p) => p.slot === slot)?.label,
    onChange: (form) => {
      Object.assign(tactic, { data: form.data, source: text.value, problem: form.problem, place: form.place });
      if (!draft || !box.isConnected) return;
      again();
      markPlace(form.place);
    },
  }).catch((error) => window.configFeedback(tr('browse.tactic_failed', { error: error.message }), 'error'));
}

/** The place on the pitch whose role and instructions are open. */
function markPlace(place) {
  const { squad: men } = drafted();
  document.querySelectorAll('#club-pitch .man').forEach((el) => el.classList.toggle('on', !!place && men[el.dataset.man].slot === place));
  document.querySelector('#club-pitch svg').classList.toggle('picked', !!place);
}

/** Two players change places, on the pitch or with the bench. `open` is the one whose page is open: it goes with him. */
function swap(a, b, open) {
  const { players } = draft.team, bench = draft.team.bench || [];
  const spot = (index) => (index < players.length ? [players, index] : [bench, index - players.length]);
  const [from, i] = spot(a), [onto, k] = spot(b), names = drafted().squad;
  [from[i], onto[k]] = [onto[k], from[i]];
  const said = tr('browse.swapped', { a: names[a].label, b: names[b].label });
  const now = open && (open.index === a ? b : open.index === b ? a : null);
  afterwards = () => {
    document.getElementById('club-say').textContent = said;
    document.querySelector(`[data-man="${b}"]`)?.focus({ preventScroll: true });
  };
  if (open && now !== null) window.location.replace(to.player({ club: open.club, index: now }));
  else if (root.querySelector('.tactic-form')) { redrawTactic(); afterwards(); afterwards = null; }      // it stays open at its place
  else render();
}

// ── Name, shirts and strategy of a team ─────────────────────────
const COLORS = [
  ['color', tr('teams.home_shirt'), tr('teams.home_shirt_help')],
  ['away_color', tr('teams.away_shirt'), tr('teams.away_shirt_help')],
];
const COLOR_RE = /^#[0-9a-fA-F]{6}$/;

/** "FC Übersee 04" to "fc_ubersee_04". */
const idFrom = (name) => name.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
  .replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 64);

const fieldsHtml = () => `
      <div class="team-fields">
        <label class="team-field">${tr('strategies.name')}
          <input id="team-name-input" type="text" class="ipt" value="${esc(draft.team.name ?? '')}" maxlength="64" placeholder="${tr('teams.name')}">
        </label>
        <label class="team-field">${tr('teams.id')}
          <input id="team-id-input" type="text" class="ipt" value="${esc(draft.team.team_id ?? '')}" ${draft.slug ? 'disabled' : ''} pattern="^[a-z0-9_-]+$" maxlength="64"
            placeholder="${tr('teams.id_auto')}" spellcheck="false" autocapitalize="none" autocorrect="off"
            title="${tr('teams.id_help')}">
        </label>
        ${COLORS.map(([key, label, hint]) => `
        <div class="team-field" title="${hint}"><label for="team-${key}-input">${label}</label>
          <span class="team-color">
            <input type="color" id="team-${key}-picker" aria-label="${tr('teams.picker', { name: label })}" value="${COLOR_RE.test(draft.team[key] || '') ? draft.team[key] : '#5b6872'}">
            <input id="team-${key}-input" type="text" class="ipt" value="${esc(draft.team[key] ?? '')}" maxlength="7" placeholder="#rrggbb" spellcheck="false">
          </span>
        </div>`).join('')}
      </div>

      <div class="team-tactics">
        <label class="team-field" for="team-strategy-select">${tr('teams.strategy')}
          <select id="team-strategy-select" class="sel"></select>
        </label>
        <button class="btn" id="team-open-strategy">${tr('teams.open')}</button>
        <button class="btn" id="team-write-strategy" title="${tr('teams.write_help')}">${tr('teams.write')}</button>
      </div>`;

/** `changed` runs after every entry. */
function wireFields(changed) {
  const idInput = document.getElementById('team-id-input');
  let ownId = !!draft.slug || !!draft.team.team_id;     // typed by the user; until then the name makes it
  idInput.oninput = () => {
    ownId = !!idInput.value;
    draft.team.team_id = idInput.value;
    changed();
  };
  document.getElementById('team-name-input').oninput = (e) => {
    draft.team.name = e.target.value;
    if (!ownId) draft.team.team_id = idInput.value = idFrom(e.target.value);
    changed();
  };
  mountTactics(changed);
  for (const [key] of COLORS) {
    const text = document.getElementById(`team-${key}-input`);
    const picker = document.getElementById(`team-${key}-picker`);
    const set = (value) => {
      if (value) draft.team[key] = value; else delete draft.team[key];
      squad?.repaint();
      changed();
    };
    text.oninput = () => {
      const value = text.value.trim();
      if (COLOR_RE.test(value)) picker.value = value;
      set(value);
    };
    picker.oninput = () => { text.value = picker.value; set(picker.value); };
  }
}

function drawNew(here) {
  draft ??= {
    slug: null, saved: null, tactics: {},
    team: {
      team_id: '', name: '', players: [['GK', { save: 16 }], ['DEF'], ['DEF'], ['MID'], ['FWD']].map(([role, more], i) => ({ role, ...more, name: tr('squad.player_n', { n: i + 1 }) })),
      ...('baseline' in data.strategies && { strategy: 'baseline' }),      // so that it can play at once
    },
  };
  draft.saved ??= clone(draft.team);
  root.innerHTML = `${bar(here, crumbs([[tr('page.teams'), to.list], [tr('teams.new_title')]]))}<div class="team-page"><header class="team-title"><h1>${tr('teams.new_title')}</h1></header>
    <div class="team-settings">${fieldsHtml()}</div><div id="squad-editor"></div></div>`;
  wireFields(tell);
  squad = mountSquad(document.getElementById('squad-editor'), draft.team, { minPlayers: 5, maxPlayers: 11, maxBench: MAX_BENCH, onChange: tell });
}

/** The strategy the team plays (issue #239). */
function mountTactics(changed) {
  const select = document.getElementById('team-strategy-select');
  const open = document.getElementById('team-open-strategy');
  const write = document.getElementById('team-write-strategy');
  const { slug, team } = draft;
  write.disabled = !slug;           // a team needs a saved squad first
  const update = () => { open.disabled = !(select.value in data.strategies); };
  select.onchange = async () => {
    if (select.value) team.strategy = select.value; else delete team.strategy;
    update();
    if (slug) await loadTactic().catch((error) => console.error('[config-teams] strategy:', error));
    changed();
  };
  open.onclick = () => { window.location.hash = `#/strategies/${select.value}`; };
  write.onclick = () => { setPicks({ team: slug }); window.location.hash = '#/strategies/new'; };
  const own = team.strategy || '', names = Object.keys(data.strategies).sort((a, b) => a.localeCompare(b));
  // One that is not in the library: written for this team a moment ago, or gone.
  const missing = own && !names.includes(own);
  if (missing) names.unshift(own);
  // Without a name in the file, a strategy called like the team counts as its own.
  const shownAs = (name) => esc(missing && name === own ? tr(draft.tactics[own] ? 'browse.new_tactic' : 'teams.strategy_gone', { name }) : strategyName(name));
  select.innerHTML = `<option value="">${names.includes(slug) ? tr('teams.same_name', { name: esc(strategyName(slug)) }) : tr('teams.no_strategy')}</option>`
    + names.map((name) => `<option value="${esc(name)}"${name === own ? ' selected' : ''}>${shownAs(name)}</option>`).join('');
  update();
}

// ── What has changed, and whether it can be saved ───────────────
function tell() {
  const tactic = draft && tacticNow();
  const dirty = !!draft && (JSON.stringify(draft.saved) !== JSON.stringify(draft.team) || (!!tactic && tactic.source !== tactic.saved));
  const why = draft ? problem() : '';
  const state = document.getElementById('club-state');
  if (state) { state.textContent = tr(dirty ? 'browse.unsaved' : 'browse.editing'); state.classList.toggle('is-dirty', dirty); }
  window.dispatchEvent(new CustomEvent('config:tabDirtyChanged', { detail: { tab: 'teams', dirty, valid: !why, why } }));
}

/** What is missing before the team can be saved, or ''. */
function problem() {
  const { team_id: id, name, players = [], bench = [] } = draft.team;
  if (!name?.trim()) return tr('teams.give_name');
  if (!/^[a-z0-9_-]+$/.test(id || '')) return tr('teams.id_characters');
  if (players.length < 5 || players.length > 11) return tr('teams.size', { n: players.length });
  if (bench.length > MAX_BENCH) return tr('teams.bench_size', { n: MAX_BENCH });
  if (COLORS.some(([key]) => draft.team[key] && !COLOR_RE.test(draft.team[key]))) return tr('teams.color');
  const keepers = players.filter((p) => p.role === 'GK').length;
  if (keepers !== 1) return keepers ? tr('teams.one_keeper') : tr('teams.keeper');
  const tactic = tacticNow();
  // A shape gives the first man of the squad the goal.
  if (tactic?.data.formation && players[0].role !== 'GK') return tr('browse.keeper_place');
  return tactic?.problem ? tr('browse.tactic_problem', { problem: tactic.problem }) : '';
}

// ── Save and discard ────────────────────────────────────────────
/** A player for the file: fields without a value stay out, so that the server fills them by his position. */
function cleanPlayer(p) {
  const out = { role: p.role };
  if (p.name) out.name = p.name;
  if (p.number !== undefined && p.number !== null && p.number !== '') out.number = +p.number;
  for (const key of ATTRIBUTES) {
    if (p[key] !== undefined && p[key] !== null && (key !== 'save' || p.role === 'GK')) out[key] = +p[key];
  }
  if (p.look && Object.keys(p.look).length) out.look = p.look;
  return out;
}

async function save() {
  await written();                 // what was chosen last is on its way to the text
  if (!draft || problem()) return;
  const { team } = draft, slug = team.team_id, tactic = tacticNow();
  const body = { team_id: slug, name: team.name, players: team.players.map(cleanPlayer) };
  for (const key of ['color', 'away_color', 'strategy']) if (team[key]) body[key] = team[key];
  if (team.bench?.length) body.bench = team.bench.map(cleanPlayer);
  try {
    // The tactic first: a team never names one that is not there.
    if (tactic && tactic.saved === null) await post('/api/strategies', { name: tactic.name, source: tactic.source, language: 'tactic' });
    else if (tactic && tactic.source !== tactic.saved) await put(`/api/strategies/${tactic.name}`, { source: tactic.source });
    if (tactic) tactic.saved = tactic.source;
    if (!draft.slug || JSON.stringify(draft.saved) !== JSON.stringify(team)) await put(`/api/config/teams/${slug}`, body);
  } catch (error) {
    window.configFeedback(tr('setup.not_saved', { error: error.message }), 'error');
    return;
  }
  const isNew = !draft.slug;
  Object.assign(draft, { slug, saved: clone(team) });
  tell();
  window.configFeedback(tr('teams.saved', { name: team.name }));
  await loadNames();
  data = null;
  if (isNew) go(`${to.list}/${slug}`); else await render();
}

function discard() {
  const { slug } = draft;
  if (slug) edit(slug); else draft = null;
  render();
}

// ── What a click does ───────────────────────────────────────────
const acts = {
  'remove-pack': (el) => removePack(el.dataset.id),
  restore: () => restore(where().slug),
  duplicate: () => duplicate(where().slug),
  delete: () => handleDelete(where().slug),
  edit: () => { edit(where().slug); render(); },
  done: () => { const leave = () => { draft = null; render(); }; if (window.configSection.hasUnsaved()) window.configSection.confirmLeave(leave); else leave(); },
  every: () => { ui.every = !ui.every; render(); },
  'compare-player': (el) => {
    const { players } = ui.compare, { key } = el.dataset;
    ui.compare.players = players.includes(key) ? players.filter((k) => k !== key) : [...players, key].slice(-4);
    keepComparison();
    render();
  },
  'compare-club': () => {
    const { slug } = where();
    ui.compare.clubs = [slug, ui.compare.clubs.find((c) => c && c !== slug) || ''];
    keepComparison();
    go(to.compare('clubs'));
  },
};

/** Draw again and keep the place of the keyboard. */
async function again(selector) { await render(); root.querySelector(selector)?.focus({ preventScroll: true }); }

function clicked(event) {
  const act = event.target.closest('[data-act]');
  if (act && acts[act.dataset.act]) return acts[act.dataset.act](act);
  const sort = event.target.closest('[data-sort]');
  if (sort) {
    const id = sort.closest('table').dataset.table, now = ui.sort[id], by = sort.dataset.sort;
    if (now.by === by) now.down = !now.down; else ui.sort[id] = { by, down: !sort.closest('th').classList.contains('text') };
    return again(`[data-table="${id}"] [data-sort="${by}"]`);
  }
  const choice = event.target.closest('[data-seg] button');
  if (choice) {
    const id = choice.parentNode.dataset.seg;
    ui[id] = choice.dataset.value;
    return again(`[data-seg="${id}"] [data-value="${choice.dataset.value}"]`);
  }
  const row = event.target.closest('[data-go]');
  if (row && !event.target.closest('a')) {
    // While its tactic is edited, a man on the pitch is his place: the form beside it shows his role.
    const man = row.closest('#club-pitch .man');
    const place = draft && where().tab === 'tactics' && root.querySelector('.tactic-form') && man && drafted().squad[man.dataset.man].slot;
    if (place) { choosePlace(place); return belowPitch(); }
    window.location.hash = row.dataset.go;
  }
  return undefined;
}

function chosen(event) {
  const { filter, club } = event.target.dataset;
  if (filter) { ui.filter[filter] = event.target.value; again(`[data-filter="${filter}"]`); }
  if (club) { ui.compare.clubs[club] = event.target.value; keepComparison(); again(`[data-club="${club}"]`); }
}

// ── Search ──────────────────────────────────────────────────────
function find(event) {
  if (event.target.id !== 'team-search') return;
  const box = document.getElementById('team-hits'), { value } = event.target;
  box.innerHTML = value.trim() ? hits(search(value, clubs)) : '';
  box.hidden = !value.trim();
  event.target.setAttribute('aria-expanded', String(!box.hidden));
}
function closeSearch() {
  const box = document.getElementById('team-hits');
  if (!box || box.hidden) return;
  box.hidden = true;
  document.getElementById('team-search').setAttribute('aria-expanded', 'false');
}

function keyed(event) {
  if (event.target.id === 'team-search') {
    const all = [...document.querySelectorAll('#team-hits a')], now = all.findIndex((a) => a.classList.contains('on'));
    if (event.key === 'Escape') closeSearch();
    else if (event.key === 'Enter' && all[now]) { window.location.hash = all[now].getAttribute('href'); closeSearch(); event.target.value = ''; }
    else if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && all.length) {
      event.preventDefault();
      const next = (now + (event.key === 'ArrowDown' ? 1 : -1) + all.length) % all.length;
      all.forEach((a, i) => { a.classList.toggle('on', i === next); a.setAttribute('aria-selected', String(i === next)); });
      all[next].scrollIntoView({ block: 'nearest' });
    }
    return;
  }
  const man = event.target.closest?.('.man');
  if (man && (event.key === 'Enter' || (event.key === ' ' && !draft))) { event.preventDefault(); clicked(event); }
}

// ── Mount ───────────────────────────────────────────────────────
const wired = new WeakSet();      // the page keeps its element while one goes from team to team
function mount(element) {
  root = element;
  frame();
  if (!wired.has(root)) {
    wired.add(root);
    root.addEventListener('click', clicked);
    root.addEventListener('change', chosen);
    root.addEventListener('keydown', keyed);
    root.addEventListener('input', find);
    root.addEventListener('focusin', find);
  }
  render();
}

// Somewhere else, teams and strategies may change: the next visit asks the server again.
window.addEventListener('app:sectionChanged', ({ detail }) => {
  if (detail.section === 'config' && detail.subsection === 'teams') return;
  [root, data, draft, shown] = [null, null, null, { address: '', slug: '' }];
});
document.addEventListener('click', (event) => { if (!event.target.closest?.('.team-find') || event.target.closest('.team-hits a')) closeSearch(); });

window.configTeamsTab = {
  removePack, duplicate, mount, save, discard,
  remove: handleDelete,
  edit: (slug) => go(`${to.list}/${slug}/edit`),
  /** Does this address show the team that is being edited? Then nothing is lost on the way. */
  keeps: (hash) => { const at = parse(hash); return !!draft?.slug && at.page === 'club' && at.slug === draft.slug; },
};
