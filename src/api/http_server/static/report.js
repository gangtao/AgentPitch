// The match in figures: who did what until a moment, every shot, who pressed when, and the page that tells the story.
//
// The functions at the top only calculate, from the recorded ticks; the look is in report.css. app.js says who the
// men are and when something is shown. tools/match-viewer.html holds an exact copy.

'use strict';

(function () {
  const SIDES = ['team_a', 'team_b'];
  const held = (d) => d.goalkeeper_save === 'success' || d.goalkeeper_save === 'blocked';
  const isShot = (a) => a.action === 'Shoot' && a.result !== 'cooldown_blocked';

  // ── What happened ─────────────────────────────────────────────────

  /** Every shot: { tick, team, by, x, y, xg, header, end }. `end`: goal, saved, frame, blocked or off.
      The places are turned so that the home team always shoots to the right and the away team to the left. */
  function shotsOf(ticks, length, width) {
    const shots = [];
    let last = null;
    const put = (tick, team, by, spot, more) => {
      const right = spot[0] > length / 2, turn = right !== (team === 'team_a');
      const shot = { tick, team, by, x: turn ? length - spot[0] : spot[0], y: turn ? width - spot[1] : spot[1], xg: null, header: false, end: 'off', ...more };
      shots.push(shot);
      return shot;
    };
    for (const t of ticks) {
      for (const a of t.actions || []) {
        const d = a.details || {};
        const his = (by) => last && by === last.by && t.tick - last.tick < 60;
        if (isShot(a) && t.ball_position) last = put(t.tick, a.team, a.player_id, t.ball_position, { xg: d.xg ?? null, header: !!d.header });
        else if (d.goal_scored) { if (his(d.scored_by)) last.end = 'goal'; last = null; }
        else if (d.penalty_outcome) {        // older recordings: the penalty is part of the foul
          put(t.tick, d.restart_team, d.scored_by || d.kicker_id, d.restart_spot || d.position || t.ball_position, { end: d.penalty_outcome === 'goal' ? 'goal' : 'saved' });
          last = null;
        } else if (held(d)) { if (his(d.saved_from)) last.end = 'saved'; }
        else if (d.goal_frame) { if (his(d.shot_by)) last.end = 'frame'; }
        else if (d.shot_deflection && d.deflected_kick !== 'Pass' && his(d.deflected_from) && last.end === 'off') last.end = 'blocked';
      }
    }
    return shots;
  }

  /** Which team attacks to the right, from which tick on: at a kick-off everybody stands in his own half. */
  function waysOf(ticks, phases) {
    const ways = [];
    let next = 0;
    for (const t of ticks) {
      if (ways.length && !(next < phases.length && t.tick >= phases[next].tick)) continue;
      while (next < phases.length && t.tick >= phases[next].tick) next++;
      const at = t.player_positions, sum = { team_a: [0, 0], team_b: [0, 0] };
      if (!at) continue;
      for (const pid in at) { const s = sum[pid.slice(0, 6)]; if (s) { s[0] += at[pid][0]; s[1]++; } }
      if (sum.team_a[1] && sum.team_b[1]) ways.push([t.tick, sum.team_a[0] / sum.team_a[1] < sum.team_b[0] / sum.team_b[1] ? 'team_a' : 'team_b']);
    }
    return ways;
  }

  /** For each part of the match the share of its time that the ball was in the last third before a goal and those who defend it
      did not have it: [{ from, to, team_a, team_b }], under the team that attacks there. */
  function pressureOf(ticks, phases, length, total, parts) {
    const ways = waysOf(ticks, phases), size = total / parts;
    const out = Array.from({ length: parts }, (_, i) => ({ from: Math.round(i * size), to: Math.round((i + 1) * size), team_a: 0, team_b: 0 }));
    let w = 0;
    for (const t of ticks) {
      while (w + 1 < ways.length && ways[w + 1][0] <= t.tick) w++;
      const part = out[Math.min(parts - 1, Math.floor(t.tick / size))];
      if (!t.ball_position || !ways.length || !part) continue;
      const x = t.ball_position[0], right = ways[w][1], left = right === 'team_a' ? 'team_b' : 'team_a';
      const team = x > length * 2 / 3 ? right : x < length / 3 ? left : null;
      if (team && (!t.ball_possession || t.ball_possession === team)) part[team]++;
    }
    for (const part of out) for (const team of SIDES) part[team] /= size;
    return out;
  }

  const nobody = (team) => ({ team, goals: 0, own: 0, assists: 0, shots: 0, on_target: 0, xg: 0, passes: 0, completed: 0,
    tackles: 0, interceptions: 0, dribbles: 0, saves: 0, conceded: 0, fouls: 0, yellow: 0, red: 0, on: null, off: null });

  /** What everybody did until a tick: { id in the squad: figures }. `who(slot, tick)` says who played in a place.
      Goals, shots and saves are counted as in src/api/http_server/match_stats.py. */
  function menOf(ticks, until, who = (slot) => slot) {
    const men = {};
    let flying = null;                       // a pass on its way
    const him = (slot, tick) => {
      if (!slot || !/^team_[ab]/.test(slot)) return null;
      const id = who(slot, tick);
      return (men[id] = men[id] || nobody(slot.slice(0, 6)));
    };
    const arrives = (slot, team) => {        // who has the ball now?
      if (flying && flying.slot !== slot && flying.team === team) flying.man.completed++;
      flying = null;
    };
    for (const t of ticks) {
      if (t.tick > until) break;
      for (const a of t.actions || []) {
        const d = a.details || {}, man = him(a.player_id, t.tick);
        if (d.substitution) {
          (men[d.player_on] = men[d.player_on] || nobody(d.team)).on = t.tick;
          (men[d.player_off] = men[d.player_off] || nobody(d.team)).off = t.tick;
          continue;
        }
        // For fouls after which play had gone on
        for (const c of d.cards || []) {
          const late = him(c.player, t.tick);
          if (c.card === 'yellow') late.yellow++;
          if (c.card === 'red' || c.sent_off) { late.red++; late.off = t.tick; }
        }
        if (d.foul) {
          const bad = him(d.offender_id, t.tick);
          if (bad) {
            bad.fouls++;
            if (d.card === 'yellow') bad.yellow++;
            if (d.card === 'red' || d.sent_off) { bad.red++; bad.off = t.tick; }
          }
          if (d.penalty_outcome === 'goal') { const taker = him(d.scored_by || d.kicker_id, t.tick); if (taker) { taker.goals++; taker.on_target++; } }
        }
        if (d.restart_type) flying = null;
        if (d.goal_scored) {
          const scorer = him(d.scored_by, t.tick);
          if (scorer && scorer.team === d.goal_scored) { scorer.goals++; scorer.on_target++; }
          else if (scorer) scorer.own++;
          if (man) man.conceded++;
          flying = null;
          continue;
        }
        if (!man) continue;
        if (held(d)) {
          man.saves++;
          const from = him(d.saved_from, t.tick);
          if (from) from.on_target++;
          flying = null;
        }
        if (d.dribble_result === 'success' && !d.first_touch) man.dribbles++;
        if (d.ball_pickup === 'success') {
          if (flying && flying.team !== man.team) man.interceptions++;
          arrives(a.player_id, man.team);
        }
        if (a.action === 'Pass' && a.result === 'ok') {
          arrives(a.player_id, man.team);
          man.passes++;
          flying = { slot: a.player_id, team: man.team, man };
        } else if (isShot(a)) {
          arrives(a.player_id, man.team);
          man.shots++; man.xg += d.xg || 0;
        } else if (a.action === 'Clear' && a.result === 'ok') flying = null;
        else if (a.action === 'Tackle' && a.result === 'controlled') { man.tackles++; flying = null; }
      }
    }
    for (const g of window.Broadcast ? Broadcast.goalsOf(ticks) : []) {
      if (g.tick <= until && g.assist) him(g.assist, g.tick).assists++;
    }
    return men;
  }

  /** Both teams until a tick, the men added up: possession in percent, corners and offsides beside their figures. */
  function teamsOf(ticks, until) {
    const sum = { team_a: { ...nobody('team_a'), had: 0, corners: 0, offsides: 0 }, team_b: { ...nobody('team_b'), had: 0, corners: 0, offsides: 0 } };
    for (const man of Object.values(menOf(ticks, until))) {
      for (const key of Object.keys(man)) if (key !== 'team' && typeof man[key] === 'number') sum[man.team][key] += man[key];
    }
    for (const t of ticks) {
      if (t.tick > until) break;
      if (sum[t.ball_possession]) sum[t.ball_possession].had++;
      for (const { details: d } of t.actions || []) {
        if (d && d.restart_type === 'corner_kick' && sum[d.restart_team]) sum[d.restart_team].corners++;
        if (d && d.offside && sum[String(d.offender_id).slice(0, 6)]) sum[d.offender_id.slice(0, 6)].offsides++;
      }
    }
    const all = sum.team_a.had + sum.team_b.had, share = all ? Math.round(100 * sum.team_a.had / all) : 50;
    sum.team_a.possession = share;
    sum.team_b.possession = 100 - share;
    return sum;
  }

  // What a deed is worth for "player of the match". Goals decide matches, and a good keeper wins them too.
  const WORTH = { goals: 4, own: -2.5, assists: 2.5, on_target: 0.5, shots: 0.1, completed: 0.03, tackles: 0.5, interceptions: 0.3, dribbles: 0.3,
    saves: 0.9, conceded: -0.4, fouls: -0.2, yellow: -0.5, red: -3 };

  /** The id of the man who did most; the winners have a small advantage. */
  function bestOf(men, score) {
    const won = score.team_a === score.team_b ? null : score.team_a > score.team_b ? 'team_a' : 'team_b';
    let best = null, most = -Infinity;
    for (const [id, man] of Object.entries(men)) {
      const points = Object.entries(WORTH).reduce((sum, [deed, worth]) => sum + man[deed] * worth, man.team === won ? 0.6 : 0);
      if (points > most) { best = id; most = points; }
    }
    return best;
  }

  /** What to say about a man, the most important first: [[text key, values]], four at most. */
  function deedsOf(man, most = 4) {
    const said = [], say = (n, key, values = { n }) => { if (n) said.push([`report.deed.${key}`, values]); };
    say(man.goals, 'goals');
    say(man.assists, 'assists');
    say(man.saves, 'saves');
    if (man.shots > man.goals) say(man.shots, 'shots', { n: man.shots, m: man.on_target });
    if (man.tackles + man.interceptions > 1) say(man.tackles + man.interceptions, 'won');
    if (man.dribbles > 1) say(man.dribbles, 'dribbles');
    if (man.passes > 3) say(man.passes, 'passes', { n: man.passes, m: man.completed });
    return said.slice(0, most);
  }

  // ── Building blocks ───────────────────────────────────────────────
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }
  const NS = 'http://www.w3.org/2000/svg';
  function svg(tag, attributes, parent) {
    const e = document.createElementNS(NS, tag);
    for (const [name, value] of Object.entries(attributes)) e.setAttribute(name, value);
    parent?.append(e);
    return e;
  }

  /** Something in a drawing that explains itself when the pointer is on it, and leads to its moment. */
  function explain(host, mark, text, go) {
    const tip = host.querySelector('.report-tip') || host.appendChild(el('div', 'report-tip'));
    tip.hidden = true;
    const show = () => {
      const box = host.getBoundingClientRect(), at = mark.getBoundingClientRect();
      tip.textContent = text;
      tip.hidden = false;
      const x = at.left + at.width / 2 - box.left, half = tip.offsetWidth / 2;
      tip.style.left = `${Math.max(half, Math.min(box.width - half, x))}px`;
      tip.style.top = `${at.top - box.top - 6}px`;
    };
    for (const kind of ['pointerenter', 'focus']) mark.addEventListener(kind, show);
    for (const kind of ['pointerleave', 'blur']) mark.addEventListener(kind, () => { tip.hidden = true; });
    mark.setAttribute('aria-label', text);
    if (!go) return;
    mark.setAttribute('role', 'button');
    mark.setAttribute('tabindex', '0');
    mark.addEventListener('click', go);
    mark.addEventListener('keydown', (e) => { if (e.code === 'Enter' || e.code === 'Space') { e.preventDefault(); e.stopPropagation(); go(); } });
  }

  const MARKINGS = [[0, 0, 105, 68], [52.5, 0, 0.001, 68], [0, 13.8, 16.5, 40.4], [88.5, 13.8, 16.5, 40.4], [0, 24.8, 5.5, 18.4], [99.5, 24.8, 5.5, 18.4],
    [-2, 30.34, 2, 7.32], [105, 30.34, 2, 7.32]];

  /** All shots on one pitch, the home team's on the right. shots: shotsOf() with { text, go }; field: [length, width]. */
  function shotMap(shots, field) {
    const host = el('div', 'shot-map'), [length, width] = field;
    const pic = svg('svg', { viewBox: '-3 -1 111 70' }, host);
    const lines = svg('g', { class: 'lines' }, pic);
    for (const [x, y, w, h] of MARKINGS) svg('rect', { x, y, width: w, height: h }, lines);
    svg('circle', { cx: 52.5, cy: 34, r: 9.15 }, lines);
    // Large ones first, so that none is hidden; the goals on top.
    for (const s of [...shots].sort((a, b) => (a.end === 'goal') - (b.end === 'goal') || (b.xg || 0) - (a.xg || 0))) {
      const x = s.x / length * 105, y = s.y / width * 68, r = 0.95 + 3.2 * Math.sqrt(Math.min(0.8, s.xg ?? 0.1));
      const mark = svg('g', { class: `shot ${s.team === 'team_a' ? 'a' : 'b'} ${s.end}`, transform: `translate(${x} ${y})` }, pic);
      svg('circle', { class: 'reach', r: Math.max(3, r) }, mark);
      svg('circle', { class: 'dot', r }, mark);
      if (s.end === 'goal') svg('circle', { class: 'ring', r: r + 0.9 }, mark);
      explain(host, mark, s.text, s.go);
    }
    return host;
  }

  /** Bars along the match: up for the home team, down for the away team. marks: goals and red cards, { at, team, kind, text, go };
      axis: { at, text }; `at` is a share of the whole length. `half`: where half-time is, or null; `until`: the tick it is told up to. */
  function pressure(parts, { marks, half, until = Infinity, axis, text, go }) {
    const host = el('div', 'pressure'), pic = svg('svg', { viewBox: '0 0 900 150', preserveAspectRatio: 'none' }, host);
    const step = 900 / parts.length, top = Math.max(0.2, ...parts.flatMap((p) => [p.team_a, p.team_b]));
    parts.forEach((p, i) => {
      if (p.from > until) return;
      const bar = svg('g', { class: 'part' }, pic);
      svg('rect', { class: 'reach', x: i * step, y: 0, width: step, height: 150 }, bar);
      for (const [team, cls] of [['team_a', 'a'], ['team_b', 'b']]) {
        const h = p[team] / top * 62;
        if (h > 0.5) svg('rect', { class: cls, x: i * step + 1.5, width: step - 3, y: cls === 'a' ? 74 - h : 76, height: h }, bar);
      }
      explain(host, bar, text(p), () => go(p.from));
    });
    svg('line', { class: 'middle', x1: 0, x2: 900, y1: 75, y2: 75 }, pic);
    if (half !== null) svg('line', { class: 'half', x1: half * 900, x2: half * 900, y1: 0, y2: 150 }, pic);
    for (const m of marks) {
      const mark = el('button', `pressure-mark ${m.kind} ${m.team === 'team_a' ? 'a' : 'b'}`);
      mark.type = 'button';
      mark.style.left = `${m.at * 100}%`;
      explain(host, mark, m.text, m.go);
      host.append(mark);
    }
    const scale = el('div', 'pressure-axis');
    for (const { at, text: words } of axis) {
      const label = el('span', '', words);
      label.style.left = `${at * 100}%`;
      scale.append(label);
    }
    host.append(scale);
    return host;
  }

  /** The figures of both teams, with a bar that is shared out between them: [{ label, a, b, text, said }]; `text` turns a number into words, `said` are the words of both. */
  function figures(rows) {
    const host = el('div', 'figures');
    rows.forEach(({ label, a, b, text = String, said = [text(a), text(b)] }, n) => {
      const row = el('div', 'figure'), bar = el('div', 'share'), all = a + b;
      row.style.setProperty('--n', n);
      row.append(el('b', a > b ? 'more' : '', said[0]), el('span', '', label), el('b', b > a ? 'more' : '', said[1]), bar);
      for (const [cls, value] of [['a', a], ['b', b]]) {
        const part = el('i', cls);
        part.style.flexGrow = all ? value / all : 0.5;
        if (!all) part.classList.add('none');
        else if (!value) part.hidden = true;
        bar.append(part);
      }
      host.append(row);
    });
    return host;
  }

  /** The shoot-out, a row for each team: { said, teams: [{ name, side, goals, kicks: [{ scored, text }] }] }. */
  function shootout({ said, teams }) {
    const host = el('div', 'shootout');
    host.append(el('p', '', said));
    for (const { name, side, goals, kicks } of teams) {
      const row = el('div', `kicks ${side}`), list = el('ol');
      for (const { scored, text } of kicks) {
        const kick = el('li', scored ? 'in' : 'out');
        kick.title = text;
        kick.setAttribute('aria-label', text);
        list.append(kick);
      }
      row.append(el('span', '', name), list, el('b', '', String(goals)));
      host.append(row);
    }
    return host;
  }

  const SHIRT = '<svg viewBox="0 0 44 40" aria-hidden="true"><path d="M15 2 3 8.5 7.5 18 12 16V38H32V16L36.5 18 41 8.5 29 2Q22 9 15 2Z"/></svg>';

  /** The whole page. data: { title, teams: [{ name, goals }], goals: [{ team, minute, name, more, score, go }], pressure, shots, rows,
      shootout: see there, or null; best: { man: { name, no, kit }, team, deeds }, words, actions: [{ text, go }] }; the words are texts in the reader's language. */
  function page(host, data) {
    const { words } = data;
    host.replaceChildren();
    const head = el('header', 'report-head');
    data.teams.forEach((team, i) => {
      const side = i ? 'b' : 'a', name = el('div', `team ${side}`);
      name.append(el('i', 'kit'), el('span', '', team.name));
      head.append(name, el('b', `goals ${side}`, String(team.goals)));
    });
    head.append(el('span', 'how', data.title));
    if (data.shootout) head.append(shootout(data.shootout));
    const list = el('ol', 'report-goals');
    for (const g of data.goals) {
      const item = el('li', g.team === 'team_a' ? 'a' : 'b'), button = el('button');
      button.type = 'button';
      button.title = words.watch;
      button.append(el('span', 'minute', g.minute), el('b', '', g.name), el('span', 'more', g.more || ''), el('span', 'score', g.score));
      button.addEventListener('click', g.go);
      item.append(button);
      list.append(item);
    }
    const actions = el('div', 'report-actions');
    for (const { text, go, first } of data.actions) {
      const button = el('button', first ? 'first' : '', text);
      button.type = 'button';
      button.addEventListener('click', go);
      actions.append(button);
    }
    const part = (cls, title, note, ...content) => {
      const section = el('section', cls), h = el('h3', '', title);
      section.append(h);
      if (note) section.append(el('p', 'note', note));
      section.append(...content);
      return section;
    };
    const key = el('div', 'shot-key');
    for (const [cls, text] of [['goal', words.goal], ['saved', words.saved], ['off', words.off], ['blocked', words.blocked]]) {
      const one = el('span');
      one.innerHTML = `<svg viewBox="-3 -3 6 6" aria-hidden="true"><g class="shot ${cls}"><circle class="dot" r="1.7"/>${cls === 'goal' ? '<circle class="ring" r="2.5"/>' : ''}</g></svg>`;
      one.append(text);
      key.append(one);
    }
    key.append(el('span', 'size', words.size));
    host.append(head, list, actions, part('wide', words.pressure, words.pressure_note, data.pressure),
      part('map', words.shots, '', shotMap(data.shots, data.field), key), part('sums', words.figures, '', figures(data.rows)));
    if (data.best) {
      const { man, team, deeds } = data.best, who = el('div', 'best'), shirt = el('div', 'best-shirt');
      shirt.style.setProperty('--shirt', man.kit.shirt);
      shirt.style.setProperty('--number', man.kit.ink);
      shirt.innerHTML = SHIRT;
      shirt.append(el('b', '', man.no ?? ''));
      const what = el('ul');
      for (const deed of deeds) what.append(el('li', '', deed));
      who.append(shirt, el('div', 'name', man.name), el('div', 'team', team), what);
      host.append(part('star', words.best, '', who));
    }
  }

  window.MatchReport = { shotsOf, waysOf, pressureOf, menOf, teamsOf, bestOf, deedsOf, shotMap, pressure, figures, shootout, page };
}());
