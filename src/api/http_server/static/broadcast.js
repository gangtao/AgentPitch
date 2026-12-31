// The graphics over the match picture: what they say and how they are built.
//
// app.js decides when something is shown; the look is in broadcast.css. The functions at the
// top only calculate, from the recorded ticks. tools/match-viewer.html holds an exact copy.

'use strict';

(function () {
  // ── What happened ─────────────────────────────────────────────────
  // Tackles that never reached the ball: they do not come between a pass and a goal.
  const MISSED = new Set(['out_of_range', 'no_op_settled', 'no_op_carrier_changed', 'no_op_restart_pending']);

  /** Every goal: { tick, team, scorer, assist, penalty, own }; `team` is the one that gets it. Assists as in src/api/http_server/match_stats.py. */
  function goalsOf(ticks) {
    const goals = [];
    let pass = null, armed = null;          // a pass on its way or received; the shot that followed it
    for (const t of ticks) {
      for (const a of t.actions || []) {
        const d = a.details || {}, action = String(a.action || '').toLowerCase();
        if (d.offside || d.out_of_bounds || d.foul) {
          if (d.penalty_outcome === 'goal') goals.push({ tick: t.tick, team: d.restart_team, scorer: d.scored_by || d.kicker_id, assist: null, penalty: true, own: false });
          pass = armed = null;
        } else if (d.goal_scored) {
          const made = armed && armed.team === d.goal_scored && armed.shooter === d.scored_by;
          goals.push({ tick: t.tick, team: d.goal_scored, scorer: d.scored_by || null, assist: made ? armed.passer : null, penalty: !!d.penalty,
            own: !!d.scored_by && !d.scored_by.startsWith(d.goal_scored) });
          pass = armed = null;
        } else if (d.goalkeeper_save === 'success' || d.goalkeeper_save === 'blocked') {
          pass = armed = null;
        } else if (action === 'pass') {
          pass = { by: a.player_id, team: a.team };
          armed = null;
        } else if (action === 'shoot') {
          armed = pass && pass.team === a.team && pass.by !== a.player_id ? { shooter: a.player_id, passer: pass.by, team: a.team } : null;
          pass = null;
        } else if (action === 'clear' || action === 'tackle' && !MISSED.has(a.result) && !d.advantage && !d.whistle
                   || action === 'move' && d.dribble_result != null && !(d.first_touch && d.dribble_result === 'success')) {
          pass = armed = null;
        }
      }
    }
    return goals;
  }

  // ── What is shown again ───────────────────────────────────────────
  // Ticks: a replay starts this long before the shot and is over this long after the event.
  const LEAD = 26, REST = { goal: 7, save: 9, frame: 9 };

  /** What a broadcast shows again: { kind, tick, shot, from, to, show, side, at }.
      `show` is the tick after which it is shown: when the scorer has celebrated, or when play has stopped after
      a save or a shot against the frame; if play goes on, there is no time for it. `side`: 0 for the goal on the left,
      1 for the right; `at`: where the shot came from. At most one in half a minute that is no goal. */
  function replaysOf(ticks, length) {
    const found = [], far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
    const jump = (i) => i <= 0 || i >= ticks.length || ticks[i].tick !== ticks[i - 1].tick + 1
      || !ticks[i].ball_position || !ticks[i - 1].ball_position || far(ticks[i].ball_position, ticks[i - 1].ball_position) > 6;
    let shot = null;
    ticks.forEach((t, i) => {
      for (const a of t.actions || []) {
        const d = a.details || {};
        if (a.action === 'Shoot' && a.result !== 'cooldown_blocked') shot = { i, xg: d.xg };
        const kind = d.goal_scored ? 'goal' : d.goal_frame ? 'frame'
          : d.goalkeeper_save === 'success' || d.goalkeeper_save === 'blocked' ? 'save' : null;
        if (!kind || !t.ball_position || found.some((r) => r.i === i)) continue;
        // A shot from far away that the goalkeeper picks up is not worth it.
        if (kind === 'save' && !(shot && (shot.xg === undefined || shot.xg >= 0.06))) continue;
        const began = shot && i - shot.i < 40 ? shot.i : i - 8;
        let from = i, to = i, show = i;
        while (from > began - LEAD && !jump(from)) from--;
        while (to < i + REST[kind] && !jump(to + 1)) to++;
        if (began - from < 5) continue;       // a restart right before it, or an old recording that does not show the shot
        const next = (last, stop) => { while (show < i + last && !jump(show + 1) && !(stop && stop(ticks[show]))) show++; };
        if (kind === 'goal') next(30);
        else {
          let over = d.goalkeeper_save === 'success';
          next(over ? 14 : 45, over ? null : (now) => (over = (now.actions || []).some((b) => (b.details || {}).restart_type)));
          if (!over) continue;
          if (d.goalkeeper_save !== 'success') { const stop = show; while (show < stop + 14 && !jump(show + 1)) show++; }
        }
        found.push({ kind, i, tick: t.tick, shot: ticks[began].tick, from: ticks[from].tick, to: ticks[to].tick, show: ticks[show].tick,
          side: t.ball_position[0] < length / 2 ? 0 : 1, at: ticks[began].ball_position.slice() });
      }
    });
    // Goals always; anything else only when no goal follows at once, and not one after the other.
    const chosen = [];
    for (const { i, ...r } of found) {
      const goalSoon = found.some((o) => o.kind === 'goal' && o.tick > r.tick && o.tick <= r.show + 60);
      if (r.kind === 'goal' || !goalSoon && !(chosen.length && r.tick < chosen[chosen.length - 1].show + 300)) chosen.push(r);
    }
    return chosen;
  }

  /** When the crowd gets up: { from, to, team, much, at }. After a goal nearly all fans of that team for six seconds (`much` 1);
      when a good shot is saved, hits the frame or goes past, about half of them until it is over. `at`: the place. */
  function excitementOf(ticks) {
    const found = [];
    let shot = null;
    for (const t of ticks) {
      for (const a of t.actions || []) {
        const d = a.details || {}, at = t.ball_position;
        if (a.action === 'Shoot' && a.result !== 'cooldown_blocked') shot = { tick: t.tick, team: a.team, good: d.xg === undefined || d.xg >= 0.06 };
        const goal = d.goal_scored || (d.penalty_outcome === 'goal' ? d.restart_team : null);
        const missed = d.goal_frame || d.goalkeeper_save === 'success' || d.goalkeeper_save === 'blocked' || d.restart_type === 'goal_kick';
        if (goal && at) found.push({ from: t.tick, to: t.tick + 60, team: goal, much: 1, at });
        else if (missed && at && shot && shot.good && t.tick - shot.tick < 30) found.push({ from: shot.tick, to: t.tick + 12, team: shot.team, much: 0.5, at });
        if (goal || missed) shot = null;
      }
    }
    return found;
  }

  /** From when until when the ball lies ready for a corner, free kick or penalty and is played: [from, to] in ticks. */
  function setPiecesOf(ticks) {
    const found = [], kinds = /^(corner_kick|free_kick|penalty)/;
    let open = null;
    for (const t of ticks) {
      for (const a of t.actions || []) {
        const d = a.details || {};
        if (open && t.tick > open[0] && (/^(pass|shoot|clear)$/i.test(a.action) && a.result === 'ok' || d.restart_type)) { open[1] = t.tick + 12; open = null; }
        if (kinds.test(d.restart_type || '')) found.push(open = [t.tick, t.tick + 100]);
      }
    }
    return found;
  }

  /** How fast it runs at a tick, 1 being the speed of the match: slower and slower until the shot. */
  function replayPace(replay, tick) {
    return 0.8 - 0.42 * Math.max(0, Math.min(1, (tick - replay.shot + 12) / 10));
  }

  const AFTER = {
    half_time: 'half_time', full_time: 'full_time', et_first_half: 'extra_time', et_half_time: 'half_time',
    et_second_half: 'extra_time', et_full_time: 'full_time', shootout: 'shootout',
  };

  /** The part of the match at a tick, and the minutes it has already run over: { name, added }.
      Recordings do not note the final whistle: a match is over at its `last` tick, if it got that far. */
  function periodAt(phases, tick, total, last) {
    if (total && tick >= last && tick >= total - 1) return { name: 'full_time', added: 0 };
    let name = 'first_half', began = 0;
    for (const p of phases) {
      if (p.tick > tick) break;
      if (p.new_phase === 'kick_off' && p.old_phase === 'half_time') name = 'second_half';
      else if (AFTER[p.new_phase]) name = AFTER[p.new_phase];
      else continue;
      began = p.tick;
    }
    const end = { first_half: total / 2, second_half: total }[name];
    const over = total && end !== undefined && began <= end ? tick - end : -1;
    return { name, added: over >= 0 ? Math.floor(over / total * 90) + 1 : 0 };
  }

  // Where a line stands in its own half: 0 is the goal line, 1 the halfway line.
  const DEPTH = { GK: 0.1, CB: 0.27, FB: 0.31, WB: 0.4, DM: 0.47, CM: 0.55, WM: 0.62, AM: 0.7, WG: 0.78, ST: 0.87,
    DEF: 0.3, MID: 0.58, FWD: 0.86 };

  /** Formation and the place of every starter: `depth` as above, `side` from 0 (his left) to 1.
      From the tactic if the recording has it; otherwise from the squad, whose order is left to right. */
  function formationOf(players, tactic) {
    const places = tactic && tactic.places;
    if (places && places.length === players.length) {
      return { name: tactic.formation || '', places: places.map(([line, side]) => ({ depth: DEPTH[line] || 0.5, side: 0.5 - side * 0.95 })) };
    }
    const lines = {};
    players.forEach((p, i) => (lines[p.role] = lines[p.role] || []).push(i));
    const at = [];
    for (const [role, men] of Object.entries(lines)) {
      men.forEach((i, n) => { at[i] = { depth: DEPTH[role] || 0.5, side: (n + 1) / (men.length + 1) }; });
    }
    return { name: ['DEF', 'MID', 'FWD'].map((role) => (lines[role] || []).length).filter(Boolean).join('-'), places: at };
  }

  // ── Building blocks ───────────────────────────────────────────────
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  /** The back of a shirt: his number on the colour of the team. */
  function number(kit, no) {
    const block = el('span', 'shirt-no', no === undefined || no === null ? '' : String(no));
    block.style.background = kit.shirt;
    block.style.color = kit.ink;
    return block;
  }

  function card(color, text) {
    const mark = el('span', `card-mark ${color}`);
    mark.setAttribute('role', 'img');
    mark.setAttribute('aria-label', text);
    return mark;
  }

  /** A small red card for every man a team has lost. */
  function dismissals(host, count, text) {
    if (host.children.length === count) return;
    host.replaceChildren(...Array.from({ length: count }, () => card('red', text)));
    host.title = count ? text : '';
  }

  /** A caption in the lower third.
      man: { name, no, kit }, or null; what: first line; card: { color, text }; more: second line;
      facts: his match so far; next: { text, team, kit }: what follows, and for whom. */
  function caption(host, { man, what, cards = [], more, facts, next, kind = '' }) {
    host.className = `caption ${kind}`;
    host.replaceChildren();
    if (man) {
      const plate = el('div', 'plate'), words = el('div', 'words'), line = el('div', 'what');
      for (const c of cards) line.append(card(c.color, c.text));
      line.append(el('span', '', what));
      if (more) line.append(el('span', 'more', more));
      words.append(el('div', 'who', man.name), line);
      plate.append(number(man.kit, man.no), words);
      host.append(plate);
    }
    if (facts) host.append(el('div', 'facts', facts));
    if (!man && !next) host.append(el('div', 'strip', what));
    if (next) {
      const strip = el('div', 'strip');
      if (!man) strip.append(el('span', 'cause', what));
      const kit = el('i', 'kit');
      kit.style.background = next.kit.shirt;
      strip.append(el('b', '', next.text), kit, el('span', 'team', next.team));
      host.append(strip);
    }
    host.hidden = false;
  }

  /** Who comes on and who goes off, a plate for each team: [{ team, title, kit, men: [{ on, off }] }]; `off.did`: his match in short. */
  function changes(host, teams) {
    host.replaceChildren(...teams.map(({ title, team, kit, men }) => {
      const plate = el('div', 'subs'), head = el('div', 'strip'), mark = el('i', 'kit');
      mark.style.background = kit.shirt;
      head.append(el('b', '', title), mark, el('span', 'team', team));
      plate.append(head);
      for (const { on, off } of men) {
        const row = el('div', 'change');
        for (const [cls, sign, man] of [['on', '▲', on], ['off', '▼', off]]) {
          const one = el('span', cls);
          one.append(el('i', '', sign), el('b', '', man.no ?? ''), el('span', '', man.name));
          if (man.did) one.lastChild.append(el('small', '', man.did));
          row.append(one);
        }
        plate.append(row);
      }
      return plate;
    }));
    host.hidden = false;
  }

  const SHIRT = '<svg viewBox="0 0 44 40" aria-hidden="true"><path d="M15 2 3 8.5 7.5 18 12 16V38H32V16L36.5 18 41 8.5 29 2Q22 9 15 2Z"/></svg>';
  // The markings as rectangles in metres. `upright`: the same pitch turned by a quarter.
  const MARKINGS = [[0, 0, 105, 68], [52.5, 0, 0.001, 68], [0, 13.8, 16.5, 40.4], [88.5, 13.8, 16.5, 40.4], [0, 24.8, 5.5, 18.4], [99.5, 24.8, 5.5, 18.4]];
  function pitch(upright) {
    const box = ([x, y, w, h]) => (upright ? `<rect x="${y}" y="${x}" width="${h}" height="${w}"/>` : `<rect x="${x}" y="${y}" width="${w}" height="${h}"/>`);
    const [w, h] = upright ? [68, 105] : [105, 68];
    return `<svg class="${upright ? 'lines-upright' : 'lines'}" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true">`
      + `${MARKINGS.map(box).join('')}<circle cx="${w / 2}" cy="${h / 2}" r="9.15"/></svg>`;
  }

  /** Both teams on one pitch: teams = [{ name, note, bench, formation, kit, keeper, players: [{ name, no, role }], places }].
      The home team stands on the left, or at the top where the screen is narrow (broadcast.css turns the pitch). */
  function lineup(host, { title, subtitle, play, close, teams }) {
    const head = el('div', 'lineup-title');
    head.append(el('h2', '', title));
    if (subtitle) head.append(el('span', '', subtitle));
    const field = el('div', 'lineup-field');
    field.innerHTML = pitch(false) + pitch(true);
    teams.forEach((team, n) => {
      const side = n === 0 ? 'home' : 'away';
      const about = el('div', `lineup-team ${side}`), mark = el('i', 'kit');
      mark.style.background = team.kit.shirt;
      const name = el('div', 'name');
      name.append(mark, el('span', '', team.name));
      const how = el('div', 'how');
      how.append(el('b', '', team.formation), ...team.note.map((text) => el('span', '', text)));
      about.append(name, how);
      if (team.bench) about.append(el('div', 'bench', team.bench));
      host.append(about);
      const list = el('ol', side);
      team.players.forEach((p, i) => {
        const { depth, side: across } = team.places[i], man = el('li'), kit = p.role === 'GK' ? team.keeper : team.kit;
        man.style.setProperty('--depth', (n === 0 ? depth : 2 - depth) / 2);
        man.style.setProperty('--across', n === 0 ? across : 1 - across);
        man.style.setProperty('--order', depth);
        man.style.setProperty('--shirt', kit.shirt);
        man.style.setProperty('--number', kit.ink);
        man.innerHTML = SHIRT;
        man.append(el('b', '', p.no ?? ''), el('span', '', p.name));
        list.append(man);
      });
      field.append(list);
    });
    const foot = el('div', 'lineup-foot');
    for (const [cls, text] of [['lineup-play', play], ['lineup-close', close]]) {
      const button = el('button', cls, text);
      button.type = 'button';
      foot.append(button);
    }
    host.prepend(head);
    host.append(field, foot);
  }

  window.Broadcast = { goalsOf, replaysOf, replayPace, setPiecesOf, excitementOf, periodAt, formationOf, caption, changes, dismissals, lineup };
}());
