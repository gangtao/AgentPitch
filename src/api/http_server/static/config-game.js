// Agent Pitch — Config Game Tab Module
// Implements the Game tab form with 5 sections and ~25 fields
// Phase 3b scope: Game tab implementation

// ── State ───────────────────────────────────────────────────────
let rootElement = null;
let savedValues = {};
let currentValues = {};
let isDirty = false;
let isValid = true;

// Field definitions with validation constraints (mirroring GameConfig Pydantic model)
const GAME_FIELDS = {
  // ── A. Match defaults ──
  match_defaults: {
    title: 'rules.match',
    fields: [
      { key: 'tick_rate', min: 1, max: 60 },
      { key: 'duration_minutes', min: 1, max: 120 },
      { key: 'field_width', min: 0.1, max: 200 },
      { key: 'field_height', min: 0.1, max: 120 },
      { key: 'goal_height', min: 0.1, max: 12 },
      { key: 'default_seed', min: -2147483648, max: 2147483647 }
    ]
  },

  // ── B. Action mechanics ──
  action_mechanics: {
    title: 'rules.actions',
    fields: [
      { key: 'action_cooldown_ticks', min: 0, max: 100 },
      { key: 'pickup_cooldown_ticks', min: 0, max: 100 },
      { key: 'pass_max_deviation', min: 0, max: 30 },
      { key: 'shot_max_angle', min: 0, max: 1, step: 0.01 },
      { key: 'duel_contrast', min: 0, max: 8, step: 0.1 },
      { key: 'tackle_clean_share', min: 0, max: 1, step: 0.01 },
      { key: 'tackle_blocked_floor', min: 0, max: 1, step: 0.01 },
      { key: 'tackle_block_speed_min', min: 0, max: 10, step: 0.1 },
      { key: 'tackle_block_speed_max', min: 0, max: 10, step: 0.1 },
      { key: 'tackle_range', min: 0, max: 10 }
    ]
  },

  // ── C. Goalkeeper / ball physics ──
  gk_ball_physics: {
    title: 'rules.keeper',
    fields: [
      { key: 'gk_caught_share', min: 0, max: 1, step: 0.01 },
      { key: 'gk_block_speed_factor', min: 0, max: 1, step: 0.01 },
      { key: 'ball_control_range_gk', min: 0, max: 5 },
      { key: 'ball_control_range_outfield', min: 0, max: 5 },
    ]
  },

  // ── D. Stamina / health ──
  stamina_health: {
    title: 'rules.stamina',
    fields: [
      { key: 'health_max', min: 0.1, max: 1000 },
      { key: 'health_drain_factor', min: 0, max: 10 },
      { key: 'health_floor', min: 0, max: 1, step: 0.01 }
    ]
  },

  // ── E. Match-flow timing ──
  match_flow_timing: {
    title: 'rules.timing',
    fields: [
      { key: 'goal_reset_ticks', min: 0, max: 300 },
      { key: 'half_time_pause_ticks', min: 0, max: 300 },
      { key: 'reference_minutes', min: 0, max: 120, step: 1 },
      { key: 'goals_level', min: 0.1, max: 5, step: 0.1 },
      { key: 'min_player_separation', min: 0, max: 5, step: 0.05 }
    ]
  },

  // ── F. Match rules (issue #31) ──
  match_rules: {
    title: 'rules.rules',
    fields: [
      {
        key: 'offside_enabled',
        type: 'checkbox'
      },
      { key: 'fouls_enabled', type: 'checkbox' },
      { key: 'advantage_enabled', type: 'checkbox' },
      { key: 'tackle_foul_base', min: 0, max: 1, step: 0.01 },
      { key: 'beaten_foul_base', min: 0, max: 1, step: 0.01 },
      { key: 'foul_yellow_share', min: 0, max: 1, step: 0.01 },
      { key: 'foul_red_share', min: 0, max: 1, step: 0.001 }
    ]
  },

  // ── G. Realism (issue #30) ──
  realism: {
    title: 'rules.realism',
    fields: [
      { key: 'restart_walk_in_enabled', type: 'checkbox' },
      { key: 'crossbar_height', min: 1.5, max: 4, step: 0.01 },
      { key: 'ball_bounce', min: 0, max: 0.95, step: 0.01 },
      { key: 'ball_rolling_resistance', min: 0.1, max: 5, step: 0.1 },
      { key: 'headers_enabled', type: 'checkbox' },
      { key: 'carry_slowdown', min: 0, max: 2, step: 0.1 },
      { key: 'carry_risk', min: 0, max: 2, step: 0.1 },
      { key: 'heavy_touch_rate', min: 0, max: 1, step: 0.01 },
      { key: 'ball_out_ticks', min: 0, max: 100, step: 1 },
      { key: 'sprint_seconds', min: 0, max: 600, step: 1 },
      { key: 'running_kick_error', min: 0, max: 3, step: 0.1 }
    ]
  },

  // ── H. Substitutions (issue #101) ──
  substitutions: {
    title: 'rules.substitutions',
    fields: [
      { key: 'substitutions_enabled', type: 'checkbox' },
      { key: 'max_substitutions', min: 0, max: 15, step: 1 },
      { key: 'substitution_windows', min: 0, max: 15, step: 1 },
      { key: 'extra_time_extra_substitution', type: 'checkbox' }
    ]
  },

  // ── I. Injuries (issue #102) ──
  injuries: {
    title: 'rules.injuries',
    fields: [
      { key: 'injuries_enabled', type: 'checkbox' },
      { key: 'injury_tackle_prob', min: 0, max: 1, step: 0.001 },
      { key: 'injury_base_rate', min: 0, max: 1, step: 0.00001 },
      { key: 'injury_minor_share', min: 0, max: 1, step: 0.01 },
      { key: 'injury_major_share', min: 0, max: 1, step: 0.01 },
      { key: 'injury_knock_ticks', min: 1, max: 10000, step: 1 },
      { key: 'injury_knock_factor', min: 0, max: 1, step: 0.05 },
      { key: 'injury_minor_factor', min: 0, max: 1, step: 0.05 },
      { key: 'injury_major_factor', min: 0, max: 1, step: 0.05 }
    ]
  }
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
function renderGameTab() {
  if (!rootElement) return;

  const sectionsHTML = Object.entries(GAME_FIELDS).map(([sectionKey, section]) => {
    const fieldsHTML = section.fields.map(field => {
      // Checkbox / boolean field
      if (field.type === 'checkbox') {
        const checked = !!currentValues[field.key];
        return `
          <div class="form-field-row" data-field="${field.key}">
            <label class="field-label" for="field-${field.key}">${tr(`rule.${field.key}`)}</label>
            <input
              type="checkbox"
              id="field-${field.key}"
              class="ipt ipt-check"
              ${checked ? 'checked' : ''}
              data-field="${field.key}"
            />
            <span class="unit-label">${tr(`rule.${field.key}.unit`)}</span>
            <div class="field-error" id="error-${field.key}"></div>
          </div>
        `;
      }
      // Numeric field (default)
      const value = currentValues[field.key] ?? '';
      const inputStep = field.step || (field.key === 'default_seed' ? '1' : '0.1');

      return `
        <div class="form-field-row" data-field="${field.key}">
          <label class="field-label" for="field-${field.key}">${tr(`rule.${field.key}`)}</label>
          <input
            type="number"
            id="field-${field.key}"
            class="ipt ipt-num"
            value="${value}"
            min="${field.min}"
            max="${field.max}"
            step="${inputStep}"
            data-field="${field.key}"
          />
          <span class="unit-label">${tr(`rule.${field.key}.unit`)}</span>
          <div class="field-error" id="error-${field.key}"></div>
        </div>
      `;
    }).join('');

    return `
      <section class="form-section" data-section="${sectionKey}">
        <div class="section-header">
          <span class="section-title">${tr(section.title)}</span>
          <button type="button" class="btn-link section-reset-link" data-section="${sectionKey}">${tr('rules.reset')}</button>
        </div>
        ${fieldsHTML}
      </section>
    `;
  }).join('');

  rootElement.innerHTML = `
    <div class="game-tab-form">
      ${sectionsHTML}
    </div>
  `;

  // Wire up event handlers
  setupFormEventHandlers();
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

  // Section reset handlers
  rootElement.querySelectorAll('.section-reset-link').forEach(link => {
    link.addEventListener('click', (e) => {
      e.preventDefault();
      const sectionKey = link.dataset.section;
      resetSection(sectionKey);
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
}

function resetSection(sectionKey) {
  const section = GAME_FIELDS[sectionKey];
  if (!section) return;

  // Reset fields in this section to their default values
  section.fields.forEach(field => {
    const defaultValue = _getDefaultValue(field.key);
    currentValues[field.key] = defaultValue;

    // Update input element (checkbox vs number)
    const input = rootElement.querySelector(`#field-${field.key}`);
    if (input) {
      if (input.type === 'checkbox') {
        input.checked = !!defaultValue;
      } else {
        input.value = defaultValue;
      }
      input.classList.remove('field-error-state');
    }

    // Clear error
    const errorElement = rootElement.querySelector(`#error-${field.key}`);
    if (errorElement) {
      errorElement.textContent = '';
      errorElement.style.display = 'none';
    }
  });

  _updateDirtyState();
  validateAllFields();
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
    tackle_foul_base: 0.13,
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

  return defaults[key] || '';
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
  // Reset all fields to schema defaults
  Object.keys(currentValues).forEach(key => {
    currentValues[key] = _getDefaultValue(key);
  });

  // Update form
  if (rootElement) {
    Object.entries(currentValues).forEach(([key, value]) => {
      const input = rootElement.querySelector(`#field-${key}`);
      if (input) {
        if (input.type === 'checkbox') {
          input.checked = !!value;
        } else {
          input.value = value;
        }
        input.classList.remove('field-error-state');
      }

      const errorElement = rootElement.querySelector(`#error-${key}`);
      if (errorElement) {
        errorElement.textContent = '';
        errorElement.style.display = 'none';
      }
    });
  }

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

