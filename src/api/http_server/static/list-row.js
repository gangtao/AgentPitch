// list-row.js — one row for every list in the app: matches, strategies,
// arena series, cups, leagues, match configs, teams. Styles: design-system.css.

export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => (
  { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

/** "25 Dec 2026, 21:20" in the reader's own time zone and language. */
export function formatWhen(iso) {
  const date = iso ? new Date(iso) : null;
  if (!date || Number.isNaN(date.getTime())) return '—';
  return date.toLocaleString(undefined, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

export const count = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

const STATUS = { running: 'Running', pending: 'Waiting', complete: 'Finished', tied: 'Finished', errored: 'Failed' };

export function statusPill(status) {
  if (!status) return '';
  return `<span class="status-pill is-${esc(status)}">${esc(STATUS[status] || status)}</span>`;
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
        ${actions.map((a) => `<button class="btn btn-sm${a.danger ? ' btn-danger' : ''}" onclick="${esc(a.run)}" aria-label="${esc(`${a.name}: ${label}`)}">${esc(a.name)}</button>`).join('')}
      </div>
    </div>`;
}

const skeleton = '<div class="list-row skeleton" aria-hidden="true"><div class="list-row-content"><div class="list-row-line-1">&nbsp;</div><div class="list-row-line-2">&nbsp;</div></div></div>';
export const loadingRows = (n = 3) => skeleton.repeat(n);

/** What a page shows when the thing in its address does not exist. */
export const notFound = (text, list) => `
  <div class="list-empty-state">
    <div class="empty-heading">${esc(text)}</div>
    <div class="empty-subtext">It may have been deleted.</div>
    <a class="btn" href="${esc(list)}">Back to the list</a>
  </div>`;
