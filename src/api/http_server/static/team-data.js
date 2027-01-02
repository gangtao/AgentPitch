// team-data.js: teams and players as the team pages show them, one shape for all of them.
// Pure functions: what the server knows (/api/browse, /api/tactics/settings) goes in, and the page that
// edits a team puts its draft in, so that everything on it follows at once.
//
//   club    { id, name, label, color, away, pack, changed: ['team', 'strategy'], strategy, kind: 'tactic' | 'code' | 'none',
//             formation, style, description, settings (every team setting), own (those the coach chose), players (place → role,
//             note, …), playmakers, takers, changes, squad, strength: { all, GK, DEF, MID, FWD } }
//   player  { club, index (in the squad, starters first), key, name, label, no, role, cm, slot (his place, null on the bench),
//             line: 'GK' | 'DEF' | 'MID' | 'FWD' where he plays, x and y (0 to 1, from the left, up the pitch),
//             r (a value for each of RATINGS, null: not his job), overall, groups: { technical, physical, mental }, raw (as in the file) }

import { ATTRIBUTES, GROUPS, average, effective } from './squad-editor.js';
import { DEPTH } from './tactic-form.js';

export const RATINGS = ATTRIBUTES.filter((key) => key !== 'height_cm');
export const ROLES = ['GK', 'DEF', 'MID', 'FWD'];
/** Groups of ratings, as in the squad editor: [name, keys]. */
export const RATING_GROUPS = GROUPS.map(([name, rows]) => [name, rows.map(([key]) => key).filter((key) => RATINGS.includes(key))]);

const LINE = { GK: 'GK', CB: 'DEF', FB: 'DEF', WB: 'DEF', DM: 'MID', CM: 'MID', WM: 'MID', AM: 'MID', WG: 'FWD', ST: 'FWD' };
// Where a man of this position is at home; elsewhere the page says so while the team is edited.
const HOME = { GK: ['GK'], DEF: ['CB', 'FB', 'WB', 'DM'], MID: ['DM', 'CM', 'AM', 'WM', 'WG', 'FB', 'WB'], FWD: ['ST', 'WG', 'AM', 'WM'] };
const HEIGHT = { GK: DEPTH.GK, DEF: 0.22, MID: DEPTH.CM, FWD: 0.8 };
// What counts in a place, and how much: a centre-forward need not dribble, a winger need not head. A player counts
// where he is best in his role. Orders players and teams on these pages; matches do not know it.
const COUNTS = {
  GK: [{ save: 6, positioning: 1, composure: 1, decisions: 1, passing: 1 }],
  DEF: [{ positioning: 2, strength: 1.5, heading: 1.5, anticipation: 1.5, speed: 1, decisions: 1, composure: 0.5, passing: 0.5, skill: 0.5 },
    { speed: 2, stamina: 1.5, passing: 1.5, positioning: 1, skill: 1, dribbling: 1, anticipation: 0.5, decisions: 0.5 }],
  MID: [{ positioning: 1.5, anticipation: 1.5, passing: 1.5, decisions: 1, strength: 1, stamina: 1, skill: 0.5, composure: 0.5 },
    { passing: 2, skill: 1.5, vision: 1.5, decisions: 1, dribbling: 1, stamina: 1, off_ball: 0.5, shooting: 0.5 }],
  FWD: [{ speed: 2, dribbling: 2, skill: 1.5, shooting: 1.5, off_ball: 1, passing: 1, vision: 0.5, flair: 0.5 },
    { shooting: 3, off_ball: 2, composure: 2, speed: 1.5, anticipation: 1, strength: 1, heading: 1, skill: 1, dribbling: 0.5, passing: 0.5 }],
};
const sum = (values) => values.reduce((a, b) => a + b, 0);
/** How good a player is, 1 to 20. */
export const overall = (raw) => Math.max(...COUNTS[raw.role].map((place) => sum(Object.entries(place).map(([key, weight]) => effective(raw, key) * weight)) / sum(Object.values(place))));

export const mean = (values) => { const there = values.filter((v) => v !== null && v !== undefined); return there.length ? there.reduce((a, b) => a + b, 0) / there.length : null; };
const rated = (p, key) => (key === 'save' && p.role !== 'GK' ? null : effective(p, key));
export const rating = (player, key) => player.r[RATINGS.indexOf(key)];

/** Where the starters stand: [{ slot, line, x, y }], in the order of the squad. */
function places(team, formation, catalog) {
  const shape = catalog.formations[formation];
  if (shape && shape.length === team.players.length) return shape.map(({ place, line, side }) => ({ slot: place, spot: line, line: LINE[line], x: 0.5 - side, y: DEPTH[line] }));
  // No shape: the roles in the squad decide, the men of a line stand side by side from the left.
  return team.players.map((p, i) => {
    const line = team.players.map((q, n) => (q.role === p.role ? n : -1)).filter((n) => n >= 0), n = line.length;
    return { slot: null, line: p.role, x: n === 1 ? 0.5 : n === 2 ? 0.34 + 0.32 * line.indexOf(i) : 0.14 + (0.72 * line.indexOf(i)) / (n - 1), y: HEIGHT[p.role] };
  });
}

/** The strategy a team plays: its own, one that is called like the team, or the base tactic. */
export const playedBy = (slug, team, strategies) => team.strategy || (slug in strategies ? slug : 'baseline');

/**
 * One club. `tactic` is the description it plays (null: code), by default that of the library; `knownAs` is the name that
 * the translations of its players go by, while the team is being renamed.
 */
export function clubOf(slug, team, { strategies, packs, catalog }, { tactic, knownAs = team.name } = {}) {
  const strategy = playedBy(slug, team, strategies);
  const said = tactic === undefined ? strategies[strategy] : tactic;
  const pack = packs.filter((p) => p.teams.includes(slug)).sort((a, b) => b.teams.length - a.teams.length)[0] || null;
  const changed = (pack?.changed || []).filter((c) => (c.kind === 'team' && c.name === slug) || (c.kind === 'strategy' && c.name === strategy)).map((c) => c.kind).sort().reverse();
  const t = said || {}, style = catalog.styles[t.style] || {}, texts = Lang.strategy(strategy);
  const club = {
    id: slug, name: team.name || slug, label: Lang.team(team.name) || slug, color: team.color || '#5b6872', away: team.away_color || team.color || '#5b6872',
    pack: pack?.id || null, changed, strategy, kind: said ? 'tactic' : strategy in strategies ? 'code' : 'none',
    formation: catalog.formations[t.formation]?.length === team.players.length ? t.formation : null, style: t.style || null, description: texts.description || Lang.text(t.description || ''),
    own: t.team || {}, settings: said ? Object.fromEntries(catalog.team.map((s) => [s.id, t.team?.[s.id] ?? style[s.id] ?? s.usual])) : {},
    players: Object.fromEntries(Object.entries(t.players || {}).map(([place, entry]) => [place, { ...entry, note: texts.notes?.[place] || entry?.note || '' }])),
    playmakers: [t.playmakers || []].flat(), takers: t.takers || {}, changes: t.changes || [],
  };
  const stand = places(team, club.formation, catalog);
  club.squad = [...team.players, ...(team.bench || [])].map((raw, index) => {
    const p = {
      club, index, raw, key: `${slug}/${raw.name || index}`, name: raw.name || '', label: raw.name ? Lang.player(raw.name, knownAs) : tr('squad.no_name'),
      no: raw.number || index + 1, role: raw.role, cm: effective(raw, 'height_cm'), slot: null, line: raw.role, ...stand[index], bench: index >= team.players.length,
      r: RATINGS.map((key) => rated(raw, key)), groups: Object.fromEntries(GROUPS.map(([name, rows]) => [name, average(raw, rows)])),
    };
    p.overall = overall(raw);
    return p;
  });
  const eleven = starters(club), of = (line) => mean(eleven.filter((p) => p.line === line).map((p) => p.overall));
  club.strength = { all: mean(eleven.map((p) => p.overall)), ...Object.fromEntries(ROLES.map((line) => [line, of(line)])) };
  return club;
}

/** Starters whose place in the shape is not one for their position. */
export const misplaced = (club) => club.squad.filter((p) => p.spot && !HOME[p.role].includes(p.spot));
export const starters = (club) => club.squad.filter((p) => !p.bench);
/** Every club that can be shown, by its file name. */
export const allClubs = (data) => new Map(Object.entries(data.teams).filter(([, team]) => team.players?.length).map(([slug, team]) => [slug, clubOf(slug, team, data)]));

/** The teams a club is measured against: those of its pack, or all when it is the user's own. */
export const fieldOf = (club, clubs) => { const all = [...clubs.values()], own = all.filter((c) => club.pack && c.pack === club.pack); return own.length > 1 ? own : all; };

/** What is usual in a position: role → a mean for each of RATINGS. Players without any rating of their own do not count. */
export function usualRatings(clubs) {
  const all = [...clubs.values()].flatMap((c) => c.squad), own = all.filter((p) => RATINGS.some((key) => p.raw[key] !== undefined));
  return Object.fromEntries(ROLES.map((role) => {
    const men = own.some((p) => p.role === role) ? own.filter((p) => p.role === role) : all.filter((p) => p.role === role);
    return [role, RATINGS.map((_, i) => mean(men.map((p) => p.r[i])))];
  }));
}

/** Mean of a rating in the eleven: saving of the goalkeeper, everything else of the others. */
export const levelOf = (club, key) => mean(starters(club).filter((p) => (key === 'save') === (p.role === 'GK')).map((p) => rating(p, key)));

/** What a club does better and worse than the others: [{ key, by, z }], best first. */
export function traits(club, field) {
  return RATINGS.filter((key) => !['penalty', 'offensive'].includes(key)).map((key) => {
    const all = field.map((c) => levelOf(c, key)).filter((v) => v !== null), middle = mean(all), by = levelOf(club, key) - middle;
    return { key, by, z: by / (Math.sqrt(mean(all.map((v) => (v - middle) ** 2))) || 1) };
  }).sort((a, b) => b.z - a.z);
}

/** The three players of the same position, from any team, whose ratings are nearest. */
export function similar(player, clubs) {
  return [...clubs.values()].flatMap((c) => c.squad).filter((p) => p.role === player.role && p.key !== player.key && RATINGS.some((key) => p.raw[key] !== undefined))
    .map((p) => ({ p, far: mean(p.r.map((v, i) => (v === null || player.r[i] === null ? null : (v - player.r[i]) ** 2))) })).sort((a, b) => a.far - b.far).slice(0, 3).map(({ p }) => p);
}

/** Without accents and capitals, for the search. */
const plain = (text) => String(text).normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/ø/gi, 'o').toLowerCase();
function fits(wanted, names) {
  return Math.max(...names.map(plain).map((name) => (name.startsWith(wanted) ? 3 : name.split(/[\s·-]/).some((word) => word.startsWith(wanted)) ? 2 : name.includes(wanted) ? 1 : 0)));
}

/** Clubs and players by name, in both languages: the best first. */
export function search(text, clubs, most = 9) {
  const wanted = plain(text.trim());
  if (!wanted) return [];
  const all = [...clubs.values()];
  return [...all.map((c) => ({ club: c, fit: fits(wanted, [c.name, c.label]), weight: 7 })),
    ...all.flatMap((c) => c.squad).map((p) => ({ club: p.club, player: p, fit: fits(wanted, [p.name, p.label]), weight: p.overall / 3 }))]
    .filter((hit) => hit.fit).sort((a, b) => b.fit * 10 + b.weight - a.fit * 10 - a.weight).slice(0, most);
}
