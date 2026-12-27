// entrants.js: choosing who plays (issue #239).
// A team brings its squad and its tactics. Another strategy can replace the
// tactics, and a strategy alone plays with the squad of the match config.

import { esc } from './list-row.js';

let library = null;

/** Teams with the tactics they play, and the names of all strategies. */
export async function loadLibrary() {
  const get = async (url) => {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`${url} returned ${response.status}`);
    return response.json();
  };
  const [{ teams, tactics }, strategies, { packs }] = await Promise.all([get('/api/config/teams'), get('/api/strategies'), get('/api/packs')]);
  // A team can be in the pack of its club and in that of its league: the larger one names the group.
  const packOf = (slug) => packs.filter((p) => p.teams.includes(slug)).sort((a, b) => b.teams.length - a.teams.length)[0]?.name || '';
  library = {
    teams: Object.entries(teams).map(([slug, team]) => ({
      slug, name: team.name || slug, players: (team.players || []).length, tactics: tactics[slug] || { strategy: null, source: 'missing' }, pack: packOf(slug),
    })).sort((a, b) => a.name.localeCompare(b.name)),
    strategies: strategies.map((s) => s.name).sort((a, b) => a.localeCompare(b)),
  };
  return library;
}

/** Teams by where they come from: [{ pack, teams }], the user's own first, with an empty `pack`. */
export function teamGroups() {
  const packs = [...new Set(library.teams.map((t) => t.pack))].sort((a, b) => a.localeCompare(b));
  return packs.map((pack) => ({ pack, teams: library.teams.filter((t) => t.pack === pack) }));
}

const grouped = (row, own) => teamGroups().map(({ pack, teams }) =>
  `<optgroup label="${esc(pack || own)}">${teams.map(row).join('')}</optgroup>`).join('');

/** "own tactics: press", for lists and options. */
export function tacticsText({ strategy, source }) {
  if (source === 'missing') return strategy ? `strategy ${strategy} is missing` : 'no strategy';
  return source === 'baseline' ? 'no tactics of its own, plays baseline' : `tactics: ${strategy}`;
}

const size = (team) => (team.players === 11 ? '' : `, ${team.players} players`);
const option = (value, text, chosen, disabled) =>
  `<option value="${esc(value)}"${value === chosen ? ' selected' : ''}${disabled ? ' disabled' : ''}>${esc(text)}</option>`;

/**
 * Two selects for one side of a match: the team and its tactics.
 * Returns { read, teamIfEmpty }; `read` gives { team, strategy }, with strategy
 * empty for the team's own tactics.
 */
export function sidePicker(root, label, value, onChange) {
  const chosen = { team: value?.team || '', strategy: value?.strategy || '' };
  const id = root.id;
  const draw = () => {
    const team = library.teams.find((t) => t.slug === chosen.team);
    if (!team) chosen.team = '';
    if (!library.strategies.includes(chosen.strategy)) chosen.strategy = '';
    const own = team ? tacticsText(team.tactics) : 'choose a team first';
    const owners = library.teams.filter((t) => t.slug !== chosen.team && t.tactics.source !== 'baseline' && t.tactics.strategy === chosen.strategy);
    root.innerHTML = `
      <label class="section-label" for="${id}-team">${esc(label)}</label>
      <div class="side-picker">
        <select class="sel" id="${id}-team" aria-label="${esc(label)}">
          ${option('', 'Choose a team', chosen.team)}
          ${grouped((t) => option(t.slug, t.name + size(t), chosen.team), 'Your teams')}
        </select>
        <select class="sel" id="${id}-strategy" aria-label="${esc(label)} tactics">
          ${option('', own[0].toUpperCase() + own.slice(1), chosen.strategy)}
          <optgroup label="Play something else">${library.strategies.map((s) => option(s, s, chosen.strategy)).join('')}</optgroup>
        </select>
      </div>
      ${owners.length ? `<div class="field-help">Written for ${esc(owners.map((t) => t.name).join(', '))}. Its roles may not suit these players.</div>` : ''}`;
    root.querySelector(`#${id}-team`).onchange = (event) => { chosen.team = event.target.value; draw(); onChange(); };
    root.querySelector(`#${id}-strategy`).onchange = (event) => { chosen.strategy = event.target.value; draw(); onChange(); };
  };
  draw();
  return {
    read: () => ({ ...chosen }),
    teamIfEmpty(slug) { if (!chosen.team && slug) { chosen.team = slug; draw(); } },
  };
}

/** Text that is missing before a match can start, or ''. */
export function sideProblem(label, { team, strategy }) {
  const found = library.teams.find((t) => t.slug === team);
  if (!found) return `Choose ${label}.`;
  return !strategy && found.tactics.source === 'missing' ? `${found.name}: ${tacticsText(found.tactics)}. Choose other tactics.` : '';
}

/** Options for one select that offers teams and strategies, as in a cup. */
export function entrantOptions(chosen) {
  return `${option('', 'Choose who plays', chosen)}
    ${grouped((t) => option(`team:${t.slug}`, `${t.name}${size(t)}${['team', 'name'].includes(t.tactics.source) ? '' : ` (${tacticsText(t.tactics)})`}`,
      chosen, t.tactics.source === 'missing'), 'Teams, each with its own players')}
    <optgroup label="Strategies, all with the players of the config">${library.strategies.map((s) =>
      option(`strategy:${s}`, s, chosen)).join('')}</optgroup>`;
}

/** 'team:red' to { team: 'red' }. */
export function toEntrant(value) {
  const [kind, name] = value.split(':');
  return { [kind]: name };
}
