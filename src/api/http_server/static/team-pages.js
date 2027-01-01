// team-pages.js: the pages that show teams: a pack, a club, a player, all players, a comparison.
// Every function gets the page (`here`: data, clubs, usual, ui) and returns HTML; config-teams.js opens and wires them.

import { esc, shirt, strategyName } from './list-row.js';
import { grade } from './squad-editor.js';
import { TAKES, groupName, placeWords, say, teamOption, teamText, whenText } from './tactic-form.js';
import { RATINGS, RATING_GROUPS, ROLES, fieldOf, levelOf, mean, rating, similar, starters, traits } from './team-data.js';
import { clubShirt } from './team-pitch.js';

const HOME = '#/config/teams';
export const TABS = ['overview', 'squad', 'tactics'];
/** Addresses. A file name has no colon, so pages of their own cannot be taken for a team. */
export const to = {
  list: HOME,
  club: (club, tab = 'overview') => `${HOME}/${club.id}${tab === 'overview' ? '' : `/${tab}`}`,
  player: (p) => `${HOME}/${p.club.id}/player/${p.index}`,
  pack: (id) => `${HOME}/pack:${id}`,
  players: `${HOME}/:players`,
  compare: (what = 'players') => `${HOME}/:compare/${what}`,
};

// ── words ────────────────────────────────────────────────────────
export const ratingName = (key) => tr(`squad.${key}`);
export const placeName = (p) => (p.slot ? placeWords(p.slot) : tr(`squad.role.${p.role}`));
const roleOf = (p) => p.club.players[p.slot]?.role;
export const roleName = (p) => (roleOf(p) ? say('role', roleOf(p)) : '');
const one = (value) => (value === null ? '–' : value.toFixed(1));
const list = (names) => names.join(tr('list.comma'));
const dots = (parts) => parts.filter(Boolean).map(esc).join(' · ');
const packOf = (here, club) => here.data.packs.find((p) => p.id === club.pack);
export const packName = (pack) => Lang.text(pack.name);

/**
 * A place for a picture of the data: window.TeamCharts has functions (data, options) → SVG or HTML.
 * Without the one of this name there is nothing on the page.
 */
export function chart(name, data, options = {}) {
  const draw = globalThis.TeamCharts?.[name];
  return draw ? `<figure class="team-chart" data-chart="${name}">${draw(data, options)}</figure>` : '';
}

// ── parts ────────────────────────────────────────────────────────
/** The line above every page: where one is, the search, the players, the comparison. */
export function bar(here, left) {
  const chosen = here.ui.compare.players.length;
  return `<div class="list-action-bar team-bar">${left}
    <div class="team-find"><input class="ipt" id="team-search" type="search" autocomplete="off" role="combobox" aria-expanded="false" aria-controls="team-hits" placeholder="${tr('browse.search')}" aria-label="${tr('browse.search')}"><div class="team-hits" id="team-hits" role="listbox" hidden></div></div>
    <nav class="team-links" aria-label="${tr('page.teams')}"><a href="${to.players}">${tr('browse.players')}</a><a href="${to.compare()}">${tr('browse.compare')}${chosen ? ` <b>${chosen}</b>` : ''}</a></nav></div>`;
}

export const crumbs = (steps) => `<nav class="bc" aria-label="${tr('browse.path')}">${steps.map(([name, href]) => (href ? `<a href="${esc(href)}">${esc(name)}</a>` : `<span class="here" aria-current="page">${esc(name)}</span>`)).join('<span class="sep">/</span>')}</nav>`;

export const clubPath = (here, club, more = []) => {
  const pack = packOf(here, club);
  return crumbs([[tr('page.teams'), to.list], ...(pack ? [[packName(pack), to.pack(pack.id)]] : []), ...(more.length ? [[club.label, to.club(club)], ...more] : [[club.label]])]);
};

export const hits = (found) => found.map(({ club, player }, n) => `<a role="option" aria-selected="${!n}" class="${n ? '' : 'on'}" href="${esc(player ? to.player(player) : to.club(club))}">${shirt(club.color)}<b>${esc(player ? player.label : club.label)}</b><span>${player ? dots([club.label, placeName(player)]) : tr('browse.club')}</span></a>`).join('') || `<p>${tr('browse.nothing')}</p>`;

const seg = (id, options, now) => `<div class="seg team-seg" role="group" data-seg="${id}">${options.map(([value, name]) => `<button type="button" data-value="${value}" aria-pressed="${value === now}" class="${value === now ? 'on' : ''}">${esc(name)}</button>`).join('')}</div>`;
const shade = (value) => `<span class="num grade-${grade(value)}">${value}</span>`;
const changedTag = (club) => (club.changed.length ? ` <span class="badge warn">${tr('browse.changed')}</span>` : '');

/** By one column, what is missing always at the end. */
const sorter = (by, sort) => (a, b) => {
  const v = by.get(a), w = by.get(b);
  if (v === null || w === null) return v === w ? 0 : v === null ? 1 : -1;
  return (typeof v === 'string' ? v.localeCompare(w, Lang.locale()) : v - w) * (sort.down ? -1 : 1);
};

/** What is sorted stands in `here.ui.sort[id]`; without `first` the rows begin in their own order. Columns: { id, label, get, show, text: for words, wide: not on a phone }. */
function table(here, id, columns, groups, link, first) {
  const sort = here.ui.sort[id] ??= { by: first, down: first !== 'name' };
  const by = columns.find((c) => c.id === sort.by) || columns.find((c) => c.id === first), order = by ? sorter(by, sort) : () => 0;
  const cls = (c) => [c.text && 'text', c.wide && 'wide-only'].filter(Boolean).join(' ');
  return `<div class="team-table"><table data-table="${id}"><thead><tr>${columns.map((c) => `<th class="${cls(c)}"${c === by ? ` aria-sort="${sort.down ? 'descending' : 'ascending'}"` : ''}><button type="button" data-sort="${c.id}"${c.title ? ` title="${esc(c.title)}"` : ''}>${esc(c.label)}${c === by ? (sort.down ? ' ▾' : ' ▴') : ''}</button></th>`).join('')}</tr></thead>
    <tbody>${groups.filter(([, rows]) => rows.length).map(([name, rows]) => (name ? `<tr class="group"><td colspan="${columns.length}">${esc(name)}</td></tr>` : '') + [...rows].sort(order).map((row) =>
      `<tr data-go="${esc(link(row))}">${columns.map((c, n) => { const value = c.get(row), html = value === null ? '–' : c.show ? c.show(value, row) : esc(value); return `<td class="${cls(c)}">${n ? html : `<a href="${esc(link(row))}">${html}</a>`}</td>`; }).join('')}</tr>`).join('')).join('')}</tbody></table></div>`;
}

const clubColumn = { id: 'name', label: tr('browse.club'), text: true, get: (c) => c.label, show: (name, c) => `${shirt(c.color)}<b>${esc(name)}</b>${changedTag(c)}` };
const playerColumn = (more) => ({ id: 'name', label: tr('browse.player'), text: true, get: (p) => p.label, show: (name, p) => `<i class="no">${p.no}</i><b>${esc(name)}</b> <small>${esc(more(p))}</small>` });
const overall = { id: 'all', label: tr('browse.overall'), title: tr('browse.overall_help'), get: (p) => p.overall, show: (v) => `<b>${one(v)}</b>` };

/** Columns of ratings: the overall picture, or every one of a group. */
function ratingColumns(group) {
  if (group !== 'all') return RATING_GROUPS.find(([name]) => name === group)[1].map((key) => ({ id: key, label: ratingName(key), get: (p) => rating(p, key), show: shade }));
  return [overall, ...RATING_GROUPS.map(([name]) => ({ id: name, label: tr(`squad.group.${name}`), wide: true, get: (p) => p.groups[name], show: shade })), { id: 'cm', label: tr('squad.height_cm'), get: (p) => p.cm }];
}
const groupSeg = (here) => seg('group', [['all', tr('browse.overall')], ...RATING_GROUPS.map(([name]) => [name, tr(`squad.group.${name}`)])], here.ui.group);

// ── a pack ───────────────────────────────────────────────────────
const SHOWN = ['pressing', 'defensive_line', 'tempo', 'passing', 'attack_down', 'after_winning_the_ball'];

export function packPage(here, pack) {
  const clubs = pack.teams.map((slug) => here.clubs.get(slug)).filter(Boolean), view = here.ui.view;
  const shape = { id: 'shape', label: tr('strategies.formation'), text: true, wide: view === 'strength', get: (c) => c.formation };
  const strength = [clubColumn, shape, { ...overall, get: (c) => c.strength.all }, ...ROLES.map((line) => ({ id: line, label: tr(`squad.role.${line}`), get: (c) => c.strength[line], show: one }))];
  const option = (id) => {
    const usual = here.data.catalog.team.find((s) => s.id === id)?.usual;
    return { id, label: teamText(id, 'label'), text: true, get: (c) => (c.settings[id] ? teamOption(id, c.settings[id]) : null), show: (name, c) => (c.settings[id] === usual ? `<span class="usual">${esc(name)}</span>` : esc(name)) };
  };
  const style = [clubColumn, shape, { id: 'style', label: tr('strategies.style'), text: true, get: (c) => (c.style ? say('style', c.style) : null) }, ...SHOWN.map(option)];
  return `${bar(here, crumbs([[tr('page.teams'), to.list], [packName(pack)]]))}<div id="pack-message" class="pack-message" role="status" hidden></div>
    <div class="team-page">
      <header class="team-title"><div><h1>${esc(packName(pack))}</h1>
        <p class="team-meta">${dots([Lang.or(`pack.type.${pack.kind}`, pack.kind), tr('count.team', { n: clubs.length }), Lang.text(pack.season || ''), tr('pack.version', { version: pack.version }), pack.author && tr('pack.author', { name: Lang.text(pack.author) })])}</p></div>
        <button type="button" class="btn btn-sm btn-quiet" data-act="remove-pack" data-id="${esc(pack.id)}">${tr('browse.remove_pack')}</button></header>
      ${pack.description ? `<p class="team-lead">${esc(Lang.text(pack.description))}</p>` : ''}
      ${chart('pack', clubs, { usual: here.usual })}
      <div class="team-row">${seg('view', [['strength', tr('browse.strength')], ['style', tr('browse.style')]], view)}</div>
      ${view === 'style' ? table(here, 'pack-style', style, [['', clubs]], (c) => to.club(c), 'name') : table(here, 'pack-strength', strength, [['', clubs]], (c) => to.club(c), 'all')}
      <p class="team-note">${view === 'style' ? tr('browse.style_help') : tr('browse.overall_help')}</p>
    </div>`;
}

// ── a club ───────────────────────────────────────────────────────
const face = (p, why) => `<a class="team-face" href="${esc(to.player(p))}"><i class="no">${p.no}</i><span><b>${esc(p.label)}</b> <small>${esc(why)}</small></span><b class="num">${one(p.overall)}</b></a>`;

/** Heading above pitch and tabs; `buttons` come from the page that edits. */
export function clubHead(here, club, { buttons, state = '' }) {
  const field = (club.pack ? fieldOf(club, here.clubs) : [...here.clubs.values()].filter((c) => !c.pack)).sort((a, b) => a.label.localeCompare(b.label, Lang.locale()));
  const at = field.findIndex((c) => c.id === club.id), step = (n, sign, name) => { const next = field[(at + n + field.length) % field.length]; return `<a href="${esc(to.club(next, here.tab))}" title="${esc(next.label)}" aria-label="${esc(tr(name, { name: next.label }))}">${sign}</a>`; };
  return `<header class="club-head">${clubShirt(club)}<h1>${esc(club.label)}</h1>
    ${field.length > 1 && at >= 0 && !here.editing ? `<nav class="club-step" aria-label="${tr('browse.others')}">${step(-1, '‹', 'browse.before')}${step(1, '›', 'browse.next')}</nav>` : ''}
    ${state}<div class="club-buttons">${buttons}</div></header>${changedLine(here, club)}`;
}

function changedLine(here, club) {
  const pack = packOf(here, club);
  if (!club.changed.length || here.editing) return '';
  const what = list(club.changed.map((kind) => tr(kind === 'team' ? 'browse.changed_team' : 'browse.changed_strategy')));
  return `<p class="club-changed">${esc(tr('browse.changed_by_you', { what, pack: packName(pack) }))} ${pack.can_restore ? `<button type="button" class="btn-link" data-act="restore">${tr('browse.restore')}</button>` : tr('browse.cannot_restore')}</p>`;
}

export const tabs = (club, now, names = {}) => `<nav class="tabs club-tabs">${TABS.map((tab) => `<a class="tab${tab === now ? ' active' : ''}" href="${esc(to.club(club, tab))}"${tab === now ? ' aria-current="page"' : ''}>${names[tab] || tr(`browse.tab.${tab}`)}</a>`).join('')}</nav>`;

export function overviewTab(here, club) {
  const field = fieldOf(club, here.clubs), all = traits(club, field), pack = packOf(here, club);
  const eleven = [...starters(club)].sort((a, b) => b.overall - a.overall), men = [];
  const put = (p, why) => { if (p && men.length < 4 && !men.some((m) => m.p === p)) men.push({ p, why }); };
  put(eleven.find((p) => p.slot && p.slot === club.playmakers[0]), tr('browse.runs_it'));
  put(eleven[0], tr('browse.best'));
  put(eleven.filter((p) => p.role !== 'GK').sort((a, b) => rating(b, 'shooting') - rating(a, 'shooting'))[0], tr('browse.finisher'));
  eleven.forEach((p) => put(p, placeName(p)));
  const side = (name, rows) => `<section><h2>${esc(name)}</h2>${rows.map((t) => `<p class="team-trait"><b>${ratingName(t.key)}</b><span class="num ${t.by > 0 ? 'up' : 'down'}">${t.by > 0 ? '+' : '−'}${Math.abs(t.by).toFixed(1)}</span></p>`).join('') || `<p class="team-note">${tr('browse.nothing_special')}</p>`}</section>`;
  // A team of the user's own, and the only one of a pack, is measured against all there are.
  const than = (key) => (pack && field[0].pack === pack.id && field.length > 1 ? tr(`browse.${key}`, { name: packName(pack) }) : tr(`browse.${key}_all`));
  return `${club.description ? `<p class="team-lead">${esc(club.description)}</p>` : ''}
    <p class="team-meta">${dots([club.formation, club.style && say('style', club.style), tr('browse.plays', { name: strategyName(club.strategy) })])}</p>
    ${chart('club', club, { field, usual: here.usual })}
    <div class="club-lines">${[['all', tr('browse.overall')], ...ROLES.map((line) => [line, tr(`squad.role.${line}`)])].map(([line, name]) => `<div><span>${name}</span><b class="num">${one(club.strength[line])}</b><small>${tr('browse.mean', { n: one(mean(field.map((c) => c.strength[line]))) })}</small></div>`).join('')}</div>
    <div class="team-pair">${side(than('better'), all.filter((t) => t.z > 0.35 && t.by >= 0.05).slice(0, 4))}${side(than('weaker'), all.filter((t) => t.z < -0.35 && t.by <= -0.05).slice(-4).reverse())}</div>
    <section><h2>${tr('browse.key_men')}</h2>${men.map((m) => face(m.p, m.why)).join('')}</section>`;
}

export const squadTab = (here, club) => `<div class="team-row">${groupSeg(here)}</div>
  ${table(here, `squad-${here.ui.group}`, [playerColumn(placeName), ...ratingColumns(here.ui.group)], [[tr('squad.starting'), starters(club)], [tr('squad.bench'), club.squad.filter((p) => p.bench)]], to.player)}
  <p class="team-note">${tr('browse.overall_help')}</p>`;

const rule = (name, value, more = '') => `<div class="team-rule"><dt>${esc(name)}</dt><dd>${value}${more ? `<small>${esc(more)}</small>` : ''}</dd></div>`;

export function tacticsTab(here, club) {
  if (club.kind !== 'tactic') return `<p class="team-lead">${tr(club.kind === 'code' ? 'browse.code' : 'browse.no_strategy')}</p>${club.kind === 'code' ? `<p><a class="btn" href="#/strategies/${esc(club.strategy)}">${tr('teams.open')}</a></p>` : ''}`;
  const { catalog } = here.data, name = (id) => teamText(id, 'label'), option = (id, value) => `<b>${esc(teamOption(id, value))}</b>`;
  const settings = catalog.team.filter((s) => here.ui.every || club.settings[s.id] !== s.usual), groups = [...new Set(settings.map((s) => s.group))];
  const men = (places) => esc(list([places].flat().map((slot) => club.squad.find((p) => p.slot === slot)?.label || slot)));
  const jobs = starters(club).filter((p) => roleOf(p) || club.players[p.slot]?.note);
  return `<p class="team-meta">${dots([club.formation || tr('tactic.from_squad'), club.style && tr('browse.style_is', { name: say('style', club.style) })])}</p>
    ${chart('tactics', club, { catalog, field: fieldOf(club, here.clubs) })}
    <section><h2>${tr('browse.asks')}<button type="button" class="btn-link" data-act="every">${tr(here.ui.every ? 'browse.only_special' : 'browse.every_setting')}</button></h2>
      ${groups.map((group) => `<h3>${esc(groupName(group))}</h3><dl>${settings.filter((s) => s.group === group).map((s) => rule(name(s.id), option(s.id, club.settings[s.id]), teamText(s.id, 'help'))).join('')}</dl>`).join('') || `<p class="team-note">${tr('browse.by_default')}</p>`}</section>
    ${jobs.length ? `<section><h2>${tr('browse.jobs')}</h2><dl>${jobs.map((p) => `<div class="team-rule" data-go="${esc(to.player(p))}"><dt>${esc(placeName(p))}</dt><dd><a href="${esc(to.player(p))}"><b>${esc(p.label)}</b></a> ${esc(roleName(p))}${club.players[p.slot].note ? `<small>${esc(club.players[p.slot].note)}</small>` : ''}</dd></div>`).join('')}</dl></section>` : ''}
    ${club.changes.length ? `<section><h2>${tr('browse.changes')}</h2><dl>${club.changes.map((c) => rule(whenText(c.when) || tr('tactic.when_all'), [c.style && esc(tr('browse.style_is', { name: say('style', c.style) })), ...Object.entries(c.team || {}).map(([id, value]) => `${esc(name(id))} ${option(id, value)}`), c.players && esc(tr('browse.changed_jobs', { n: Object.keys(c.players).length }))].filter(Boolean).join('<br>'))).join('')}</dl></section>` : ''}
    ${Object.keys(club.takers).length ? `<section><h2>${tr('browse.takers')}</h2><dl>${Object.entries(club.takers).filter(([id]) => TAKES[id]).map(([id, places]) => rule(tr(TAKES[id]), `<b>${men(places)}</b>`)).join('')}</dl></section>` : ''}`;
}

// ── a player ─────────────────────────────────────────────────────
const rail = (value, usual = null) => `<span class="rail grade-${grade(value)}"><i style="width:${value * 5}%"></i>${usual === null ? '' : `<u style="left:${usual * 5}%"></u>`}</span>`;
const bars = (here, p) => `<div class="team-bars">${RATING_GROUPS.map(([group, keys]) => `<section><h2>${tr(`squad.group.${group}`)}</h2>${keys.filter((key) => rating(p, key) !== null).map((key) => `<div class="team-bar-row"><span>${ratingName(key)}</span>${rail(rating(p, key), here.usual[p.role][RATINGS.indexOf(key)])}<b class="num">${rating(p, key)}</b></div>`).join('')}</section>`).join('')}</div>`;

/** Name, place, number and how good he is; the same whether he is looked at or edited. */
export const playerHead = (p) => `<header class="player-title"><div><h2>${esc(p.label)}${p.label !== p.name && p.name ? ` <small>${esc(p.name)}</small>` : ''}</h2>
  <p class="team-meta">${dots([placeName(p), p.slot ? '' : p.bench ? tr('squad.bench') : tr('squad.starting'), tr('browse.number', { n: p.no }), tr('browse.cm', { n: p.cm })])}</p></div><div class="player-overall" title="${tr('browse.overall_help')}">${one(p.overall)}</div></header>`;

export function playerPage(here, p) {
  const note = p.club.players[p.slot]?.note, role = roleName(p), chosen = here.ui.compare.players.includes(p.key), near = similar(p, here.clubs);
  return `${playerHead(p)}
    ${role || note ? `<div class="player-job">${role ? `<b>${esc(role)}</b>` : ''}${note ? `<p>${esc(note)}</p>` : ''}</div>` : ''}
    <div class="team-row"><button type="button" class="btn btn-sm" data-act="compare-player" data-key="${esc(p.key)}" aria-pressed="${chosen}">${tr(chosen ? 'browse.drop' : 'browse.add')}</button><span class="team-note tick">${tr('browse.tick', { role: tr(`squad.role.${p.role}`) })}</span></div>
    ${chart('player', p, { usual: here.usual[p.role], ratings: RATINGS })}
    ${bars(here, p)}
    ${near.length ? `<section><h2>${tr('browse.similar')}</h2>${near.map((q) => face(q, dots([q.club.label, placeName(q)]))).join('')}</section>` : ''}`;
}

// ── all players ──────────────────────────────────────────────────
const MOST = 100;
export function playersPage(here) {
  const { filter, group } = here.ui, rows = [...here.clubs.values()].filter((c) => !filter.pack || (c.pack || 'own') === filter.pack).flatMap((c) => c.squad).filter((p) => !filter.role || p.role === filter.role);
  const named = playerColumn(placeName), withClub = { ...named, show: (name, p) => `${named.show(name, p)}<small class="phone-only"> · ${esc(p.club.label)}</small>` };
  const columns = [withClub, { id: 'club', label: tr('browse.club'), text: true, wide: true, get: (p) => p.club.label, show: (name, p) => `${shirt(p.club.color)}${esc(name)}` }, ...ratingColumns(group)];
  const first = group === 'all' ? 'all' : columns[2].id, sort = here.ui.sort[`players-${group}`] ??= { by: first, down: true }, by = columns.find((c) => c.id === sort.by) || columns[2];
  // Only the first hundred are drawn: chosen by what is sorted, the better player first where that is equal.
  const order = sorter(by, sort);
  const top = [...rows].sort((a, b) => order(a, b) || b.overall - a.overall).slice(0, MOST);
  const select = (id, empty, options) => `<select class="sel" data-filter="${id}" aria-label="${esc(empty)}"><option value="">${esc(empty)}</option>${options.map(([value, name]) => `<option value="${esc(value)}"${filter[id] === value ? ' selected' : ''}>${esc(name)}</option>`).join('')}</select>`;
  return `${bar(here, crumbs([[tr('page.teams'), to.list], [tr('browse.players')]]))}<div class="team-page"><header class="team-title"><h1>${tr('browse.players')}</h1></header>
    <div class="team-row">${select('role', tr('browse.all_positions'), ROLES.map((role) => [role, tr(`squad.role.${role}`)]))}${select('pack', tr('browse.all_teams'), [...here.data.packs.map((p) => [p.id, packName(p)]), ['own', tr('browse.own')]])}${groupSeg(here)}</div>
    ${table(here, `players-${group}`, columns, [['', top]], to.player, first)}
    <p class="team-note">${rows.length > MOST ? tr('browse.first_of', { n: MOST, of: rows.length }) : tr('count.player', { n: rows.length })}</p></div>`;
}

// ── comparison ───────────────────────────────────────────────────
/** One row for each value, one column for each player or club; the best of a row stands out. */
function compareTable(heads, groups) {
  const row = ([name, values, draw]) => { const best = Math.max(...values.map((v) => v ?? 0)); return `<tr><th scope="row">${esc(name)}</th>${values.map((v) => `<td class="${typeof v === 'number' && v < best ? 'less' : ''}">${v === null ? '–' : draw(v)}</td>`).join('')}</tr>`; };
  return `<div class="team-table team-compare" style="--n:${heads.length}"><table><thead><tr><td></td>${heads.map((head) => `<th scope="col">${head}</th>`).join('')}</tr></thead><tbody>${groups.map(([name, rows]) => (name ? `<tr class="group"><td colspan="${heads.length + 1}">${esc(name)}</td></tr>` : '') + rows.filter(([, values]) => values.some((v) => v !== null)).map(row).join('')).join('')}</tbody></table></div>`;
}
const withRail = (value) => `<span class="with-rail">${rail(value)}<b class="num">${value}</b></span>`;
const withMean = (value) => `<span class="with-rail">${rail(value)}<b class="num">${one(value)}</b></span>`;

function comparePlayers(here) {
  const byKey = new Map([...here.clubs.values()].flatMap((c) => c.squad.map((p) => [p.key, p]))), men = here.ui.compare.players.map((key) => byKey.get(key)).filter(Boolean);
  if (!men.length) return `<p class="team-lead">${tr('browse.compare_none')}</p><p><a class="btn" href="${to.players}">${tr('browse.players')}</a></p>`;
  const heads = men.map((p) => `<a href="${esc(to.player(p))}">${esc(p.label)}</a><small>${dots([p.club.label, placeName(p)])}</small><button type="button" class="btn-link" data-act="compare-player" data-key="${esc(p.key)}">${tr('browse.drop')}</button>`);
  return `${chart('comparePlayers', men, { usual: here.usual, ratings: RATINGS })}${compareTable(heads, [['', [[tr('browse.overall'), men.map((p) => p.overall), withMean], [tr('squad.height_cm'), men.map((p) => p.cm), (v) => tr('browse.cm', { n: v })]]],
    ...RATING_GROUPS.map(([name, keys]) => [tr(`squad.group.${name}`), keys.map((key) => [ratingName(key), men.map((p) => rating(p, key)), withRail])])])}`;
}

function compareClubs(here) {
  const all = [...here.clubs.values()].sort((a, b) => a.label.localeCompare(b.label, Lang.locale())), chosen = [0, 1].map((n) => here.clubs.get(here.ui.compare.clubs[n]));
  const groups = [...here.data.packs.map((p) => [packName(p), all.filter((c) => c.pack === p.id)]), [tr('browse.own'), all.filter((c) => !c.pack)]].filter(([, clubs]) => clubs.length);
  const select = (n) => `<select class="sel" data-club="${n}" aria-label="${tr('browse.choose_club')}"><option value="">${tr('browse.choose_club')}</option>${groups.map(([name, clubs]) => `<optgroup label="${esc(name)}">${clubs.map((c) => `<option value="${esc(c.id)}"${chosen[n] === c ? ' selected' : ''}>${esc(c.label)}</option>`).join('')}</optgroup>`).join('')}</select>`;
  const two = chosen.filter(Boolean), { catalog } = here.data;
  const row = `<div class="team-row compare-clubs">${select(0)}<span>:</span>${select(1)}</div>`;
  if (two.length < 2) return row;
  const text = (v) => esc(v), heads = two.map((c) => `<a href="${esc(to.club(c))}">${shirt(c.color)}${esc(c.label)}</a>`);
  const differ = catalog.team.filter((s) => two.some((c) => c.settings[s.id]) && two[0].settings[s.id] !== two[1].settings[s.id]);
  return `${row}${chart('compareClubs', two, { usual: here.usual })}${compareTable(heads, [
    ['', [[tr('browse.overall'), two.map((c) => c.strength.all), withMean], ...ROLES.map((line) => [tr(`squad.role.${line}`), two.map((c) => c.strength[line]), withMean])]],
    [tr('browse.style'), [[tr('strategies.formation'), two.map((c) => c.formation), text], [tr('strategies.style'), two.map((c) => c.style && say('style', c.style)), text],
      ...differ.map((s) => [teamText(s.id, 'label'), two.map((c) => (c.settings[s.id] ? teamOption(s.id, c.settings[s.id]) : null)), text])]],
    ...RATING_GROUPS.map(([name, keys]) => [tr('browse.eleven_mean', { group: tr(`squad.group.${name}`) }), keys.map((key) => [ratingName(key), two.map((c) => levelOf(c, key)), withMean])])])}`;
}

export const comparePage = (here, what) => `${bar(here, crumbs([[tr('page.teams'), to.list], [tr('browse.compare')]]))}<div class="team-page"><header class="team-title"><h1>${tr('browse.compare')}</h1>
  <nav class="seg team-seg" aria-label="${tr('browse.compare')}">${[['players', tr('browse.players')], ['clubs', tr('browse.clubs')]].map(([id, name]) => `<a href="${to.compare(id)}" class="${id === what ? 'on' : ''}"${id === what ? ' aria-current="page"' : ''}>${name}</a>`).join('')}</nav></header>${what === 'clubs' ? compareClubs(here) : comparePlayers(here)}</div>`;
