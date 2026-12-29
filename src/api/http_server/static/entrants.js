// entrants.js: choosing who plays (issue #239).
// One chooses teams only. A team plays the strategy it names in Design → Teams;
// what that is stands beside every chosen team, with the way to change it.

import { esc } from './list-row.js';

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
      slug, name: team.name || slug, players: (team.players || []).length, tactics: tactics[slug] || { strategy: null, source: 'missing' }, pack: packOf(slug),
    })).sort((a, b) => a.name.localeCompare(b.name)),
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
  if (source === 'missing' && strategy) return `its strategy ${strategy} does not exist`;
  return source === 'missing' || source === 'baseline' ? 'it has no strategy' : '';
}

/** "plays press", for lists. */
export const tacticsText = (tactics) => problemOf(tactics).replace('it has', 'has') || `plays ${tactics.strategy}`;

const formationText = ({ formation }) => (formation === 'auto' ? 'formation from the squad' : formation || '');
const size = (team) => (team.players === 11 ? '' : `, ${team.players} players`);

/** What a team plays, or why it cannot play, with the way to change it. HTML; '' without a team. */
export function playsHtml(slug) {
  const team = findTeam(slug);
  if (!team) return '';
  const { tactics } = team;
  const problem = problemOf(tactics);
  const link = `<a class="btn-link" href="#/config/teams/${esc(slug)}" aria-label="${esc(`${problem ? 'Give' : 'Change'} the strategy of ${team.name} in Design`)}">${problem ? 'Give it one in Design' : 'Change in Design'}</a>`;
  if (problem) return `<div class="team-plays is-problem"><div class="team-plays-line"><span>Cannot play: ${esc(problem)}.</span>${link}</div></div>`;
  return `<div class="team-plays">
    <div class="team-plays-line"><span>Plays <b>${esc(tactics.strategy)}</b>${tactics.formation ? ` · ${esc(formationText(tactics))}` : ''}</span>${link}</div>
    ${tactics.description ? `<div class="team-plays-text" title="${esc(tactics.description)}">${esc(tactics.description)}</div>` : ''}
  </div>`;
}

/** Options of a list of teams, in groups. */
export function teamOptions(chosen, empty = 'Choose a team') {
  const row = (t) => `<option value="${esc(t.slug)}"${t.slug === chosen ? ' selected' : ''}>${esc(t.name + size(t) + (problemOf(t.tactics) ? ', cannot play' : ''))}</option>`;
  return `<option value="">${esc(empty)}</option>${teamGroups().map(({ pack, teams }) =>
    `<optgroup label="${esc(pack || 'Your teams')}">${teams.map(row).join('')}</optgroup>`).join('')}`;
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
export function sideProblem(label, { team }) {
  const found = findTeam(team);
  if (!found) return `Choose ${label}.`;
  const problem = problemOf(found.tactics);
  return problem && `${found.name} cannot play: ${problem}.`;
}

/** The teams of a form that was kept. Forms from before could name strategies as well: those places are free again. */
export const keptTeams = (values) => (values || []).map((value) => String(value).replace(/^team:/, '')).map((slug) => (findTeam(slug) ? slug : ''));

/** The config a new form starts with: the last one, the usual one, or any. */
export const usualConfig = (names, last) => [last, '11v11', names[0]].find((name) => names.includes(name)) || '';

export const TRY_HELP = `To try another tactic with a team, <a href="#/config/teams">duplicate the team in Design</a> and give the copy that strategy.`;
