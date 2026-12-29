// Agent Pitch — Strategies Section Module
// Phase 3a: List sub-view with routing to Editor/New placeholders
// List, editor and new-strategy form

import { showDeleteConfirmModal, dismissOpenDeleteConfirmModal } from './modals.js';
import { esc, listRow, loadingRows, strategyName as displayName } from './list-row.js';
import { findTeam, loadLibrary, problemOf, tacticsText, teamsWith } from './entrants.js';
import { mountTacticForm } from './tactic-form.js';
import { clearPicks, loadGuide, pick, picks, requestText, setPicks } from './tactics-picks.js';

// ── State ───────────────────────────────────────────────────────
let currentSubView = 'list';  // 'list' | 'editor' | 'new'
let currentStrategyName = null;
let strategiesData = [];
let isLoading = false;

// Editor state
let editorData = null;
let isDirty = false;
let lastSavedSource = '';
let unsaved = null;   // { name, source } of an editor left with changes

// ── Sub-view Routing ────────────────────────────────────────────
// Map a language identifier to the highlight.js class name + hljs language id.
// Centralised so adding a 4th language (currently python/javascript/rust) needs
// one edit instead of six.
function languageClass(language) {
  if (language === 'javascript') return 'language-javascript';
  if (language === 'rust') return 'language-rust';
  return 'language-python';
}
function languageHljsId(language) {
  if (language === 'javascript') return 'javascript';
  if (language === 'rust') return 'rust';
  return 'python';
}


function parseRoute(route) {
  // Expected format: { section: 'strategies', subsection: '' | '<name>' | 'new' }
  const { section, subsection } = route;

  if (section !== 'strategies') return { subView: 'list', strategyName: null };

  if (!subsection) {
    return { subView: 'list', strategyName: null };
  } else if (subsection === 'new') {
    return { subView: 'new', strategyName: null };
  } else {
    return { subView: 'editor', strategyName: subsection };
  }
}

function navigateToSubView(subView, strategyName = null) {
  const route = strategyName
    ? `#/strategies/${strategyName}`
    : `#/strategies${subView === 'new' ? '/new' : ''}`;

  window.location.hash = route;
}

// ── List Sub-view Implementation ────────────────────────────────
function renderListSubView() {
  currentSubView = 'list';
  currentStrategyName = null;

  // Show strategies section, hide placeholder if any
  const strategiesSection = document.getElementById('section-strategies');
  if (strategiesSection) {
    strategiesSection.removeAttribute('hidden');
  }

  updateSubtitle(tr('page.strategies'));

  // Create or show list view container
  showListViewContainer();

  // Load and render strategies
  loadStrategies();
}

function showListViewContainer() {
  let listView = document.getElementById('strategies-list-view');

  if (!listView) {
    listView = document.createElement('div');
    listView.id = 'strategies-list-view';

    // Replace any existing content in strategies section
    const strategiesSection = document.getElementById('section-strategies');
    if (strategiesSection) {
      strategiesSection.innerHTML = '';
      strategiesSection.appendChild(listView);
    }
  }

  listView.style.display = '';
}

function hideListViewContainer() {
  const listView = document.getElementById('strategies-list-view');
  if (listView) {
    listView.style.display = 'none';
  }
}

async function loadStrategies() {
  if (isLoading) return;

  isLoading = true;

  try {
    renderLoadingState();

    const [response] = await Promise.all([fetch('/api/strategies'), loadLibrary()]);
    if (!response.ok) {
      throw new Error(`Server returned ${response.status}`);
    }

    strategiesData = await response.json();
    renderStrategiesList();

  } catch (error) {
    console.error('[strategies.js] Failed to load strategies:', error);
    renderErrorState();
  } finally {
    isLoading = false;
  }
}

function renderLoadingState() {
  const listView = document.getElementById('strategies-list-view');
  if (!listView) return;

  listView.innerHTML = `
    <div class="list-action-bar">
      <button class="btn btn-primary" disabled>${tr('strategies.new')}</button>
      <div class="list-count">${tr('common.loading')}</div>
    </div>
    <div class="list-body strategies-list">
      ${loadingRows(3)}
    </div>
  `;
}


function renderErrorState() {
  const listView = document.getElementById('strategies-list-view');
  if (!listView) return;

  listView.innerHTML = `
    <div class="list-action-bar">
      <button class="btn btn-primary" onclick="navigateStrategiesSubView('new')">${tr('strategies.new')}</button>
      <div class="list-count">${tr('common.error')}</div>
    </div>
    <div class="list-error">
      <div class="error-message">${tr('strategies.failed')}</div>
      <button class="btn" onclick="loadStrategies()">${tr('common.retry')}</button>
    </div>
  `;
}

function renderStrategiesList() {
  const listView = document.getElementById('strategies-list-view');
  if (!listView) return;

  if (strategiesData.length === 0) {
    renderEmptyState();
    return;
  }

  // The list isn't empty — render rows. (No sparse-state CTA panel: the
  // action-bar's `+ NEW STRATEGY` button is already the primary way to add
  // a new one, so a second CTA below the rows would just duplicate it.)
  const strategyCount = strategiesData.length;
  const rowsHTML = strategiesData.map(renderStrategyRow).join('');

  listView.innerHTML = `
    <div class="list-action-bar">
      <button class="btn btn-primary" onclick="navigateStrategiesSubView('new')">${tr('strategies.new')}</button>
      <div class="list-count">${tr('count.strategy', { n: strategyCount })}</div>
    </div>
    <div class="list-body strategies-list">
      ${rowsHTML}
    </div>
  `;
}

function renderEmptyState() {
  const listView = document.getElementById('strategies-list-view');
  if (!listView) return;

  listView.innerHTML = `
    <div class="list-empty-state">
      <div class="empty-heading">${tr('strategies.none')}</div>
      <div class="empty-subtext">${tr('strategies.none_hint')}</div>
      <button class="btn btn-primary btn-lg" onclick="navigateStrategiesSubView('new')">${tr('strategies.new')}</button>
    </div>
  `;
}

const LANGUAGE = { javascript: 'JavaScript', rust: 'Rust', tactic: tr('strategies.described') };

/** "played by Blue Sharks, Red Lions and 3 more" */
function playedBy(name) {
  const teams = teamsWith(name).map((t) => t.name);
  if (!teams.length) return tr('strategies.nobody');
  const names = teams.slice(0, 3).join(tr('list.comma'));
  return tr('strategies.played_by', { names: teams.length > 3 ? tr('guide.and_more', { names, n: teams.length - 3 }) : names });
}

function renderStrategyRow({ name, line_count: lines, size_bytes: size, modified_iso: when, meta, language }) {
  return listRow({
    id: name, tag: 'data-strategy-name',
    title: esc(displayName(name)),
    detail: [displayName(name) === name ? '' : esc(name), esc(playedBy(name)), esc(Lang.text(formatProviderBadge(meta))), LANGUAGE[language] || 'Python', tr('count.line', { n: lines }),
      size < 1024 ? `${size} B` : `${(size / 1024).toFixed(1)} KB`].filter(Boolean).join(' · '),
    when, label: tr('strategies.one', { name }),
    open: `openStrategyEditor('${name}')`,
    actions: [teamsWith(name).length ? { name: tr('strategies.play'), run: `playStrategy('${name}')` } : { name: tr('strategies.give_team'), run: `openStrategyEditor('${name}')` }, { name: tr('common.edit'), run: `openStrategyEditor('${name}')` }, { name: tr('common.delete'), danger: true, run: `openDeleteStrategyConfirm('${name}')` }],
  });
}

// Render the sidecar provider/model into a single human label.
//   ('anthropic', 'claude-sonnet-4-6')  → 'anthropic/claude-sonnet-4-6'
//   ('openai',    'gpt-4o')             → 'openai/gpt-4o'
//   ('baseline',  'hand-written')       → 'baseline'
//   ('manual',    'hand-written')       → 'manual'
//   ('unknown',   'unknown') / no meta  → '—'
function formatProviderBadge(meta) {
  if (!meta || !meta.provider || meta.provider === 'unknown') return '—';
  if (meta.provider === 'baseline' || meta.provider === 'manual') return meta.provider;
  if (!meta.model || meta.model === 'unknown') return meta.provider;
  return `${meta.provider}/${meta.model}`;
}

// ── Editor Sub-view Implementation ──────────────────────────────
function renderEditorSubView(strategyName) {
  currentSubView = 'editor';
  currentStrategyName = strategyName;

  hideListViewContainer();
  updateSubtitle(`${tr('page.strategies')} · ${strategyName.toUpperCase()}`);

  // Load strategy data and render editor
  loadStrategyForEditor(strategyName);
}

async function loadStrategyForEditor(strategyName) {
  try {
    const response = await fetch(`/api/strategies/${strategyName}`);
    if (!response.ok) {
      if (response.status === 404) {
        renderStrategyNotFound(strategyName);
        return;
      }
      throw new Error(`Server returned ${response.status}`);
    }

    editorData = await response.json();
    editorData.language = editorData.language || (editorData.meta && editorData.meta.language) || 'python';
    lastSavedSource = editorData.source;
    isDirty = unsaved?.name === strategyName && unsaved.source !== lastSavedSource;
    if (isDirty) editorData.source = unsaved.source;
    unsaved = null;

    renderEditor();

  } catch (error) {
    console.error('[strategies.js] Failed to load strategy:', error);
    renderEditorError(strategyName);
  }
}

function renderStrategyNotFound(strategyName) {
  const strategiesSection = document.getElementById('section-strategies');
  if (strategiesSection) {
    strategiesSection.innerHTML = `
      <div class="editor-error">
        <div class="error-heading">${tr('strategies.missing', { name: esc(strategyName) })}</div>
        <div class="error-subtext">${tr('list.gone_short')}</div>
        <button class="btn" onclick="navigateStrategiesSubView('list')">${tr('common.back')}</button>
      </div>
    `;
  }
}

function renderEditorError(strategyName) {
  const strategiesSection = document.getElementById('section-strategies');
  if (strategiesSection) {
    strategiesSection.innerHTML = `
      <div class="editor-error">
        <div class="error-heading">${tr('strategies.load_failed', { name: esc(strategyName) })}</div>
        <div class="error-subtext">${tr('strategies.no_server')}</div>
        <button class="btn" onclick="loadStrategyForEditor('${strategyName}')">${tr('common.retry')}</button>
        <button class="btn" onclick="navigateStrategiesSubView('list')">${tr('common.back')}</button>
      </div>
    `;
  }
}

function renderEditor() {
  const strategiesSection = document.getElementById('section-strategies');
  if (!strategiesSection || !editorData) return;

  const dirtyIndicator = isDirty ? ` ● ${tr('strategies.changed')}` : '';
  if (editorData.language === 'tactic') return renderTacticEditor(strategiesSection, dirtyIndicator);

  strategiesSection.innerHTML = `
    <div class="editor-container">
      <div class="editor-header">
        <div class="strategy-name">${editorData.name}${dirtyIndicator}</div>
      </div>
      <div class="strategy-players" id="strategy-players"></div>

      <div class="editor-body">
        <div class="editor-left">
          <div class="code-editor-container">
            <div class="code-editor">
              <div class="line-numbers" id="editor-line-numbers"></div>
              <div class="code-source-wrap">
                <pre class="code-highlight hljs" id="editor-highlight" aria-hidden="true"><code class="${languageClass(editorData.language)}"></code></pre>
                <textarea
                  class="code-source"
                  id="editor-textarea"
                  aria-label="${tr('strategies.source')}"
                  aria-describedby="editor-escape-hint"
                  spellcheck="false"
                  autocapitalize="off"
                  autocorrect="off"
                >${esc(editorData.source)}</textarea>
              </div>
            </div>
            <div class="editor-escape-hint" id="editor-escape-hint" style="display: none;">
              ${tr('strategies.esc')}
            </div>
          </div>

          <div class="editor-footer">
            ${tr('count.line', { n: editorData.line_count })} · ${formatFileSize(editorData.size_bytes)}
          </div>
        </div>

        <div class="editor-right">
          ${renderMetaPanel(editorData.meta)}
        </div>
      </div>

      <div class="editor-action-row">
        <button class="btn" onclick="handleEditorCancel()">${tr('common.cancel')}</button>
        <button class="btn" onclick="handleSaveAs()">${tr('strategies.save_copy')}</button>
        <button class="btn" id="editor-play-btn" onclick="playStrategy('${editorData.name}')" disabled>${tr('strategies.play_match')}</button>
        <button class="btn btn-primary" id="editor-save-btn" onclick="handleSave()" ${!isDirty ? 'disabled' : ''}>${tr('common.save')}</button>
      </div>
    </div>
  `;

  // Set up editor functionality
  setupEditor();
}

/** A described tactic: a form, and the same thing as text. Saving works on the text, like for code. */
async function renderTacticEditor(section, dirtyIndicator) {
  section.innerHTML = `
    <div class="editor-container">
      <div class="editor-header"><div class="strategy-name">${editorData.name}${dirtyIndicator}</div></div>
      <div class="strategy-players" id="strategy-players"></div>
      <div class="tactic-editor">
        <div class="tabs" role="tablist">
          <button class="tab active" role="tab" data-view="form" aria-selected="true">${tr('strategies.form')}</button>
          <button class="tab" role="tab" data-view="text" aria-selected="false">${tr('strategies.text')}</button>
        </div>
        <div id="tactic-form"></div>
        <div class="editor-body" id="tactic-text" hidden>
          <div class="editor-left">
            <div class="code-editor-container"><div class="code-editor">
              <div class="line-numbers" id="editor-line-numbers"></div>
              <div class="code-source-wrap"><textarea class="code-source plain" id="editor-textarea" aria-label="${tr('strategies.tactic_text')}"
                spellcheck="false" autocapitalize="off" autocorrect="off">${esc(editorData.source)}</textarea></div>
            </div></div>
            <div class="editor-footer">${tr('count.line', { n: editorData.line_count })} · ${formatFileSize(editorData.size_bytes)}</div>
          </div>
        </div>
      </div>
      <div class="editor-action-row">
        <button class="btn" onclick="handleEditorCancel()">${tr('common.cancel')}</button>
        <button class="btn" onclick="handleSaveAs()">${tr('strategies.save_copy')}</button>
        <button class="btn" id="editor-play-btn" onclick="playStrategy('${editorData.name}')" disabled>${tr('strategies.play_match')}</button>
        <button class="btn btn-primary" id="editor-save-btn" onclick="handleSave()" ${!isDirty ? 'disabled' : ''}>${tr('common.save')}</button>
      </div>
    </div>`;
  setupEditor();
  const box = document.getElementById('tactic-form');
  const text = document.getElementById('tactic-text');
  const show = async (view) => {
    section.querySelectorAll('.tactic-editor .tab').forEach((tab) => {
      tab.classList.toggle('active', tab.dataset.view === view);
      tab.setAttribute('aria-selected', String(tab.dataset.view === view));
    });
    text.hidden = view !== 'text';
    box.hidden = view === 'text';
    if (view === 'form') await mountTacticForm(box, document.getElementById('editor-textarea'), editorData.name);
    else updateLineNumbers();
  };
  section.querySelectorAll('.tactic-editor .tab').forEach((tab) => { tab.onclick = () => show(tab.dataset.view); });
  await show('form').catch((error) => { console.error('[strategies.js] tactic form:', error); show('text'); });
}

/** Which teams play the open strategy, and a way to give it to another one. */
async function renderPlayers(name, message = '') {
  let all;
  try {
    all = (await loadLibrary()).teams;
  } catch (error) {
    console.error('[strategies.js] teams:', error);
    return;
  }
  const box = document.getElementById('strategy-players');
  if (!box || currentStrategyName !== name) return;
  const teams = teamsWith(name);
  const others = all.filter((t) => !teams.includes(t));
  const links = teams.map((t) => `<a href="#/config/teams/${esc(t.slug)}">${esc(t.name)}</a>`);
  const more = links.splice(8);
  const play = document.getElementById('editor-play-btn');
  play.disabled = !teams.length;
  play.title = teams.length ? '' : tr('strategies.give_first');
  box.innerHTML = `
    <div class="strategy-players-now">${teams.length ? `${tr('strategies.players', { names: links.join(tr('list.comma')) })}${more.length ? `<details><summary>${tr('pack.more', { n: more.length })}</summary>${more.join(tr('list.comma'))}</details>` : ''}` : tr('strategies.no_players')}</div>
    <div class="strategy-players-give">
      <select class="sel" id="give-team" aria-label="${tr('strategies.give_label')}">
        <option value="">${tr('strategies.give_choose')}</option>
        ${others.map((t) => `<option value="${esc(t.slug)}">${esc(tr(problemOf(t.tactics) ? 'strategies.team_has' : 'strategies.team_now', { team: t.name, what: tacticsText(t.tactics) }))}</option>`).join('')}
      </select>
      <button class="btn" id="give-btn" disabled>${tr('strategies.give')}</button>
    </div>
    <div class="strategy-players-note" role="status">${message}</div>`;
  const select = box.querySelector('#give-team');
  const button = box.querySelector('#give-btn');
  select.onchange = () => { button.disabled = !select.value; };
  button.onclick = async () => {
    button.disabled = true;
    const team = findTeam(select.value);
    const before = problemOf(team.tactics) ? '' : displayName(team.tactics.strategy);
    const now = { team: team.name, name: displayName(name), before };
    const given = await giveStrategy(team.slug, name);
    await renderPlayers(name, given ? esc(tr(before ? 'strategies.given_instead' : 'strategies.given', now)) : `<span class="is-error">${tr('strategies.give_failed')}</span>`);
  };
}

function setupEditor() {
  renderPlayers(editorData.name);
  const textarea = document.getElementById('editor-textarea');
  const lineNumbers = document.getElementById('editor-line-numbers');
  const escapeHint = document.getElementById('editor-escape-hint');

  if (!textarea || !lineNumbers) return;

  // Update line numbers
  updateLineNumbers();

  // Handle input changes
  textarea.oninput = () => {
    updateLineNumbers();
    updateDirtyState();
  };

  // Handle scrolling to sync line numbers
  textarea.onscroll = () => {
    lineNumbers.scrollTop = textarea.scrollTop;
  };

  // Layer the syntax-highlight overlay on top of the existing oninput /
  // onscroll handlers (they're decorated, not replaced).
  attachHighlightOverlay('editor-textarea', 'editor-highlight', editorData?.language || 'python');

  // Handle focus for escape hint
  textarea.onfocus = () => {
    if (escapeHint) escapeHint.style.display = 'block';
  };

  textarea.onblur = () => {
    if (escapeHint) escapeHint.style.display = 'none';
  };

  // Handle Tab key for indentation
  textarea.onkeydown = (e) => {
    if (e.key === 'Tab') {
      e.preventDefault();
      const start = textarea.selectionStart;
      const end = textarea.selectionEnd;

      // Insert 4 spaces
      const beforeTab = textarea.value.substring(0, start);
      const afterTab = textarea.value.substring(end);
      textarea.value = beforeTab + '    ' + afterTab;

      // Move cursor
      textarea.selectionStart = textarea.selectionEnd = start + 4;

      // Trigger input event to update line numbers and dirty state
      textarea.dispatchEvent(new Event('input'));
    } else if (e.key === 'Escape') {
      // Blur to exit editor
      textarea.blur();
    }
  };
}

function updateLineNumbers() {
  const textarea = document.getElementById('editor-textarea');
  const lineNumbers = document.getElementById('editor-line-numbers');

  if (!textarea || !lineNumbers) return;

  const lines = textarea.value.split('\n');
  const lineNumbersHTML = lines.map((_, index) =>
    `<div class="line-number">${index + 1}</div>`
  ).join('');

  lineNumbers.innerHTML = lineNumbersHTML;
}

function updateDirtyState() {
  const textarea = document.getElementById('editor-textarea');
  if (!textarea) return;

  const currentSource = textarea.value;
  const newIsDirty = currentSource !== lastSavedSource;

  if (newIsDirty !== isDirty) {
    isDirty = newIsDirty;
    updateEditorHeader();
    updateSaveButton();
  }
}

function updateEditorHeader() {
  const headerEl = document.querySelector('.strategy-name');
  if (headerEl && editorData) {
    const dirtyIndicator = isDirty ? ` ● ${tr('strategies.changed')}` : '';
    headerEl.textContent = `${editorData.name}${dirtyIndicator}`;
  }
}

function updateSaveButton() {
  const saveBtn = document.getElementById('editor-save-btn');
  if (saveBtn) {
    saveBtn.disabled = !isDirty;
  }
}

function formatFileSize(bytes) {
  if (bytes < 1024) return `${bytes}B`;
  return `${(bytes / 1024).toFixed(1)}KB`;
}

function formatIso(iso) {
  if (!iso) return '—';
  return iso.replace('T', ' ').replace('Z', '').slice(0, 16);
}

function renderMetaPanel(meta) {
  if (!meta) return '';
  const rows = [];

  // Provider / model
  const providerLabel = formatProviderBadge(meta);
  rows.push({ key: tr('strategies.meta.provider'), val: providerLabel });

  // Created by
  if (meta.created_by) {
    rows.push({ key: tr('strategies.meta.created_by'), val: Lang.or(`strategies.by.${meta.created_by}`, meta.created_by) });
  }

  // Language (normalised display)
  if (meta.language) {
    const langMap = { python: 'Python', javascript: 'JavaScript', rust: 'Rust' };
    rows.push({ key: tr('strategies.meta.language'), val: langMap[meta.language] || meta.language });
  }

  // Timestamps
  rows.push({ key: tr('strategies.meta.created'), val: formatIso(meta.created_at) });
  rows.push({ key: tr('strategies.meta.modified'), val: formatIso(meta.last_modified_at) });

  // LLM provenance (optional)
  if (meta.template_version) {
    rows.push({ key: tr('strategies.meta.template'), val: meta.template_version });
  }

  // Generation performance (optional)
  if (meta.generation_latency_ms != null) {
    rows.push({ key: tr('strategies.meta.latency'), val: tr('match.s', { s: (meta.generation_latency_ms / 1000).toFixed(1) }) });
  }
  if (meta.generation_input_tokens != null || meta.generation_output_tokens != null) {
    const inTok  = meta.generation_input_tokens  != null ? meta.generation_input_tokens.toLocaleString(Lang.locale())  : '?';
    const outTok = meta.generation_output_tokens != null ? meta.generation_output_tokens.toLocaleString(Lang.locale()) : '?';
    rows.push({ key: tr('strategies.meta.tokens'), val: tr('strategies.meta.in_out', { a: inTok, b: outTok }) });
  }

  const rowsHtml = rows.map(r => `
    <div class="meta-row">
      <span class="meta-key">${r.key}</span>
      <span class="meta-val">${r.val}</span>
    </div>`).join('');

  // Prompt — collapsible if present (may be long)
  const promptHtml = meta.prompt
    ? `<details class="meta-prompt-details">
        <summary class="meta-row meta-row-prompt">
          <span class="meta-key">${tr('strategies.meta.prompt')}</span>
          <span class="meta-val meta-val-expand">${tr('strategies.meta.expand')}</span>
        </summary>
        <div class="meta-prompt-body">${meta.prompt.replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}</div>
      </details>`
    : '';

  return `
    <div class="editor-meta-panel">
      <div class="meta-panel-heading">${tr('strategies.meta.title')}</div>
      <div class="meta-table">
        ${rowsHtml}
        ${promptHtml}
      </div>
    </div>
  `;
}

function handleEditorExit(event) {
  if (event) event.preventDefault();

  if (isDirty) {
    showDiscardChangesModal();
  } else {
    navigateToSubView('list');
  }
}

function handleEditorCancel() {
  handleEditorExit();
}

function showDiscardChangesModal() {
  // Save the element that had focus before opening the modal
  const triggerElement = document.activeElement;

  // Create modal overlay
  const modal = document.createElement('div');
  modal.className = 'discard-modal-overlay';
  modal.setAttribute('role', 'dialog');
  modal.setAttribute('aria-modal', 'true');
  modal.setAttribute('aria-labelledby', 'discard-modal-title');
  modal.innerHTML = `
    <div class="discard-modal">
      <div class="discard-modal-title" id="discard-modal-title">${tr('strategies.discard', { name: esc(editorData?.name) })}</div>
      <div class="discard-modal-body">${tr('strategies.discard_body')}</div>
      <div class="discard-modal-actions">
        <button class="btn" onclick="closeDiscardChangesModal()">${tr('common.cancel')}</button>
        <button class="btn btn-danger" onclick="confirmDiscardChanges()">${tr('common.discard')}</button>
      </div>
    </div>
  `;

  // Close on backdrop click
  modal.onclick = (e) => {
    if (e.target === modal) closeDiscardChangesModal();
  };

  // Focus trap + Esc handler
  const focusableSelectors = '.discard-modal-cancel, .discard-modal-confirm';
  const trapHandler = (e) => {
    if (e.key === 'Escape') {
      e.preventDefault();
      closeDiscardChangesModal();
      return;
    }
    if (e.key !== 'Tab') return;
    const focusable = Array.from(modal.querySelectorAll(focusableSelectors))
      .filter(el => !el.disabled && el.offsetParent !== null);
    if (focusable.length === 0) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  };
  document.addEventListener('keydown', trapHandler);

  document.body.appendChild(modal);

  // Stash the trap handler + trigger for cleanup
  modal._trapHandler = trapHandler;
  modal._triggerElement = triggerElement;

  // Focus the Cancel button (default for discard modals)
  setTimeout(() => {
    const cancelBtn = modal.querySelector('.discard-modal-cancel');
    if (cancelBtn) cancelBtn.focus();
  }, 100);
}

function closeDiscardChangesModal() {
  const modal = document.querySelector('.discard-modal-overlay');
  if (modal) {
    // Clean up the focus-trap keydown handler
    if (modal._trapHandler) {
      document.removeEventListener('keydown', modal._trapHandler);
    }
    // Restore focus to the element that opened the modal
    const trigger = modal._triggerElement;
    modal.remove();
    if (trigger && typeof trigger.focus === 'function') {
      trigger.focus();
    }
  }
}

function confirmDiscardChanges() {
  closeDiscardChangesModal();
  navigateToSubView('list');
}

async function handleSave() {
  const textarea = document.getElementById('editor-textarea');
  if (!textarea || !editorData || !isDirty) return;

  const saveBtn = document.getElementById('editor-save-btn');
  if (saveBtn) {
    saveBtn.disabled = true;
    saveBtn.textContent = tr('common.saving');
  }

  try {
    const response = await fetch(`/api/strategies/${editorData.name}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        source: textarea.value
      })
    });

    if (response.status === 422) {
      return showSaveError(Lang.message(await response.json()) || undefined);
    }
    if (!response.ok) {
      throw new Error(`Save failed: ${response.status}`);
    }

    const result = await response.json();

    // Update state
    lastSavedSource = textarea.value;
    isDirty = false;

    // Update editor data with new metadata
    editorData.size_bytes = result.size_bytes;
    editorData.line_count = result.line_count;
    editorData.modified_iso = result.modified_iso;

    updateEditorHeader();
    updateSaveButton();

    // Update footer
    const footerEl = document.querySelector('.editor-footer');
    if (footerEl) {
      footerEl.textContent = `${tr('count.line', { n: result.line_count })} · ${formatFileSize(result.size_bytes)}`;
    }

    // Show brief "Saved" feedback
    showSavedFeedback();


  } catch (error) {
    console.error('[strategies.js] Failed to save strategy:', error);
    showSaveError();
  } finally {
    if (saveBtn) {
      saveBtn.disabled = !isDirty;
      saveBtn.textContent = tr('common.save');
    }
  }
}

function showSavedFeedback() {
  const footerEl = document.querySelector('.editor-footer');
  if (!footerEl) return;

  const originalText = footerEl.textContent;
  footerEl.textContent = `${originalText} · ${tr('strategies.saved')}`;

  setTimeout(() => {
    if (footerEl && editorData) {
      footerEl.textContent = `${tr('count.line', { n: editorData.line_count })} · ${formatFileSize(editorData.size_bytes)}`;
    }
  }, 5000);
}

function showSaveError(text = tr('strategies.save_failed')) {
  // Create error banner
  const editor = document.querySelector('.editor-container');
  if (!editor) return;

  // Remove any existing error banner
  const existingBanner = editor.querySelector('.save-error-banner');
  if (existingBanner) existingBanner.remove();

  const banner = document.createElement('div');
  banner.className = 'banner err save-error-banner';
  banner.innerHTML = `
    <span class="b-mark">!</span>
    <div style="flex:1">${esc(text)}</div>
    <button class="btn-link" onclick="this.parentElement.remove()" style="color:var(--ink-dim)">${tr('strategies.dismiss')}</button>
  `;

  editor.insertBefore(banner, editor.firstChild);
}

async function handleSaveAs() {
  const textarea = document.getElementById('editor-textarea');
  if (!textarea || !editorData) return;
  const name = (window.prompt(tr('strategies.copy_name'), `${editorData.name}-2`) || '').trim();
  if (!name) return;
  const { valid, error } = validateStrategyName(name);
  if (!valid) return showSaveError(error);
  const response = await fetch('/api/strategies', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, source: textarea.value, language: editorData.language }),
  }).catch(() => null);
  if (!response?.ok) return showSaveError(response?.status === 409 ? tr('strategies.exists', { name }) : tr('strategies.copy_failed'));
  isDirty = false;
  navigateToSubView('editor', name);
}

// ── New Sub-view Implementation ────────────────────────────────
let newSubViewState = {
  currentMode: 'describe', // 'describe' | 'blank' | 'llm'
  blankForm: {
    name: '',
    source: null,
    language: 'python',
    isDirty: false
  },
  llmForm: {
    name: '',
    prompt: '',
    language: 'tactic',
    isDirty: false,
    isGenerating: false,
    generatedCode: null,
    generationError: null,
    // Provider/model selection — populated from /api/config on mount and
    // refreshed via /api/config/llm/test when the user picks a provider.
    // These get sent in the StrategyGeneratePayload when generation lands.
    provider: '',
    model: '',
    availableProviders: [],     // [{name, model}] from /api/config
    availableModels: []         // ['gpt-4o', ...] for current provider
  }
};

// A draft stays while you look something up; saving or discarding it resets the form.
function resetNewSubViewState() {
  // Wipe user-entered content. Keep currentMode (driven by localStorage)
  // and provider/model selectors (driven by /api/config) so the form lands
  // pre-populated with the user's default LLM, not blank dropdowns.
  newSubViewState.blankForm.name = '';
  newSubViewState.blankForm.isDirty = false;
  newSubViewState.blankForm.source = null;
  clearPicks();
  newSubViewState.llmForm.name = '';
  newSubViewState.llmForm.prompt = '';
  newSubViewState.llmForm.isDirty = false;
  newSubViewState.llmForm.isGenerating = false;
  newSubViewState.llmForm.generatedCode = null;
  newSubViewState.llmForm.generationError = null;
  newSubViewState.blankForm.language = 'python';
  newSubViewState.llmForm.language = 'tactic';
}

function renderNewSubView() {
  currentSubView = 'new';
  currentStrategyName = null;

  hideListViewContainer();
  updateSubtitle(`${tr('page.strategies')} · ${tr('page.new')}`);

  // Load last used mode from localStorage
  const lastMode = localStorage.getItem('ap_strategy_lastNewMode') || 'describe';
  newSubViewState.currentMode = lastMode;

  const strategiesSection = document.getElementById('section-strategies');
  if (strategiesSection) {
    strategiesSection.innerHTML = `
      <div class="new-container">
        <div class="tabs new-mode-tabs">
          <button class="tab ${newSubViewState.currentMode === 'describe' ? 'active' : ''}"
                  onclick="switchNewMode('describe')" aria-pressed="${newSubViewState.currentMode === 'describe'}">${tr('strategies.tab.describe')}</button>
          <button class="tab ${newSubViewState.currentMode === 'blank' ? 'active' : ''}"
                  onclick="switchNewMode('blank')" aria-pressed="${newSubViewState.currentMode === 'blank'}">${tr('strategies.tab.write')}</button>
          <button class="tab ${newSubViewState.currentMode === 'llm' ? 'active' : ''}"
                  onclick="switchNewMode('llm')" aria-pressed="${newSubViewState.currentMode === 'llm'}">${tr('strategies.tab.llm')}</button>
        </div>

        <div class="strategy-team" id="strategy-team"></div>
        <div class="new-mode-body">
          ${renderNewModeBody()}
        </div>
      </div>
    `;

    setupNewSubView();
    renderTeamChoice();
  }
}

/** The team this strategy is for. It gets the strategy when it is saved (issue #239). */
async function renderTeamChoice() {
  const box = document.getElementById('strategy-team');
  if (!box) return;
  try {
    const { teams } = await loadLibrary();
    const { team } = picks();
    box.innerHTML = `
      <label class="field-label" for="strategy-team-select">${tr('strategies.for_team')}</label>
      <select class="sel" id="strategy-team-select">
        <option value="">${tr('strategies.any_team')}</option>
        ${teams.map((t) => `<option value="${esc(t.slug)}"${t.slug === team ? ' selected' : ''}>${esc(Lang.team(t.name))}</option>`).join('')}
      </select>
      <div class="name-help">${team ? tr('strategies.team_help') : tr('strategies.team_hint')}</div>`;
    box.querySelector('select').onchange = (event) => { setPicks({ team: event.target.value }); renderTeamChoice(); };
  } catch (error) { console.error('[strategies.js] teams:', error); }
}

/** Give the saved strategy to the team it was written for. */
async function giveToTeam(name) {
  const { team } = picks();
  if (team) await giveStrategy(team, name);
}

/** From now on the team plays this strategy. */
async function giveStrategy(team, name) {
  const response = await fetch(`/api/config/teams/${team}/strategy`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ strategy: name }),
  }).catch(() => null);
  if (!response?.ok) console.error(`[strategies.js] could not give ${name} to ${team}: ${response?.status}`);
  return !!response?.ok;
}

function renderNewModeBody() {
  if (newSubViewState.currentMode === 'describe') return renderDescribeModeBody();
  if (newSubViewState.currentMode === 'blank') {
    return renderBlankModeBody();
  } else {
    return renderLLMModeBody();
  }
}

function renderDescribeModeBody() {
  return `
    <div class="blank-mode">
      <p class="tactic-note" style="margin:0 0 16px">${tr('strategies.describe_help')}</p>
      <div class="strategy-name-input-container">
        <label for="describe-name" class="field-label">${tr('strategies.name')}</label>
        <input type="text" id="describe-name" class="ipt strategy-name-input" placeholder="my-tactic" value="${esc(newSubViewState.blankForm.name)}" aria-describedby="describe-error">
        <div class="name-help">${tr('strategies.name_help')}</div>
        <div id="describe-error" class="field-error" role="alert" style="display:none"></div>
      </div>
      <div class="tactic-fields" id="describe-start" style="max-width:520px"></div>
      <div class="blank-action-row">
        <button class="btn" onclick="handleNewCancel()">${tr('common.cancel')}</button>
        <button class="btn btn-primary" onclick="handleDescribe()">${tr('strategies.describe')}</button>
      </div>
    </div>`;
}

/** Formations and styles to start from. */
async function setupDescribeMode() {
  const box = document.getElementById('describe-start');
  if (!box) return;
  const { formations, styles } = await fetch('/api/tactics/settings').then((r) => r.json());
  const list = (id, label, names, chosen) => `<label class="tactic-field"><span>${label}</span><select class="sel" id="describe-${id}">
    ${names.map((n) => `<option value="${n}"${n === chosen ? ' selected' : ''}>${esc(Lang.or(`tactic.${id}.${n}`, n.replaceAll('_', ' ')).replace(/^./, (c) => c.toUpperCase()))}</option>`).join('')}</select></label>`;
  box.innerHTML = list('formation', tr('strategies.formation'), Object.keys(formations), '4-3-3') + list('style', tr('strategies.style'), Object.keys(styles), 'balanced');
}

async function handleDescribe() {
  const name = document.getElementById('describe-name').value.trim();
  const box = document.getElementById('describe-error');
  const fail = (text) => { box.textContent = text; box.style.display = 'block'; };
  const { valid, error } = validateStrategyName(name);
  if (!valid) return fail(error);
  const value = (id) => document.getElementById(`describe-${id}`)?.value;
  const source = `name: ${name}\nstyle: ${value('style') || 'balanced'}\nformation: ${value('formation') || '4-3-3'}\n`;
  const response = await fetch('/api/strategies', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name, source, language: 'tactic' }),
  }).catch(() => null);
  if (!response?.ok) return fail(response?.status === 409 ? tr('strategies.exists', { name }) : tr('strategies.tactic_failed'));
  await giveToTeam(name);
  resetNewSubViewState();
  navigateToSubView('editor', name);
}
window.handleDescribe = handleDescribe;

function renderBlankModeBody() {
  return `
    <div class="blank-mode">
      <div class="strategy-name-input-container">
        <label for="blank-name-input" class="field-label">${tr('strategies.strategy_name')}</label>
        <input type="text"
               id="blank-name-input"
               class="ipt strategy-name-input"
               placeholder="my-strategy"
               value="${newSubViewState.blankForm.name}"
               aria-describedby="blank-name-help blank-name-error">
        <div id="blank-name-help" class="name-help">${tr('strategies.name_help')}</div>
        <div id="blank-name-error" class="field-error" style="display: none;"></div>
      </div>

      <div class="language-selector" style="margin-bottom:10px;display:flex;gap:8px;align-items:center">
        <label for="blank-language-select" style="color:var(--ink-dim);font-size:12px">${tr('strategies.meta.language')}</label>
        <select id="blank-language-select" class="sel" onchange="switchBlankLanguage(this.value)">
          <option value="python" ${newSubViewState.blankForm.language === 'python' ? 'selected' : ''}>Python</option>
          <option value="javascript" ${newSubViewState.blankForm.language === 'javascript' ? 'selected' : ''}>JavaScript</option>
          <option value="rust" ${newSubViewState.blankForm.language === 'rust' ? 'selected' : ''}>Rust</option>
        </select>
      </div>

      <div class="blank-editor-container">
        <div class="code-editor">
          <div class="line-numbers" id="blank-line-numbers"></div>
          <div class="code-source-wrap">
            <pre class="code-highlight hljs" id="blank-editor-highlight" aria-hidden="true"><code class="${languageClass(newSubViewState.blankForm.language)}"></code></pre>
            <textarea
              class="code-source"
              id="blank-editor-textarea"
              aria-label="${tr('strategies.source')}"
              spellcheck="false"
              autocapitalize="off"
              autocorrect="off"
            >${esc(getBlankTemplate())}</textarea>
          </div>
        </div>
      </div>

      <div class="blank-action-row">
        <button class="btn" onclick="handleNewCancel()">${tr('common.cancel')}</button>
        <button class="btn btn-primary" id="blank-save-btn" onclick="handleBlankSave()" disabled>${tr('common.save')}</button>
      </div>
    </div>
  `;
}

function renderLLMModeBody() {
  if (newSubViewState.llmForm.generatedCode) {
    return renderLLMPostGenerateBody();
  } else {
    return renderLLMPreGenerateBody();
  }
}

function renderLLMPreGenerateBody() {
  return `
    <div class="llm-mode">
      <div class="language-selector" style="margin-bottom:10px;display:flex;gap:8px;align-items:center">
        <label for="llm-language-select" style="color:var(--ink-dim);font-size:12px">${tr('strategies.model_writes')}</label>
        <select id="llm-language-select" class="sel" onchange="switchLLMLanguage(this.value)">
          <option value="tactic" ${newSubViewState.llmForm.language === 'tactic' ? 'selected' : ''}>${tr('strategies.settings')}</option>
          <option value="python" ${newSubViewState.llmForm.language === 'python' ? 'selected' : ''}>Python</option>
          <option value="javascript" ${newSubViewState.llmForm.language === 'javascript' ? 'selected' : ''}>JavaScript</option>
          <option value="rust" ${newSubViewState.llmForm.language === 'rust' ? 'selected' : ''}>Rust</option>
        </select>
      </div>

      <div class="tactics-picks" id="tactics-picks"></div>

      <div class="llm-prompt-container">
        <label for="llm-prompt-textarea" class="field-label">${tr('strategies.words')}</label>
        <textarea
          id="llm-prompt-textarea"
          class="ipt llm-prompt-textarea"
          placeholder="${tr('strategies.words_example')}"
          aria-describedby="llm-prompt-help"
        >${esc(newSubViewState.llmForm.prompt)}</textarea>
        <div id="llm-prompt-help" class="prompt-help" role="status">${tr('strategies.playbook')}</div>
      </div>

      <div class="llm-model-row">
        <div class="llm-model-selectors" style="display:flex;gap:10px;align-items:center;flex:1">
          <label for="llm-provider-select" style="color:var(--ink-dim);font-size:12px">${tr('strategies.meta.provider')}</label>
          <select id="llm-provider-select" class="sel" onchange="handleLLMProviderChange(this.value)">
            ${renderLLMProviderOptions()}
          </select>
          <label for="llm-model-select" style="color:var(--ink-dim);font-size:12px;margin-left:8px">${tr('strategies.model')}</label>
          <select id="llm-model-select" class="sel" onchange="handleLLMModelChange(this.value)">
            ${renderLLMModelOptions()}
          </select>
        </div>
        <button class="btn btn-primary"
                id="llm-generate-btn"
                onclick="handleLLMGenerate()"
                disabled>${tr('strategies.generate')}</button>
      </div>
      <p id="llm-no-key" class="llm-no-key" hidden>${tr('strategies.no_key', { models: `<a href="#/config/llm">${tr('nav.models')}</a>` })}</p>

      <div id="llm-generate-status"
           class="llm-generate-status"
           role="status"
           aria-live="polite"
           style="display:none">
        <span class="spinner" aria-hidden="true"></span>
        <span id="llm-generate-status-text">${tr('strategies.generating')}</span>
        <span class="elapsed" id="llm-generate-elapsed">0s</span>
      </div>

      ${newSubViewState.llmForm.generationError ? `
        <div class="banner err generation-error-banner">
          <span class="b-mark">!</span>
          <div style="flex:1">${tr('strategies.generation_failed', { error: esc(newSubViewState.llmForm.generationError) })}</div>
          <button class="btn-link" onclick="clearGenerationError()" style="color:var(--ink-dim)">${tr('strategies.dismiss')}</button>
        </div>
      ` : ''}

      <details class="llm-template-panel">
        <summary>
          <span id="llm-template-summary">${tr('strategies.rest')}</span>
        </summary>
        <pre id="llm-template-content"
            >${tr('common.loading')}</pre>
        <div>
          ${tr('strategies.rest_help')}
        </div>
      </details>

    </div>
  `;
}

// Syntax-highlight with the vendored highlight.js (window.hljs). Returns HTML with
// .hljs-* spans; plain escaped text when the library did not load.
function highlightCode(code, language) {
  const safe = (code || '');
  if (language === 'tactic') return esc(safe);
  if (typeof window !== 'undefined' && window.hljs) {
    return window.hljs.highlight(safe, { language: languageHljsId(language) }).value;
  }
  return safe.replace(/[&<>"']/g, c => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
  ));
}

// Wires a transparent <textarea> on top of a highlighted <pre><code>: as
// the user types, re-highlight; as they scroll, sync the pre's scroll
// position so the colored layer tracks the caret. The textarea retains
// focus + editing semantics; the pre is purely visual (pointer-events:none).
function attachHighlightOverlay(textareaId, highlightId, language = 'python') {
  const textarea = document.getElementById(textareaId);
  const highlight = document.getElementById(highlightId);
  if (!textarea || !highlight) return;
  const codeEl = highlight.querySelector('code');
  if (!codeEl) return;

  codeEl.className = languageClass(language);

  const renderHighlight = () => {
    const value = textarea.value;
    const padded = value.endsWith('\n') ? value + ' ' : value;
    codeEl.innerHTML = highlightCode(padded, language);
  };

  const syncScroll = () => {
    highlight.scrollTop = textarea.scrollTop;
    highlight.scrollLeft = textarea.scrollLeft;
  };

  const prevInput = textarea.oninput;
  textarea.oninput = (e) => {
    renderHighlight();
    if (typeof prevInput === 'function') prevInput.call(textarea, e);
  };
  const prevScroll = textarea.onscroll;
  textarea.onscroll = (e) => {
    syncScroll();
    if (typeof prevScroll === 'function') prevScroll.call(textarea, e);
  };

  renderHighlight();
  syncScroll();
}

function renderLLMPostGenerateBody() {
  return `
    <div class="llm-mode">
      <div class="llm-generated-container">
        <div class="generated-code-label">${newSubViewState.llmForm.language === 'tactic' ? tr('strategies.generated_tactic') : tr('strategies.generated_code')}</div>
        <div class="code-editor">
          <div class="line-numbers" id="generated-line-numbers"></div>
          <pre class="generated-code-preview hljs" id="generated-code-preview"><code class="${languageClass(newSubViewState.llmForm.language)}">${highlightCode(newSubViewState.llmForm.generatedCode || '', newSubViewState.llmForm.language)}</code></pre>
        </div>
      </div>

      <div class="llm-accept-container">
        <div class="strategy-name-input-container">
          <label for="generated-name-input" class="field-label">${tr('strategies.strategy_name')}</label>
          <input type="text"
                 id="generated-name-input"
                 class="ipt strategy-name-input"
                 placeholder="generated-strategy"
                 value="${newSubViewState.llmForm.name}"
                 aria-describedby="generated-name-help generated-name-error">
          <div id="generated-name-help" class="name-help">${tr('strategies.name_help')}</div>
          <div id="generated-name-error" class="field-error" style="display: none;"></div>
        </div>

        <div class="llm-action-row">
          <button class="btn btn-danger" onclick="handleLLMDiscard()">${tr('common.discard')}</button>
          <button class="btn" onclick="handleLLMRetry()">${tr('common.retry')}</button>
          <button class="btn btn-primary" id="llm-accept-btn" onclick="handleLLMAccept()" disabled>${tr('strategies.accept')}</button>
        </div>
      </div>
    </div>
  `;
}

function getBlankTemplateForLanguage(language) {
  const defaultName = newSubViewState.blankForm.name || 'my-strategy';
  if (language === 'javascript') {
    return `// Strategy: ${defaultName}

function decide(game_state, player_state, history) {
    // Return one of: {type:"Hold"}, {type:"Move",dx,dy,speed}, {type:"Pass",target_pos,power}, {type:"Shoot",angle,power}, {type:"Tackle",target_player_id}
    return {type: "Hold"};
}`;
  }
  if (language === 'rust') {
    // Skeleton mirrors the cargo template (src/foundation/sandbox/cargo_template/
    // src/lib.rs.in). The user authors the whole lib.rs; only edit decide_logic.
    return `// Strategy: ${defaultName}
use serde::{Deserialize, Serialize};
use std::alloc::{alloc, dealloc, Layout};

#[derive(Deserialize)]
struct GameState { tick: u32, ball: Ball, field: Field, my_team: String, my_player_id: String }
#[derive(Deserialize)]
struct Ball { position: (f64, f64), carrier_id: Option<String> }
#[derive(Deserialize)]
struct Field { width: f64, height: f64, team_a_goal_x: f64, team_b_goal_x: f64 }
#[derive(Deserialize)]
struct PlayerState { role: String, position: (f64, f64), has_ball: bool, speed: i32 }
#[derive(Deserialize)]
struct TickRecord { tick: u32 }
#[derive(Serialize)]
#[serde(tag = "type")]
enum Action {
    Move { dx: f64, dy: f64, speed: f64 },
    Pass { target_pos: (f64, f64), power: i32 },
    Shoot { angle: f64, power: i32 },
    Tackle { target_player_id: String },
    Hold,
}

#[link(wasm_import_module = "host")]
extern "C" { fn random_u64() -> u64; }

// EDIT THIS — your strategy logic.
fn decide_logic(gs: &GameState, ps: &PlayerState, _hist: &[TickRecord]) -> Action {
    if ps.has_ball { return Action::Hold; }
    let (bx, by) = gs.ball.position;
    let (mx, my) = ps.position;
    let dx = bx - mx; let dy = by - my;
    let mag = (dx * dx + dy * dy).sqrt();
    let (ndx, ndy) = if mag > 0.001 { (dx / mag, dy / mag) } else { (1.0, 0.0) };
    Action::Move { dx: ndx, dy: ndy, speed: 1.0 }
}

// ── DO NOT EDIT BELOW: ABI surface required by WasmtimeSandbox ───────────
static mut RETURN_PTR: i32 = 0;
static mut RETURN_LEN: i32 = 0;
#[no_mangle] pub extern "C" fn alloc_buf(size: usize) -> *mut u8 {
    let layout = Layout::from_size_align(size.max(1), 8).unwrap();
    unsafe { alloc(layout) }
}
#[no_mangle] pub extern "C" fn dealloc_buf(ptr: *mut u8, size: usize) {
    let layout = Layout::from_size_align(size.max(1), 8).unwrap();
    unsafe { dealloc(ptr, layout) };
}
#[no_mangle] pub extern "C" fn return_ptr() -> i32 { unsafe { RETURN_PTR } }
#[no_mangle] pub extern "C" fn return_len() -> i32 { unsafe { RETURN_LEN } }
#[no_mangle] pub extern "C" fn decide(ptr: *const u8, len: usize) -> i32 {
    let bytes = unsafe { std::slice::from_raw_parts(ptr, len) };
    let (gs, ps, hist): (GameState, PlayerState, Vec<TickRecord>) =
        match rmp_serde::from_slice(bytes) { Ok(v) => v, Err(_) => return -1 };
    let action = decide_logic(&gs, &ps, &hist);
    let out = match rmp_serde::to_vec_named(&action) { Ok(v) => v, Err(_) => return -1 };
    let out_ptr = alloc_buf(out.len());
    unsafe {
        std::ptr::copy_nonoverlapping(out.as_ptr(), out_ptr, out.len());
        RETURN_PTR = out_ptr as i32; RETURN_LEN = out.len() as i32;
    }
    0
}`;
  }
  return `"""Strategy: ${defaultName}"""

def decide(game_state, player_state, history):
    """Return one of: Hold(), Move(direction), Pass(target_id), Shoot(), Tackle(target_id)."""
    return Hold()`;
}

function getBlankTemplate() {
  return newSubViewState.blankForm.source ?? getBlankTemplateForLanguage(newSubViewState.blankForm.language);
}

function setupNewSubView() {
  if (newSubViewState.currentMode === 'describe') {
    setupDescribeMode().catch((error) => console.error('[strategies.js] describe:', error));
    return;
  }
  // Load active LLM config for model indicator
  loadActiveLLMConfig();

  if (newSubViewState.currentMode === 'blank') {
    setupBlankMode();
  } else {
    setupLLMMode();
  }
}

function renderLLMProviderOptions() {
  const providers = newSubViewState.llmForm.availableProviders;
  if (providers.length === 0) {
    return `<option value="">${tr('strategies.no_providers')}</option>`;
  }
  const selected = newSubViewState.llmForm.provider;
  return providers.map(p =>
    `<option value="${p.name}" ${p.name === selected ? 'selected' : ''}>${p.name}${p.keyless ? ` (${tr('strategies.keyless')})` : ''}</option>`
  ).join('');
}

function renderLLMModelOptions() {
  const models = newSubViewState.llmForm.availableModels;
  const savedModel = newSubViewState.llmForm.model;
  if (models.length === 0) {
    // Fallback so the form is still POSTable: show whatever model was loaded
    // from /api/config for the current provider, even before /test runs.
    const label = savedModel || tr('strategies.pick_provider');
    return `<option value="${savedModel}" selected>${label}</option>`;
  }
  const savedInList = !savedModel || models.includes(savedModel);
  const fallback = (savedModel && !savedInList)
    ? `<option value="${savedModel}" selected>${tr('strategies.saved_model', { model: savedModel })}</option>`
    : '';
  return fallback + models.map(m =>
    `<option value="${m}" ${m === savedModel ? 'selected' : ''}>${m}</option>`
  ).join('');
}

async function loadActiveLLMConfig() {
  try {
    const response = await fetch('/api/config');
    if (!response.ok) {
      throw new Error(`Server returned ${response.status}`);
    }

    const config = await response.json();
    const llmConfig = config.llm || {};
    const providers = (llmConfig.providers || []).map(p => ({
      name: p.name,
      model: p.model,
      type: p.type || null,  // Custom providers have "openai_compatible", built-in are null
      url: p.url || null,    // Custom endpoint URL (ollama, vllm, etc.)
      keyless: !!p.builtin && p.key_status === 'unset',
    }));

    newSubViewState.llmForm.availableProviders = providers;

    // Seed defaults from llm.active (server's "first provider with a key").
    // User can override either dropdown after this.
    if (!newSubViewState.llmForm.provider && llmConfig.active) {
      newSubViewState.llmForm.provider = llmConfig.active.provider;
      newSubViewState.llmForm.model = llmConfig.active.model;
    } else if (!newSubViewState.llmForm.provider && providers.length > 0) {
      newSubViewState.llmForm.provider = providers[0].name;
      newSubViewState.llmForm.model = providers[0].model;
    }

    refreshLLMSelectors();
    updateLLMGenerateButton();

    // Kick off a live model-list fetch so the model dropdown reflects what
    // the provider's key can actually access. Failure is non-fatal — the
    // saved-default fallback in renderLLMModelOptions keeps the form usable.
    if (newSubViewState.llmForm.provider) {
      fetchAvailableModels(newSubViewState.llmForm.provider);
    }

  } catch (error) {
    console.error('[strategies.js] Failed to load LLM config:', error);
    newSubViewState.llmForm.availableProviders = [];
    refreshLLMSelectors();
  }
}

function refreshLLMSelectors() {
  const providerSelect = document.getElementById('llm-provider-select');
  const modelSelect = document.getElementById('llm-model-select');
  if (providerSelect) providerSelect.innerHTML = renderLLMProviderOptions();
  if (modelSelect) modelSelect.innerHTML = renderLLMModelOptions();
}

const providerHasNoKey = () => !!newSubViewState.llmForm.availableProviders
  .find((p) => p.name === newSubViewState.llmForm.provider)?.keyless;

async function fetchAvailableModels(provider) {
  updateLLMGenerateButton();
  if (!provider || providerHasNoKey()) return;
  try {
    // Build request body. For custom providers (ollama, vllm, etc.), include
    // type and url so the backend knows how to route the test request.
    const body = { provider };
    const providerMeta = newSubViewState.llmForm.availableProviders.find(p => p.name === provider);
    if (providerMeta && providerMeta.type) {
      body.type = providerMeta.type;
      body.url = providerMeta.url;
    }

    const response = await fetch('/api/config/llm/test', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    });
    const result = await response.json();
    if (result.ok && Array.isArray(result.models) && result.models.length > 0) {
      newSubViewState.llmForm.availableModels = result.models;
      // If the saved model isn't in the live list, fall back to the first.
      if (!result.models.includes(newSubViewState.llmForm.model)) {
        newSubViewState.llmForm.model = result.models[0];
      }
      refreshLLMSelectors();
    }
    // On !ok we leave availableModels empty — fallback option keeps form usable.
  } catch (error) {
    console.warn('[strategies.js] Could not fetch models for', provider, error);
  }
}

function handleLLMProviderChange(provider) {
  newSubViewState.llmForm.provider = provider;
  // Default the model to whatever's saved for this provider in /api/config.
  const providerEntry = newSubViewState.llmForm.availableProviders
    .find(p => p.name === provider);
  if (providerEntry) {
    newSubViewState.llmForm.model = providerEntry.model;
  }
  // Clear stale model list — the new provider has its own.
  newSubViewState.llmForm.availableModels = [];
  refreshLLMSelectors();
  fetchAvailableModels(provider);
}

function handleLLMModelChange(model) {
  newSubViewState.llmForm.model = model;
}

function setupBlankMode() {
  const nameInput = document.getElementById('blank-name-input');
  const textarea = document.getElementById('blank-editor-textarea');

  if (nameInput) {
    nameInput.oninput = validateBlankForm;
    validateBlankForm(); // Initial validation
  }

  if (textarea) {
    updateBlankLineNumbers();
    textarea.oninput = () => {
      updateBlankLineNumbers();
      markBlankFormDirty();
    };

    // Handle Tab key for indentation
    textarea.onkeydown = (e) => {
      if (e.key === 'Tab') {
        e.preventDefault();
        const start = textarea.selectionStart;
        const end = textarea.selectionEnd;

        const beforeTab = textarea.value.substring(0, start);
        const afterTab = textarea.value.substring(end);
        textarea.value = beforeTab + '    ' + afterTab;

        textarea.selectionStart = textarea.selectionEnd = start + 4;
        textarea.dispatchEvent(new Event('input'));
      }
    };

    attachHighlightOverlay('blank-editor-textarea', 'blank-editor-highlight', newSubViewState.blankForm.language);
  }
}

function setupLLMMode() {
  const promptTextarea = document.getElementById('llm-prompt-textarea');

  if (promptTextarea) {
    promptTextarea.oninput = () => {
      newSubViewState.llmForm.prompt = promptTextarea.value;
      previewTopics();
    };
    renderPicks();
    updateLLMGenerateButton(); // Initial state
  }

  // Fetch the raw template once per mode mount. Cheap (single file read),
  // and the template only changes on process restart so no need to refresh.
  loadLLMTemplate();

  if (newSubViewState.llmForm.generatedCode) {
    updateGeneratedLineNumbers();
    const nameInput = document.getElementById('generated-name-input');
    if (nameInput) {
      nameInput.oninput = validateLLMAcceptForm;
      validateLLMAcceptForm(); // Initial validation
    }
  }
}

// ── What the model learns from the tactics guide (issue #238) ───
const PICK_FIELDS = [['formations', 'strategies.formation'], ['styles', 'strategies.style'], ['roles', 'strategies.roles']];

async function renderPicks() {
  const box = document.getElementById('tactics-picks');
  if (!box) return;
  let groups;
  try { groups = await loadGuide(); } catch (error) { console.error('[strategies.js] tactics guide:', error); return; }
  const chosen = picks();
  const options = (id, value) => groups.find((g) => g.id === id).topics
    .filter((t) => t.choice && !chosen.roles.includes(t.name))
    .map((t) => `<option value="${esc(t.name)}"${t.name === value ? ' selected' : ''}>${esc(t.title)}</option>`).join('');
  const roleTitle = (name) => groups.find((g) => g.id === 'roles').topics.find((t) => t.name === name)?.title || name;
  box.innerHTML = `
    ${PICK_FIELDS.map(([id, label]) => `
      <div>
        <label class="field-label" for="pick-${id}">${tr(label)}</label>
        <select class="sel" id="pick-${id}" data-group="${id}">
          <option value="">${id === 'roles' ? tr('strategies.add_role') : tr('strategies.model_chooses')}</option>${options(id, chosen[id])}
        </select>
      </div>`).join('')}
    <div class="tactics-roles">${chosen.roles.map((role) => `
      <button type="button" class="tactics-role" data-role="${esc(role)}" aria-label="${esc(tr('strategies.remove_role', { role: roleTitle(role) }))}">${esc(roleTitle(role))} ×</button>`).join('')}</div>`;
  box.onchange = (event) => {
    const { group } = event.target.dataset;
    if (event.target.value) pick(group, event.target.value);
    else setPicks({ [group]: '' });
    renderPicks();
  };
  box.onclick = (event) => {
    const { role } = event.target.dataset;
    if (!role) return;
    setPicks({ roles: picks().roles.filter((r) => r !== role) });
    renderPicks();
  };
  previewTopics();
}

let previewTimer = null;
/** Say which topics of the guide go to the model with this request. */
function previewTopics() {
  clearTimeout(previewTimer);
  previewTimer = setTimeout(async () => {
    const help = document.getElementById('llm-prompt-help');
    if (!help) return;
    const { language, prompt } = newSubViewState.llmForm;
    try {
      const response = await fetch('/api/tactics/match', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ prompt: requestText(prompt), language }),
      });
      if (!response.ok) return;
      const { topics } = await response.json();
      const groups = await loadGuide();
      const title = (t) => groups.find((g) => g.id === t.group)?.topics.find((x) => x.name === t.title)?.title || t.title;
      const names = (named) => topics.filter((t) => t.named === named).map((t) => esc(title(t))).join(', ');
      help.innerHTML = !topics.length ? tr('strategies.pages_none')
        : tr(names(false) ? 'strategies.pages_roles' : 'strategies.pages', { pages: `<b>${names(true)}</b>`, roles: names(false) });
    } catch { /* the hint is not essential */ }
  }, 250);
}

async function loadLLMTemplate() {
  const summary = document.getElementById('llm-template-summary');
  const content = document.getElementById('llm-template-content');
  if (!summary || !content) return;

  const lang = newSubViewState.llmForm.language;
  const mode = lang === 'javascript' ? 'generation-js'
             : lang === 'rust' ? 'generation-rust'
             : lang === 'tactic' ? 'generation-tactic'
             : 'generation';
  try {
    const response = await fetch(`/api/strategies/llm-template?mode=${mode}`);
    if (!response.ok) {
      throw new Error(`Server returned ${response.status}`);
    }
    const body = await response.json();
    const kb = (body.size_bytes / 1024).toFixed(1);
    summary.textContent = tr('strategies.rest_version', { version: body.version, size: kb });
    content.textContent = body.content;  // textContent escapes Jinja braces safely
  } catch (error) {
    console.warn('[strategies.js] Failed to load LLM template:', error);
    summary.textContent = tr('strategies.rest_failed');
    content.textContent = error.message;
  }
}

function updateBlankLineNumbers() {
  const textarea = document.getElementById('blank-editor-textarea');
  const lineNumbers = document.getElementById('blank-line-numbers');

  if (!textarea || !lineNumbers) return;

  const lines = textarea.value.split('\n');
  const lineNumbersHTML = lines.map((_, index) =>
    `<div class="line-number">${index + 1}</div>`
  ).join('');

  lineNumbers.innerHTML = lineNumbersHTML;
}

function updateGeneratedLineNumbers() {
  const codePreview = document.getElementById('generated-code-preview');
  const lineNumbers = document.getElementById('generated-line-numbers');

  if (!codePreview || !lineNumbers || !newSubViewState.llmForm.generatedCode) return;

  const lines = newSubViewState.llmForm.generatedCode.split('\n');
  const lineNumbersHTML = lines.map((_, index) =>
    `<div class="line-number">${index + 1}</div>`
  ).join('');

  lineNumbers.innerHTML = lineNumbersHTML;
}

function validateBlankForm() {
  const nameInput = document.getElementById('blank-name-input');
  const saveBtn = document.getElementById('blank-save-btn');
  const errorDiv = document.getElementById('blank-name-error');

  if (!nameInput || !saveBtn || !errorDiv) return;

  const name = nameInput.value.trim();
  newSubViewState.blankForm.name = name;

  const validation = validateStrategyName(name);

  // An empty field is no mistake before anything has been typed.
  const untouched = !name && !nameInput.dataset.typed;
  if (name) nameInput.dataset.typed = '1';
  if (validation.valid || untouched) {
    nameInput.classList.remove('field-error-state');
    errorDiv.style.display = 'none';
    saveBtn.disabled = !validation.valid;
  } else {
    nameInput.classList.add('field-error-state');
    errorDiv.textContent = validation.error;
    errorDiv.style.display = 'block';
    saveBtn.disabled = true;
  }
}

function validateLLMAcceptForm() {
  const nameInput = document.getElementById('generated-name-input');
  const acceptBtn = document.getElementById('llm-accept-btn');
  const errorDiv = document.getElementById('generated-name-error');

  if (!nameInput || !acceptBtn || !errorDiv) return;

  const name = nameInput.value.trim();
  newSubViewState.llmForm.name = name;

  const validation = validateStrategyName(name);

  // An empty field is no mistake before anything has been typed.
  const untouched = !name && !nameInput.dataset.typed;
  if (name) nameInput.dataset.typed = '1';
  if (validation.valid || untouched) {
    nameInput.classList.remove('field-error-state');
    errorDiv.style.display = 'none';
    acceptBtn.disabled = !validation.valid;
  } else {
    nameInput.classList.add('field-error-state');
    errorDiv.textContent = validation.error;
    errorDiv.style.display = 'block';
    acceptBtn.disabled = true;
  }
}

function validateStrategyName(name) {
  if (!name) {
    return { valid: false, error: tr('strategies.give_name') };
  }

  if (name.length > 64) {
    return { valid: false, error: tr('strategies.too_long') };
  }

  if (!/^[A-Za-z0-9_-]+$/.test(name)) {
    return { valid: false, error: tr('strategies.characters') };
  }

  // TODO: Check for uniqueness against existing strategies
  // For now, we'll rely on the server-side 409 check

  return { valid: true };
}

function updateLLMGenerateButton() {
  const generateBtn = document.getElementById('llm-generate-btn');
  if (!generateBtn) return;

  // Empty prompt is allowed (template's USER INTENT section has a fallback);
  // only block while a generation is already in flight.
  const noKey = providerHasNoKey();
  generateBtn.disabled = newSubViewState.llmForm.isGenerating || noKey;
  document.getElementById('llm-no-key').hidden = !noKey;

  if (newSubViewState.llmForm.isGenerating) {
    generateBtn.textContent = tr('strategies.generating');
  } else {
    generateBtn.textContent = tr('strategies.generate');
  }
}

function markBlankFormDirty() {
  newSubViewState.blankForm.source = document.getElementById('blank-editor-textarea')?.value ?? null;
  newSubViewState.blankForm.isDirty = true;
}

function switchBlankLanguage(language) {
  if (language === newSubViewState.blankForm.language) return;
  newSubViewState.blankForm.language = language;
  const textarea = document.getElementById('blank-editor-textarea');
  if (textarea && !newSubViewState.blankForm.isDirty) {
    textarea.value = getBlankTemplate();
  }
  const modeBody = document.querySelector('.new-mode-body');
  if (modeBody) {
    modeBody.innerHTML = renderNewModeBody();
    setupNewSubView();
  }
}

function switchLLMLanguage(language) {
  if (language === newSubViewState.llmForm.language) return;
  newSubViewState.llmForm.language = language;
  const modeBody = document.querySelector('.new-mode-body');
  if (modeBody) {
    modeBody.innerHTML = renderNewModeBody();
    setupLLMMode();
  }
}

function switchNewMode(mode) {
  if (mode === newSubViewState.currentMode) return;

  // Check if current mode has unsaved changes
  let isDirty = false;
  if (newSubViewState.currentMode === 'describe') {
    isDirty = false;
  } else if (newSubViewState.currentMode === 'blank') {
    isDirty = newSubViewState.blankForm.isDirty;
  } else {
    isDirty = newSubViewState.llmForm.isDirty || newSubViewState.llmForm.generatedCode !== null;
  }

  if (isDirty) {
    showModeDiscardModal(mode);
    return;
  }

  // Safe to switch
  completeModeSwitch(mode);
}

function completeModeSwitch(mode) {
  newSubViewState.currentMode = mode;
  localStorage.setItem('ap_strategy_lastNewMode', mode);

  renderNewSubView();
}

function showModeDiscardModal(targetMode) {
  const triggerElement = document.activeElement;

  const modal = document.createElement('div');
  modal.className = 'discard-modal-overlay';
  modal.setAttribute('role', 'dialog');
  modal.setAttribute('aria-modal', 'true');
  modal.setAttribute('aria-labelledby', 'mode-discard-modal-title');
  modal.innerHTML = `
    <div class="discard-modal">
      <div class="discard-modal-title" id="mode-discard-modal-title">${tr('strategies.switch')}</div>
      <div class="discard-modal-body">${tr('strategies.switch_body')}</div>
      <div class="discard-modal-actions">
        <button class="btn" onclick="closeModeDiscardModal()">${tr('common.cancel')}</button>
        <button class="btn btn-danger" onclick="confirmModeSwitch('${targetMode}')">${tr('strategies.switch_yes')}</button>
      </div>
    </div>
  `;

  modal.onclick = (e) => {
    if (e.target === modal) closeModeDiscardModal();
  };

  const focusableSelectors = '.discard-modal-cancel, .discard-modal-confirm';
  const trapHandler = (e) => {
    if (e.key === 'Escape') {
      e.preventDefault();
      closeModeDiscardModal();
      return;
    }
    if (e.key !== 'Tab') return;
    const focusable = Array.from(modal.querySelectorAll(focusableSelectors))
      .filter(el => !el.disabled && el.offsetParent !== null);
    if (focusable.length === 0) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  };

  document.addEventListener('keydown', trapHandler);
  document.body.appendChild(modal);

  modal._trapHandler = trapHandler;
  modal._triggerElement = triggerElement;

  setTimeout(() => {
    const cancelBtn = modal.querySelector('.discard-modal-cancel');
    if (cancelBtn) cancelBtn.focus();
  }, 100);
}

function closeModeDiscardModal() {
  const modal = document.querySelector('.discard-modal-overlay');
  if (modal) {
    if (modal._trapHandler) {
      document.removeEventListener('keydown', modal._trapHandler);
    }
    const trigger = modal._triggerElement;
    modal.remove();
    if (trigger && typeof trigger.focus === 'function') {
      trigger.focus();
    }
  }
}

function confirmModeSwitch(targetMode) {
  closeModeDiscardModal();

  resetNewSubViewState();
  completeModeSwitch(targetMode);
}

function handleNewExit(event) {
  if (event) event.preventDefault();

  // Check if any mode has unsaved changes
  let isDirty = false;
  if (newSubViewState.currentMode === 'describe') {
    isDirty = false;
  } else if (newSubViewState.currentMode === 'blank') {
    isDirty = newSubViewState.blankForm.isDirty;
  } else {
    isDirty = newSubViewState.llmForm.isDirty || newSubViewState.llmForm.generatedCode !== null;
  }

  if (isDirty) {
    showNewExitDiscardModal();
  } else {
    navigateToSubView('list');
  }
}

function handleNewCancel() {
  handleNewExit();
}

function showNewExitDiscardModal() {
  const triggerElement = document.activeElement;

  const modal = document.createElement('div');
  modal.className = 'discard-modal-overlay';
  modal.setAttribute('role', 'dialog');
  modal.setAttribute('aria-modal', 'true');
  modal.setAttribute('aria-labelledby', 'new-exit-modal-title');
  modal.innerHTML = `
    <div class="discard-modal">
      <div class="discard-modal-title" id="new-exit-modal-title">${tr('strategies.leave')}</div>
      <div class="discard-modal-body">${tr('strategies.leave_body')}</div>
      <div class="discard-modal-actions">
        <button class="btn" onclick="closeNewExitDiscardModal()">${tr('common.cancel')}</button>
        <button class="btn btn-danger" onclick="confirmNewExit()">${tr('strategies.leave_yes')}</button>
      </div>
    </div>
  `;

  modal.onclick = (e) => {
    if (e.target === modal) closeNewExitDiscardModal();
  };

  const focusableSelectors = '.discard-modal-cancel, .discard-modal-confirm';
  const trapHandler = (e) => {
    if (e.key === 'Escape') {
      e.preventDefault();
      closeNewExitDiscardModal();
      return;
    }
    if (e.key !== 'Tab') return;
    const focusable = Array.from(modal.querySelectorAll(focusableSelectors))
      .filter(el => !el.disabled && el.offsetParent !== null);
    if (focusable.length === 0) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  };

  document.addEventListener('keydown', trapHandler);
  document.body.appendChild(modal);

  modal._trapHandler = trapHandler;
  modal._triggerElement = triggerElement;

  setTimeout(() => {
    const cancelBtn = modal.querySelector('.discard-modal-cancel');
    if (cancelBtn) cancelBtn.focus();
  }, 100);
}

function closeNewExitDiscardModal() {
  const modal = document.querySelector('.discard-modal-overlay');
  if (modal) {
    if (modal._trapHandler) {
      document.removeEventListener('keydown', modal._trapHandler);
    }
    const trigger = modal._triggerElement;
    modal.remove();
    if (trigger && typeof trigger.focus === 'function') {
      trigger.focus();
    }
  }
}

function confirmNewExit() {
  closeNewExitDiscardModal();
  resetNewSubViewState();
  navigateToSubView('list');
}

async function handleBlankSave() {
  const nameInput = document.getElementById('blank-name-input');
  const textarea = document.getElementById('blank-editor-textarea');
  const saveBtn = document.getElementById('blank-save-btn');

  if (!nameInput || !textarea || !saveBtn) return;

  const name = nameInput.value.trim();
  const source = textarea.value;

  if (!name || saveBtn.disabled) return;

  saveBtn.disabled = true;
  saveBtn.textContent = tr('common.saving');

  try {
    const response = await fetch('/api/strategies', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        name: name,
        source: source,
        language: newSubViewState.blankForm.language,
      })
    });

    if (!response.ok) {
      if (response.status === 409) {
        throw new Error(tr('strategies.exists', { name }));
      }
      throw new Error(`Save failed: ${response.status}`);
    }

    const result = await response.json();

    // Clear blank-form dirty flag — the strategy is now persisted, so the
    // "discard unsaved work?" prompt would be a lie if the user leaves.
    await giveToTeam(name);
    resetNewSubViewState();

    // Navigate to the editor for the new strategy
    navigateToSubView('editor', name);

  } catch (error) {
    console.error('[strategies.js] Failed to save blank strategy:', error);

    // Show error in validation area
    const errorDiv = document.getElementById('blank-name-error');
    if (errorDiv) {
      errorDiv.textContent = error.message;
      errorDiv.style.display = 'block';
    }

  } finally {
    if (saveBtn) {
      saveBtn.disabled = false;
      saveBtn.textContent = tr('common.save');
    }
  }
}

// Turn a server error payload into human-readable text. FastAPI 422s return
// `detail` as an ARRAY of {loc, msg, type} objects; naive string interpolation
// renders that as "[object Object]". Handle string / array / object shapes so
// the user sees the actual reason (e.g. "prompt: String should have at most
// 32768 characters").
function formatErrorDetail(detail) {
  if (detail == null) return '';
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail.map(item => {
      if (item && typeof item === 'object' && item.msg) {
        // loc is like ["body", "prompt"] — drop the leading "body" frame.
        const loc = Array.isArray(item.loc)
          ? item.loc.filter(p => p !== 'body').join('.')
          : '';
        return loc ? `${loc}: ${item.msg}` : item.msg;
      }
      return typeof item === 'string' ? item : JSON.stringify(item);
    }).join('; ');
  }
  if (typeof detail === 'object') return detail.msg || JSON.stringify(detail);
  return String(detail);
}

async function handleLLMGenerate() {
  const promptTextarea = document.getElementById('llm-prompt-textarea');
  const generateBtn = document.getElementById('llm-generate-btn');

  if (!promptTextarea || !generateBtn) return;

  // Empty prompt is OK — backend uses USER INTENT fallback prose. Only
  // block re-entry while an in-flight generation hasn't returned yet.
  const prompt = requestText(promptTextarea.value);
  if (newSubViewState.llmForm.isGenerating) return;

  const provider = newSubViewState.llmForm.provider;
  const model = newSubViewState.llmForm.model;
  if (!provider || !model) {
    newSubViewState.llmForm.generationError = tr('strategies.pick_first');
    rerenderLLMMode();
    return;
  }

  // Find the provider config to get type and url for custom providers
  const providerConfig = newSubViewState.llmForm.availableProviders.find(p => p.name === provider);
  const providerType = providerConfig?.type || null;
  const baseUrl = providerConfig?.url || null;

  // Backend (subprocess) doesn't save — it just returns validated code.
  // The user picks a final name in the post-generate panel and saves via
  // the existing handleLLMAccept flow (POST /api/strategies).
  // Server schema requires `name` even for generate; pass a placeholder.
  const placeholderName = `gen-${Date.now()}`;

  newSubViewState.llmForm.isGenerating = true;
  newSubViewState.llmForm.generationError = null;
  updateLLMGenerateButton();  // flips label to "Generating..."
  const stopStatusTicker = startLLMGenerateStatus(provider, model);

  try {
    const payload = {
      name: placeholderName,
      prompt,
      provider,
      model,
      language: newSubViewState.llmForm.language
    };
    // Include provider_type and base_url for custom providers (ollama, vllm, etc.)
    if (picks().team) payload.team = picks().team;
    if (providerType) payload.provider_type = providerType;
    if (baseUrl) payload.base_url = baseUrl;

    const response = await fetch('/api/strategies/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const result = await response.json();

    if (response.ok && result.ok) {
      newSubViewState.llmForm.generatedCode = result.code;
      // Default name: <language>-<provider>-<model>-<ms-timestamp>. Sanitize defensively
      // so unusual model ids don't break the strategy-name regex (^[A-Za-z0-9_-]+$).
      const sanitize = s => String(s).replace(/[^A-Za-z0-9_-]/g, '-');
      const language = newSubViewState.llmForm.language || 'python';
      newSubViewState.llmForm.name = `${sanitize(language)}-${sanitize(provider)}-${sanitize(model)}-${Date.now()}`;
      // Stash the provenance so handleLLMAccept can write a truthful sidecar
      // (per ADR-0023). The server echoes back what we sent plus the
      // template_version it actually used.
      newSubViewState.llmForm.savedProvenance = {
        provider:               result.provider || provider,
        model:                  result.model || model,
        prompt:                 result.prompt != null ? result.prompt : prompt,
        template_version:       result.template_version || null,
        generation_latency_ms:  result.latency_ms != null ? result.latency_ms : null,
        generation_input_tokens: result.input_tokens != null ? result.input_tokens : null,
        generation_output_tokens: result.output_tokens != null ? result.output_tokens : null,
      };
    } else {
      const detail = formatErrorDetail(result.error || result.detail)
        || `HTTP ${response.status}`;
      // Diagnostic (stderr tail from the subprocess) — useful for path-mismatch
      // and other env issues. Concatenate when present.
      const diag = result.diagnostic ? `\n\n[diagnostic]\n${result.diagnostic}` : '';
      newSubViewState.llmForm.generationError = detail + diag;
    }
  } catch (error) {
    console.error('[strategies.js] Generation request failed:', error);
    newSubViewState.llmForm.generationError = tr('strategies.request_failed', { error: error.message });
  } finally {
    newSubViewState.llmForm.isGenerating = false;
    stopStatusTicker();
    rerenderLLMMode();
  }
}

// Reveals the in-flight status block and starts a 1Hz elapsed-seconds
// ticker. Returns a stop() callback to invoke in the request's finally
// block — caller owns lifecycle so a thrown fetch can't leak the timer.
function startLLMGenerateStatus(provider, model) {
  const status = document.getElementById('llm-generate-status');
  const text = document.getElementById('llm-generate-status-text');
  const elapsed = document.getElementById('llm-generate-elapsed');
  if (!status) return () => {};

  if (text) text.textContent = tr('strategies.generating_with', { model: `${provider}/${model}` });
  if (elapsed) elapsed.textContent = '0s';
  status.style.display = '';

  const startedAt = Date.now();
  const intervalId = setInterval(() => {
    if (!elapsed) return;
    const secs = Math.floor((Date.now() - startedAt) / 1000);
    elapsed.textContent = `${secs}s`;
  }, 1000);

  return () => {
    clearInterval(intervalId);
    // The post-generate render swaps the whole panel out, so DOM-cleanup
    // here is only for the error path (panel stays on the pre-generate body).
    if (status && status.isConnected) status.style.display = 'none';
  };
}

function rerenderLLMMode() {
  const modeBody = document.querySelector('.new-mode-body');
  if (modeBody) {
    modeBody.innerHTML = renderNewModeBody();
    setupLLMMode();
  }
}

function clearGenerationError() {
  newSubViewState.llmForm.generationError = null;

  // Re-render to hide the error
  const modeBody = document.querySelector('.new-mode-body');
  if (modeBody) {
    modeBody.innerHTML = renderNewModeBody();
    setupLLMMode();
  }
}

function handleLLMDiscard() {
  newSubViewState.llmForm.generatedCode = null;
  newSubViewState.llmForm.name = '';
  newSubViewState.llmForm.isDirty = false;

  // Re-render to go back to pre-generate state
  const modeBody = document.querySelector('.new-mode-body');
  if (modeBody) {
    modeBody.innerHTML = renderNewModeBody();
    setupLLMMode();
  }
}

function handleLLMRetry() {
  // For now, just go back to pre-generate and show the not-yet-wired message again
  handleLLMDiscard();
  setTimeout(() => {
    handleLLMGenerate();
  }, 100);
}

async function handleLLMAccept() {
  const nameInput = document.getElementById('generated-name-input');
  const acceptBtn = document.getElementById('llm-accept-btn');

  if (!nameInput || !acceptBtn || !newSubViewState.llmForm.generatedCode) return;

  const name = nameInput.value.trim();
  if (!name || acceptBtn.disabled) return;

  acceptBtn.disabled = true;
  acceptBtn.textContent = tr('common.saving');

  try {
    // Build the sidecar meta from the provenance we stashed at generate time.
    // Per ADR-0023, an LLM-generated strategy must include provider, model,
    // prompt, and template_version. Defensive fallback: if savedProvenance is
    // missing (shouldn't happen — generate must run before accept) we save
    // as 'manual' rather than blocking the user.
    const prov = newSubViewState.llmForm.savedProvenance;
    const meta = prov
      ? {
          provider:                 prov.provider,
          model:                    prov.model,
          created_by:               'llm',
          prompt:                   prov.prompt || '',
          template_version:         prov.template_version || 'unknown',
          generation_latency_ms:    prov.generation_latency_ms ?? null,
          generation_input_tokens:  prov.generation_input_tokens ?? null,
          generation_output_tokens: prov.generation_output_tokens ?? null,
        }
      : null;

    const response = await fetch('/api/strategies', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        name:     name,
        source:   newSubViewState.llmForm.generatedCode,
        meta:     meta,
        language: newSubViewState.llmForm.language,
      })
    });

    if (!response.ok) {
      if (response.status === 409) {
        throw new Error(tr('strategies.exists', { name }));
      }
      throw new Error(`Save failed: ${response.status}`);
    }

    const result = await response.json();

    // Clear LLM-form state — the work is now persisted, so leaving the
    // workflow should NOT trigger the "discard unsaved" modal. (The form
    // is destroyed when we navigate away anyway, but the dirty flag lives
    // on `newSubViewState` which outlives the DOM.)
    await giveToTeam(name);
    resetNewSubViewState();

    // Navigate to the editor for the new strategy
    navigateToSubView('editor', name);

  } catch (error) {
    console.error('[strategies.js] Failed to save LLM strategy:', error);

    // Show error in validation area
    const errorDiv = document.getElementById('generated-name-error');
    if (errorDiv) {
      errorDiv.textContent = error.message;
      errorDiv.style.display = 'block';
    }

  } finally {
    if (acceptBtn) {
      acceptBtn.disabled = false;
      acceptBtn.textContent = tr('strategies.accept');
    }
  }
}

// ── Strategy Actions ────────────────────────────────────────────
function openStrategyEditor(strategyName) {
  navigateToSubView('editor', strategyName);
}

/** From Design to Play: a new match with a team that plays this strategy at home. */
function playStrategy(name) {
  const teams = teamsWith(name).map((t) => t.slug);
  if (!teams.length) return;
  try {
    const form = JSON.parse(localStorage.getItem('ap_match_lastForm') || '{}');
    const last = form.a?.team;
    const home = teams.includes(last) ? last : teams.find((slug) => slug !== form.b?.team) || teams[0];
    localStorage.setItem('ap_match_lastForm', JSON.stringify({ ...form, a: { team: home } }));
  } catch { /* the form opens without it */ }
  window.location.hash = '#/matches/new';
}

function openDeleteStrategyConfirm(strategyName) {
  showDeleteConfirmModal({
    title: tr('strategies.delete', { name: strategyName }),
    body: teamsWith(strategyName).length ? tr('strategies.delete_played', { who: playedBy(strategyName) }) : tr('strategies.delete_body'),
    expectedText: strategyName,
    onConfirm: async (ctx) => {
      ctx.setBusy(tr('common.deleting'));
      const response = await fetch(`/api/strategies/${strategyName}`, { method: 'DELETE' });
      if (!response.ok) {
        ctx.setError(tr('common.delete_failed'));
        console.error(`[strategies.js] DELETE /api/strategies/${strategyName} → ${response.status}`);
        return;
      }
      ctx.close();
      await loadStrategies();
    },
  });
}

// ── Utility Functions ───────────────────────────────────────────
function updateSubtitle(subtitle) {
  window.dispatchEvent(new CustomEvent('shell:subtitleChanged', {
    detail: { subtitle }
  }));
}

// ── Main Section API ────────────────────────────────────────────
function activate(route = {}) {

  // Parse route and render appropriate sub-view
  const { subView, strategyName } = parseRoute(route);

  if (subView === 'list') {
    removeBackButton();
    renderListSubView();
  } else if (subView === 'editor') {
    addBackButton(handleEditorExit);
    renderEditorSubView(strategyName);
  } else if (subView === 'new') {
    addBackButton(handleNewExit);
    renderNewSubView();
  }
}

// ── Top-strip tr('common.back') button ─────────────────────────────
// Mirrors the matches-replay pattern: parks the back affordance in the
// App Shell's #right-cap so it's always in the same spot regardless of
// section/sub-view. The handler defers to the editor/new-specific exit
// callback so dirty-check confirm modals still fire correctly.
function addBackButton(exitHandler) {
  const rightCap = document.getElementById('right-cap');
  if (!rightCap) return;

  // Reuse the existing button if present so we don't churn DOM, but always
  // re-bind onclick to the current handler. The previous early-return when
  // a button already existed left the handler bound to whichever sub-view
  // installed it FIRST — e.g. transitioning new→editor (post-save) kept the
  // back button calling handleNewExit, which then checked the new-form's
  // (now-stale) dirty state and popped a spurious tr('strategies.leave')
  // modal even though the strategy had just been saved.
  let backBtn = rightCap.querySelector('.strategies-back-btn');
  if (!backBtn) {
    backBtn = document.createElement('button');
    backBtn.className = 'btn-link strategies-back-btn';
    backBtn.textContent = tr('common.back');
    rightCap.innerHTML = '';
    rightCap.appendChild(backBtn);
  }
  backBtn.onclick = (e) => {
    if (typeof exitHandler === 'function') {
      exitHandler(e);
    } else {
      navigateToSubView('list');
    }
  };
}

function removeBackButton() {
  const rightCap = document.getElementById('right-cap');
  const backBtn = rightCap && rightCap.querySelector('.strategies-back-btn');
  if (backBtn) backBtn.remove();
}

function deactivate() {
  // Looking something up in the guide or watching a match must not cost your changes.
  const editor = document.getElementById('editor-textarea');
  if (currentSubView === 'editor' && isDirty && editor) unsaved = { name: currentStrategyName, source: editor.value };

  // Clean up any modals
  dismissOpenDeleteConfirmModal();
  // Tear down the right-cap back button so it doesn't linger when the
  // user navigates to a different top-level section.
  removeBackButton();

}

// ── Export Section Object ───────────────────────────────────────
window.strategiesSection = {
  activate,
  deactivate
};

// Expose handlers that inline onclick="..." attributes call. Without these,
// `<script type="module">` keeps the functions in module scope and clicks
// silently fail because window.<name> is undefined.
window.navigateStrategiesSubView = navigateToSubView;
window.loadStrategies = loadStrategies;
window.openStrategyEditor = openStrategyEditor;
window.playStrategy = playStrategy;
window.openDeleteStrategyConfirm = openDeleteStrategyConfirm;
// closeDeleteStrategyModal / confirmDeleteStrategy removed 2026-04-25 — the
// shared modals.js helper wires its own event listeners; no inline onclick
// refs remain to need a window-global.

// Editor handlers
window.handleEditorExit = handleEditorExit;
window.handleEditorCancel = handleEditorCancel;
window.handleSave = handleSave;
window.handleSaveAs = handleSaveAs;
window.closeDiscardChangesModal = closeDiscardChangesModal;
window.confirmDiscardChanges = confirmDiscardChanges;
window.loadStrategyForEditor = loadStrategyForEditor;

// New sub-view handlers
window.handleNewExit = handleNewExit;
window.handleNewCancel = handleNewCancel;
window.switchNewMode = switchNewMode;
window.closeModeDiscardModal = closeModeDiscardModal;
window.confirmModeSwitch = confirmModeSwitch;
window.closeNewExitDiscardModal = closeNewExitDiscardModal;
window.confirmNewExit = confirmNewExit;
window.handleBlankSave = handleBlankSave;
window.handleLLMGenerate = handleLLMGenerate;
window.clearGenerationError = clearGenerationError;
window.handleLLMDiscard = handleLLMDiscard;
window.handleLLMRetry = handleLLMRetry;
window.handleLLMAccept = handleLLMAccept;
window.handleLLMProviderChange = handleLLMProviderChange;
window.handleLLMModelChange = handleLLMModelChange;
window.switchBlankLanguage = switchBlankLanguage;
window.switchLLMLanguage = switchLLMLanguage;

