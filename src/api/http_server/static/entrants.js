// entrants.js: choosing who plays (issue #239).
// One chooses teams only. A team plays the strategy it names in Design → Teams;
// what that is stands beside every chosen team, with the way to change it.

import { esc, shirt, strategyName } from './list-row.js';

let library = null;

/** Teams with the strategy they play. */
export async function loadLibrary() {
  const get = async (url) => {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`${url} returned ${response.status}`);
    return response.json();
  };
  const [{ teams, tactics }, { packs }] = await Promise.all([get('/api/config/teams'), get('/api/packs')]);
  Lang.know(Object.fromEntries(Object.values(tactics).filter((t) => t.title).map((t) => [t.strategy, t.title])));
  // A team can be in the pack of its club and in that of its league: the larger one names the group.
  const packOf = (slug) => packs.filter((p) => p.teams.includes(slug)).sort((a, b) => b.teams.length - a.teams.length)[0]?.name || '';
  library = {
    packs,
    teams: Object.entries(teams).map(([slug, team]) => ({
      slug, name: Lang.team(team.name) || slug, color: team.color, players: (team.players || []).length, tactics: tactics[slug] || { strategy: null, source: 'missing' }, pack: packOf(slug),
    })).sort((a, b) => a.name.localeCompare(b.name, Lang.locale())),
  };
  return library;
}

/** The name of an installed pack, for its id. */
export const packName = (id) => library?.packs.find((p) => p.id === id)?.name || '';

export const findTeam = (slug) => library.teams.find((t) => t.slug === slug);

/** The shirt of a team by its file name; without a colour when it is gone or not known yet. */
export const shirtOf = (slug) => shirt(library?.teams.find((t) => t.slug === slug)?.color);

/** `count` teams for a new competition: those that were wanted, then others that can play; twice the same name only at the end. */
export function suggestTeams(count, players, wanted = []) {
  const able = (slug) => { const t = findTeam(slug); return t && fits(t, players) && !problemOf(t.tactics); };
  const chosen = Array.from({ length: count }, (_, i) => (able(wanted[i]) ? wanted[i] : ''));
  const free = library.teams.filter((t) => able(t.slug) && !chosen.includes(t.slug));
  const names = new Set(chosen.filter(Boolean).map((slug) => findTeam(slug).name));
  const order = [];
  for (const t of free) if (!names.has(t.name)) { names.add(t.name); order.push(t); }
  order.push(...free.filter((t) => !order.includes(t)));
  return chosen.map((slug) => slug || order.shift()?.slug || '');
}

/** "Cup, 30 Dec": a name to begin with. */
export const datedName = (kind) => tr('play.dated_name', { kind, date: new Date().toLocaleDateString(Lang.locale(), { day: 'numeric', month: 'short' }) });

/** Teams that play a strategy. */
export const teamsWith = (strategy) => library.teams.filter((t) => !problemOf(t.tactics) && t.tactics.strategy === strategy);

/** Teams by where they come from: [{ pack, teams }], the user's own first, with an empty `pack`. */
export function teamGroups() {
  const packs = [...new Set(library.teams.map((t) => t.pack))].sort((a, b) => a.localeCompare(b));
  return packs.map((pack) => ({ pack, teams: library.teams.filter((t) => t.pack === pack) }));
}

/** Why a team cannot play, or ''. Nothing takes the place of a strategy that is not there. */
export function problemOf({ strategy, source }) {
  if (source === 'missing' && strategy) return tr('play.strategy_gone', { name: strategy });
  return source === 'missing' || source === 'baseline' ? tr('play.no_strategy') : '';
}

/** "plays press", for lists. */
export const tacticsText = (tactics) => (problemOf(tactics)
  ? (tactics.source === 'missing' && tactics.strategy ? problemOf(tactics) : tr('play.has_none')) : tr('play.plays', { name: strategyName(tactics.strategy) }));

const formationText = ({ formation }) => (formation === 'auto' ? tr('play.formation_auto') : formation || '');
/** "Red Lions, 5 players"; the usual eleven are not mentioned. */
export const sized = (team) => (team.players === 11 ? team.name : tr('play.sized', { team: team.name, players: tr('count.player', { n: team.players }) }));

/** What a team plays, or why it cannot play, with the way to change it. HTML; '' without a team. */
export function playsHtml(slug) {
  const team = findTeam(slug);
  if (!team) return '';
  const { tactics } = team;
  const problem = problemOf(tactics);
  const about = Lang.strategy(tactics.strategy).description || Lang.text(tactics.description || '');
  const link = `<a class="btn-link" href="#/config/teams/${esc(slug)}/edit" aria-label="${esc(tr(problem ? 'play.give_label' : 'play.change_label', { team: team.name }))}">${problem ? tr('play.give') : tr('play.change')}</a>`;
  if (problem) return `<div class="team-plays is-problem"><div class="team-plays-line"><span>${tr('play.cannot', { problem: esc(problem) })}</span>${link}</div></div>`;
  return `<div class="team-plays">
    <div class="team-plays-line"><span>${tr('play.plays_now', { name: `<b>${esc(strategyName(tactics.strategy))}</b>` })}${tactics.formation ? ` · ${esc(formationText(tactics))}` : ''}</span>${link}</div>
    ${about ? `<div class="team-plays-text" title="${esc(about)}">${esc(about)}</div>` : ''}
  </div>`;
}

// ── Match configs: the conditions, among them how many players a side has ──

/** The match configs, the usual one first: [{ name, summary }]. */
export async function loadConfigs() {
  const response = await fetch('/api/config/match');
  if (!response.ok) throw new Error(`/api/config/match returned ${response.status}`);
  return response.json();
}

/** "11 against 11 · 18 minutes · 105 × 68 m" */
export const conditionsText = ({ players, duration_min: n, field_w: width, field_h: height }) => [
  players ? tr('config.against', { n: players }) : tr('config.any_players'), tr('count.minute', { n }), tr('config.pitch', { width, height })].join(' · ');

/** Options of the list of configs. */
export const configOptions = (configs, last) => {
  const chosen = usualConfig(configs.map(({ name }) => name), last);
  return `<option value="">${tr('play.choose_config')}</option>${configs.map(({ name }) =>
    `<option value="${esc(name)}"${name === chosen ? ' selected' : ''}>${esc(name)}</option>`).join('')}`;
};

/** Can this team start with so many players? Without a number any team can. */
export const fits = (team, players) => !players || team.players === players;

/** The line below the chosen config: its conditions, and that not all teams have the players for it. */
export function configHelp(config) {
  if (!config) return '';
  const { players } = config.summary;
  const n = library.teams.filter((t) => fits(t, players)).length;
  return conditionsText(config.summary) + (n < library.teams.length ? ` · ${tr('play.fitting', { n, of: library.teams.length, players })}` : '');
}

/** Options of a list of teams, in groups: those that start with so many players. */
export function teamOptions(chosen, players) {
  const twice = (t) => library.teams.some((other) => other !== t && other.name === t.name && fits(other, players) === fits(t, players));
  const label = (t) => (players ? t.name : sized(t)) + (twice(t) && !problemOf(t.tactics) ? tr('list.comma') + strategyName(t.tactics.strategy) : '');
  const row = (t) => `<option value="${esc(t.slug)}"${t.slug === chosen ? ' selected' : ''}>${esc(problemOf(t.tactics) ? tr('play.unable', { team: label(t) }) : label(t))}</option>`;
  return `<option value="">${tr('play.choose_team')}</option>${teamGroups().map(({ pack, teams }) => ({ pack, teams: teams.filter((t) => fits(t, players)) }))
    .filter(({ teams }) => teams.length).map(({ pack, teams }) =>
      `<optgroup label="${esc(pack ? Lang.text(pack) : tr('play.your_teams'))}">${teams.map(row).join('')}</optgroup>`).join('')}`;
}

/**
 * Both sides of a match: a list of teams each, and what the chosen one plays.
 * `roots` and `kept` are { a, b }. Returns { read, setPlayers, swap }: `read` gives
 * { a: { team }, b: { team } }, `setPlayers` offers the teams for another config.
 * A side whose team does not have the players gets another one, until it fits again.
 */
export function sidePickers(roots, kept, onChange) {
  const wanted = { a: kept.a?.team || '', b: kept.b?.team || '' };
  const shown = { a: '', b: '' };
  let players = null;
  const usable = (slug) => { const team = findTeam(slug); return !!team && fits(team, players); };
  const choose = () => {
    for (const side of ['a', 'b']) shown[side] = usable(wanted[side]) ? wanted[side] : '';
    for (const [side, other] of [['a', 'b'], ['b', 'a']]) {
      const free = library.teams.filter((t) => fits(t, players) && !problemOf(t.tactics) && t.slug !== shown[other]);
      // Two copies of one team are no good first match.
      shown[side] ||= (free.find((t) => t.name !== findTeam(shown[other])?.name) || free[0])?.slug || '';
    }
  };
  const draw = (side) => {
    const id = `${roots[side].id}-team`;
    roots[side].innerHTML = `
      <label class="section-label" for="${id}">${shirt(findTeam(shown[side])?.color)}${tr(side === 'a' ? 'match.home' : 'match.away')}</label>
      <select class="sel" id="${id}">${teamOptions(shown[side], players)}</select>
      ${playsHtml(shown[side])}`;
    roots[side].querySelector('select').onchange = (event) => {
      wanted[side] = shown[side] = event.target.value;
      draw(side);
      roots[side].querySelector('select').focus();
      onChange();
    };
  };
  return {
    read: () => ({ a: { team: shown.a }, b: { team: shown.b } }),
    setPlayers(n) { players = n; choose(); draw('a'); draw('b'); },
    swap() {
      [shown.a, shown.b] = [shown.b, shown.a];
      [wanted.a, wanted.b] = [shown.a, shown.b];
      draw('a'); draw('b');
      onChange();
    },
  };
}

/** Text that is missing before a match can start, or ''. */
export function sideProblem(side, { team }) {
  const found = findTeam(team);
  if (!found) return tr(side === 'a' ? 'play.choose_home' : 'play.choose_away');
  const problem = problemOf(found.tactics);
  return problem && tr('play.team_cannot', { team: found.name, problem });
}

/** The teams of a form that was kept. Forms from before could name strategies as well: those places are free again. */
export const keptTeams = (values) => (values || []).map((value) => String(value).replace(/^team:/, '')).map((slug) => (findTeam(slug) ? slug : ''));

/** The config a new form starts with: the last one, the usual one, or any. */
export const usualConfig = (names, last) => [last, '11v11-18min', names[0]].find((name) => names.includes(name)) || '';

export const TRY_HELP = tr('play.try', { link: `<a href="#/config/teams">${tr('play.try_link')}</a>` });
