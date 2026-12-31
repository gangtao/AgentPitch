// Agent Pitch — the game rules (Play → Setup → Game rules)
// What a person wants to decide stands open, in words; the numbers behind it are folded in groups. Every
// value says what is usual and can go back to it. Length, pitch and seed belong to the match configs.

// ── State ───────────────────────────────────────────────────────
let rootElement = null;
let savedValues = {};
let currentValues = {};
let isDirty = false;
let isValid = true;

// The groups with their fields. `unit`: rules.unit.*, a share is also shown in percent; `fine`: folded.
// Limits as in the GameConfig model.
const GAME_FIELDS = {
  game: {
    title: 'rules.rules',
    fields: [
      { key: 'offside_enabled', type: 'checkbox' },
      { key: 'fouls_enabled', type: 'checkbox' },
      { key: 'advantage_enabled', type: 'checkbox' },
      { key: 'whistle_seconds', min: 0, max: 5, step: 0.1, unit: 'seconds' },
      { key: 'headers_enabled', type: 'checkbox' },
      { key: 'substitutions_enabled', type: 'checkbox' },
      { key: 'max_substitutions', min: 0, max: 15, step: 1 },
      { key: 'substitution_windows', min: 0, max: 15, step: 1 },
      { key: 'extra_time_extra_substitution', type: 'checkbox' },
      { key: 'injuries_enabled', type: 'checkbox' },
    ],
  },
  feel: {
    title: 'rules.feel',
    fields: [
      { key: 'goals_level', min: 0.1, max: 5, step: 0.1, unit: 'times' },
      { key: 'duel_contrast', min: 0, max: 8, step: 0.1 },
      { key: 'sprint_seconds', min: 0, max: 600, step: 1, unit: 'seconds' },
      { key: 'carry_slowdown', min: 0, max: 2, step: 0.1, unit: 'times' },
      { key: 'running_kick_error', min: 0, max: 3, step: 0.1, unit: 'times' },
    ],
  },
  duels: {
    title: 'rules.duels', fine: true,
    fields: [
      { key: 'tackle_range', min: 0, max: 10, step: 0.1, unit: 'metres' },
      { key: 'tackle_clean_share', min: 0, max: 1, step: 0.01, unit: 'share' },
      { key: 'tackle_blocked_floor', min: 0, max: 1, step: 0.01, unit: 'share' },
      { key: 'tackle_block_speed_min', min: 0, max: 10, step: 0.1, unit: 'metres_tick' },
      { key: 'tackle_block_speed_max', min: 0, max: 10, step: 0.1, unit: 'metres_tick' },
      { key: 'tackle_foul_base', min: 0, max: 1, step: 0.01, unit: 'share' },
      { key: 'beaten_foul_base', min: 0, max: 1, step: 0.01, unit: 'share' },
      { key: 'foul_yellow_share', min: 0, max: 1, step: 0.01, unit: 'share' },
      { key: 'foul_red_share', min: 0, max: 1, step: 0.001, unit: 'share' },
      { key: 'min_player_separation', min: 0, max: 5, step: 0.05, unit: 'metres' },
    ],
  },
  ball: {
    title: 'rules.ball', fine: true,
    fields: [
      { key: 'pass_max_deviation', min: 0, max: 30, step: 0.1, unit: 'metres' },
      { key: 'shot_max_angle', min: 0, max: 1, step: 0.01, unit: 'radians' },
      { key: 'carry_risk', min: 0, max: 2, step: 0.1, unit: 'times' },
      { key: 'heavy_touch_rate', min: 0, max: 1, step: 0.01, unit: 'share' },
      { key: 'ball_control_range_outfield', min: 0, max: 5, step: 0.1, unit: 'metres' },
      { key: 'ball_control_range_gk', min: 0, max: 5, step: 0.1, unit: 'metres' },
      { key: 'gk_caught_share', min: 0, max: 1, step: 0.01, unit: 'share' },
      { key: 'gk_block_speed_factor', min: 0, max: 1, step: 0.01, unit: 'share' },
      { key: 'ball_bounce', min: 0, max: 0.95, step: 0.01, unit: 'share' },
      { key: 'ball_rolling_resistance', min: 0.1, max: 5, step: 0.1, unit: 'braking' },
      { key: 'crossbar_height', min: 1.5, max: 4, step: 0.01, unit: 'metres' },
    ],
  },
  timing: {
    title: 'rules.timing', fine: true,
    fields: [
      { key: 'action_cooldown_ticks', min: 0, max: 100, step: 1, unit: 'ticks' },
      { key: 'pickup_cooldown_ticks', min: 0, max: 100, step: 1, unit: 'ticks' },
      { key: 'restart_walk_in_enabled', type: 'checkbox' },
      { key: 'ball_out_ticks', min: 0, max: 100, step: 1, unit: 'ticks' },
      { key: 'goal_reset_ticks', min: 0, max: 300, step: 1, unit: 'ticks' },
      { key: 'half_time_pause_ticks', min: 0, max: 300, step: 1, unit: 'ticks' },
      { key: 'reference_minutes', min: 0, max: 120, step: 1, unit: 'minutes' },
    ],
  },
  stamina: {
    title: 'rules.stamina', fine: true,
    fields: [
      { key: 'health_drain_factor', min: 0, max: 10, step: 0.1, unit: 'times' },
      { key: 'health_floor', min: 0, max: 1, step: 0.01, unit: 'share' },
      { key: 'health_max', min: 0.1, max: 1000, step: 0.1 },
    ],
  },
  injuries: {
    title: 'rules.injuries', fine: true,
    fields: [
      { key: 'injury_tackle_prob', min: 0, max: 1, step: 0.001, unit: 'share' },
      { key: 'injury_base_rate', min: 0, max: 1, step: 0.00001, unit: 'share' },
      { key: 'injury_minor_share', min: 0, max: 1, step: 0.01, unit: 'share' },
      { key: 'injury_major_share', min: 0, max: 1, step: 0.01, unit: 'share' },
      { key: 'injury_knock_ticks', min: 1, max: 10000, step: 1, unit: 'ticks' },
      { key: 'injury_knock_factor', min: 0, max: 1, step: 0.05, unit: 'share' },
      { key: 'injury_minor_factor', min: 0, max: 1, step: 0.05, unit: 'share' },
      { key: 'injury_major_factor', min: 0, max: 1, step: 0.05, unit: 'share' },
    ],
  },
};

// ── Validation ──────────────────────────────────────────────────
function validateField(key, value) {
  const field = _findFieldByKey(key);
  if (!field) return { valid: true };

  // Boolean / checkbox fields — always valid (browser provides the value).
  if (field.type === 'checkbox') return { valid: true };

  const num = parseFloat(value);
  if (isNaN(num)) {
    return { valid: false, error: tr('rules.number') };
  }

  if (num < field.min) {
    return { valid: false, error: tr('rules.range', { min: field.min, max: field.max }) };
  }

  if (num > field.max) {
    return { valid: false, error: tr('rules.range', { min: field.min, max: field.max }) };
  }

  return { valid: true };
}

function _findFieldByKey(key) {
  for (const section of Object.values(GAME_FIELDS)) {
    const field = section.fields.find(f => f.key === key);
    if (field) return field;
  }
  return null;
}

function validateAllFields() {
  let allValid = true;
  for (const [key, value] of Object.entries(currentValues)) {
    const validation = validateField(key, value);
    if (!validation.valid) {
      allValid = false;
      break;
    }
  }
  isValid = allValid;
  _emitDirtyChangedEvent();
}

// ── DOM Rendering ───────────────────────────────────────────────
const same = (a, b) => (typeof b === 'boolean' ? !!a === b : Number(a) === Number(b) && a !== '');
const plain = (value) => String(value).includes('e') ? Number(value).toFixed(5) : String(value);

/** The unit behind a field; a share says what it is in percent. */
function unitText({ key, unit }) {
  if (!unit) return '';
  if (unit !== 'share') return tr(`rules.unit.${unit}`);
  const value = Number(currentValues[key]);
  return Number.isFinite(value) ? `= ${Number((value * 100).toFixed(3))}%` : '';
}

function fieldHtml(field) {
  const { key } = field, usual = _getDefaultValue(key), id = `field-${key}`;
  const control = field.type === 'checkbox'
    ? `<label class="rule-switch"><input type="checkbox" id="${id}" class="ipt-check" ${currentValues[key] ? 'checked' : ''} data-field="${key}" aria-describedby="help-${key}"></label>`
    : `<input type="number" id="${id}" class="ipt ipt-num" value="${plain(currentValues[key] ?? '')}" min="${field.min}" max="${field.max}" step="${field.step}"
        data-field="${key}" aria-describedby="help-${key}">`;
  const words = field.type === 'checkbox' ? tr(usual ? 'rules.on' : 'rules.off') : plain(usual);
  return `
    <div class="game-rule" data-field="${key}">
      <div class="rule-text"><label for="${id}">${tr(`rule.${key}`)}</label><p id="help-${key}">${tr(`rule.${key}.help`)}</p></div>
      <div class="rule-value">${control}<span class="unit-label">${unitText(field)}</span></div>
      <button type="button" class="btn-link rule-usual" data-field="${key}">${tr('rules.usual', { value: words })}</button>
      <div class="field-error" id="error-${key}"></div>
    </div>`;
}

function renderGameTab() {
  if (!rootElement) return;
  rootElement.innerHTML = `
    <div class="game-tab-form">
      <p class="page-intro">${tr('rules.intro', { link: `<a href="#/config/match">${tr('rules.intro_link')}</a>` })}</p>
      ${Object.entries(GAME_FIELDS).map(([key, { title, fine, fields }], n, all) => {
        const rows = fields.map(fieldHtml).join('');
        if (!fine) return `<section class="rules" data-section="${key}"><h3>${tr(title)}</h3>${rows}</section>`;
        const first = !all[n - 1][1].fine;
        return `${first ? `<h3 class="rules-fine">${tr('rules.fine')}</h3><p class="page-intro">${tr('rules.fine_intro')}</p>` : ''}
          <details class="rules" data-section="${key}"><summary><b>${tr(title)}</b><span class="rules-changed"></span></summary>${rows}</details>`;
      }).join('')}
    </div>`;
  setupFormEventHandlers();
  showChanged();
}

/** Marks what is not as usual, also on groups that are closed. */
function showChanged() {
  for (const section of rootElement.querySelectorAll('.rules')) {
    let changed = 0;
    for (const { key, ...field } of GAME_FIELDS[section.dataset.section].fields) {
      const own = !same(currentValues[key], _getDefaultValue(key)), row = section.querySelector(`.game-rule[data-field="${key}"]`);
      row.classList.toggle('is-own', own);
      row.querySelector('.rule-usual').disabled = !own;
      row.querySelector('.unit-label').textContent = unitText({ key, ...field });
      changed += own;
    }
    const mark = section.querySelector('.rules-changed');
    if (mark) mark.textContent = changed ? tr('rules.changed', { n: changed }) : '';
  }
}

/** Puts a value into its field, as if somebody had typed it. */
function setField(key, value) {
  const input = rootElement.querySelector(`#field-${key}`);
  if (input.type === 'checkbox') input.checked = !!value;
  else input.value = plain(value);
  handleFieldChange(input);
}

function setupFormEventHandlers() {
  if (!rootElement) return;

  // Number-input field handlers (debounced for typing)
  rootElement.querySelectorAll('.ipt-num').forEach(input => {
    let debounceTimer;

    input.addEventListener('input', () => {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => {
        handleFieldChange(input);
      }, 300); // 300ms debounce per UX spec
    });

    input.addEventListener('blur', () => {
      clearTimeout(debounceTimer);
      handleFieldChange(input);
    });
  });

  // Checkbox handlers — fire on every change (no debounce needed)
  rootElement.querySelectorAll('.ipt-check').forEach(input => {
    input.addEventListener('change', () => {
      handleFieldChange(input);
    });
  });

  rootElement.querySelectorAll('.rule-usual').forEach((button) => {
    button.addEventListener('click', () => {
      setField(button.dataset.field, _getDefaultValue(button.dataset.field));
      rootElement.querySelector(`#field-${button.dataset.field}`).focus();
    });
  });
}

function handleFieldChange(input) {
  const fieldKey = input.dataset.field;
  // The server validates strictly: a number typed into a field must be sent as
  // a number, not as text. An empty field stays '' so validation can flag it.
  const value = input.type === 'checkbox' ? input.checked
    : input.value === '' ? '' : Number(input.value);

  // Update current values
  currentValues[fieldKey] = value;

  // Validate field
  const validation = validateField(fieldKey, value);
  const errorElement = rootElement.querySelector(`#error-${fieldKey}`);

  if (!validation.valid) {
    input.classList.add('field-error-state');
    input.setAttribute('aria-invalid', 'true');
    input.setAttribute('aria-describedby', `error-${fieldKey}`);
    errorElement.textContent = `⚠ ${validation.error}`;
    errorElement.style.display = 'block';
    errorElement.setAttribute('role', 'status');
  } else {
    input.classList.remove('field-error-state');
    input.removeAttribute('aria-invalid');
    input.removeAttribute('aria-describedby');
    errorElement.textContent = '';
    errorElement.style.display = 'none';
  }

  // Update dirty state
  _updateDirtyState();
  validateAllFields();
  showChanged();
}

function _getDefaultValue(key) {
  // Hard-coded defaults matching GameConfig Pydantic model defaults
  const defaults = {
    tick_rate: 10,
    duration_minutes: 18,
    field_width: 100.0,
    field_height: 60.0,
    goal_height: 7.32,
    crossbar_height: 2.44,
    default_seed: 42,
    action_cooldown_ticks: 10,
    pickup_cooldown_ticks: 4,
    pass_max_deviation: 8.0,
    shot_max_angle: 0.25,
    duel_contrast: 2.5,
    tackle_clean_share: 0.55,
    tackle_blocked_floor: 0.15,
    tackle_block_speed_min: 0.4,
    tackle_block_speed_max: 1.2,
    tackle_range: 2.0,
    gk_caught_share: 0.60,
    gk_block_speed_factor: 0.4,
    ball_control_range_gk: 1.5,
    ball_control_range_outfield: 1.0,
    health_max: 100.0,
    health_drain_factor: 1.0,
    health_floor: 0.6,
    goal_reset_ticks: 30,
    half_time_pause_ticks: 60,
    reference_minutes: 18,
    goals_level: 1,
    min_player_separation: 0.6,
    offside_enabled: true,
    fouls_enabled: true,
    advantage_enabled: true,
    whistle_seconds: 1.2,
    tackle_foul_base: 0.18,
    beaten_foul_base: 0.14,
    foul_yellow_share: 0.18,
    foul_red_share: 0.006,
    restart_walk_in_enabled: true,
    ball_bounce: 0.62,
    ball_rolling_resistance: 0.9,
    headers_enabled: true,
    carry_slowdown: 1.0,
    carry_risk: 1.0,
    heavy_touch_rate: 0.03,
    ball_out_ticks: 15,
    sprint_seconds: 9.0,
    running_kick_error: 1.0,
    substitutions_enabled: true,
    max_substitutions: 5,
    substitution_windows: 3,
    extra_time_extra_substitution: true,
    injuries_enabled: true,
    injury_tackle_prob: 0.02,
    injury_base_rate: 0.00002,
    injury_minor_share: 0.27,
    injury_major_share: 0.10,
    injury_knock_ticks: 150,
    injury_knock_factor: 0.90,
    injury_minor_factor: 0.75,
    injury_major_factor: 0.45
  };

  return defaults[key] ?? '';
}

// ── State Management ────────────────────────────────────────────
function _updateDirtyState() {
  const wasDirty = isDirty;
  isDirty = _hasChanges();

  if (isDirty !== wasDirty) {
    _emitDirtyChangedEvent();
  }
}

function _hasChanges() {
  for (const [key, value] of Object.entries(currentValues)) {
    const savedValue = savedValues[key];
    if (String(value) !== String(savedValue)) {
      return true;
    }
  }
  return false;
}

function _emitDirtyChangedEvent() {
  window.dispatchEvent(new CustomEvent('config:tabDirtyChanged', {
    detail: {
      tab: 'game',
      dirty: isDirty,
      valid: isValid
    }
  }));
}

// ── Public API ──────────────────────────────────────────────────
function mount(element, initialValues = {}) {
  rootElement = element;
  savedValues = { ...initialValues };
  currentValues = { ...initialValues };

  // Fill in missing values with defaults
  Object.keys(_getAllFieldKeys()).forEach(key => {
    if (!(key in currentValues)) {
      currentValues[key] = _getDefaultValue(key);
      savedValues[key] = _getDefaultValue(key);
    }
  });

  isDirty = false;
  isValid = true;

  renderGameTab();
  _emitDirtyChangedEvent();

}

function unmount() {
  rootElement = null;
  savedValues = {};
  currentValues = {};
  isDirty = false;
  isValid = true;

}

function getDirty() {
  return isDirty;
}

function getValues() {
  return { ...currentValues };
}

/** The values on the page are the saved ones now. */
function saved() {
  savedValues = { ...currentValues };
  isDirty = false;
  _emitDirtyChangedEvent();
}

function reset() {
  // Also what the page does not show
  Object.keys(currentValues).forEach((key) => { currentValues[key] = _getDefaultValue(key); });
  if (rootElement) Object.keys(_getAllFieldKeys()).forEach((key) => setField(key, _getDefaultValue(key)));
  _updateDirtyState();
  validateAllFields();
}

function _getAllFieldKeys() {
  const keys = {};
  Object.values(GAME_FIELDS).forEach(section => {
    section.fields.forEach(field => {
      keys[field.key] = true;
    });
  });
  return keys;
}

// ── Module Exports ──────────────────────────────────────────────
window.configGameTab = {
  mount,
  unmount,
  getDirty,
  getValues,
  reset,
  saved
};

