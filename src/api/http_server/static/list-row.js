// list-row.js — one row for every list in the app: matches, strategies,
// arena series, cups, leagues, match configs, teams. Styles: design-system.css.

export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => (
  { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

/** "25 Dec 2026, 21:20" in the reader's own time zone and language. */
export function formatWhen(iso) {
  const date = iso ? new Date(iso) : null;
  if (!date || Number.isNaN(date.getTime())) return '—';
  return date.toLocaleString(Lang.locale(), { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

/** The shirt of a team, beside its name. */
export const shirt = (color) => `<i class="kit" style="background:${/^#[0-9a-f]{6}$/i.test(color) ? color : 'var(--line-2)'}"></i>`;

/** What a strategy is called in the reader's language; its file name where nobody translated it. */
export const strategyName = (name) => Lang.strategy(name).name || Lang.text(name);

export function statusPill(status) {
  if (!status) return '';
  return `<span class="status-pill is-${esc(status)}">${esc(Lang.or(`run.${status}`, status))}</span>`;
}

/**
 * `title` and `detail` are HTML: escape names with esc(). `open` and the
 * `run` of each action are JavaScript for an inline handler.
 */
export function listRow({ id, title, detail, when, status, label, open, actions = [], tag = 'data-id' }) {
  return `
    <div class="list-row" role="listitem" ${tag}="${esc(id)}">
      <div class="list-row-content" role="button" tabindex="0" aria-label="${esc(label)}"
           onclick="${esc(open)}"
           onkeydown="if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); ${esc(open)}; }">
        <div class="list-row-line-1">${title}</div>
        <div class="list-row-line-2">${detail}</div>
      </div>
      ${status ? statusPill(status) : ''}
      ${when ? `<div class="list-row-when">${esc(formatWhen(when))}</div>` : ''}
      <div class="list-row-actions">
        ${actions.map((a) => `<button class="btn btn-sm${a.danger ? ' btn-danger' : ''}" onclick="${esc(a.run)}" aria-label="${esc(tr('list.action', { action: a.name, what: label }))}">${esc(a.name)}</button>`).join('')}
      </div>
    </div>`;
}

const skeleton = '<div class="list-row skeleton" aria-hidden="true"><div class="list-row-content"><div class="list-row-line-1">&nbsp;</div><div class="list-row-line-2">&nbsp;</div></div></div>';
export const loadingRows = (n = 3) => skeleton.repeat(n);

/** What a page shows when the thing in its address does not exist. */
export const notFound = (text, list) => `
  <div class="list-empty-state">
    <div class="empty-heading">${esc(text)}</div>
    <div class="empty-subtext">${tr('list.gone')}</div>
    <a class="btn" href="${esc(list)}">${tr('common.back_to_list')}</a>
  </div>`;
