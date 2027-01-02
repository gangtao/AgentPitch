/* Charts for teams and players: TeamCharts.<name>(data, options) -> a string of HTML or SVG.

   One rule for all of them: whoever sees one for the first time understands it without an explanation. So the value itself comes
   first, as a bar or a place on a scale, and a comparison is one small mark on it.

   charts.js and charts.css are used twice: by the pages of Design → Teams (team-pages.js), and as copies in tools/browser/ of
   the content repository, whose team browser is one HTML file. Change them here and copy them there, so that both stay the same.

   Pure functions: no network, no library, no knowledge of the page. Every text, number and link comes from the caller, already
   in the reader's language; everything is escaped here. What is null or missing is left out or shown as "–", never as zero.
   Colours are the CSS variables named at the head of charts.css; shirt colours of clubs are data.

   bars(groups)       A bar for each figure, from 0 to its maximum.
     groups: [{title?, rows: [{label, at, max, value?, mark?, note?}]}]
       at, max: numbers; value: text at the end, otherwise `at`; mark: a number, drawn as a small line (the mean of the others);
       note: a few soft words behind it
   steps(groups)      Settings with ordered steps: a slider that shows which one is chosen.
     groups: [{title?, rows: [{label, value, at?, ends?: [first, last], count?, help?}]}]
       at: index of the step, from 0; count: number of steps; without them only the text is shown (settings that have no order)
   depth(rows, {first, bench, none})   Who starts and who is on the bench, by position: a table.
     rows: [{label, players: [{name, value, first?, out?, href?}]}], best first; value: text; out: text why he cannot play;
       first, bench: heads of the columns; none: text for an empty bench
   scatter(points, {width, height?, x, y, label, join?, note?, table})   Two figures against each other.
     points: [{label, x, y, href?, colors?: [shirt, hem]}]; colors: drawn as a shirt, otherwise a dot
     x, y: {label, show?, mean?, more?, less?}; show: number -> text; mean: text, draws the average;
       more, less: words for a high and a low figure, written into the corners; on both axes or on none
     width: in CSS pixels, so that text keeps its size; table: text on the button that opens the table behind the chart
   compare(groups, {who})   Two to four players or clubs next to each other, a bar for each; the better one is dark.
     who: [{label, sub?, href?, extra?}]; extra: HTML of the caller
     groups: [{title?, rows: [{label, values: [number|text|null], max?, lower?, even?, show?}]}]; without max only the numbers; texts are shown as they are;
       lower: less is better; even: neither is better */
globalThis.TeamCharts = (() => {
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt() + ';');
  const n1 = x => +x.toFixed(1), known = v => v != null && Number.isFinite(v), plain = v => String(v);
  const block = (kind, groups, row) => groups.filter(g => g.rows.length).map(g =>
    `<div class="tc ${kind}">${g.title ? `<h3>${esc(g.title)}</h3>` : ''}<ul>${g.rows.map(row).join('')}</ul></div>`).join('');
  const share = (v, max) => n1(Math.max(0, Math.min(1, v / max)) * 100);
  const rail = (at, max, mark) => `<span class="tc-rail" aria-hidden="true">${known(at) ? `<i style="width:${share(at, max)}%"></i>` : ''}${known(mark) ? `<u style="left:${share(mark, max)}%"></u>` : ''}</span>`;

  const bars = groups => groups.filter(g => g.rows.length).map(g => block(`tc-bars${g.rows.some(r => r.note) ? ' noted' : ''}`, [g], r =>
    `<li><span>${esc(r.label)}</span>${rail(r.at, r.max, r.mark)}<b>${known(r.at) ? esc(r.value ?? r.at) : '–'}</b>${r.note ? `<small>${esc(r.note)}</small>` : ''}</li>`)).join('');

  const steps = groups => block('tc-steps', groups, r => {
    const scale = known(r.at) && r.count > 1, [a, b] = r.ends || ['', ''];
    return `<li><span>${esc(r.label)}</span><b>${esc(r.value)}</b>${scale ? `<span class="tc-scale" aria-hidden="true"><small>${esc(a)}</small><span>${
      Array.from({length: r.count}, (_, i) => `<i${i === r.at ? ' class="me"' : ''} style="left:${n1(i / (r.count - 1) * 100)}%"></i>`).join('')}</span><small>${esc(b)}</small></span>` : ''}${r.help ? `<p>${esc(r.help)}</p>` : ''}</li>`;
  });

  function depth(rows, o) {
    const one = p => {
      const body = `${esc(p.name)} <span>${esc(p.value ?? '–')}</span>`;
      return `<div${p.out ? ' class="out"' : ''}>${p.href ? `<a href="${esc(p.href)}">${body}</a>` : body}${p.out ? `<small>${esc(p.out)}</small>` : ''}</div>`;
    };
    return `<div class="tc tc-depth"><table><thead><tr><th></th><th scope="col">${esc(o.first)}</th><th scope="col">${esc(o.bench)}</th></tr></thead><tbody>${rows.map(r => {
      const first = r.players.filter(p => p.first), bench = r.players.filter(p => !p.first);
      return `<tr><th scope="row">${esc(r.label)}</th><td class="first">${first.map(one).join('')}</td><td>${bench.map(one).join('') || `<span class="none">${esc(o.none)}</span>`}</td></tr>`;
    }).join('')}</tbody></table></div>`;
  }

  const wide = (s, size) => [...String(s)].reduce((w, c) => w + (c > '\u2e7f' ? 1 : /[A-ZÄÖÜmwMW@%]/.test(c) ? .76 : /[iljtf.,'’ ]/.test(c) ? .33 : .58), 0) * size;
  const hits = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
  function ticks(lo, hi, about) {
    const raw = (hi - lo) / about, p = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].find(k => k * p >= raw) * p, out = [];
    for (let v = Math.ceil(lo / step - 1e-9) * step; v <= hi + step * 1e-6; v += step) out.push(+v.toPrecision(10));
    return out;
  }
  const SHIRT = 'M8 3 L3 6 L1 12 L5 13.5 L5 22 L19 22 L19 13.5 L23 12 L21 6 L16 3 C15 5.2 9 5.2 8 3Z';
  /* A place for each name next to its mark where nothing else stands; null when there is none. The lonely ones on the edge come first. */
  function arrange(marks, box, taken, size) {
    const r = 11, h = size * 1.2, busy = [...marks.map(m => ({x: m.x - 8, y: m.y - 8, w: 16, h: 16})), ...taken], out = marks.map(() => null);
    const near = marks.map(m => marks.filter(q => Math.abs(q.x - m.x) < 70 && Math.abs(q.y - m.y) < 26).length);
    for (const i of marks.map((_, i) => i).sort((a, b) => near[a] - near[b])) {
      const m = marks[i], w = wide(m.label, size) + 2;
      const spots = [[r, -h / 2], [-r - w, -h / 2], [-w / 2, -r - h + 2], [-w / 2, r - 2], [r - 4, -h - 4], [r - 4, 4], [-w - r + 4, -h - 4], [-w - r + 4, 4],
        ...[-r - h + 2, r - 2].flatMap(y => [[-w + 6, y], [-6, y]])];
      for (const [dx, dy] of spots) {
        const b = {x: m.x + dx, y: m.y + dy, w, h};
        if (b.x < box.x || b.y < box.y || b.x + w > box.x + box.w || b.y + h > box.y + box.h || busy.some(q => hits(b, q))) continue;
        busy.push(b); out[i] = b; break;
      }
    }
    return out;
  }
  function scatter(points, o) {
    const ps = points.filter(p => known(p.x) && known(p.y));
    if (ps.length < 2) return '';
    const W = Math.round(o.width || 700), H = Math.round(o.height || Math.min(560, Math.max(330, W * .62))), size = 13;
    // Room inside the frame, so that no mark stands on the words in the corners.
    const axis = (a, k, about, free) => {
      const v = ps.map(p => p[k]), l = Math.min(...v), h = Math.max(...v), pad = (h - l || Math.abs(h) || 1) * free / (1 - 2 * free), lo = l - pad, hi = h + pad;
      return {...a, lo, hi, show: a.show || plain, ticks: ticks(lo, hi, about), avg: v.reduce((s, x) => s + x, 0) / v.length};
    };
    const X = axis(o.x, 'x', W < 500 ? 4 : 7, .05), Y = axis(o.y, 'y', 5, 30 / (H - 72));
    const left = 14 + Math.max(...Y.ticks.map(v => wide(Y.show(v), 12))), box = {x: left, y: 26, w: W - left - 8, h: H - 26 - 46}, right = box.x + box.w, foot = box.y + box.h;
    const at = (a, v) => (v - a.lo) / (a.hi - a.lo);
    const px = v => n1(box.x + at(X, v) * box.w), py = v => n1(foot - at(Y, v) * box.h);
    const marks = ps.map(p => ({...p, px: p.x, py: p.y, x: px(p.x), y: py(p.y)}));
    const text = (x, y, s, more = '') => `<text x="${n1(x)}" y="${n1(y)}" ${more}>${esc(s)}</text>`, taken = [], notes = [];
    // Writes at the first of the places where no mark and no other word stands.
    const write = (s, ...places) => {
      for (const [x, y, end] of places) {
        const w = wide(s, 12), b = {x: end ? x - w : x, y: y - 12, w, h: 16};
        if (taken.some(q => hits(b, q)) || marks.some(m => hits(b, {x: m.x - 9, y: m.y - 9, w: 18, h: 18}))) continue;
        taken.push(b); notes.push(text(x, y, s, `class="soft"${end ? ' text-anchor="end"' : ''}`)); return;
      }
    };
    if (X.more && Y.more) {
      const xe = [X.less, X.more], ye = [Y.more, Y.less], join = o.join || ', ';
      [[0, 0], [1, 0], [0, 1], [1, 1]].forEach(([i, j]) => write(ye[j] + join + xe[i], [i ? right - 6 : box.x + 6, j ? foot - 8 : box.y + 16, i]));
    }
    if (X.mean) write(X.mean, [px(X.avg) + 4, foot - 26], [px(X.avg) - 4, foot - 26, true], [px(X.avg) + 4, box.y + 34], [px(X.avg) - 4, box.y + 34, true]);
    if (Y.mean) write(Y.mean, [right - 6, py(Y.avg) - 5, true], [right - 6, py(Y.avg) + 15, true], [box.x + 6, py(Y.avg) - 5], [box.x + 6, py(Y.avg) + 15]);
    const names = arrange(marks, box, taken, size);
    const mark = m => m.colors ? `<path d="${SHIRT}" transform="translate(${n1(m.x - 9)} ${n1(m.y - 10)}) scale(.76)" fill="${esc(m.colors[0])}" class="shirt"/><path d="M5 19H19V22H5Z" transform="translate(${n1(m.x - 9)} ${n1(m.y - 10)}) scale(.76)" fill="${esc(m.colors[1])}"/>`
      : `<circle cx="${m.x}" cy="${m.y}" r="5" class="dot"/>`;
    const tip = m => {
      const lines = [m.label, `${X.label} ${X.show(m.px)}`, `${Y.label} ${Y.show(m.py)}`, ...(m.more ? [m.more] : [])], w = Math.min(W - 4, Math.max(...lines.map(s => wide(s, size))) + 24), h = lines.length * 19 + 12;
      const x = Math.max(2, Math.min(W - w - 2, m.x + 14)), y = Math.max(2, Math.min(H - h - 2, m.y - h - 8));
      return `<g class="tip" aria-hidden="true"><circle cx="${m.x}" cy="${m.y}" r="13"/><rect x="${n1(x)}" y="${n1(y)}" width="${n1(w)}" height="${h}" rx="6"/>${lines.map((s, i) => text(x + 12, y + 21 + i * 19, s, i ? '' : 'class="strong"')).join('')}</g>`;
    };
    const order = [...ps].sort((a, b) => b.y - a.y);
    return `<figure class="tc tc-scatter"><svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="group" aria-label="${esc(o.label)}">
<path class="axis" d="M${box.x} ${box.y}V${foot}H${right}" aria-hidden="true"/>
<g aria-hidden="true">${X.mean ? `<path class="mean" d="M${px(X.avg)} ${box.y}V${foot}"/>` : ''}${Y.mean ? `<path class="mean" d="M${box.x} ${py(Y.avg)}H${right}"/>` : ''}
${X.ticks.map(v => text(Math.min(px(v), W - wide(X.show(v), 12) / 2), foot + 17, X.show(v), 'text-anchor="middle" class="soft"')).join('')}${Y.ticks.map(v => text(box.x - 7, py(v) + 4, Y.show(v), 'text-anchor="end" class="soft"')).join('')}
${text(right, H - 6, X.label, 'text-anchor="end"')}${text(0, 13, Y.label)}${notes.join('')}</g>
<g aria-hidden="true">${marks.map(mark).join('')}${names.map((b, i) => {
      // Anchored on the side of the mark: the width of the text is only an estimate.
      if (!b) return '';
      const mid = b.x + b.w / 2 - marks[i].x, end = Math.abs(mid) < 1 ? 1 : mid < 0 ? 2 : 0;
      return text([b.x + 1, b.x + b.w / 2, b.x + b.w - 1][end], b.y + b.h - 4, marks[i].label, `class="name" text-anchor="${['start', 'middle', 'end'][end]}"`);
    }).join('')}</g>
${marks.map(m => `<a ${m.href ? `href="${esc(m.href)}"` : 'tabindex="0" role="img"'} class="hit" aria-label="${esc([m.label, `${X.label} ${X.show(m.px)}`, `${Y.label} ${Y.show(m.py)}`, m.more].filter(Boolean).join(', '))}"><circle cx="${m.x}" cy="${m.y}" r="13" class="area"/>${tip(m)}</a>`).join('')}</svg>
${o.note ? `<figcaption>${esc(o.note)}</figcaption>` : ''}<details><summary>${esc(o.table)}</summary><table><thead><tr><th></th><th>${esc(X.label)}</th><th>${esc(Y.label)}</th></tr></thead><tbody>${order.map(p => `<tr><td>${esc(p.label)}</td><td>${esc(X.show(p.x))}</td><td>${esc(Y.show(p.y))}</td></tr>`).join('')}</tbody></table></details></figure>`;
  }

  function compare(groups, {who}) {
    const head = `<thead><tr><th></th>${who.map(w => `<th scope="col">${w.href ? `<a href="${esc(w.href)}">${esc(w.label)}</a>` : `<b>${esc(w.label)}</b>`}${w.sub ? `<small>${esc(w.sub)}</small>` : ''}${w.extra || ''}</th>`).join('')}</tr></thead>`;
    const row = r => {
      const show = r.show || plain, k = r.values.filter(known), best = r.even || k.length < 2 ? null : r.lower ? Math.min(...k) : Math.max(...k);
      return `<tr><th scope="row">${esc(r.label)}</th>${r.values.map(v => typeof v === 'string' ? `<td><b>${esc(v)}</b></td>` : `<td${best != null && known(v) && show(v) !== show(best) ? ' class="less"' : ''}>${!known(v) ? '–' : `${r.max ? rail(v, r.max) : ''}<b>${esc(show(v))}</b>`}</td>`).join('')}</tr>`;
    };
    return `<div class="tc tc-compare"><table style="--n:${who.length}">${head}${groups.filter(g => g.rows.length).map(g =>
      `<tbody>${g.title ? `<tr class="tc-group"><th scope="rowgroup" colspan="${who.length + 1}">${esc(g.title)}</th></tr>` : ''}${g.rows.map(row).join('')}</tbody>`).join('')}</table></div>`;
  }

  return {bars, steps, depth, scatter, compare, arrange};
})();
