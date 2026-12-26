// guide.js: the tactics guide, a reader for the soccer-tactics skill (issue #238).
// Routes: #/guide, #/guide/<topic id>

import { esc } from './list-row.js';
import { markdown } from './markdown.js';
import { loadGuide, pick } from './tactics-picks.js';

const $ = (id) => document.getElementById(id);
let groups = [];

function build() {
  $('section-guide').innerHTML = `
    <div class="guide">
      <aside class="guide-index">
        <input id="guide-search" class="ipt" type="search" placeholder="Search: false nine, 高位逼抢" aria-label="Search the guide">
        <nav id="guide-topics" aria-label="Topics"></nav>
        <a class="guide-download" href="/api/tactics/skill.zip" download>Download as a skill</a>
      </aside>
      <article class="guide-article" id="guide-article" tabindex="-1"></article>
    </div>`;
  $('guide-search').oninput = renderIndex;
}

const matches = (topic, words) => {
  const text = `${topic.title} ${topic.aliases.join(' ')} ${topic.text}`.toLowerCase();
  return words.every((word) => text.includes(word));
};

function renderIndex() {
  const words = $('guide-search').value.toLowerCase().split(/\s+/).filter(Boolean);
  const current = location.hash.split('/')[2];
  // A topic called what you typed comes before one that only mentions it.
  const inName = (t) => words.length && words.every((w) => `${t.title} ${t.aliases.join(' ')}`.toLowerCase().includes(w));
  const html = groups.map((group) => {
    const found = group.topics.filter((t) => matches(t, words)).sort((a, b) => inName(b) - inName(a));
    return found.length ? `<h2>${esc(group.title)}</h2><ul>${found.map((t) => `
      <li><a href="#/guide/${t.id}"${t.id === current ? ' aria-current="page"' : ''}>${esc(t.title)}</a></li>`).join('')}</ul>` : '';
  }).join('');
  $('guide-topics').innerHTML = html || '<p class="guide-none">Nothing found.</p>';
}

/** Draw the slots of a formation: where they stand with the ball and in the block. */
function pitch(text) {
  const rows = text.split('\n').filter((l) => /^\| [^-|]/.test(l)).map((l) => l.split('|').map((c) => c.trim()).slice(1, 5));
  if (rows[0]?.join() !== 'Slot,lat,attack,block') return '';
  // "±0.85 / ±0.55": both sides, first with the ball, then without. "line" is the offside line.
  const lats = (cell) => { const n = Math.abs(parseFloat(cell.replace('±', ''))); return cell.includes('±') ? [-n, n] : [parseFloat(cell)]; };
  const dots = (phase) => rows.slice(1).flatMap(([slot, lat, attack, block]) => {
    const parts = lat.split('/');
    const adv = phase === 'attack' ? attack : block;
    const y = adv === 'line' ? 0.85 : parseFloat(adv);
    return lats(parts[phase === 'attack' ? 0 : parts.length - 1].trim()).map((x) => ({ slot, x, y }));
  }).filter(({ x, y }) => Number.isFinite(x) && Number.isFinite(y));
  const field = (phase, title) => `
    <figure><svg viewBox="0 0 136 210" role="img" aria-label="${title}">
      <g fill="none" stroke="var(--line)"><rect x="4" y="4" width="128" height="202"/><path d="M4 105 H132 M36 4 V34 H100 V4 M36 206 V176 H100 V206"/><circle cx="68" cy="105" r="18"/></g>
      ${dots(phase).map(({ slot, x, y }) => `<circle cx="${68 + x * 64}" cy="${206 - y * 202}" r="6" fill="var(--a)"><title>${esc(slot)}</title></circle>`).join('')}
      <circle cx="68" cy="${phase === 'attack' ? 184 : 197}" r="6" fill="none" stroke="var(--a)" stroke-width="2"><title>goalkeeper</title></circle>
    </svg><figcaption>${title}</figcaption></figure>`;
  return `<div class="guide-pitch">${field('attack', 'With the ball')}${field('block', 'Without the ball')}</div>`;
}

function renderTopic(id) {
  const article = $('guide-article');
  const group = groups.find((g) => g.topics.some((t) => t.id === id));
  if (!group) {
    article.innerHTML = `
      <h1>Football tactics for strategy code</h1>
      <p>What a formation, a style or a role means for a player who decides ten times a second: where to stand, when to run, when to press. The same text goes to the model when you <a href="#/strategies/new">write a strategy with an LLM</a> and name a topic.</p>
      <div class="guide-start">${groups.map((g) => `
        <a href="#/guide/${g.topics[0].id}"><strong>${esc(g.title)}</strong><span>${g.topics.slice(0, 4).map((t) => esc(t.title)).join(', ')}${g.topics.length > 4 ? ` and ${g.topics.length - 4} more` : ''}</span></a>`).join('')}
      </div>`;
    return;
  }
  const topic = group.topics.find((t) => t.id === id);
  article.innerHTML = `
    <header>
      <h1>${esc(topic.title)}</h1>
      ${topic.choice ? '<button class="btn btn-primary" id="guide-use">Use in a new strategy</button>' : ''}
    </header>
    ${topic.aliases.length ? `<p class="guide-aliases">Also called ${topic.aliases.map(esc).join(', ')}</p>` : ''}
    ${group.id === 'formations' ? pitch(topic.text) : ''}
    ${markdown(topic.text)}`;
  if ($('guide-use')) $('guide-use').onclick = () => { pick(group.id, topic.title); location.hash = '#/strategies/new'; };
  article.scrollTop = 0;
}

window.guideSection = {
  async activate({ subsection }) {
    if (!$('guide-article')) build();
    window.shell?.updateSubtitle('TACTICS GUIDE');
    try {
      groups = await loadGuide();
    } catch (error) {
      console.error('[guide]', error);
      $('guide-article').innerHTML = '<p>Could not load the guide. Is the server running?</p>';
      return;
    }
    renderIndex();
    renderTopic(subsection);
    document.querySelector('.guide-index [aria-current]')?.scrollIntoView({ block: 'nearest' });
  },
};
