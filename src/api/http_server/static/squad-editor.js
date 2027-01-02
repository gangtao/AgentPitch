// squad-editor.js — the squad part of the team editor: a list of players on
// the left, all attributes of the selected one on the right.
//
// A blank attribute is legal and means "follow another one"; the editor shows
// the value the engine will use, dimmed. Mirrors ROLE_DEFAULTS and
// ROLE_HEIGHT_CM in src/foundation/player_attribute.py and the fallbacks in
// src/core/game_state_manager.py (checked by test_squad_editor.py).

const ROLE_DEFAULTS = {
  "GK": {"speed": 8, "skill": 10, "strength": 8, "save": 16, "discipline": 14, "dribbling": 4},
  "DEF": {"speed": 12, "skill": 8, "strength": 16, "save": 0, "discipline": 16, "dribbling": 6},
  "MID": {"speed": 14, "skill": 16, "strength": 10, "save": 0, "discipline": 14, "dribbling": 12},
  "FWD": {"speed": 16, "skill": 14, "strength": 14, "save": 0, "discipline": 10, "dribbling": 16}
};
const ROLE_HEIGHT_CM = {"GK": 188, "DEF": 184, "MID": 179, "FWD": 181};

const ROLES = ['GK', 'DEF', 'MID', 'FWD'];

// key (its name and help are texts), what a blank one follows
export const GROUPS = [
  ['technical', [
    ['save', 'role'],
    ['skill', 'role'],
    ['passing', 'skill'],
    ['shooting', 'skill'],
    ['dribbling', 'role'],
    ['heading', 'skill'],
    ['penalty', 'shooting'],
  ]],
  ['physical', [
    ['speed', 'role'],
    ['stamina', '10'],
    ['strength', 'role'],
    ['jumping', 'strength'],
    ['height_cm', 'height'],
  ]],
  ['mental', [
    ['vision', 'passing'],
    ['decisions', 'skill'],
    ['composure', 'both'],
    ['anticipation', 'skill'],
    ['off_ball', 'skill'],
    ['positioning', 'discipline'],
    ['discipline', 'role'],
    ['teamwork', '13'],
    ['temperament', 'discipline'],
    ['offensive', '10'],
    ['flair', 'dribbling'],
  ]],
];

// How he is drawn in the 3D view; blank is up to chance. Mirrors PlayerLook in src/foundation/config_models.py.
export const LOOKS = {
  skin: [1, 2, 3, 4, 5, 6],
  hair: ['black', 'dark_brown', 'brown', 'blond', 'red', 'grey', 'none'],
  beard: [true, false],
  build: ['slim', 'normal', 'strong'],
};

// The foot he kicks with decides which way he curls a ball; blank is the right one.
export const FEET = ['right', 'left', 'both'];

export const ATTRIBUTES = GROUPS.flatMap(([, rows]) => rows.map(([key]) => key));

/** The value the engine uses for a blank attribute. */
export function followed(p, key) {
  const v = (k) => effective(p, k);
  switch (key) {
    case 'passing': case 'shooting': case 'heading':
    case 'decisions': case 'anticipation': case 'off_ball': return v('skill');
    case 'vision': return v('passing');
    case 'composure': return Math.floor((v('skill') + v('discipline') + 1) / 2);
    case 'positioning': case 'temperament': return v('discipline');
    case 'teamwork': return 13;
    case 'flair': return v('dribbling');
    case 'penalty': return v('shooting');
    case 'jumping': return v('strength');
    case 'stamina': case 'offensive': return 10;
    case 'height_cm': return ROLE_HEIGHT_CM[p.role];
    default: return ROLE_DEFAULTS[p.role][key];
  }
}

const isSet = (p, key) => p[key] !== undefined && p[key] !== null && p[key] !== '';
export const effective = (p, key) => (isSet(p, key) ? p[key] : followed(p, key));

const range = (key) => (key === 'height_cm' ? [150, 215] : [key === 'save' ? 0 : 1, 20]);
const shown = (p, key) => key !== 'save' || p.role === 'GK';

export function average(p, rows) {
  const keys = p.role === 'GK' && rows === GROUPS[0][1] ? ['save', 'skill', 'passing']
    : rows.map(([key]) => key).filter((k) => !['save', 'height_cm', 'penalty'].includes(k));
  return Math.round(keys.reduce((sum, k) => sum + effective(p, k), 0) / keys.length);
}

export const grade = (value) => (value >= 16 ? 'top' : value >= 12 ? 'good' : value >= 8 ? 'mid' : 'low');
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

/** A shirt, 64 wide and 60 high, and the colour of the number on it. */
export const SHIRT = 'M22 4 6 12 1 27l11 4 1-4v31h38V27l1 4 11-4-5-15L42 4c-2 5-6 7-10 7S24 9 22 4Z';
export function shirtInk(color) {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16));
  return 0.299 * r + 0.587 * g + 0.114 * b > 150 ? '#11161b' : '#ffffff';
}

/**
 * Mounts the editor in `root`. `team` is edited in place ({players, bench,
 * color}); `onChange` runs after every edit.
 *
 * `only` shows one half of it: 'list' or 'player', who is `selected`. The page then opens players itself:
 * `onSelect` gets { list, i }, or null for the whole squad after a removal. `knownAs` is the name of the team
 * that its translations go by, while it is being renamed.
 */
export function mountSquad(root, team, { minPlayers, maxPlayers, maxBench, onChange, only = '', selected = { list: 'players', i: 0 }, onSelect, knownAs = () => team.name }) {
  const listOf = (name) => (name === 'players' ? team.players : (team.bench || (team.bench = [])));
  const current = () => listOf(selected.list)[selected.i];

  root.innerHTML = `
    <div class="squad ${only && `only-${only}`}">
      <div class="squad-list">
        <div class="squad-scroll"></div>
      </div>
      <div class="squad-player"></div>
    </div>`;
  const scroll = root.querySelector('.squad-scroll');
  const panel = root.querySelector('.squad-player');

  // Without a number of his own a player wears his place in the squad.
  const numberOf = (list, i) => listOf(list)[i].number || i + 1 + (list === 'bench' ? team.players.length : 0);

  // ── List ────────────────────────────────────────────────────────
  function rowHtml(p, list, i) {
    const active = only !== 'list' && selected.list === list && selected.i === i;
    return `
      <button type="button" class="squad-row${active ? ' is-active' : ''}" data-list="${list}" data-i="${i}" aria-pressed="${active}">
        <span class="squad-number${p.number ? '' : ' is-auto'}">${numberOf(list, i)}</span>
        <span class="squad-name">${esc(p.name ? Lang.player(p.name, knownAs()) : tr('squad.no_name'))}</span>
        <span class="squad-role role-${p.role}">${tr(`squad.role_short.${p.role}`)}</span>
        ${GROUPS.map(([, rows]) => { const v = average(p, rows); return `<span class="squad-avg grade-${grade(v)}">${v}</span>`; }).join('')}
      </button>`;
  }

  function renderList() {
    const keepers = team.players.filter((p) => p.role === 'GK').length;
    const bench = team.bench || [];
    const top = scroll.scrollTop;
    scroll.innerHTML = `
      <div class="squad-head">
        <span class="squad-title">${tr('squad.starting')} <b>${team.players.length}</b></span>
        ${GROUPS.map(([name]) => `<abbr title="${tr('squad.average', { group: tr(`squad.group.${name}`) })}">${tr(`squad.group_short.${name}`)}</abbr>`).join('')}
      </div>
      ${keepers === 1 ? '' : `<p class="squad-warning">${keepers ? tr('squad.many_keepers', { n: keepers }) : tr('squad.no_keeper')}</p>`}
      ${team.players.map((p, i) => rowHtml(p, 'players', i)).join('')}
      <button type="button" class="btn btn-sm squad-add" data-add="players" ${team.players.length >= maxPlayers ? 'disabled' : ''}>${tr('squad.add_player')}</button>
      <div class="squad-head"><span class="squad-title">${tr('squad.bench')} <b>${bench.length}</b></span></div>
      ${bench.length ? '' : `<p class="squad-empty">${tr('squad.no_bench')}</p>`}
      ${bench.map((p, i) => rowHtml(p, 'bench', i)).join('')}
      <button type="button" class="btn btn-sm squad-add" data-add="bench" ${bench.length >= maxBench ? 'disabled' : ''}>${tr('squad.add_substitute')}</button>`;
    scroll.scrollTop = top;
  }

  function select(list, i) {
    if (onSelect) return onSelect({ list, i });
    selected = { list, i };
    renderList();
    renderPlayer();
  }

  scroll.addEventListener('click', (e) => {
    const row = e.target.closest('.squad-row');
    if (row) {
      select(row.dataset.list, +row.dataset.i);
      if (onSelect) return;
      scroll.querySelector('.squad-row.is-active')?.focus();
      return;
    }
    const add = e.target.closest('[data-add]');
    if (!add) return;
    const list = add.dataset.add;
    const n = team.players.length + (team.bench || []).length + 1;
    listOf(list).push({ role: list === 'players' ? 'DEF' : 'MID', name: tr('squad.player_n', { n }) });
    onChange();
    select(list, listOf(list).length - 1);
    scroll.querySelector('.squad-row.is-active')?.scrollIntoView({ block: 'nearest' });
  });

  // Arrow keys walk through the squad.
  scroll.addEventListener('keydown', (e) => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    const rows = [...scroll.querySelectorAll('.squad-row')];
    const next = rows[rows.indexOf(document.activeElement) + (e.key === 'ArrowDown' ? 1 : -1)];
    if (!next || !rows.includes(document.activeElement)) return;
    e.preventDefault();
    if (only) next.focus(); else next.click();
  });

  // ── Selected player ─────────────────────────────────────────────
  function attributeHtml(p, [key]) {
    const label = tr(`squad.${key}`);
    const [min, max] = range(key);
    return `
      <div class="attr" data-key="${key}">
        <label class="attr-label" for="attr-${key}">${label}</label>
        <input class="attr-bar" type="range" min="${min}" max="${max}" tabindex="-1" aria-label="${tr('squad.slider', { name: label })}">
        <input class="attr-value" id="attr-${key}" type="number" min="${min}" max="${max}" step="1" inputmode="numeric">
        <button type="button" class="attr-clear" title="${tr('squad.clear')}" aria-label="${tr('squad.clear_one', { name: label })}">×</button>
      </div>`;
  }

  function lookHtml(p, key) {
    const chosen = (p.look || {})[key];
    return `
      <div class="attr attr-look" data-look="${key}">
        <label class="attr-label" for="look-${key}">${tr(`squad.look.${key}`)}</label>
        <select class="ipt" id="look-${key}">
          <option value="">${tr('squad.look.chance')}</option>
          ${LOOKS[key].map((v, i) => `<option value="${i}" ${v === chosen ? 'selected' : ''}>${tr(`squad.look.${key}.${v}`)}</option>`).join('')}
        </select>
      </div>`;
  }

  function paintAttributes() {
    const p = current();
    panel.querySelectorAll('.attr[data-key]').forEach((row) => {
      const key = row.dataset.key;
      const set = isSet(p, key);
      const value = effective(p, key);
      const [min, max] = range(key);
      const bar = row.querySelector('.attr-bar');
      const box = row.querySelector('.attr-value');
      row.classList.toggle('is-blank', !set);
      row.className = row.className.replace(/ ?grade-\w+/, '') + ` grade-${key === 'height_cm' ? 'mid' : grade(value)}`;
      bar.value = value;
      const from = key === 'height_cm' ? min : 0;
      bar.style.setProperty('--fill', `${(100 * (Math.min(max, Math.max(min, value)) - from)) / (max - from)}%`);
      box.placeholder = value;
      if (document.activeElement !== box) box.value = set ? p[key] : '';
      row.querySelector('.attr-clear').disabled = !set;
    });
  }

  function renderPlayer() {
    const p = current();
    const list = listOf(selected.list);
    const keep = selected.list === 'players' && list.length <= minPlayers;
    panel.innerHTML = `
      <div class="player-head">
        <svg class="player-shirt" viewBox="0 0 64 60" aria-hidden="true">
          <path d="${SHIRT}"/>
          <text x="32" y="42" text-anchor="middle"></text>
        </svg>
        <label class="player-field player-field-name">${tr('strategies.name')}<input class="ipt" data-f="name" maxlength="64" value="${esc(p.name)}"></label>
        <label class="player-field player-field-number">${tr('tactic.number_label')}<input class="ipt" data-f="number" type="number" min="0" max="99" value="${esc(p.number || '')}" placeholder="${selected.i + 1 + (selected.list === 'bench' ? team.players.length : 0)}"></label>
        <label class="player-field" title="${tr('squad.foot.help')}">${tr('squad.foot')}<select class="ipt" data-f="foot">${FEET.map((foot) => `<option value="${foot}" ${(p.foot || 'right') === foot ? 'selected' : ''}>${tr(`squad.foot.${foot}`)}</option>`).join('')}</select></label>
        <fieldset class="player-field player-roles"><legend>${tr('squad.position')}</legend>
          <div>${ROLES.map((role) => `<label title="${tr(`squad.role.${role}`)}"><input type="radio" name="squad-role" value="${role}" ${p.role === role ? 'checked' : ''}><span>${tr(`squad.role_short.${role}`)}</span></label>`).join('')}</div>
        </fieldset>
        <button type="button" class="btn btn-danger btn-sm player-remove" ${keep ? `disabled title="${tr('squad.minimum', { n: minPlayers })}"` : ''}>${tr('common.remove')}</button>
      </div>
      <div class="player-groups">
        ${GROUPS.map(([name, rows]) => `
          <section class="player-group">
            <h3>${tr(`squad.group.${name}`)}</h3>
            ${rows.filter(([key]) => shown(p, key)).map((row) => attributeHtml(p, row)).join('')}
          </section>`).join('')}
        <section class="player-group">
          <h3>${tr('squad.group.look')}</h3>
          ${Object.keys(LOOKS).map((key) => lookHtml(p, key)).join('')}
        </section>
      </div>
      <p class="player-hint" aria-live="polite">${tr('squad.hint')}</p>`;
    paintHead();
    paintAttributes();
  }

  function paintHead() {
    const p = current();
    const color = /^#[0-9a-f]{6}$/i.test(team.color || '') ? team.color : '#5b6872';
    const shirt = panel.querySelector('.player-shirt');
    shirt.style.setProperty('--shirt', color);
    shirt.style.setProperty('--shirt-ink', shirtInk(color));
    shirt.classList.toggle('is-auto', !p.number);
    shirt.querySelector('text').textContent = numberOf(selected.list, selected.i);
  }

  function changed() {
    paintAttributes();
    renderList();
    onChange();
  }

  panel.addEventListener('input', (e) => {
    const p = current();
    const field = e.target.dataset.f;
    if (field === 'name') p.name = e.target.value;
    else if (field === 'number') {
      if (e.target.value === '') delete p.number; else p.number = Math.max(0, Math.min(99, parseInt(e.target.value, 10) || 0));
      paintHead();
    } else if (field === 'foot') {
      if (e.target.value === 'right') delete p.foot; else p.foot = e.target.value;
    } else if (e.target.name === 'squad-role') {
      p.role = e.target.value;
      if (p.role !== 'GK') delete p.save;
      renderPlayer();
      panel.querySelector('[name=squad-role]:checked').focus();
    } else if (e.target.closest('[data-look]')) {
      const key = e.target.closest('[data-look]').dataset.look;
      const look = { ...p.look, [key]: LOOKS[key][e.target.value] };
      if (e.target.value === '') delete look[key];
      if (Object.keys(look).length) p.look = look; else delete p.look;
    } else {
      const key = e.target.closest('.attr')?.dataset.key;
      if (!key) return;
      const value = parseInt(e.target.value, 10);
      if (Number.isNaN(value)) delete p[key];
      else p[key] = value;
    }
    changed();
  });

  // Out-of-range numbers are corrected when the field is left, not while typing ("1" on the way to "185").
  panel.addEventListener('change', (e) => {
    if (!e.target.classList.contains('attr-value')) return;
    const p = current();
    const key = e.target.closest('.attr').dataset.key;
    if (!isSet(p, key)) return;
    const [min, max] = range(key);
    p[key] = Math.max(min, Math.min(max, p[key]));
    e.target.value = p[key];
    changed();
  });

  panel.addEventListener('click', (e) => {
    const clear = e.target.closest('.attr-clear');
    if (clear) {
      const row = clear.closest('.attr');
      delete current()[row.dataset.key];
      row.querySelector('.attr-value').value = '';
      changed();
      row.querySelector('.attr-value').focus();
    } else if (e.target.closest('.player-remove')) {
      const list = listOf(selected.list);
      list.splice(selected.i, 1);
      if (onSelect) { onChange(); onSelect(null); return; }
      if (!list.length) selected = { list: 'players', i: team.players.length - 1 };
      else selected.i = Math.min(selected.i, list.length - 1);
      renderPlayer();
      renderList();
      onChange();
    }
  });

  const explain = (e) => {
    const hint = panel.querySelector('.player-hint');
    if (hint && e.target.closest?.('[data-look]')) hint.textContent = tr('squad.look.help');
    const key = e.target.closest?.('.attr')?.dataset.key;
    if (!key || !hint) return;
    const [, follows] = GROUPS.flatMap(([, rows]) => rows).find(([k]) => k === key);
    const source = /^\d+$/.test(follows) ? follows : ['role', 'height', 'both'].includes(follows) ? tr(`squad.blank.${follows}`) : tr('squad.blank.same', { name: tr(`squad.${follows}`) });
    hint.innerHTML = `<b>${tr(`squad.${key}`)}</b> ${tr(`squad.${key}.help`)} <span>${tr('squad.blank', { source })}</span>`;
  };
  panel.addEventListener('focusin', explain);
  panel.addEventListener('mouseover', explain);

  renderList();
  renderPlayer();
  return { repaint: paintHead };
}
