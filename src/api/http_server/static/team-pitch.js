// team-pitch.js: the eleven of a club on the pitch and its bench, and how two players change places.

import { esc } from './list-row.js';
import { roleLines } from './tactic-form.js';
import { SHIRT, shirtInk } from './squad-editor.js';

const W = 420, H = 540;
const color = (c) => (/^#[0-9a-f]{6}$/i.test(c) ? c : '#5b6872');

/** What fits under a shirt: the last part of a name, unless it is short. */
const short = (name) => (name.length > (/[\u2e80-\uffff]/.test(name) ? 5 : 8) ? name.split(/[\s·]/).pop() : name);

/** The shirt of a club, for its heading. */
export const clubShirt = (club) => `<svg class="club-shirt" viewBox="0 0 64 60" aria-hidden="true"><path d="${SHIRT}" fill="${color(club.color)}"/><path d="M13 50h38v8H13z" fill="${color(club.away)}"/></svg>`;

/**
 * `under(player)` is a second line below the name, `link(player)` where a click leads, `on` the chosen player.
 * With `editing` the players can be dragged, see wireSwaps.
 */
export function pitch(club, { under = () => '', link, on = null, editing = false }) {
  const men = club.squad.filter((p) => !p.bench).map((p) => {
    // Two centre-backs or two strikers stand so close that their names would touch.
    const side = Math.abs(p.x - 0.5) < 0.13 ? 0.5 + (p.x - 0.5) * 1.5 : p.x;
    const x = 44 + side * (W - 88), y = H - 50 - p.y * (H - 74), more = under(p);
    return `<g class="man${p === on ? ' on' : ''}" data-man="${p.index}" data-go="${esc(link(p))}" tabindex="0" role="link" aria-label="${esc([p.label, p.slot && Lang.or(`tactic.place.${p.slot}`, p.slot), more].filter(Boolean).join(', '))}">
      <circle class="ring" cx="${x}" cy="${y}" r="25"/><path d="${SHIRT}" transform="translate(${x - 20} ${y - 20}) scale(.625)" fill="${color(club.color)}"/>
      <text class="no" x="${x}" y="${y + 6}" fill="${shirtInk(color(club.color))}">${p.no}</text>
      <text class="name" x="${x}" y="${y + 33}">${esc(short(p.label))}</text>${more ? roleLines(more).map((line, n) => `<text class="more" x="${x}" y="${y + 47 + 12 * n}">${esc(line)}</text>`).join('') : ''}</g>`;
  }).join('');
  return `<svg class="club-pitch${on ? ' picked' : ''}${editing ? ' editing' : ''}" viewBox="0 0 ${W} ${H}" role="group" aria-label="${esc(club.label)}">
    <rect class="grass" width="${W}" height="${H}"/>${[0, 1, 2, 3].map((n) => `<rect class="mown" y="${67.5 + n * 135}" width="${W}" height="67.5"/>`).join('')}
    <g class="lines"><path d="M14 14H${W - 14}V${H - 14}H14ZM14 ${H / 2}H${W - 14}M100 14v78h220v-78M100 ${H - 14}v-78h220v78M158 14v27h104v-27M158 ${H - 14}v-27h104v27"/><circle cx="${W / 2}" cy="${H / 2}" r="46"/></g>${men}</svg>`;
}

/** The substitutes while the team is edited: to drag onto the pitch, or to open. */
export const benchOf = (club, { link, on = null }) => `<div class="club-bench" role="group" aria-label="${tr('squad.bench')}">${club.squad.filter((p) => p.bench).map((p) =>
  `<button type="button" class="bench-man${p === on ? ' on' : ''}" data-man="${p.index}" data-go="${esc(link(p))}"><b>${p.no}</b> ${esc(short(p.label))} <span>${tr(`squad.role_short.${p.role}`)}</span></button>`).join('')}</div>`;

/**
 * Two players change places: drag one onto the other, or press space on one and then on the other.
 * `swap(a, b)` gets their places in the squad, `say(text)` tells what is going on.
 */
export function wireSwaps(root, { nameOf, swap, say }) {
  let held = null, drag = null, dropped = false;
  const men = () => [...root.querySelectorAll('[data-man]')];
  const mark = (name, index) => men().forEach((el) => el.classList.toggle(name, Number(el.dataset.man) === index));
  const manAt = (x, y) => document.elementFromPoint(x, y)?.closest?.('[data-man]');
  const letGo = () => { held = null; mark('held', -1); };

  root.addEventListener('keydown', (event) => {
    const man = event.target.closest('[data-man]');
    if (!man || ![' ', 'Escape'].includes(event.key)) return;
    event.preventDefault();
    const index = Number(man.dataset.man);
    if (event.key === 'Escape' || index === held) { letGo(); say(''); return; }
    if (held === null) { held = index; mark('held', index); say(tr('browse.held', { name: nameOf(index) })); return; }
    const from = held;
    letGo();
    swap(from, index);
  });
  // A button is pressed when the space bar comes up again.
  root.addEventListener('keyup', (event) => { if (event.key === ' ' && event.target.closest('[data-man]')) event.preventDefault(); });

  root.addEventListener('pointerdown', (event) => {
    const man = event.target.closest('[data-man]');
    dropped = false;
    if (man && event.button === 0) drag = { from: Number(man.dataset.man), x: event.clientX, y: event.clientY, id: event.pointerId, ghost: null };
  });
  root.addEventListener('pointermove', (event) => {
    if (!drag || event.pointerId !== drag.id) return;
    if (!drag.ghost) {
      if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 6) return;
      root.setPointerCapture(drag.id);
      drag.ghost = document.createElement('div');
      drag.ghost.className = 'man-ghost';
      drag.ghost.textContent = nameOf(drag.from);
      document.body.append(drag.ghost);
      mark('held', drag.from);
    }
    drag.ghost.style.transform = `translate(${event.clientX + 12}px, ${event.clientY + 8}px)`;
    const page = root.closest('.config-tab-body'), box = page.getBoundingClientRect();
    if (event.clientY < box.top + 50) page.scrollTop -= 12;
    if (event.clientY > box.bottom - 50) page.scrollTop += 12;
    const over = manAt(event.clientX, event.clientY);
    mark('over', over && Number(over.dataset.man) !== drag.from ? Number(over.dataset.man) : -1);
  });
  const end = (event, done) => {
    if (!drag || event.pointerId !== drag.id) return;
    const { from, ghost } = drag;
    drag = null;
    if (!ghost) return;
    ghost.remove();
    dropped = true;                       // the click that follows opens nobody
    letGo();
    mark('over', -1);
    const over = done && manAt(event.clientX, event.clientY);
    if (over && Number(over.dataset.man) !== from) swap(from, Number(over.dataset.man));
  };
  root.addEventListener('pointerup', (event) => end(event, true));
  root.addEventListener('pointercancel', (event) => end(event, false));
  root.addEventListener('click', (event) => { if (dropped) { event.stopPropagation(); event.preventDefault(); dropped = false; } }, true);
}
