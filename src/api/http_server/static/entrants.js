// entrants.js: choosing who plays (issue #239).
// One chooses teams only. A team plays the strategy it names in Design → Teams;
// what that is stands beside every chosen team, with the way to change it.

import { esc, strategyName } from './list-row.js';

let library = null;

/** Teams with the strategy they play. */
export async function loadLibrary() {
  const get = async (url) => {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`${url} returned ${response.status}`);
    return response.json();
  };
  const [{ teams, tactics }, { packs }] = await Promise.all([get('/api/config/teams'), get('/api/packs')]);
  // A team can be in the pack of its club and in that of its league: the larger one names the group.
  const packOf = (slug) => packs.filter((p) => p.teams.includes(slug)).sort((a, b) => b.teams.length - a.teams.length)[0]?.name || '';
  library = {
    teams: Object.entries(teams).map(([slug, team]) => ({
      slug, name: Lang.team(team.name) || slug, players: (team.players || []).length, tactics: tactics[slug] || { strategy: null, source: 'missing' }, pack: packOf(slug),
    })).sort((a, b) => a.name.localeCompare(b.name, Lang.locale())),
  };
  return library;
}

export const findTeam = (slug) => library.teams.find((t) => t.slug === slug);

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
  const link = `<a class="btn-link" href="#/config/teams/${esc(slug)}" aria-label="${esc(tr(problem ? 'play.give_label' : 'play.change_label', { team: team.name }))}">${problem ? tr('play.give') : tr('play.change')}</a>`;
  if (problem) return `<div class="team-plays is-problem"><div class="team-plays-line"><span>${tr('play.cannot', { problem: esc(problem) })}</span>${link}</div></div>`;
  return `<div class="team-plays">
    <div class="team-plays-line"><span>${tr('play.plays_now', { name: `<b>${esc(strategyName(tactics.strategy))}</b>` })}${tactics.formation ? ` · ${esc(formationText(tactics))}` : ''}</span>${link}</div>
    ${about ? `<div class="team-plays-text" title="${esc(about)}">${esc(about)}</div>` : ''}
  </div>`;
}

/** Options of a list of teams, in groups. */
export function teamOptions(chosen, empty = tr('play.choose_team')) {
  const row = (t) => `<option value="${esc(t.slug)}"${t.slug === chosen ? ' selected' : ''}>${esc(problemOf(t.tactics) ? tr('play.unable', { team: sized(t) }) : sized(t))}</option>`;
  return `<option value="">${esc(empty)}</option>${teamGroups().map(({ pack, teams }) =>
    `<optgroup label="${esc(pack ? Lang.text(pack) : tr('play.your_teams'))}">${teams.map(row).join('')}</optgroup>`).join('')}`;
}

/**
 * One side of a match: a list of teams, and what the chosen one plays.
 * Returns { read, teamIfEmpty }; `read` gives { team }.
 */
export function sidePicker(root, label, value, onChange) {
  let chosen = value?.team || '';
  const id = `${root.id}-team`;
  const draw = () => {
    if (!findTeam(chosen)) chosen = '';
    root.innerHTML = `
      <label class="section-label" for="${id}">${esc(label)}</label>
      <select class="sel" id="${id}">${teamOptions(chosen)}</select>
      ${playsHtml(chosen)}`;
    root.querySelector('select').onchange = (event) => {
      chosen = event.target.value;
      draw();
      root.querySelector('select').focus();
      onChange();
    };
  };
  draw();
  return {
    read: () => ({ team: chosen }),
    teamIfEmpty(slug) { if (!chosen && slug) { chosen = slug; draw(); } },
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
export const usualConfig = (names, last) => [last, '11v11', names[0]].find((name) => names.includes(name)) || '';

export const TRY_HELP = tr('play.try', { link: `<a href="#/config/teams">${tr('play.try_link')}</a>` });
