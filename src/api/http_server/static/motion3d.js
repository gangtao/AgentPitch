// Movement of the players in the 3D match view: turns a recording into poses. No drawing here,
// see pitch3d.js. tools/match-viewer.html carries an exact copy; tests/unit/field_renderer checks it.
//
// Body axes are ahead, right and up, in metres for a man of BODY height. A pose:
//   heading            the way he faces, in radians on the pitch
//   hip                height of the hip joints above the ground he stands on
//   lift               how far the whole man is off the ground (jump, dive)
//   lean, twist, sway  trunk forward, chest turned to the right, whole body to the right
//   pelvis, tilt       pelvis turned to the right and dropped on the right
//   look, nod          head turned to the right and bent forward, against the chest
//   tipSide, tipAhead  fallen over to the right, forward
//   legs[2], arms[2]   left first. thigh and arm: angle forward from hanging down; knee and
//                      elbow: how far bent; out: sideways away from the body; foot: toes down
window.Motion3D = (function () {
  "use strict";

  const BODY = 1.8, THIGH = 0.44, SHIN = 0.44, ANKLE = 0.08;
  const HIP = 0.095;                    // half the distance between the hip joints
  const HIP_STANDING = 0.945;
  const TURN = 2 * Math.PI;
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const mix = (a, b, t) => a + (b - a) * t;
  const ease = (t) => { const u = clamp(t, 0, 1); return u * u * (3 - 2 * u); };
  const angle = (a, b) => Math.atan2(Math.sin(b - a), Math.cos(b - a));

  // Value at x in a table of [x, value, value ...], straight between the rows.
  function table(rows, x) {
    if (x <= rows[0][0]) return rows[0].slice(1);
    for (let i = 1; i < rows.length; i++) {
      if (x > rows[i][0]) continue;
      const t = (x - rows[i - 1][0]) / (rows[i][0] - rows[i - 1][0]);
      return rows[i].slice(1).map((v, k) => mix(rows[i - 1][k + 1], v, t));
    }
    return rows[rows.length - 1].slice(1);
  }

  // ── Walking and running ──────────────────────────────────────────
  // One stride is a step with each foot. A foot is on the ground for a part of it and
  // moves back under the body exactly as fast as the body goes forward, so that it
  // does not slide; the leg angles follow from that. In the air the leg swings through
  // the angles that runners show at that speed.
  //            m/s  on ground  in front  hip    bounce  land   push off
  const GROUND = [[0.0, 0.66, 0.50, 0.945, 0.004, -0.10, 0.35],
                  [1.4, 0.62, 0.50, 0.925, 0.018, -0.30, 0.85],
                  [2.2, 0.50, 0.44, 0.905, 0.006, -0.18, 0.95],
                  [3.0, 0.39, 0.41, 0.890, -0.030, -0.08, 1.05],
                  [5.0, 0.30, 0.38, 0.885, -0.038, 0.02, 1.15],
                  [7.0, 0.25, 0.36, 0.890, -0.034, 0.12, 1.20],
                  [9.0, 0.22, 0.35, 0.895, -0.030, 0.18, 1.20]];
  // Thigh and knee at 0.28, 0.52, 0.74 and 0.9 of the swing.
  const SWING = [[0.0, 0.05, 0.35, 0.18, 0.45, 0.20, 0.25, 0.14, 0.12],
                 [1.4, -0.02, 0.85, 0.30, 0.98, 0.47, 0.48, 0.43, 0.15],
                 [3.0, -0.10, 1.35, 0.42, 1.35, 0.62, 0.80, 0.52, 0.38],
                 [5.0, -0.06, 1.75, 0.70, 1.65, 0.92, 1.00, 0.72, 0.48],
                 [7.0, 0.00, 2.05, 0.95, 1.85, 1.15, 1.15, 0.86, 0.52],
                 [9.0, 0.05, 2.20, 1.12, 1.95, 1.30, 1.20, 0.95, 0.50]];
  const stride = (speed) => (speed < 1.5 ? 0.6 + 0.65 * speed : 0.93 + 0.43 * speed);

  // Angles of a leg whose ankle is at (ahead, right, down) from the hip.
  function reach(ahead, right, down) {
    const far = clamp(Math.hypot(ahead, right, down), 0.2, THIGH + SHIN - 0.004);
    const knee = Math.PI - Math.acos(clamp((THIGH * THIGH + SHIN * SHIN - far * far) / (2 * THIGH * SHIN), -1, 1));
    const inner = Math.acos(clamp((THIGH * THIGH + far * far - SHIN * SHIN) / (2 * THIGH * far), -1, 1));
    const below = Math.hypot(right, down);
    return { thigh: Math.atan2(ahead, below) + inner, knee, out: Math.atan2(right, down) };
  }

  // Where the ankle is when the ball of the foot is at `ball` on the ground and the toes point down by `foot`.
  function ankleOver(ball, foot) {
    const lifted = foot < 0 ? 0.16 * Math.sin(-foot) : 0;
    return [ball - 0.12 * Math.cos(foot) + 0.07 * Math.sin(foot), lifted + 0.12 * Math.sin(foot) + (ANKLE - 0.01) * Math.cos(foot) + 0.01];
  }

  // A smooth curve through [x, value] points with given slopes at the ends.
  function spline(points, first, last, x) {
    let i = 1;
    while (i < points.length - 1 && x > points[i][0]) i++;
    const slope = (k) => (k === 0 ? first : k === points.length - 1 ? last
      : (points[k + 1][1] - points[k - 1][1]) / (points[k + 1][0] - points[k - 1][0]));
    const [x0, y0] = points[i - 1], [x1, y1] = points[i], wide = x1 - x0, t = (x - x0) / wide;
    const t2 = t * t, t3 = t2 * t;
    return (2 * t3 - 3 * t2 + 1) * y0 + (t3 - 2 * t2 + t) * wide * slope(i - 1) + (3 * t2 - 2 * t3) * y1 + (t3 - t2) * wide * slope(i);
  }

  // How high the lowest point of the boot is.
  function sole(leg, hip) {
    const ankle = hip - (THIGH * Math.cos(leg.thigh) + SHIN * Math.cos(leg.thigh - leg.knee)) * Math.cos(leg.out || 0), sin = Math.sin(leg.foot || 0);
    return ankle - ANKLE * Math.cos(leg.foot || 0) + Math.min(0.07 * sin, -0.13 * sin, -0.19 * sin + 0.09 * Math.max(0, sin));
  }
  // A foot that would go through the grass is pulled up at the knee.
  function clear(leg, hip, above) {
    for (let i = 0; i < 6; i++) {
      const missing = above - sole(leg, hip);
      if (missing < 0.003) break;
      leg.knee += missing * 2.2; leg.thigh += missing * 1.1;
      if (leg.foot > 0) leg.foot *= 0.85;
    }
    return leg;
  }

  // One leg at `p` of its stride (0 = touches the ground). `way` is the direction of
  // the movement against the heading, `side` -1 for the left leg, `hip` the hip height.
  function gaitLeg(p, speed, way, side, hip, width) {
    const [share, front, , , land, push] = table(GROUND, speed);
    const travel = stride(speed) * share, cos = Math.cos(way), sin = Math.sin(way);
    const footAt = (q) => (q < 0.25 ? mix(land, 0, q / 0.25) : push * ease((q - 0.45) / 0.55) * (cos < 0 ? 0.6 : 1));
    // Standing on it, q from 0 to 1.
    const stand = (q) => {
      const foot = footAt(q), at = travel * (front - q);
      const [ahead, up] = ankleOver(at * cos + 0.10, foot);
      return Object.assign(reach(ahead, side * width + at * sin, hip - up), { foot });
    };
    if (p < share) return stand(p / share);
    const u = (p - share) / (1 - share);
    const from = stand(1), to = stand(0), near = 0.04;
    const bent = (key) => {
      // The slopes with which the leg leaves the ground and comes back to it.
      const k = (1 - share) / share / near;
      const off = clamp((from[key] - stand(1 - near)[key]) * k, -5, 5), on = clamp((stand(near)[key] - to[key]) * k, -4, 4);
      return [off, on];
    };
    const keys = table(SWING, speed), at = [0.28, 0.52, 0.74, 0.9];
    const curve = (key, n) => spline([[0, from[key]], ...at.map((x, i) => [x, keys[2 * i + n]]), [1, to[key]]], ...bent(key), u);
    const forward = { thigh: curve("thigh", 0), knee: Math.max(0.03, curve("knee", 1)), out: mix(from.out, to.out, ease(u)),
                      foot: spline([[0, from.foot], [0.25, 0.95], [0.6, 0.35], [0.85, -0.1], [1, land]], 0.5, 0.3, u) };
    const ahead = ease((cos - 0.35) / 0.5);
    const above = (0.035 + 0.012 * Math.min(speed, 5)) * Math.sin(Math.PI * u) ** 0.6 * clamp(speed, 0, 1);
    if (ahead > 0.999) return clear(forward, hip, above);
    // Sideways or backwards: the foot is lifted a little and put down again.
    const place = travel * mix(front - 1, front, ease(u)), up = ANKLE + (0.07 + 0.035 * Math.min(speed, 4)) * Math.sin(Math.PI * u) ** 0.8;
    const shuffle = Object.assign(reach(place * cos - 0.02, side * width + place * sin, hip - up - 0.04), { foot: mix(from.foot, land, ease(u * 2)) });
    const out = {};
    for (const key in forward) out[key] = mix(shuffle[key], forward[key], ahead);
    return clear(out, hip, above);
  }

  // The whole body at phase `p` of the left foot.
  function gait(p, speed, way, crouch) {
    const [share, , height, bounce] = table(GROUND, speed);
    const frac = (v) => v - Math.floor(v);
    const run = clamp((speed - 1.8) / 1.6, 0, 1), fast = clamp((speed - 3) / 5, 0, 1), move = clamp(speed / 1.2, 0, 1);
    // Highest over the standing leg at a walk, between the steps at a run.
    const hip = height - crouch + bounce * Math.cos(2 * TURN * (p - share / 2));
    const legs = [], arms = [], width = mix(0.02, -0.035, run);
    for (const i of [0, 1]) {
      const q = frac(p + (i ? 0.5 : 0));
      legs.push(gaitLeg(q, speed, way, i ? 1 : -1, hip, width));
    }
    // An arm swings with the opposite leg; the elbow opens behind the body and closes in front.
    for (const i of [0, 1]) {
      const swing = Math.cos(TURN * (p + (i ? 0 : 0.5) - 0.84)) * (0.45 + 0.55 * Math.max(0, Math.cos(way)));
      const much = move * mix(mix(0.32, 0.5, run), 0.82, fast);
      arms.push({ up: mix(0.05, -0.12, run) + much * swing, elbow: mix(0.34 + 0.12 * move * Math.max(0, swing), mix(1.55, 1.72, fast) + 0.38 * swing, run),
                  out: mix(0.13, 0.14, run) + 0.05 * run * -swing, fore: mix(0.02, -0.12 - 0.32 * Math.max(0, swing), run) });
    }
    const turn = Math.cos(TURN * (p - 0.84));             // the left leg is in front at 1
    return { hip, legs, arms, pelvis: move * mix(0.08, 0.17, run) * turn, twist: -move * mix(0.07, 0.2, run) * turn,
             tilt: move * mix(0.05, 0.07, run) * Math.sin(TURN * (p - share / 2 + 0.25)), lean: mix(0.03, 0.1, run) + 0.06 * fast };
  }

  // ── Recording → poses ────────────────────────────────────────────
  // `ticks` are the recorded ticks in order; times are in ticks, `rate` ticks to a second.
  function create({ rate = 10, tallOf = () => BODY } = {}) {
    let source = null, count = 0, acts = {}, throws = [], holds = [];
    let aside = { now: -99, gap: [0, 0, 0] };      // how far from its recorded place the ball is drawn
    let state = {};                   // what has built up per player: heading, stride, speed

    // Value at `off` on a list of [time, value] corners.
    function curve(corners, off) {
      if (off <= corners[0][0]) return corners[0][1];
      for (let i = 1; i < corners.length; i++) {
        const [t1, v1] = corners[i];
        if (off > t1) continue;
        const [t0, v0] = corners[i - 1];
        return mix(v0, v1, ease((off - t0) / (t1 - t0)));
      }
      return corners[corners.length - 1][1];
    }

    function index(ticks) {
      if (ticks === source && ticks.length === count) return;
      if (ticks !== source) state = {};
      source = ticks; count = ticks.length; acts = {}; throws = []; holds = [];
      const add = (pid, act) => { (acts[pid] = acts[pid] || []).push(act); };
      const side = (pid) => String(pid).slice(0, 6);
      let thrower = null, held = null;
      for (let i = 0; i < ticks.length; i++) {
        const t = ticks[i], at = t.player_positions || {};
        for (const a of t.actions || []) {
          const d = a.details || {}, pid = a.player_id, tick = t.tick;
          if (d.restart_type) thrower = d.restart_type === "throw_in" && d.kicker_id ? { pid: d.kicker_id, tick } : null;
          if (d.fouled_player) add(d.fouled_player, { kind: "fall", tick, to: 26 });
          if (d.knocked) {
            // Pushed off his feet, or nearly: away from the man who ran into him.
            const by = at[d.knocked_by], me = at[pid];
            const push = by && me ? Math.atan2(me[1] - by[1], me[0] - by[0]) : 0;
            const fouled = (t.actions || []).some((b) => b.details && b.details.fouled_player === pid);
            if (!fouled) add(pid, d.knocked === "down" ? { kind: "tumble", tick, to: 18, push } : { kind: "stumble", tick, to: 8, push });
          }
          if (d.goal_scored) {
            // Arms up for the scorer, his team-mates a little later, hanging heads for the others.
            for (const other of Object.keys(at)) {
              add(other, side(other) !== d.goal_scored ? { kind: "gloom", tick: tick + (other === pid ? 17 : 4), to: other === pid ? 29 : 42 }
                : { kind: "joy", tick: tick + (other === d.scored_by ? 1 : 3 + (other.charCodeAt(other.length - 1) % 5)), to: 42,
                    scorer: other === d.scored_by });
            }
          }
          if (d.ball_pickup === "success" && i > 1 && ticks[i - 2].ball_position && !d.goalkeeper_save) {
            // A ball that comes to him is taken: with the foot, the thigh or the chest.
            const was = ticks[i - 2].ball_position, is = ticks[i - 1].ball_position || t.ball_position;
            const pace = Math.hypot(is[0] - was[0], is[1] - was[1]) * rate;
            if (pace > 2.5) add(pid, { kind: "take", tick, to: 5, from: was, high: ticks[i - 1].ball_height || 0, pace });
          }
          if (d.dribble_target) add(d.dribble_target, { kind: "lunge", tick, to: 6 });
          if (d.goalkeeper_save && at[pid]) {
            const reach = t.ball_position[1] - at[pid][1];
            // He faces where the shot comes from until he is up again.
            const before = ticks[Math.max(0, i - 6)].ball_position || t.ball_position;
            add(pid, Math.abs(reach) > 0.8 ? { kind: "dive", tick, to: 16, way: Math.sign(reach), aim: before }
              : { kind: "block", tick, to: 8 });
            if (d.goalkeeper_save === "success") held = { pid, from: tick, until: tick + 60 };
          }
          if (a.result !== "ok" && a.action !== "Tackle") continue;
          if (d.header) {
            const high = Number.isFinite(d.contact_height) ? d.contact_height : 2.2;
            // He meets it with his forehead, and against an opponent nobody waits for it with both feet on the ground.
            const near = (other, metres) => other !== pid && side(other) !== side(pid)
              && Math.hypot(at[other][0] - at[pid][0], at[other][1] - at[pid][1]) < metres;
            const fight = high > 1.7 && at[pid] && Object.keys(at).some((other) => near(other, 3));
            const jump = (who) => Math.max(fight ? 0.3 : 0, high - tallOf(who, tick) + 0.12);
            add(pid, { kind: "header", tick, to: 6, jump: jump(pid) });
            // Whoever challenges for it goes up as well.
            if (fight) {
              for (const other of Object.keys(at)) {
                if (near(other, 2.4)) add(other, { kind: "header", tick: tick + 0.6, to: 6, jump: 0.8 * jump(other), beaten: true });
              }
            }
          } else if (a.action === "Pass" || a.action === "Shoot" || a.action === "Clear") {
            // A shot has no landing point: it goes where the ball is a moment later.
            const later = ticks[Math.min(ticks.length - 1, i + 2)];
            const aim = d.landing_pos || (later.tick <= tick + 3 && later.ball_position) || null;
            const far = aim && at[pid] ? Math.hypot(aim[0] - at[pid][0], aim[1] - at[pid][1]) : 30;
            if (thrower && thrower.pid === pid) {
              add(pid, { kind: "throw", tick, to: 5, aim });
              throws.push({ pid, from: Math.max(thrower.tick + 1, tick - 9), tick });
              thrower = null;
            } else {
              add(pid, { kind: "kick", tick, to: 6, aim, goal: a.action === "Shoot",
                         power: a.action === "Pass" ? clamp(far / 28, 0.35, 1) : 1 });
            }
            if (held && held.pid === pid) held.until = tick - 1;
          } else if (a.action === "Tackle") {
            add(pid, { kind: d.push ? "shove" : a.result === "foul" ? "slide" : "lunge", tick, to: 7 });
          }
        }
        if (held) {
          if (t.ball_possession && t.ball_possession !== side(held.pid)) held.until = Math.min(held.until, t.tick - 1);
          if (t.tick >= held.until) { if (held.until > held.from + 2) holds.push(held); held = null; }
        }
      }
    }

    // Position at any moment, on a smooth path through the recorded ones.
    function spot(ticks, idx, fraction, pid) {
      const at = (i) => { const t = ticks[i]; return t && t.player_positions && t.player_positions[pid]; };
      const here = at(idx);
      const by = (i) => {
        const p = at(i);
        return p && Math.hypot(p[0] - here[0], p[1] - here[1]) < 1.4 * Math.max(1, Math.abs(i - idx)) ? p : null;
      };
      const smooth = (i) => {
        const p = by(i) || here, a = by(i - 1) || p, b = by(i + 1) || p;
        return [(a[0] + 2 * p[0] + b[0]) / 4, (a[1] + 2 * p[1] + b[1]) / 4];
      };
      const p1 = smooth(idx), p2 = by(idx + 1) ? smooth(idx + 1) : p1;
      const p0 = by(idx - 1) ? smooth(idx - 1) : p1, p3 = by(idx + 2) ? smooth(idx + 2) : p2;
      const f = fraction, out = {};
      ["x", "y"].forEach((axis, k) => {
        // Catmull-Rom: the speed changes evenly, without a kink at every tick.
        const m1 = (p2[k] - p0[k]) / 2, m2 = (p3[k] - p1[k]) / 2, d = p2[k] - p1[k];
        const c2 = 3 * d - 2 * m1 - m2, c3 = m1 + m2 - 2 * d;
        out[axis] = p1[k] + m1 * f + c2 * f * f + c3 * f * f * f;
      });
      const from = by(idx - 2) || by(idx - 1) || here, to = by(idx + 3) || by(idx + 2) || by(idx + 1) || here;
      const span = (by(idx + 3) ? 3 : by(idx + 2) ? 2 : by(idx + 1) ? 1 : 0) + (by(idx - 2) ? 2 : by(idx - 1) ? 1 : 0);
      out.vx = span ? (to[0] - from[0]) / span * rate : 0;
      out.vy = span ? (to[1] - from[1]) / span * rate : 0;
      return out;
    }

    // The nearest opponent when he is close enough to touch: where he is and how close, 0 to 1.
    function rival(pid, spots) {
      const me = spots[pid], team = String(pid).slice(0, 6);
      let near = 1.05, other = null;
      for (const id in spots) {
        if (id.slice(0, 6) === team) continue;
        const d = Math.hypot(spots[id].x - me.x, spots[id].y - me.y);
        if (d < near) { near = d; other = spots[id]; }
      }
      return other && { dir: Math.atan2(other.y - me.y, other.x - me.x), much: clamp((1.05 - near) / 0.35, 0, 1),
                        x: other.x, y: other.y };
    }

    function pose(pid, now, m, ball, close) {
      const speed = Math.hypot(m.vx, m.vy);
      const mine = acts[pid] || [];
      // Whoever does something after a fall is on his feet again.
      const up = (a) => mine.some((b) => b.tick > a.tick + 3 && now > b.tick - 4 && now < b.tick + 40);
      // How much he is still down once he gets up: half a second, nobody jumps from his back to his feet.
      const risen = (a) => (a.rises === undefined || now < a.rises ? 1 : 1 - ease((now - a.rises) / 5));
      const act = mine.filter((a) => now > a.tick - 9 && now < a.tick + a.to && !(a.kind === "fall" && up(a) && risen(a) <= 0))
        .sort((a, b) => Math.abs(now - a.tick) - Math.abs(now - b.tick))[0];
      const off = act ? now - act.tick : 0;

      // Facing: the way he runs, or the ball when he is slow; the target when he kicks.
      const moving = Math.atan2(m.vy, m.vx), looking = Math.atan2(ball[1] - m.y, ball[0] - m.x);
      const away = Math.hypot(ball[0] - m.x, ball[1] - m.y), atFeet = away < 1.3;
      let want = looking + angle(looking, moving) * clamp((speed - 1.6) / 1.8, 0, 1);
      if (act && act.aim && off > -6 && off < 3 && (act.kind === "kick" || act.kind === "throw")) {
        want = Math.atan2(act.aim[1] - m.y, act.aim[0] - m.x);
      }
      if (act && act.kind === "dive") want = Math.atan2(act.aim[1] - m.y, act.aim[0] - m.x);
      if (act && act.kind === "block") want = looking;
      const fresh = () => ({ heading: want, phase: (pid.charCodeAt(pid.length - 1) * 0.37) % 1, look: 0, touch: 0, dir: 0, x: m.x, y: m.y, now,
                             vx: m.vx, vy: m.vy, ax: 0, ay: 0, turning: 0, speed });
      let st = state[pid] || (state[pid] = fresh());
      // With the ball at his feet there is no direction to look for it: he faces the way he
      // goes, and when he stands he stays as he is.
      if (atFeet && !(act && act.aim)) want = speed > 0.8 ? moving : st.heading;
      const passed = now - st.now, jumped = passed < -0.01 || passed > 6;
      // Body to body with an opponent; with the ball at his feet he turns his back on him.
      if (close) st.dir = close.dir;
      const touching = close ? close.much : 0, his = close ? Math.hypot(ball[0] - close.x, ball[1] - close.y) : 99;
      const shields = away < 1.8 && away < his;
      if (atFeet && shields && close && close.much > 0.4 && speed < 1.2 && !(act && act.aim)) want = close.dir + Math.PI;
      if (jumped) st = state[pid] = Object.assign(fresh(), { phase: st.phase, touch: touching, dir: st.dir });
      else if (passed > 0) {
        const soft = (ticks) => 1 - Math.exp(-passed / ticks);
        // How hard he brakes, starts or turns, in m/s², without the jitter of single ticks.
        st.ax += ((m.vx - st.vx) / passed * rate - st.ax) * soft(2.5); st.ay += ((m.vy - st.vy) / passed * rate - st.ay) * soft(2.5);
        st.vx = m.vx; st.vy = m.vy;
        st.speed += (speed - st.speed) * soft(1.2);
        st.touch += (touching - st.touch) * soft(1.5);
        // Standing, half a turn takes him 0.6 s, with the ball nearly a second; at a run he needs a curve.
        const quick = (act && off > -6 ? 6 : atFeet ? 3.4 : 5.2) / (1 + (atFeet ? 0.15 : 0.12) * speed);
        const most = quick * passed / rate, turned = clamp(angle(st.heading, want), -most, most);     // radians
        st.heading += turned;
        st.turning += (Math.abs(turned) / passed * rate - st.turning) * soft(2);
        const step = Math.min(2, Math.hypot(m.x - st.x, m.y - st.y));
        // Whoever turns on the spot takes small steps.
        st.phase += (step + 0.22 * Math.max(0, st.turning - 0.6) * clamp(1 - speed / 1.5, 0, 1) * passed / rate) / stride(st.speed);
        st.phase -= Math.floor(st.phase);
        // The head follows the ball, as far as a neck turns.
        const eyes = clamp(angle(st.heading, looking), -1.2, 1.2) * (away > 0.6 ? 1 : 0);
        st.look += (eyes - st.look) * soft(2.2);
        st.x = m.x; st.y = m.y;
      }
      st.now = now;

      const v = st.speed, run = clamp((v - 2) / 3, 0, 1), walk = clamp(v / 1.2, 0, 1);
      const stepping = Math.max(v, 1.1 * clamp(st.turning / 3, 0, 1));
      const near = away < 14 ? (atFeet ? 0.12 : 0.14) : 0;      // ready to go when the ball is near, or at his feet
      const cos = Math.cos(st.heading), sin = Math.sin(st.heading);
      const ahead = st.ax * cos + st.ay * sin, beside = st.ay * cos - st.ax * sin;
      // Low when he is ready, brakes, turns hard or has the ball at his feet.
      const crouch = clamp(0.35 * near * (1 - run) + (atFeet ? 0.02 : 0) + 0.008 * Math.hypot(ahead, beside) * walk, 0, 0.09);
      const way = v > 0.3 ? angle(st.heading, moving) : 0;
      const moved = gait(st.phase, stepping, way, crouch);
      const { legs, arms } = moved;
      // Standing: weight on one leg, then on the other, breathing.
      const still = 1 - clamp((stepping - 0.1) / 0.7, 0, 1), own = pid.charCodeAt(pid.length - 1) * 1.7, slow = Math.sin(now / rate * 0.5 + own);
      const breath = Math.sin(now / rate * 1.7 + own);
      const hip = mix(moved.hip, HIP_STANDING - crouch - 0.25 * near, still);
      for (const i of [0, 1]) {
        const side = i ? 1 : -1, stand = reach((i ? 0.05 : -0.04) + 0.3 * near * side, side * (0.045 + 0.6 * near) - 0.025 * slow, hip - ANKLE - 0.002);
        for (const key of ["thigh", "knee", "out"]) legs[i][key] = mix(legs[i][key], stand[key], still);
        legs[i].foot *= 1 - still;
        // Ready: the hands in front of the body, away from it.
        const ready = near / 0.14 * (1 - run) * (0.35 + 0.65 * still);
        for (const [key, value] of [["up", 0.12], ["elbow", atFeet ? 1.05 : 0.75], ["out", atFeet ? 0.42 : 0.3], ["fore", atFeet ? 0.1 : -0.1]]) arms[i][key] = mix(arms[i][key], value + (key === "up" ? 0.03 * breath : 0), ready);
        arms[i].up += 0.02 * breath * still;
        // Sideways and braking he balances with them.
        arms[i].out += clamp(0.035 * Math.abs(beside) + 0.03 * Math.max(0, -ahead), 0, 0.45) * walk;
      }
      const out = { heading: st.heading, speed, legs, arms, hip, lift: 0, lean: moved.lean + 1.1 * near * (1 - run), twist: moved.twist, pelvis: moved.pelvis,
                    tilt: moved.tilt * (1 - still) + 0.05 * slow * still, look: st.look, nod: clamp(0.5 - away / 14, 0, 0.45) * (ball[2] < 1 ? 1 : 0) - 0.1 * moved.lean };
      if (ball[2] > 2) out.nod = -clamp(Math.atan2(ball[2] - 1.7, away), 0, 0.7);
      // He leans into a turn, forward when he starts and back when he stops.
      const much = 1.1 / 9.8 * clamp((v - 0.8) / 2, 0, 1);
      out.sway = clamp(beside * much, -0.4, 0.4);
      out.lean += clamp(ahead * much, -0.34, 0.32);
      const blend = (o, key, value, w) => { o[key] = (o[key] || 0) * (1 - w) + value * w; };
      let taken = [0, 0];                  // how much of a leg an action has taken over
      const limbs = (list, i, w, values) => {
        for (const k in values) blend(list[i], k, values[k], w);
        if (list !== legs) return;
        taken[i] = Math.max(taken[i], w);
        if (values.out === undefined) blend(legs[i], "out", (i ? 0.03 : -0.03), w);
        if (values.foot === undefined) blend(legs[i], "foot", 0.25 - legs[i].thigh + 0.8 * legs[i].knee, w);
      };
      // Whatever the legs do now, the lower foot stands on the ground.
      const settle = () => {
        const w = Math.max(...taken);
        if (!w) return out;
        out.hip = mix(out.hip, Math.max(0.2, ...legs.map((l) => -sole(l, 0))), w);
        for (const key of ["pelvis", "tilt"]) out[key] *= 1 - 0.7 * w;
        return out;
      };
      if (st.touch > 0.02 && !(act && ["dive", "fall", "tumble", "throw", "joy", "gloom"].includes(act.kind))) {
        // He leans into the other. Whoever has the ball holds him off with an arm, the other has a hand on him.
        const front = Math.cos(angle(st.heading, st.dir)), side = Math.sin(angle(st.heading, st.dir));
        out.sway += 0.2 * st.touch * side;
        out.lean += (front > 0 ? 0.16 : 0.2) * st.touch * front;
        const fight = away < 6 ? st.touch : 0.4 * st.touch;
        for (const i of [0, 1]) {
          const here = clamp(0.5 + (i ? 1 : -1) * side * 1.5, 0, 1) * fight;
          if (shields) limbs(arms, i, here, { up: 0.75 * front, elbow: 0.35, out: 0.45 + 0.5 * Math.abs(side) });
          else limbs(arms, i, 0.8 * here * clamp(1 + front, 0, 1), { up: 0.35 + 0.75 * Math.max(0, front), elbow: 0.7, out: 0.2 + 0.4 * Math.abs(side) });
        }
        // Low and broad, to be hard to push away.
        if (shields) for (const i of [0, 1]) limbs(legs, i, 0.6 * st.touch * (1 - run), { thigh: i ? 0.55 : 0.05, knee: i ? 0.75 : 0.55, out: i ? 0.15 : -0.15 });
      }
      out.shield = shields ? st.touch * Math.sin(angle(st.heading, st.dir)) : 0;
      if (!act) return settle();
      if (["dive", "fall", "tumble", "stumble", "throw", "header", "joy"].includes(act.kind)) out.sway *= 0.3;
      if (act.kind === "fall" && off > 4 && (speed > 2.2 || up(act)) && act.rises === undefined) act.rises = now;      // he runs on

      const w = {
        kick: () => curve([[-3.5 - act.power, 0], [-1.8 - 0.5 * act.power, 1], [2.5, 1], [6.5, 0]], off),
        header: () => curve([[-6, 0], [-3.5, 1], [3, 1], [6, 0]], off),
        throw: () => curve([[-9, 0], [-7, 1], [2, 1], [5, 0]], off),
        take: () => curve([[-4, 0], [-1, 1], [0.8, 1], [4.5, 0]], off) * (1 - 0.6 * run),
        lunge: () => curve([[-2.5, 0], [0, 1], [2, 1], [6, 0]], off),
        slide: () => curve([[-3, 0], [0, 1], [4, 1], [7, 0]], off),
        block: () => curve([[-4, 0], [-1, 1], [3, 1], [8, 0]], off),
        dive: () => curve([[-4, 0], [-0.5, 1], [7, 1], [16, 0]], off),
        fall: () => curve([[0, 0], [4, 1], [15, 1], [26, 0]], off) * risen(act),
        tumble: () => curve([[0, 0], [3.5, 1], [11, 1], [18, 0]], off),
        stumble: () => curve([[-0.5, 0], [1.8, 1], [4, 0.8], [8, 0]], off),
        shove: () => curve([[-2.5, 0], [0, 1], [2, 1], [7, 0]], off),
        joy: () => curve([[0, 0], [4, 1], [36, 1], [42, 0]], off),
        gloom: () => curve([[0, 0], [8, 1], [act.to - 6, 1], [act.to, 0]], off),
      }[act.kind]();
      if (act.kind === "kick") {
        // Which foot: the one on the side the ball is; the right one straight ahead.
        if (act.foot === undefined && off > -4) act.foot = angle(st.heading, looking) < -0.35 ? 0 : 1;
        const kicks = act.foot === undefined ? 1 : act.foot, stands = 1 - kicks, hard = act.power, side = kicks ? 1 : -1;
        // The leg goes back with the knee bent, the thigh leads, the shin whips through and the foot swings on across the body.
        limbs(legs, kicks, w, { thigh: curve([[-3.5 - hard, 0], [-1.5, -0.35 - 0.45 * hard], [-0.4, 0.2], [0, 0.42], [1.6, 0.5 + 0.95 * hard], [6, 0.25]], off),
                                knee: curve([[-3.5 - hard, 0.3], [-1.3, 0.8 + 1.0 * hard], [-0.4, 0.9], [0, 0.32], [1.2, 0.08], [3, 0.35], [6, 0.35]], off),
                                out: side * curve([[-1.5, 0.22], [0, 0.12], [1.8, -0.2 * hard], [5, 0]], off),
                                foot: curve([[-3, 0.6], [-1.2, 1.5], [0, 0.75], [2, 0.1 - 0.4 * hard], [6, 0]], off) });
        limbs(legs, stands, w, { thigh: curve([[-2, 0.42], [0, 0.18], [3, -0.1]], off), knee: curve([[-2, 0.4], [0, 0.42 + 0.12 * hard], [2.5, 0.15]], off), out: -side * (0.1 + 0.12 * hard),
                                 foot: curve([[0, 0], [2.5, 0.35 * hard]], off) });
        // The other arm goes far out for the balance and swings in front of the chest with the kick.
        limbs(arms, stands, w, { up: curve([[-1.5, -0.55 * hard], [1.5, 0.9 * hard]], off), elbow: 0.35, out: 0.4 + curve([[-1.5, 1.05], [0.3, 0.9], [2, 0.35]], off) * hard,
                                 fore: 0.4 + curve([[-1.5, 1.0], [2, -0.5]], off) * hard });
        limbs(arms, kicks, w, { up: curve([[-1.5, 0.35 * hard], [1.5, -0.85 * hard]], off), elbow: 0.6, out: 0.3 + 0.55 * hard, fore: 0.25 + 0.3 * hard });
        // He leans back and away from the ball, comes over it as he hits it, and a hard kick lifts him off the ground.
        blend(out, "lean", curve([[-1.6, -0.16 * hard], [0, act.goal ? 0.16 : 0.06], [2, act.goal ? 0.24 : 0.08], [4, 0.12]], off), w);
        if (hard > 0.6) out.lift = 0.09 * hard * w * curve([[0.2, 0], [1.8, 1], [3.6, 0]], off) * run;
        blend(out, "twist", side * curve([[-1.5, 0.45 * hard], [1.5, -0.4 * hard]], off), w);
        out.pelvis = mix(out.pelvis, side * curve([[-1.5, 0.35 * hard], [1.5, -0.4 * hard]], off), w);
        out.sway -= curve([[-2.5, 0.05], [-0.8, 0.24], [2, 0.1]], off) * hard * side * w; out.nod = mix(out.nod, 0.35, w);
      } else if (act.kind === "take") {
        // The foot goes out to meet the ball and gives way with it; he is low, on a bent leg, and balances with bent arms.
        if (act.foot === undefined && off > -3) act.foot = angle(st.heading, Math.atan2(act.from[1] - m.y, act.from[0] - m.x)) < 0 ? 0 : 1;
        const foot = act.foot === undefined ? 1 : act.foot, side = foot ? 1 : -1, give = curve([[-1, 0], [1.6, 1]], off);
        const wide = Math.abs(Math.sin(angle(st.heading, Math.atan2(act.from[1] - m.y, act.from[0] - m.x))));
        if (act.high < 1.05) {
          const up = clamp((act.high - 0.25) / 0.7, 0, 1);       // 0 on the grass, 1 at the height of the thigh
          limbs(legs, foot, w, { thigh: mix(0.62 - 0.4 * give, 1.25 - 0.45 * give, up), knee: mix(0.38 + 0.25 * give, 1.35 + 0.2 * give, up),
                                 out: side * (0.1 + 0.4 * wide * (1 - 0.6 * give)), foot: mix(-0.25, 0.4, up) });
          limbs(legs, 1 - foot, w, { thigh: 0.42, knee: 0.85, out: -side * 0.14 });
          blend(out, "lean", mix(0.24, 0.05, up), w);
        } else {
          for (const i of [0, 1]) limbs(legs, i, w, { thigh: i === foot ? 0.4 : -0.05, knee: 0.6, out: (i ? 1 : -1) * 0.12 });
          blend(out, "lean", -0.3 + 0.22 * give, w);
        }
        for (const i of [0, 1]) limbs(arms, i, w, { up: i === foot ? -0.35 : 0.3, elbow: 1.0, out: act.high < 1.05 ? 0.6 : 0.95, fore: 0.25 });
        out.nod = mix(out.nod, act.high < 1.05 ? 0.5 : 0.2, w);
      } else if (act.kind === "header") {
        if (act.jump > 0.04) out.lift = act.jump * Math.max(0, 1 - (off / 3.8) ** 2);
        const air = act.jump > 0.12 ? w : w * 0.4;
        limbs(legs, 0, air, { thigh: -0.25, knee: 1.0 }); limbs(legs, 1, air, { thigh: 0.2, knee: 0.9 });
        for (const i of [0, 1]) limbs(arms, i, air, { up: 0.15, elbow: 1.0, out: 0.95, fore: 0.7 });
        blend(out, "lean", act.beaten ? 0.05 : curve([[-3, 0], [-1.2, -0.38], [0.6, 0.3], [2.5, 0.25]], off), w);
        out.nod = act.beaten ? 0 : curve([[-1.5, -0.4], [0.5, 1], [3, 0]], off) * w;
       
      } else if (act.kind === "throw") {
        for (const i of [0, 1]) {
          limbs(arms, i, w, { up: curve([[-3, 3.0], [0, 2.7], [2, 1.7]], off), elbow: curve([[-4, 0.3], [-2, 0.9], [0, 0.1]], off), out: 0 });
          arms[i].inward = 0.15 * w;
        }
        limbs(legs, 0, w, { thigh: 0.35, knee: 0.25 }); limbs(legs, 1, w, { thigh: -0.3, knee: 0.2 });
        blend(out, "lean", curve([[-4, 0], [-1.5, -0.3], [1, 0.25]], off), w);
      } else if (act.kind === "lunge" || act.kind === "slide") {
        const low = act.kind === "slide";
        // Sliding he sits on the folded leg, stretches the other one and props himself up with a hand.
        limbs(legs, 1, w, { thigh: low ? 1.4 : 0.8, knee: low ? 0.1 : 0.25 });
        limbs(legs, 0, w, low ? { thigh: 1.15, knee: 2.45, out: -0.5 } : { thigh: -0.35, knee: 0.65 });
        limbs(arms, 0, w, { up: low ? -1.0 : 0.4, elbow: 0.2, out: low ? 0.5 : 0.7 }); limbs(arms, 1, w, { up: low ? 0.5 : -0.6, elbow: 0.4, out: low ? 1.1 : 0.6 });
        blend(out, "lean", low ? -0.6 : 0.12, w);
        if (low) out.sway -= 0.25 * w;
      } else if (act.kind === "block") {
        for (const i of [0, 1]) { limbs(arms, i, w, { up: 1.2, elbow: 0.5, out: 0.1 }); limbs(legs, i, w, { thigh: 0.5, knee: 0.9 }); }
        blend(out, "lean", 0.25, w);
      } else if (act.kind === "dive") {
        // `way` is along the pitch's y; he faces up or down the pitch.
        const right = Math.cos(st.heading) >= 0 ? act.way : -act.way;
        out.tipSide = 1.38 * w * right;
        out.lift = 0.45 * Math.max(0, 1 - (off / 3.5) ** 2);
        for (const i of [0, 1]) limbs(arms, i, w, { up: 2.9, elbow: 0.15, out: 0 });
        limbs(legs, 0, w, { thigh: 0.1, knee: 0.3 }); limbs(legs, 1, w, { thigh: 0.35, knee: 0.8 });
        blend(out, "lean", 0, w);
      } else if (act.kind === "fall") {
        out.tipAhead = 1.45 * w;
        for (const i of [0, 1]) limbs(arms, i, w, { up: 1.9, elbow: 0.7, out: 0.4 });
        limbs(legs, 0, w, { thigh: 0, knee: 0.5 }); limbs(legs, 1, w, { thigh: 0.4, knee: 1.1 });
      } else if (act.kind === "tumble" || act.kind === "stumble") {
        // Over in the direction he was pushed; a stumble he catches with a long step.
        if (act.way === undefined) act.way = angle(st.heading, act.push);
        const front = Math.cos(act.way), side = Math.sin(act.way), flat = act.kind === "tumble";
        out.tipAhead = (flat ? 1.42 : 0.3) * w * front;
        out.tipSide = (flat ? 1.42 : 0.3) * w * side;
        for (const i of [0, 1]) limbs(arms, i, w, flat ? { up: front > 0 ? 1.9 : 0.5, elbow: 0.6, out: 0.6 } : { up: i ? 0.9 : -0.5, elbow: 0.4, out: 1.15 });
        const step = side > 0 ? 1 : 0;
        limbs(legs, step, w, flat ? { thigh: 0.5, knee: 1.1 } : { thigh: front < -0.3 ? -0.7 : 0.95, knee: 0.55 });
        limbs(legs, 1 - step, w, flat ? { thigh: 0.05, knee: 0.4 } : { thigh: front < -0.3 ? 0.3 : -0.45, knee: 0.5 });
        blend(out, "lean", flat ? 0 : 0.35 * front, w);
      } else if (act.kind === "shove") {
        for (const i of [0, 1]) limbs(arms, i, w, { up: 1.35, elbow: 0.25, out: 0.1 });
        blend(out, "lean", 0.3, w);
      } else if (act.kind === "joy") {
        const hop = Math.abs(Math.sin(off * (act.scorer ? 0.85 : 0.7)));
        const way = act.scorer ? 0 : (pid.charCodeAt(pid.length - 1) + 1) % 3;
        if (way === 0) {                                    // both arms up in a V, elbows a little bent
          for (const i of [0, 1]) limbs(arms, i, w, { up: 0.12, elbow: 0, out: 2.35 + 0.1 * hop, fore: 2.75 });
        } else if (way === 1) {                             // one fist in the air, pumping
          limbs(arms, 1, w, { up: 0.2, elbow: 0.1, out: 2.45, fore: 2.95 - 0.35 * hop });
          limbs(arms, 0, w, { up: 0.1, elbow: 1.5, out: 0.25, fore: 0.1 });
        } else {                                            // both fists clenched in front of the chest
          for (const i of [0, 1]) limbs(arms, i, w, { up: 0.35, elbow: 1.75 + 0.25 * hop, out: 0.35, fore: 0 });
        }
        for (const i of [0, 1]) limbs(legs, i, w * (1 - hop), { thigh: 0.3, knee: 0.6 });
        out.lift = (act.scorer ? 0.3 : 0.16) * hop * w * (1 - walk);
        blend(out, "lean", -0.08, w);
      } else if (act.kind === "gloom") {
        for (const i of [0, 1]) limbs(arms, i, w * (1 - run), { up: -0.35, elbow: 1.5, out: 0.55 });      // hands on his hips
        out.nod = 0.8 * w;
      }
      return settle();
    }

    // Everybody's place and pose at `fraction` after ticks[idx]; `ball` is where it is drawn.
    // Also moves the ball: into the hands for a throw-in or a catch, and ahead of a man who dribbles.
    function frame(ticks, idx, fraction, ball, carrier) {
      index(ticks);
      const now = ticks[idx].tick + fraction, players = {};
      const spots = {};
      for (const pid of Object.keys(ticks[idx].player_positions || {})) spots[pid] = spot(ticks, idx, fraction, pid);
      for (const pid in spots) {
        const m = spots[pid];
        players[pid] = { x: m.x, y: m.y, vx: m.vx, vy: m.vy, pose: pose(pid, now, m, ball, rival(pid, spots)) };
      }
      const put = (pid, ahead, z, right = 0) => {
        const p = players[pid], h = p.pose.heading;
        return [p.x + Math.cos(h) * ahead - Math.sin(h) * right, p.y + Math.sin(h) * ahead + Math.cos(h) * right, z];
      };
      let at = ball;
      const hold = holds.find((h) => now >= h.from + 2 && now < h.until);
      const throwing = throws.find((t) => now >= t.from && now < t.tick);
      if (throwing && players[throwing.pid]) at = put(throwing.pid, 0.05, 2.12 * tallOf(throwing.pid, now) / BODY);
      else if (hold && players[hold.pid]) {
        const pose_ = players[hold.pid].pose;
        if (!pose_.tipSide) {
          for (const arm of pose_.arms) { arm.up = 0.55; arm.elbow = 1.25; arm.out = 0; arm.inward = 0.35; }
          at = put(hold.pid, 0.36, 1.12);
        }
      } else if (carrier && players[carrier]) {
        // He pushes the ball ahead with every other step; the faster he goes, the further.
        const p = players[carrier], quick = clamp((p.pose.speed - 1.5) / 5, 0, 1);
        at = put(carrier, 0.38 + 0.12 * quick + 0.5 * quick * (0.5 - 0.5 * Math.cos(TURN * state[carrier].phase)), 0,
                 -0.24 * p.pose.shield);         // on the foot away from the opponent
        const act = (acts[carrier] || []).find((a) => a.kind === "header" && Math.abs(now - a.tick) < 1);
        if (act) at = ball;
      }
      // Drawn at his foot and recorded under his body: once he has kicked it, it comes back to its path in a moment.
      const passed = now - aside.now, still = passed >= 0 && passed < 4;
      const gap = at === ball ? [0, 0, 0] : at.map((v, k) => v - ball[k]);
      const less = Math.exp(-Math.max(0, passed) / 1.6);
      if (at === ball && still && Math.hypot(...aside.gap) > 0.02) {
        for (const k of [0, 1, 2]) gap[k] = aside.gap[k] * less;
        at = ball.map((v, k) => v + gap[k]);
      }
      aside = { now, gap };
      return { players, ball: at };
    }

    return { frame };
  }

  return { create, gait, stride };
})();
