// tactics-picks.js: team, formation, style and roles chosen for the next strategy.
// The tactics guide and the "With an LLM" form share them (issue #238).

const KEY = 'ap_tactics_picks';
const EMPTY = { team: '', formations: '', styles: '', roles: [] };

export function picks() {
  try { return { ...EMPTY, ...JSON.parse(localStorage.getItem(KEY)) }; } catch { return { ...EMPTY }; }
}

export function setPicks(changes) {
  try { localStorage.setItem(KEY, JSON.stringify({ ...picks(), ...changes })); } catch { /* private mode */ }
}

export const clearPicks = () => { try { localStorage.removeItem(KEY); } catch { /* private mode */ } };

/** Add a topic of the guide: a team has one formation and one style, but many roles. */
export function pick(group, title) {
  if (group !== 'roles') return setPicks({ [group]: title });
  const { roles } = picks();
  if (!roles.includes(title)) setPicks({ roles: [...roles, title] });
}

/** The request for the model: what was picked, then what was typed. */
export function requestText(typed) {
  const { formations, styles, roles } = picks();
  return [formations && `Formation: ${formations}.`, styles && `Style: ${styles}.`,
    roles.length && `Roles: ${roles.join(', ')}.`, typed.trim()].filter(Boolean).join('\n');
}

let guide = null;
/** Groups of topics from the soccer-tactics skill. */
export async function loadGuide() {
  if (guide) return guide;
  const response = await fetch(`/api/tactics?lang=${Lang.code}`);
  if (!response.ok) throw new Error(`Server returned ${response.status}`);
  guide = (await response.json()).groups;
  return guide;
}
