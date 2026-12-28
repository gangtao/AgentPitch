// tactic-form.js — a described tactic as a form (issue #293).
//
// The text of the description stays the one truth: the form reads it from the
// editor's textarea and writes every choice back into it. The server knows the
// settings (/api/tactics/settings) and turns choices into text and back
// (/api/tactics/check), so nothing about tactics is written down here.

import { esc } from './list-row.js';

const DEPTH = { GK: 0.04, CB: 0.19, FB: 0.25, WB: 0.36, DM: 0.39, CM: 0.5, WM: 0.55, AM: 0.65, WG: 0.76, ST: 0.87 };
const words = (id) => String(id).replaceAll('_', ' ');
const capital = (text) => text.charAt(0).toUpperCase() + text.slice(1);
const post = (body) => fetch('/api/tactics/check', {
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
}).then((r) => r.json());

let catalog = null;
let form = null;      // { box, textarea, data, place, change, problem }

/** Show the form for the description in `textarea`; false if the text has to be repaired by hand first. */
export async function mountTacticForm(box, textarea) {
  catalog ??= await fetch('/api/tactics/settings').then((r) => r.json());
  const read = await post({ source: textarea.value });
  form = { box, textarea, data: read.tactic || {}, place: null, change: null, problem: read.problem };
  draw();
  return !read.problem;
}

// ── reading and changing the description ─────────────────────────
/** The part that is being edited: the whole match, or one change during it. */
const part = () => (form.change === null ? form.data : form.data.changes[form.change]);
const styleOf = () => catalog.styles[part().style || form.data.style || 'balanced'] || {};
const places = () => catalog.formations[form.data.formation] || null;

function usualOf(table, id) { return catalog[table].find((s) => s.id === id).usual; }

/** What a team setting is when this part says nothing about it. */
function teamBefore(id) {
  const base = form.change === null ? undefined : form.data.team?.[id];
  return base ?? styleOf()[id] ?? usualOf('team', id);
}

function groupsOf(line) {
  return Object.entries(catalog.groups).filter(([, lines]) => lines.includes(line)).sort((a, b) => b[1].length - a[1].length).map(([name]) => name);
}

function roleOf(place) { return part().players?.[place]?.role ?? form.data.players?.[place]?.role; }

/** What a player setting is when this part says nothing about it, and who says so. */
function playerBefore(place, id) {
  const { line } = places().find((p) => p.place === place);
  const own = form.change === null ? undefined : form.data.players?.[place]?.[id];
  if (own) return { value: own, from: 'the whole match' };
  const role = roleOf(place);
  if (role && catalog.roles[role]?.settings[id]) return { value: catalog.roles[role].settings[id], from: words(role) };
  for (const group of groupsOf(line).reverse()) {
    const value = form.data.players?.[group]?.[id];
    if (value) return { value, from: words(group) };
  }
  return { value: usualOf('player', id), from: '' };
}

/** Set `key` in `parent[name]`; null removes it, and the empty rest with it. */
function put(parent, name, key, value) {
  const target = { ...(parent[name] || {}) };
  if (value === null || value === undefined || value === '' || (Array.isArray(value) && !value.length)) delete target[key];
  else target[key] = value;
  if (Object.keys(target).length) parent[name] = target; else delete parent[name];
}

function setPlayer(place, key, value) {
  const target = part();
  target.players = { ...(target.players || {}) };
  put(target.players, place, key, value);
  if (!Object.keys(target.players).length) delete target.players;
}

/** Write the description back into the textarea. */
async function changed() {
  draw();
  const mine = form;
  const written = await post({ tactic: form.data });
  if (form !== mine) return;
  form.problem = written.problem;
  form.textarea.value = written.source;
  form.textarea.dispatchEvent(new Event('input', { bubbles: true }));
  drawProblem();
}

// ── drawing ──────────────────────────────────────────────────────
const select = (id, label, options, value, none) => `
  <label class="tactic-field"><span>${label}</span>
    <select class="sel" data-field="${id}">
      ${none === undefined ? '' : `<option value="">${esc(none)}</option>`}
      ${options.map((o) => `<option value="${esc(o)}"${o === value ? ' selected' : ''}>${esc(capital(words(o)))}</option>`).join('')}
    </select></label>`;

function pitch() {
  const list = places();
  if (!list) return '<p class="tactic-note">Without a formation the roles in the squad decide who plays where. Choose one to give players their own settings.</p>';
  const W = 320, H = 420;
  const men = list.map(({ place, line, side }) => {
    const x = W * (0.5 - side), y = H * (0.97 - 0.92 * DEPTH[line]);
    const role = roleOf(place);
    const own = Object.keys(form.data.players?.[place] || {}).length || (form.change !== null && Object.keys(part().players?.[place] || {}).length);
    return `<g class="man${form.place === place ? ' chosen' : ''}${own ? ' own' : ''}" data-place="${place}" role="button" tabindex="0"
               aria-label="${place}${role ? `, ${words(role)}` : ''}" aria-pressed="${form.place === place}" transform="translate(${x} ${y})">
      <circle r="15"/><text class="place" y="4">${place}</text><text class="role" y="28">${esc(role ? words(role) : '')}</text></g>`;
  }).join('');
  return `<svg class="tactic-pitch" viewBox="0 0 ${W} ${H}" role="group" aria-label="The team, attacking upwards">
    <rect width="${W}" height="${H}" class="grass"/>
    <g class="lines"><rect x="6" y="6" width="${W - 12}" height="${H - 12}"/><path d="M6 ${H / 2}H${W - 6}"/><circle cx="${W / 2}" cy="${H / 2}" r="34"/>
      <rect x="${W * 0.22}" y="6" width="${W * 0.56}" height="58"/><rect x="${W * 0.22}" y="${H - 64}" width="${W * 0.56}" height="58"/></g>
    ${men}</svg>`;
}

function settingRows(table, valueOf, beforeOf, fits = () => true) {
  const list = catalog[table].filter(fits);
  const groups = [...new Set(list.map((s) => s.group))];
  return groups.map((group) => `
    <fieldset class="tactic-group"><legend>${esc(group)}</legend>
      ${list.filter((s) => s.group === group).map((s) => {
        const own = valueOf(s.id), before = beforeOf(s.id);
        return `<div class="tactic-setting">
          <div class="tactic-label"><b>${esc(s.label)}</b><span>${esc(s.help)}${before.from && !own ? ` <em>From ${esc(before.from)}.</em>` : ''}</span></div>
          <div class="seg" role="group" aria-label="${esc(s.label)}">
            ${s.options.map((o) => `<button type="button" data-set="${s.id}" data-option="${o}" aria-pressed="${o === (own || before.value)}"
              class="${o === own ? 'on' : !own && o === before.value ? 'inherited' : ''}">${esc(words(o))}</button>`).join('')}
          </div></div>`;
      }).join('')}
    </fieldset>`).join('');
}

function teamPanel() {
  const own = part().team || {};
  const code = form.data.code ? [...form.data.code.matchAll(/^def (\w+)/gm)].map((m) => m[1]).filter((n) => catalog.hooks[n]) : [];
  return `<h3>${form.change === null ? 'The team' : 'The team from then on'}</h3>
    ${settingRows('team', (id) => own[id], (id) => ({ value: teamBefore(id), from: form.change !== null && form.data.team?.[id] ? 'the whole match' : styleOf()[id] ? `the style ${words(part().style || form.data.style)}` : '' }))}
    ${code.length ? `<p class="tactic-note">This tactic has its own code for: ${code.map((c) => esc(words(c))).join(', ')}. See Text.</p>` : ''}`;
}

const PHASES = { with_ball: 'With the ball', without_ball: 'Without the ball' };
const TAKES = { corners: 'corners', free_kicks: 'free kicks near their goal', penalties: 'penalties' };
const takers = (id) => [form.data.takers?.[id] || []].flat();

function setTaker(id, next) {
  form.data.takers = { ...form.data.takers, [id]: next };
  if (!next.length) delete form.data.takers[id];
  if (!Object.keys(form.data.takers).length) delete form.data.takers;
}

function playerPanel() {
  const { place } = form;
  const { line } = places().find((p) => p.place === place);
  const own = part().players?.[place] || {};
  const base = form.change === null ? {} : form.data.players?.[place] || {};
  const roles = Object.keys(catalog.roles).filter((r) => catalog.roles[r].lines.includes(line));
  const others = places().map((p) => p.place).filter((p) => p !== place && p !== 'GK');
  const looks = [own.look_for ?? base.look_for ?? []].flat();
  const mark = own.mark ?? base.mark ?? '';
  const hubs = [form.data.playmakers || []].flat();
  return `<h3>${place} <button type="button" class="btn btn-sm" data-act="team">Back to the team</button></h3>
    <div class="tactic-fields">
      ${select('role', 'Role', roles, own.role ?? base.role ?? '', 'No special role')}
      <label class="tactic-field"><span>Marks</span>
        <select class="sel" data-field="mark">
          <option value="">Whoever is in his zone</option>
          ${Object.entries(catalog.opponents).map(([id, help]) => `<option value="${id}"${mark === id ? ' selected' : ''}>${esc(capital(help))}</option>`).join('')}
          <option value="number"${typeof mark === 'number' ? ' selected' : ''}>A shirt number…</option>
        </select></label>
      ${form.change === null ? Object.entries(PHASES).map(([phase, label]) => {
        const shape = line !== 'GK' && catalog.formations[form.data[`formation_${phase}`]];
        return shape ? select(phase, label, shape.map((p) => p.place).filter((p) => p !== 'GK'), own[phase] ?? '', 'The nearest place') : '';
      }).join('') : ''}
      ${typeof mark === 'number' ? `<label class="tactic-field narrow"><span>Number</span><input class="ipt" type="number" min="1" max="99" value="${mark}" data-field="mark-number"></label>` : ''}
    </div>
    ${form.change === null ? `<label class="tactic-field note"><span>Note</span><input class="ipt" data-field="note" maxlength="300" value="${esc(own.note ?? '')}" placeholder="What he is there for. Players do not read it."></label>` : ''}
    <div class="tactic-setting"><div class="tactic-label"><b>Looks for</b><span>Whom he likes to pass to.</span></div>
      <div class="seg wrap" role="group" aria-label="Looks for">${others.map((p) => `<button type="button" data-look="${p}" aria-pressed="${looks.includes(p)}" class="${looks.includes(p) ? 'on' : ''}">${p}</button>`).join('')}</div></div>
    ${form.change === null && line !== 'GK' ? `<label class="tactic-check"><input type="checkbox" data-field="hub"${hubs.includes(place) ? ' checked' : ''}> The game is built through him</label>
    <div class="tactic-takes"><span>Takes our</span>${Object.entries(TAKES).map(([id, name]) => `<label class="tactic-check"><input type="checkbox" data-takes="${id}"${takers(id).includes(place) ? ' checked' : ''}> ${name}</label>`).join('')}</div>` : ''}
    ${settingRows('player', (id) => own[id], (id) => playerBefore(place, id),
    (s) => (s.group === 'Goalkeeper') === (line === 'GK') || (line === 'GK' && ['passing', 'risk'].includes(s.id)))}`;
}

function changeBar() {
  const label = (c) => {
    const w = c.when || {};
    const time = w.from_minute !== undefined ? `from ${w.from_minute}'` : w.to_minute !== undefined ? `to ${w.to_minute}'` : '';
    return [time, w.score && w.score !== 'any' ? words(w.score) : ''].filter(Boolean).join(', ') || 'new';
  };
  const changes = form.data.changes || [];
  return `<div class="tactic-changes"><span class="field-label">When</span><div class="seg wrap" role="group" aria-label="Part of the match">
      <button type="button" data-change="" class="${form.change === null ? 'on' : ''}">Whole match</button>
      ${changes.map((c, i) => `<button type="button" data-change="${i}" class="${form.change === i ? 'on' : ''}">${esc(label(c))}</button>`).join('')}
      ${changes.length < 6 ? '<button type="button" data-act="add-change">+ Change</button>' : ''}</div></div>`;
}

function whenFields() {
  if (form.change === null) return '';
  const w = part().when || {};
  return `<div class="tactic-fields when">
    <label class="tactic-field narrow"><span>From minute</span><input class="ipt" type="number" min="0" max="120" data-when="from_minute" value="${w.from_minute ?? ''}"></label>
    <label class="tactic-field narrow"><span>To minute</span><input class="ipt" type="number" min="0" max="120" data-when="to_minute" value="${w.to_minute ?? ''}"></label>
    <label class="tactic-field"><span>Score</span><select class="sel" data-when="score">${catalog.scores.map((s) => `<option value="${s === 'any' ? '' : s}"${w.score === s ? ' selected' : ''}>${esc(capital(words(s)))}</option>`).join('')}</select></label>
    <button type="button" class="btn btn-sm btn-danger" data-act="drop-change">Remove</button></div>`;
}

function drawProblem() {
  const box = form.box.querySelector('.tactic-problem');
  if (!box) return;
  box.hidden = !form.problem;
  box.textContent = form.problem || '';
}

function draw() {
  const scroll = form.box.querySelector('.tactic-settings')?.scrollTop ?? 0;
  const focus = document.activeElement && form.box.contains(document.activeElement) ? selectorOf(document.activeElement) : null;
  if (form.place && !places()?.some((p) => p.place === form.place)) form.place = null;
  form.box.innerHTML = `<div class="tactic-problem banner err" role="alert" hidden></div>
    <div class="tactic-form">
      <div class="tactic-side">
        <div class="tactic-fields">
          ${form.change === null ? select('formation', 'Formation', Object.keys(catalog.formations), form.data.formation, 'From the squad') : ''}
          ${form.change === null && places() ? select('formation_with_ball', 'With the ball', Object.keys(catalog.formations), form.data.formation_with_ball, 'The same') : ''}
          ${form.change === null && places() ? select('formation_without_ball', 'Without the ball', Object.keys(catalog.formations), form.data.formation_without_ball, 'The same') : ''}
          ${select('style', 'Style', Object.keys(catalog.styles), part().style ?? form.data.style ?? 'balanced')}
        </div>
        ${changeBar()}${whenFields()}
        ${pitch()}
        <p class="tactic-note">${places() ? 'Choose a player to give him a role and settings of his own.' : ''}</p>
      </div>
      <div class="tactic-settings">${form.place ? playerPanel() : teamPanel()}</div>
    </div>`;
  drawProblem();
  form.box.querySelector('.tactic-settings').scrollTop = scroll;
  if (focus) form.box.querySelector(focus)?.focus();
  form.box.onclick = clicked;
  form.box.onchange = entered;
  form.box.onkeydown = (event) => {
    if ((event.key === 'Enter' || event.key === ' ') && event.target.closest('.man')) { event.preventDefault(); clicked(event); }
  };
}

function selectorOf(node) {
  const key = ['data-place', 'data-look', 'data-field', 'data-when', 'data-change', 'data-act'].find((a) => node.hasAttribute(a));
  if (key) return `[${key}="${node.getAttribute(key)}"]`;
  return node.dataset.set ? `[data-set="${node.dataset.set}"][data-option="${node.dataset.option}"]` : null;
}

// ── what a click or an entry does ────────────────────────────────
function clicked(event) {
  const man = event.target.closest('.man');
  if (man) { form.place = form.place === man.dataset.place ? null : man.dataset.place; form.box.querySelector('.tactic-settings').scrollTop = 0; return draw(); }
  const button = event.target.closest('button');
  if (!button) return undefined;
  const { set, option, look, change, act } = button.dataset;
  if (set) {
    // the same option again: back to what the level above says
    const now = form.place ? part().players?.[form.place]?.[set] : part().team?.[set];
    const value = now === option ? null : option;
    if (form.place) setPlayer(form.place, set, value); else put(part(), 'team', set, value);
    return changed();
  }
  if (look) {
    const now = [part().players?.[form.place]?.look_for ?? form.data.players?.[form.place]?.look_for ?? []].flat();
    setPlayer(form.place, 'look_for', now.includes(look) ? now.filter((p) => p !== look) : [...now, look]);
    return changed();
  }
  if (change !== undefined) { form.change = change === '' ? null : Number(change); return draw(); }
  if (act === 'team') { form.place = null; return draw(); }
  if (act === 'add-change') {
    form.data.changes = [...(form.data.changes || []), { when: { from_minute: 75, score: 'losing' } }];
    form.change = form.data.changes.length - 1;
    return changed();
  }
  if (act === 'drop-change') {
    form.data.changes.splice(form.change, 1);
    if (!form.data.changes.length) delete form.data.changes;
    form.change = null;
    return changed();
  }
  return undefined;
}

function entered(event) {
  const { field, when, takes } = event.target.dataset;
  const { value } = event.target;
  if (when) {
    put(part(), 'when', when, value === '' ? null : when === 'score' ? value : Number(value));
    part().when ??= {};
  } else if (takes) {
    const rest = takers(takes).filter((p) => p !== form.place);
    setTaker(takes, event.target.checked ? [...rest, form.place] : rest);
  } else if (field === 'hub') {
    const hubs = [form.data.playmakers || []].flat();
    const next = event.target.checked ? [...hubs, form.place] : hubs.filter((p) => p !== form.place);
    if (next.length) form.data.playmakers = next; else delete form.data.playmakers;
  } else if (['role', 'note', 'with_ball', 'without_ball'].includes(field)) setPlayer(form.place, field, value);
  else if (field === 'mark') setPlayer(form.place, 'mark', value === 'number' ? 9 : value);
  else if (field === 'mark-number') setPlayer(form.place, 'mark', Math.min(99, Math.max(1, Number(value) || 9)));
  else if (field === 'formation') changeFormation(value);
  else if (field === 'formation_with_ball' || field === 'formation_without_ball') changeShape(field, value);
  else if (field) { if (value) part()[field] = value; else delete part()[field]; }
  return changed();
}

/** Another shape for one phase: places that it does not have are forgotten. */
function changeShape(field, name) {
  if (name) form.data[field] = name; else delete form.data[field];
  const phase = field.replace('formation_', '');
  const there = new Set((catalog.formations[name] || []).map((p) => p.place));
  for (const place of Object.keys(form.data.players || {})) {
    if (form.data.players[place][phase] && !there.has(form.data.players[place][phase])) setPlayer(place, phase, null);
  }
}

/** Another formation: whoever has no place in it any more loses his settings. */
function changeFormation(name) {
  if (name) form.data.formation = name; else { delete form.data.formation; delete form.data.formation_with_ball; delete form.data.formation_without_ball; }
  const left = new Set((places() || []).map((p) => p.place));
  const keep = (name_) => left.has(name_) || name_ in catalog.groups;
  for (const target of [form.data, ...(form.data.changes || [])]) {
    if (!target.players) continue;
    target.players = Object.fromEntries(Object.entries(target.players).filter(([p]) => keep(p)).map(([p, entry]) => {
      const line = places()?.find((x) => x.place === p)?.line;
      const fits = !entry.role || !line || catalog.roles[entry.role]?.lines.includes(line);
      const looks = entry.look_for && [entry.look_for].flat().filter((x) => left.has(x));
      return [p, { ...entry, ...(fits ? {} : { role: undefined }), ...(looks ? { look_for: looks } : {}) }];
    }));
  }
  if (form.data.playmakers) form.data.playmakers = [form.data.playmakers].flat().filter((p) => left.has(p));
  for (const id of Object.keys(form.data.takers || {})) setTaker(id, takers(id).filter((p) => left.has(p)));
}
