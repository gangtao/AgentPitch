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

const ROLES = [['GK', 'Goalkeeper'], ['DEF', 'Defender'], ['MID', 'Midfielder'], ['FWD', 'Forward']];

// key, label, what it does, what a blank one follows
const GROUPS = [
  ['Technical', [
    ['save', 'Saving', 'Reach and reliability of the goalkeeper.', 'role'],
    ['skill', 'Technique', 'Ball control, tackling and everything without a rating of its own.', 'role'],
    ['passing', 'Passing', 'Accuracy of passes, crosses and clearances.', 'skill'],
    ['shooting', 'Shooting', 'Accuracy of shots.', 'skill'],
    ['dribbling', 'Dribbling', 'Getting past an opponent with the ball.', 'role'],
    ['heading', 'Heading', 'Accuracy of headers.', 'skill'],
    ['penalty', 'Penalties', 'Converting penalty kicks.', 'shooting'],
  ]],
  ['Physical', [
    ['speed', 'Speed', 'Top speed.', 'role'],
    ['stamina', 'Stamina', 'How long he keeps his strength and can sprint.', '10'],
    ['strength', 'Strength', 'Holding off opponents and winning duels.', 'role'],
    ['jumping', 'Jumping', 'How high he gets for a header.', 'strength'],
    ['height_cm', 'Height', 'In centimetres.', 'average for his position'],
  ]],
  ['Mental', [
    ['vision', 'Vision', 'Sees passes into space that others miss.', 'passing'],
    ['decisions', 'Decisions', 'Picks the best of his options.', 'technique'],
    ['composure', 'Composure', 'Stays accurate with an opponent close to him.', 'between technique and discipline'],
    ['anticipation', 'Anticipation', 'Reacts early to passes and loose balls.', 'technique'],
    ['off_ball', 'Off the ball', 'Runs, support and timing without the ball.', 'technique'],
    ['positioning', 'Positioning', 'Marking and cover.', 'discipline'],
    ['discipline', 'Discipline', 'Keeps his place in the formation.', 'role'],
    ['offensive', 'Aggression', 'Wins more tackles, and commits more fouls.', '10'],
    ['flair', 'Flair', 'Now and then does what nobody expects, and it comes off.', 'dribbling'],
  ]],
];

export const ATTRIBUTES = GROUPS.flatMap(([, rows]) => rows.map(([key]) => key));

/** The value the engine uses for a blank attribute. */
export function followed(p, key) {
  const v = (k) => effective(p, k);
  switch (key) {
    case 'passing': case 'shooting': case 'heading':
    case 'decisions': case 'anticipation': case 'off_ball': return v('skill');
    case 'vision': return v('passing');
    case 'composure': return Math.floor((v('skill') + v('discipline') + 1) / 2);
    case 'positioning': return v('discipline');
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

function average(p, rows) {
  const keys = p.role === 'GK' && rows === GROUPS[0][1] ? ['save', 'skill', 'passing']
    : rows.map(([key]) => key).filter((k) => !['save', 'height_cm', 'penalty'].includes(k));
  return Math.round(keys.reduce((sum, k) => sum + effective(p, k), 0) / keys.length);
}

const grade = (value) => (value >= 16 ? 'top' : value >= 12 ? 'good' : value >= 8 ? 'mid' : 'low');
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

const HINT = 'Dimmed values are blank: they follow another attribute until you set them.';

/**
 * Mounts the editor in `root`. `team` is edited in place ({players, bench,
 * color}); `onChange` runs after every edit.
 */
export function mountSquad(root, team, { minPlayers, maxPlayers, maxBench, onChange }) {
  let selected = { list: 'players', i: 0 };
  const listOf = (name) => (name === 'players' ? team.players : (team.bench || (team.bench = [])));
  const current = () => listOf(selected.list)[selected.i];

  root.innerHTML = `
    <div class="squad">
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
    const active = selected.list === list && selected.i === i;
    return `
      <button type="button" class="squad-row${active ? ' is-active' : ''}" data-list="${list}" data-i="${i}" aria-pressed="${active}">
        <span class="squad-number${p.number ? '' : ' is-auto'}">${numberOf(list, i)}</span>
        <span class="squad-name">${esc(p.name || 'No name')}</span>
        <span class="squad-role role-${p.role}">${p.role}</span>
        ${GROUPS.map(([, rows]) => { const v = average(p, rows); return `<span class="squad-avg grade-${grade(v)}">${v}</span>`; }).join('')}
      </button>`;
  }

  function renderList() {
    const keepers = team.players.filter((p) => p.role === 'GK').length;
    const bench = team.bench || [];
    const top = scroll.scrollTop;
    scroll.innerHTML = `
      <div class="squad-head">
        <span class="squad-title">Starting players <b>${team.players.length}</b></span>
        ${GROUPS.map(([name]) => `<abbr title="${name}, average">${name.slice(0, 3)}</abbr>`).join('')}
      </div>
      ${keepers === 1 ? '' : `<p class="squad-warning">${keepers ? `${keepers} goalkeepers: a team needs exactly one. Change the position of the others.` : 'No goalkeeper: give one player that position.'}</p>`}
      ${team.players.map((p, i) => rowHtml(p, 'players', i)).join('')}
      <button type="button" class="btn btn-sm squad-add" data-add="players" ${team.players.length >= maxPlayers ? 'disabled' : ''}>+ Add player</button>
      <div class="squad-head"><span class="squad-title">Bench <b>${bench.length}</b></span></div>
      ${bench.length ? '' : '<p class="squad-empty">No substitutes: the team makes no changes during a match.</p>'}
      ${bench.map((p, i) => rowHtml(p, 'bench', i)).join('')}
      <button type="button" class="btn btn-sm squad-add" data-add="bench" ${bench.length >= maxBench ? 'disabled' : ''}>+ Add substitute</button>`;
    scroll.scrollTop = top;
  }

  function select(list, i) {
    selected = { list, i };
    renderList();
    renderPlayer();
  }

  scroll.addEventListener('click', (e) => {
    const row = e.target.closest('.squad-row');
    if (row) {
      select(row.dataset.list, +row.dataset.i);
      scroll.querySelector('.squad-row.is-active')?.focus();
      return;
    }
    const add = e.target.closest('[data-add]');
    if (!add) return;
    const list = add.dataset.add;
    const n = team.players.length + (team.bench || []).length + 1;
    listOf(list).push({ role: list === 'players' ? 'DEF' : 'MID', name: `Player ${n}` });
    select(list, listOf(list).length - 1);
    scroll.querySelector('.squad-row.is-active')?.scrollIntoView({ block: 'nearest' });
    onChange();
  });

  // Arrow keys walk through the squad.
  scroll.addEventListener('keydown', (e) => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    const rows = [...scroll.querySelectorAll('.squad-row')];
    const next = rows[rows.indexOf(document.activeElement) + (e.key === 'ArrowDown' ? 1 : -1)];
    if (!next || !rows.includes(document.activeElement)) return;
    e.preventDefault();
    next.click();
  });

  // ── Selected player ─────────────────────────────────────────────
  function attributeHtml(p, [key, label]) {
    const [min, max] = range(key);
    return `
      <div class="attr" data-key="${key}">
        <label class="attr-label" for="attr-${key}">${label}</label>
        <input class="attr-bar" type="range" min="${min}" max="${max}" tabindex="-1" aria-label="${label}, slider">
        <input class="attr-value" id="attr-${key}" type="number" min="${min}" max="${max}" step="1" inputmode="numeric">
        <button type="button" class="attr-clear" title="Clear" aria-label="Clear ${label}">×</button>
      </div>`;
  }

  function paintAttributes() {
    const p = current();
    panel.querySelectorAll('.attr').forEach((row) => {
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
          <path d="M22 4 6 12 1 27l11 4 1-4v31h38V27l1 4 11-4-5-15L42 4c-2 5-6 7-10 7S24 9 22 4Z"/>
          <text x="32" y="42" text-anchor="middle"></text>
        </svg>
        <label class="player-field player-field-name">Name<input class="ipt" data-f="name" maxlength="64" value="${esc(p.name)}"></label>
        <label class="player-field player-field-number">Number<input class="ipt" data-f="number" type="number" min="0" max="99" value="${esc(p.number || '')}" placeholder="${selected.i + 1 + (selected.list === 'bench' ? team.players.length : 0)}"></label>
        <fieldset class="player-field player-roles"><legend>Position</legend>
          <div>${ROLES.map(([role, name]) => `<label title="${name}"><input type="radio" name="squad-role" value="${role}" ${p.role === role ? 'checked' : ''}><span>${role}</span></label>`).join('')}</div>
        </fieldset>
        <button type="button" class="btn btn-danger btn-sm player-remove" ${keep ? `disabled title="A team needs at least ${minPlayers} players"` : ''}>Remove</button>
      </div>
      <div class="player-groups">
        ${GROUPS.map(([name, rows]) => `
          <section class="player-group">
            <h3>${name}</h3>
            ${rows.filter(([key]) => shown(p, key)).map((row) => attributeHtml(p, row)).join('')}
          </section>`).join('')}
      </div>
      <p class="player-hint" aria-live="polite">${HINT}</p>`;
    paintHead();
    paintAttributes();
  }

  function paintHead() {
    const p = current();
    const color = /^#[0-9a-f]{6}$/i.test(team.color || '') ? team.color : '#5b6872';
    const [r, g, b] = [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16));
    const shirt = panel.querySelector('.player-shirt');
    shirt.style.setProperty('--shirt', color);
    shirt.style.setProperty('--shirt-ink', 0.299 * r + 0.587 * g + 0.114 * b > 150 ? '#11161b' : '#ffffff');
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
    } else if (e.target.name === 'squad-role') {
      p.role = e.target.value;
      if (p.role !== 'GK') delete p.save;
      renderPlayer();
      panel.querySelector('[name=squad-role]:checked').focus();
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
      if (!list.length) selected = { list: 'players', i: team.players.length - 1 };
      else selected.i = Math.min(selected.i, list.length - 1);
      renderPlayer();
      renderList();
      onChange();
    }
  });

  const explain = (e) => {
    const key = e.target.closest?.('.attr')?.dataset.key;
    const hint = panel.querySelector('.player-hint');
    if (!key || !hint) return;
    const [, label, text, follows] = GROUPS.flatMap(([, rows]) => rows).find(([k]) => k === key);
    const source = follows === 'role' ? 'usual for his position' : follows === '10' ? '10' : follows.startsWith('average') ? follows : follows.startsWith('between') ? follows : `same as ${follows === 'skill' ? 'technique' : follows}`;
    hint.innerHTML = `<b>${label}.</b> ${text} <span>Blank: ${source}.</span>`;
  };
  panel.addEventListener('focusin', explain);
  panel.addEventListener('mouseover', explain);

  renderList();
  renderPlayer();
  return { repaint: paintHead };
}
