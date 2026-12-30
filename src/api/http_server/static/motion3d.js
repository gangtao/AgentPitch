// Movement of the players in the 3D match view: turns a recording into poses. No drawing here,
// see pitch3d.js. tools/match-viewer.html carries an exact copy; tests/unit/field_renderer checks it.
//
// Body axes are ahead, right and up, in metres for a man of BODY height. A pose:
//   heading            the way he faces, in radians on the pitch
//   hip                height of the hip joints above the ground he stands on
//   lift               how far the whole man is off the ground (jump, dive)
//   lean, twist, sway  trunk forward, chest turned to the right, whole body to the right
//   shift              hips moved to the right, over the leg he stands on
//   pelvis, tilt       pelvis turned to the right and dropped on the right
//   look, nod          head turned to the right and bent forward, against the chest
//   tipSide, tipAhead  fallen over to the right, forward
//   legs[2], arms[2]   left first. thigh and arm: angle forward from hanging down; knee and
//                      elbow: how far bent; out: sideways away from the body; foot: toes down
//                      fore, across: forearm away from the body, and turned in front of it;
//                      turn, flat: a foot on the ground that does not turn or lean with the body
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
                  [1.4, 0.62, 0.48, 0.928, 0.016, -0.28, 0.80],
                  [2.2, 0.47, 0.44, 0.918, -0.010, -0.14, 0.85],
                  [3.0, 0.37, 0.41, 0.910, -0.026, -0.06, 0.95],
                  [5.0, 0.29, 0.38, 0.902, -0.032, 0.02, 1.10],
                  [7.0, 0.24, 0.36, 0.898, -0.032, 0.12, 1.20],
                  [9.0, 0.21, 0.35, 0.898, -0.030, 0.18, 1.20]];
  // Thigh and knee at 0.28, 0.52, 0.74 and 0.9 of the swing.
  const SWING = [[0.0, 0.05, 0.35, 0.18, 0.45, 0.20, 0.25, 0.14, 0.12],
                 [1.4, -0.02, 0.85, 0.28, 0.98, 0.42, 0.48, 0.40, 0.15],
                 [2.2, -0.08, 1.00, 0.30, 1.05, 0.46, 0.62, 0.44, 0.28],
                 [3.0, -0.10, 1.22, 0.36, 1.22, 0.54, 0.76, 0.48, 0.38],
                 [5.0, -0.06, 1.62, 0.60, 1.55, 0.80, 0.98, 0.64, 0.48],
                 [7.0, 0.00, 1.98, 0.90, 1.80, 1.10, 1.15, 0.83, 0.52],
                 [9.0, 0.05, 2.20, 1.12, 1.95, 1.30, 1.20, 0.95, 0.50]];
  // Arms: the middle of the swing of the upper arm, how far it swings, the elbow and how much it closes in front,
  // away from the body, forearm in front of the body.
  const ARMS = [[0.0, 0.02, 0.00, 0.24, 0.00, 0.12, 0.05],
                [1.4, -0.02, 0.27, 0.32, 0.12, 0.11, 0.15],
                [2.2, -0.14, 0.27, 0.85, 0.12, 0.13, 0.28],
                [3.0, -0.26, 0.34, 1.28, 0.14, 0.15, 0.42],
                [5.0, -0.30, 0.50, 1.48, 0.22, 0.17, 0.46],
                [7.0, -0.26, 0.70, 1.55, 0.32, 0.17, 0.42],
                [9.0, -0.22, 0.84, 1.60, 0.38, 0.17, 0.40]];
  // Metres with both feet: at a jog 160 steps a minute, at a run 175, at a sprint 240.
  const STRIDE = [[0.0, 0.55], [1.4, 1.50], [2.2, 1.74], [3.0, 2.22], [4.0, 2.82], [5.0, 3.40], [7.0, 4.20], [9.0, 4.50]];
  // Sideways and backwards the steps are shorter and quicker.
  const stride = (speed, way = 0) => table(STRIDE, speed)[0]
    * (1 - mix(0.48, 0.15, clamp((speed - 1.5) / 2, 0, 1)) * Math.abs(Math.sin(way)) - 0.22 * Math.max(0, -Math.cos(way)));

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
  // the movement against the heading, `side` -1 for the left leg, `hip` the hip height,
  // `ground` and `keys` the rows of the tables above for this speed.
  function gaitLeg(p, speed, way, side, hip, width, ground, keys, far) {
    const [share, front, , , land, push] = ground;
    const travel = stride(speed, way) * share * far, cos = Math.cos(way), sin = Math.sin(way);
    const footAt = (q) => (q < 0.25 ? mix(land, 0, q / 0.25) : push * ease((q - 0.45) / 0.55) * (cos < 0 ? 0.6 : 1) * mix(0.4, 1, far));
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
    const at = [0.28, 0.52, 0.74, 0.9];
    const curve = (key, n) => spline([[0, from[key]], ...at.map((x, i) => [x, keys[2 * i + n]]), [1, to[key]]], ...bent(key), u);
    const forward = { thigh: curve("thigh", 0), knee: Math.max(0.03, curve("knee", 1)), out: mix(from.out, to.out, ease(u)),
                      foot: spline([[0, from.foot], [0.25, 0.95], [0.6, 0.35], [0.85, -0.1], [1, land]], 0.5, 0.3, u) };
    const ahead = ease((cos - 0.35) / 0.5) * ease(far * 1.6 - 0.6);
    const above = (0.03 + 0.012 * Math.min(speed, 5)) * Math.sin(Math.PI * u) ** 0.6 * clamp(speed, 0, 1);
    if (ahead > 0.999) return clear(forward, hip, above);
    // Sideways, backwards or on the spot: the foot is lifted a little and put down again.
    const place = travel * mix(front - 1, front, ease(u)), up = ANKLE + (0.05 + 0.025 * Math.min(speed, 4)) * Math.sin(Math.PI * u) ** 0.8;
    const shuffle = Object.assign(reach(place * cos - 0.02, side * width + place * sin, hip - up - 0.02), { foot: mix(from.foot, land, ease(u * 2)) });
    const out = {};
    for (const key in forward) out[key] = mix(shuffle[key], forward[key], ahead);
    return clear(out, hip, above);
  }

  // The whole body at phase `p` of the left foot. `far` shortens the steps: 0 for a man who treads on the spot.
  // `own` from -1 to 1 is how this man carries his arms.
  function gait(p, speed, way, crouch, far = 1, own = 0) {
    const ground = table(GROUND, speed), keys = table(SWING, speed), [share, , height, bounce] = ground;
    const [mid, much, elbow, close, wide, across] = table(ARMS, speed);
    const frac = (v) => v - Math.floor(v);
    const run = clamp((speed - 1.8) / 1.6, 0, 1), fast = clamp((speed - 3) / 5, 0, 1), move = clamp(speed / 1.2, 0, 1);
    const aside = Math.abs(Math.sin(way));
    // Highest over the standing leg at a walk, between the steps at a run.
    const hip = height - crouch + bounce * mix(0.5, 1, far) * Math.cos(2 * TURN * (p - share / 2));
    const legs = [], arms = [], on = [], width = mix(0.02, -0.035, run) + 0.07 * aside * (1 - fast);
    for (const i of [0, 1]) {
      const q = frac(p + (i ? 0.5 : 0));
      on.push(q < share);
      legs.push(gaitLeg(q, speed, way, i ? 1 : -1, hip, width, ground, keys, far));
    }
    // An arm swings with the opposite leg, a little later than it; the elbow opens behind the body and closes in front.
    const swings = (0.4 + 0.6 * Math.max(0, Math.cos(way))) * mix(0.35, 1, far) * (1 + 0.2 * own);
    for (const i of [0, 1]) {
      const swing = Math.cos(TURN * (p + (i ? 0 : 0.5) - 0.87)) * swings;
      arms.push({ up: mid + much * swing, elbow: elbow * (1 + 0.14 * own) + close * swing, out: wide + 0.05 * run * -swing + 0.08 * aside * move,
                  fore: mix(0.02, -0.05, run), across: across * (1 + 0.45 * swing) });
    }
    const turn = Math.cos(TURN * (p - 0.84)) * far * Math.cos(way);             // the left leg is in front at 1
    return { hip, legs, arms, on, pelvis: move * mix(0.08, 0.15, run) * turn, twist: -move * mix(0.07, mix(0.15, 0.22, fast), run) * turn,
             tilt: move * mix(0.05, 0.06, run) * mix(0.4, 1, far) * Math.sin(TURN * (p - share / 2 + 0.25)), lean: mix(0.025, 0.07, run) + 0.11 * fast,
             // Over the foot he stands on.
             shift: move * mix(0.022, 0.012, run) * -Math.cos(TURN * (p - share / 2)) };
  }

  // The hands on the hips.
  const ON_HIPS = { up: -0.35, out: 0.72, elbow: 0.95, fore: -0.80, across: 0 };

  // The most a joint turns in a tenth of a second.
  const LIMITS = { lean: 0.9, twist: 0.9, sway: 0.5, nod: 0.6, look: 0.9, pelvis: 0.7, tilt: 0.4, shift: 0.12, hip: 0.22 };
  const LEG_LIMITS = { thigh: 2.2, knee: 3.2, foot: 3 }, ARM_LIMITS = { up: 1.8, elbow: 1.8, out: 1.5, fore: 1.5, across: 1.5 };

  // ── Recording → poses ────────────────────────────────────────────
  // `ticks` are the recorded ticks in order; times are in ticks, `rate` ticks to a second.
  function create({ rate = 10, tallOf = () => BODY, keeper = (pid) => /_0$/.test(pid) } = {}) {
    let source = null, count = 0, acts = {}, throws = [], holds = [], rests = [];
    let aside = { now: -99, gap: [0, 0, 0] };      // how far from its recorded place the ball is drawn
    let shown = { now: -99, at: null, who: null }, slide = { now: -99, gap: [0, 0, 0] };    // where it was drawn last, and at whose feet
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

    // The referee and his assistants, see _addCrew() in app.js.
    const OFFICIALS = "official_", official = (pid) => String(pid).startsWith(OFFICIALS);

    function index(ticks) {
      if (ticks === source && ticks.length === count) return;
      if (ticks !== source) state = {};
      source = ticks; count = ticks.length; acts = {}; throws = []; holds = []; rests = [];
      const add = (pid, act) => { (acts[pid] = acts[pid] || []).push(act); };
      const side = (pid) => String(pid).slice(0, 6);
      let thrower = null, held = null, struck = -99, lies = 0, free = 0;
      for (let i = 0; i < ticks.length; i++) {
        const t = ticks[i], at = t.player_positions || {};
        // The ball lies there for a free kick or a corner: play has stopped.
        const [bx, by] = t.ball_position || [0, 0], [cx, cy] = (ticks[lies] || t).ball_position || [0, 0];
        if (t.ball_possession || Math.hypot(bx - cx, by - cy) > 0.05 || i === ticks.length - 1) {
          if (t.tick - ticks[lies].tick > 12) rests.push([ticks[lies].tick, t.tick]);
          lies = i;
        }
        // Somebody takes a ball that was on its way: his first touch.
        free = t.ball_possession ? free : free + 1;
        if (t.ball_possession && free) {
          const near = (pid) => Math.hypot(at[pid][0] - bx, at[pid][1] - by);
          const who = Object.keys(at).filter((pid) => side(pid) === t.ball_possession && near(pid) < 0.8).sort((a, b) => near(a) - near(b))[0];
          if (who && free > 2 && !keeper(who)) add(who, { kind: "touch", tick: t.tick, to: 4, high: ticks[i - 1].ball_height || 0 });
          free = 0;
        }
        for (const a of t.actions || []) {
          const d = a.details || {}, pid = a.player_id, tick = t.tick;
          if (d.restart_type && (d.foul || d.offside) && at[OFFICIALS + 0]) {
            // The whistle: he points to where the free kick goes, or holds up the card; the assistant has seen the offside.
            const spot_ = d.restart_spot || d.position || t.ball_position, right_ = spot_[0] > at[OFFICIALS + 0][0] ? 1 : -1;
            add(OFFICIALS + 0, d.card ? { kind: "card", tick: tick + 26, to: 18, card: d.card === "yellow" ? 1 : 2 } : { kind: "point", tick: tick + 5, to: 14, right: right_ });
            const flag = [1, 2].map((k) => OFFICIALS + k).filter((id) => at[id]).sort((a, b) => Math.abs(at[a][0] - spot_[0]) - Math.abs(at[b][0] - spot_[0]))[0];
            if (d.offside && flag) add(flag, { kind: "card", tick: tick + 2, to: 24 });
          }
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
              if (official(other)) continue;
              add(other, side(other) !== d.goal_scored ? { kind: "gloom", tick: tick + (other === pid ? 17 : 4), to: other === pid ? 29 : 42 }
                : { kind: "joy", tick: tick + (other === d.scored_by ? 1 : 3 + (other.charCodeAt(other.length - 1) % 5)), to: 42,
                    scorer: other === d.scored_by });
            }
          }
          // Where the ball was when he went for it: his foot has to get there.
          const was = (ticks[Math.max(0, i - 1)] || t).ball_position || t.ball_position;
          if (d.dribble_target) add(d.dribble_target, { kind: "lunge", tick, to: 7, ball: was });
          // He goes past him: a body swerve to the one side first, then the ball and the man on the other.
          if (d.dribble_result === "success" && !d.first_touch && at[pid] && at[d.dribble_target]) {
            add(pid, { kind: "swerve", tick, to: 5, man: at[d.dribble_target] });
          }
          if (d.goalkeeper_save && at[pid]) {
            // He faces where the shot comes from until he is up again.
            const before = ticks[Math.max(0, i - 6)].ball_position || t.ball_position;
            const ball = crossing(ticks, i, at[pid]), wide = Math.abs(ball.reach);
            // Nobody dives before the ball is struck, and the first moment he only sees it.
            const when = Math.max(ball.tick, Math.min(tick, struck + 3));
            const save = wide > 0.6 ? { kind: "dive", tick: when, to: 19, way: Math.sign(ball.reach), aim: before, wide, high: ball.high }
              : { kind: "block", tick: when, to: 8, high: ball.high };
            add(pid, save);
            if (d.goalkeeper_save === "success") held = { pid, from: when, until: tick + 90, save };
          } else if (d.in_hands && at[pid]) {
            const ball = ticks[Math.max(0, i - 1)], save = { kind: "block", tick, to: 8, high: ball.ball_height || 0 };
            add(pid, save);
            held = { pid, from: tick, until: tick + 90, save };
          }
          if (a.result !== "ok" && a.action !== "Tackle") continue;
          if (d.header) {
            const high = Number.isFinite(d.contact_height) ? d.contact_height : 2.2;
            // He meets it with his forehead, and against an opponent nobody waits for it with both feet on the ground.
            const near = (other, metres) => other !== pid && side(other) !== side(pid)
              && Math.hypot(at[other][0] - at[pid][0], at[other][1] - at[pid][1]) < metres;
            const fight = high > 1.7 && at[pid] && Object.keys(at).some((other) => near(other, 3));
            const jump = (who) => Math.max(fight ? 0.3 : 0, high - tallOf(who, tick) + 0.12);
            add(pid, { kind: "header", tick, to: 6, jump: jump(pid), ball: t.ball_position });
            // Whoever challenges for it goes up as well.
            if (fight) {
              for (const other of Object.keys(at)) {
                if (near(other, 2.4)) add(other, { kind: "header", tick: tick + 0.6, to: 6, jump: 0.8 * jump(other), beaten: true, ball: t.ball_position });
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
            if (held && held.pid === pid) held.until = tick - 0.5;
            if (a.action === "Shoot") struck = tick;
          } else if (a.action === "Tackle") {
            add(pid, { kind: d.push ? "shove" : a.result === "foul" ? "slide" : "lunge", tick, to: 7, ball: was });
          }
        }
        if (held) {
          if (t.ball_possession && t.ball_possession !== side(held.pid)) held.until = Math.min(held.until, t.tick - 1);
          if (t.tick >= held.until) { if (held.until > held.from + 2) holds.push(held); held = null; }
        }
      }
    }

    // When the ball was next to the keeper, how far to the side of him and how high. Tick `i` is the one in which
    // it was held or went in, so the last free flight before it is followed to him.
    function crossing(ticks, i, me) {
      const t = ticks[i], a = ticks[i - 2], b = ticks[i - 1];
      if (!a || !b || !a.ball_position || !b.ball_position) return { tick: t.tick, reach: t.ball_position[1] - me[1], high: t.ball_height || 0 };
      const at = (n) => [...ticks[n].ball_position, ticks[n].ball_height || 0];
      for (let n = i - 1; n > Math.max(1, i - 8); n--) {
        const [from, to] = [at(n - 1), at(n)], dx = to[0] - from[0];
        if (Math.abs(dx) < 0.25) break;                // it lies there, or is played across the goal
        const f = (me[0] - from[0]) / dx;
        if (f < 0) continue;                           // it had passed him by then
        const past = Math.min(f, 2);
        return { tick: ticks[n - 1].tick + past, reach: mix(from[1], to[1], past) - me[1], high: Math.max(0.1, mix(from[2], to[2], past)) };
      }
      return { tick: b.tick, reach: at(i - 1)[1] - me[1], high: at(i - 1)[2] };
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
        if (id.slice(0, 6) === team || official(id) || official(pid)) continue;
        const d = Math.hypot(spots[id].x - me.x, spots[id].y - me.y);
        if (d < near) { near = d; other = spots[id]; }
      }
      return other && { dir: Math.atan2(other.y - me.y, other.x - me.x), much: clamp((1.05 - near) / 0.35, 0, 1),
                        x: other.x, y: other.y };
    }

    function pose(pid, now, m, ball, close, owner) {
      const speed = Math.hypot(m.vx, m.vy);
      const mine = acts[pid] || [], own = pid.charCodeAt(pid.length - 1) * 1.7 + (pid.charCodeAt(5) || 0);
      // Whoever does something after a fall is on his feet again.
      const up = (a) => mine.some((b) => b.tick > a.tick + 3 && now > b.tick - 4 && now < b.tick + 40);
      // How much he is still down once he gets up: half a second, nobody jumps from his back to his feet.
      const risen = (a) => (a.rises === undefined || now < a.rises ? 1 : 1 - ease((now - a.rises) / 5));
      const since = (a) => Math.abs(now - a.tick) + (a.kind === "touch" ? 2 : 0);
      const act = mine.filter((a) => now > a.tick - 9 && now < a.tick + a.to && !(a.kind === "fall" && up(a) && risen(a) <= 0))
        .sort((a, b) => since(a) - since(b))[0];
      const off = act ? now - act.tick : 0;

      // Facing: the way he runs, or the ball when he is slow; the target when he kicks.
      const moving = Math.atan2(m.vy, m.vx), looking = Math.atan2(ball[1] - m.y, ball[0] - m.x);
      const away = Math.hypot(ball[0] - m.x, ball[1] - m.y), atFeet = away < 1.3;
      const side = String(pid).slice(0, 6), theirs = owner && owner !== side;
      // Who stands in the way of a man with the ball never takes his eyes off it: he goes sideways and backwards.
      // A keeper does so whenever the ball can come at his goal.
      const goalie = keeper(pid), watches = official(pid) ? speed < 4.5 : goalie ? away < 32 && owner !== side : theirs && away < 9 && away > 1.3;
      let st = state[pid];
      // At a walk he may turn towards the ball, the faster he goes the less: hips go where he runs, and only shoulders
      // and head turn. Who watches the ball goes backwards, others only a few slow steps.
      const gap = angle(moving, looking), free = watches ? 3.2 - 2.4 * ease((speed - 1.4) / 1.8) : 3.2 - 2.9 * ease((speed - 0.3) / 0.9);
      const back = Math.abs(gap) > (st && st.back ? 1.7 : 2.1) && speed < (watches ? 3.6 : theirs ? 1.7 : 1.1) + (st && st.back ? 0.4 : 0);
      let want = back ? moving + Math.PI + clamp(angle(moving + Math.PI, looking), -0.6, 0.6) : moving + clamp(gap, -free, free);
      // Standing he looks round before he turns his feet.
      if (speed < 0.35) want = st && Math.abs(angle(st.heading, looking)) < (st.turning > 0.3 ? 0.15 : 0.6) ? st.heading : looking;
      if (act && act.aim && off > -6 && off < 3 && (act.kind === "kick" || act.kind === "throw")) {
        want = Math.atan2(act.aim[1] - m.y, act.aim[0] - m.x);
      }
      if (act && act.kind === "dive") want = Math.atan2(act.aim[1] - m.y, act.aim[0] - m.x);
      if (act && act.kind === "block") want = looking;
      if (act && act.kind === "header" && off < 1 && away > 0.6) want = looking;
      if (act && (act.kind === "lunge" || act.kind === "slide") && act.ball && off < 2) want = Math.atan2(act.ball[1] - m.y, act.ball[0] - m.x);
      const fresh = () => ({ heading: want, chest: 0, apart: st ? st.apart : [0, 0], feet: [{ on: false, gap: [0, 0, 0, 0] }, { on: false, gap: [0, 0, 0, 0] }], phase: (pid.charCodeAt(pid.length - 1) * 0.37) % 1, look: 0, touch: 0, set: 0, ball: want, plant: 0, foot: 0, dir: 0, x: m.x, y: m.y, now,
                             vx: m.vx, vy: m.vy, ax: 0, ay: 0, turning: 0, speed });
      st = st || (state[pid] = fresh());
      st.back = back;
      // With the ball at his feet there is no direction to look for it: he faces the way he
      // goes, and when he stands he stays as he is.
      if (atFeet && !(act && act.aim)) want = speed > 0.8 ? moving : st.heading;
      const passed = now - st.now, jumped = passed < -0.01 || passed > 6;
      // Body to body with an opponent; with the ball at his feet he turns his back on him.
      if (close) st.dir = close.dir;
      const touching = close ? close.much : 0, his = close ? Math.hypot(ball[0] - close.x, ball[1] - close.y) : 99;
      const shields = away < 1.8 && away < his;
      if (atFeet && shields && close && close.much > 0.4 && speed < 1.2 && !(act && act.aim)) want = close.dir + Math.PI;
      st.jumped = jumped; st.passed = Math.max(0, passed);
      if (jumped) st = state[pid] = Object.assign(fresh(), { phase: st.phase, touch: touching, dir: st.dir, jumped, passed: 0 });
      else if (passed > 0) {
        const soft = (ticks) => 1 - Math.exp(-passed / ticks);
        // How hard he brakes, starts or turns, in m/s², without the jitter of single ticks.
        st.ax += ((m.vx - st.vx) / passed * rate - st.ax) * soft(2.5); st.ay += ((m.vy - st.vy) / passed * rate - st.ay) * soft(2.5);
        st.vx = m.vx; st.vy = m.vy;
        st.speed += (speed - st.speed) * soft(1.2);
        st.touch += (touching - st.touch) * soft(1.5);
        st.set += ((goalie && watches ? clamp((30 - away) / 9, 0, 1) * clamp((4 - speed) / 2, 0, 1) : 0) - st.set) * soft(2.5);
        // Standing, half a turn takes him 0.6 s, with the ball nearly a second; at a run he needs a curve.
        // With the ball he turns with small quick steps, and the ball goes round before his shoulders do.
        const quick = (act && off > -6 ? 6 : atFeet ? 4.6 : 5.2) / (1 + (atFeet ? 0.15 : 0.12) * speed);
        const lead = 9 * passed / rate;
        st.ball += clamp(angle(st.ball, want), -lead, lead);
        const most = quick * passed / rate, turned = clamp(angle(st.heading, want), -most, most);     // radians
        st.heading += turned;
        st.turning += (Math.abs(turned) / passed * rate - st.turning) * soft(2);
        const step = Math.min(2, Math.hypot(m.x - st.x, m.y - st.y));
        // Whoever turns on the spot takes small steps.
        st.phase += (step + 0.30 * Math.max(0, st.turning - 0.4) * clamp(1 - speed / 1.5, 0, 1) * passed / rate) / stride(st.speed, speed > 0.3 ? angle(st.heading, moving) : 0);
        st.phase -= Math.floor(st.phase);
        // The head follows the ball, as far as a neck turns, and the shoulders help. Far from it he looks round now and then.
        const to = angle(st.heading, looking), glance = now / rate / 5.5 + own;
        const round = away > 14 && speed < 5 && glance - Math.floor(glance) < 0.13 ? (to > 0 ? -0.8 : 0.8) : to;
        const eyes = clamp(round, -1.35, 1.35) * (away > 0.6 ? 1 : 0);
        st.look += (eyes - st.look) * soft(2.2);
        const chest = away > 1 ? clamp(to, -1.5, 1.5) * (Math.abs(to) > 2.4 ? 0.1 : 0.36) * clamp(1.25 - speed / 7, 0.2, 1) : 0;
        st.chest += (chest - st.chest) * soft(3);
        st.x = m.x; st.y = m.y;
      }
      st.now = now;

      const v = st.speed, run = clamp((v - 2) / 3, 0, 1), walk = clamp(v / 1.2, 0, 1);
      const stepping = Math.max(v, 1.1 * clamp(st.turning / 3, 0, 1));
      // Ready to go when the ball is near, or at his feet.
      const near = atFeet ? 0.10 : 0.12 * clamp((16 - away) / 6, 0, 1);
      const cos = Math.cos(st.heading), sin = Math.sin(st.heading);
      const ahead = st.ax * cos + st.ay * sin, beside = st.ay * cos - st.ax * sin, pull = Math.hypot(ahead, beside);
      // A sharp stop, start or cut: one foot is planted far out against the way he wants to go, the body drops and leans away from it.
      const plants = clamp((pull - 3) / 3.5, 0, 1) * clamp((3.4 - v) / 1.6, 0, 1);
      if (st.plant < 0.05 && plants > 0.05) st.foot = Math.abs(beside) > 0.35 * pull ? (beside < 0 ? 1 : 0) : (st.phase < 0.5 ? 0 : 1);
      if (!jumped && passed > 0) st.plant += (plants - st.plant) * (1 - Math.exp(-passed / 1.3));
      // Low when he is ready, brakes, turns hard or has the ball at his feet.
      const crouch = clamp(0.35 * near * (1 - run) + (atFeet ? 0.02 : 0) + 0.008 * Math.hypot(ahead, beside) * walk, 0, 0.09);
      const way = v > 0.3 ? angle(st.heading, moving) : 0, far = clamp(1.25 * v / Math.max(0.2, stepping) - 0.1, 0, 1);
      const moved = gait(st.phase, stepping, way, crouch, far, Math.sin(own * 7));
      const { legs, arms } = moved;
      // Standing: the weight on one leg for a few seconds, then on the other, breathing.
      const still = 1 - clamp((stepping - 0.1) / 0.7, 0, 1), turns = Math.sin(now / rate * 0.45 + own);
      const weight = turns / (0.25 + Math.abs(turns)) * 1.2 * (1 - 3 * near), breath = Math.sin(now / rate * 1.7 + own);
      const hip = mix(moved.hip, HIP_STANDING - 0.012 - crouch - 0.25 * near, still);
      for (const i of [0, 1]) {
        // The leg without weight stands a little in front, its knee bent.
        const side = i ? 1 : -1, free = clamp(-side * weight, 0, 1);
        const stand = reach(0.03 * side + 0.06 * free + 0.2 * near * side, side * (0.035 + 0.035 * free + 0.6 * near) - 0.045 * weight, hip - ANKLE - 0.002);
        for (const key of ["thigh", "knee", "out"]) legs[i][key] = mix(legs[i][key], stand[key], still);
        legs[i].foot *= 1 - still;
        moved.on[i] = moved.on[i] || still > 0.95;
        // Ready: the hands a little in front of the body, away from it.
        const ready = near / 0.12 * (1 - run) * (0.35 + 0.65 * still);
        for (const [key, value] of [["up", 0.05], ["elbow", 0.72], ["out", 0.24], ["across", 0.25]]) arms[i][key] = mix(arms[i][key], value + (key === "up" ? 0.02 * breath : 0), ready);
        arms[i].up += 0.015 * breath * still;
        // Sideways and braking he balances with them.
        arms[i].out += clamp(0.035 * Math.abs(beside) + 0.03 * Math.max(0, -ahead), 0, 0.45) * walk;
      }
      // Play has stopped, and the ball is not his business: some put their hands on their hips.
      const idle = still * clamp((away - 9) / 3, 0, 1) * (Math.sin(own * 5) > -0.2 ? 1 : 0);
      const rest = idle && !goalie ? rests.find((r) => now > r[0] && now < r[1]) : null;
      const hips = rest ? idle * ease((now - rest[0] - 6 - 4 * Math.abs(Math.sin(own))) / 5) * ease((rest[1] - now) / 5) : 0;
      if (hips > 0) for (const i of [0, 1]) for (const key in ON_HIPS) arms[i][key] = mix(arms[i][key], ON_HIPS[key], hips);
      // He leans into a turn, forward when he starts and back when he stops.
      const much = 1.1 / 9.8 * Math.max(clamp((v - 0.8) / 2, 0, 1), 0.75 * st.plant);
      const low = mix(hip, HIP_STANDING - 0.17, 0.9 * st.plant);
      if (st.plant > 0.02) {
        const w = st.plant, foot = st.foot, tips = clamp(beside * much, -0.4, 0.4), drop = 0.1 * Math.abs(Math.sin(tips));
        // The whole body leans, so the place on the grass is worked out in the leaning body.
        const far = (i, metres, w2) => {
          const right = -metres * beside / Math.max(pull, 1) + (i ? 0.07 : -0.07), up = ANKLE + 0.04 + 0.06 * Math.abs(metres) - drop;
          const leg = reach(-metres * ahead / Math.max(pull, 1), right * Math.cos(tips) - up * Math.sin(tips),
                            low - right * Math.sin(tips) - up * Math.cos(tips));
          for (const key of ["thigh", "knee", "out"]) legs[i][key] = mix(legs[i][key], leg[key], w2);
          legs[i].foot = mix(legs[i].foot, 0.1, w2);
        };
        far(foot, 0.38, 0.95 * w); far(1 - foot, -0.10, 0.75 * w);
        for (const i of [0, 1]) { arms[i].out += 0.45 * w; arms[i].elbow = mix(arms[i].elbow, 0.9, 0.6 * w); }
      }
      const lean = moved.lean + 0.9 * near * (1 - run);
      // He looks at the ball: down at one that is near, and with it at his feet up again now and then.
      const down = Math.atan2(1.6 - ball[2], Math.max(0.5, away));
      const nod = atFeet ? 0.32 + 0.14 * Math.sin(now / rate * 1.3 + own) : clamp(0.62 * down, -0.7, 0.42);
      const out = { heading: st.heading, speed, legs, arms, on: moved.on, hip: low, lift: 0, lean, twist: moved.twist + st.chest, pelvis: moved.pelvis + 0.3 * st.chest,
                    tilt: moved.tilt * (1 - still) - 0.055 * weight * still, shift: moved.shift * (1 - still) + 0.045 * weight * still,
                    look: st.look - 0.2 * st.chest, nod: nod - 0.35 * lean };
      if (st.set > 0.02) {
        // The keeper is set: on the balls of his feet, knees bent, broad, the hands low in front of him.
        const s = st.set;
        for (const i of [0, 1]) {
          const side = i ? 1 : -1, stand = reach(0.10, side * 0.21, HIP_STANDING - 0.15 - ANKLE);
          for (const key of ["thigh", "knee", "out"]) legs[i][key] = mix(legs[i][key], stand[key], s * still);
          for (const [key, value] of [["up", 0.35], ["elbow", 0.95], ["out", 0.42], ["fore", 0.1]]) arms[i][key] = mix(arms[i][key], value, s);
        }
        out.hip = mix(out.hip, HIP_STANDING - 0.15, s * still) - 0.05 * s * (1 - still);
        out.lean = mix(out.lean, 0.42, s); out.tilt *= 1 - s;
      }
      out.sway = clamp(beside * much, -0.4, 0.4);
      out.lean += clamp(ahead * much, -0.34, 0.32);
      const blend = (o, key, value, w) => { o[key] = (o[key] || 0) * (1 - w) + value * w; };
      let taken = [0, 0];                  // how much of a leg an action has taken over
      const limbs = (list, i, w, values) => {
        for (const k in values) blend(list[i], k, values[k], w);
        if (list !== legs) { if (values.across === undefined) blend(list[i], "across", 0, w); return; }
        taken[i] = Math.max(taken[i], w);
        if (w > 0.4) out.on[i] = false;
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
        touch: () => curve([[-3, 0], [-0.8, 1], [0.6, 1], [4, 0]], off),
        throw: () => curve([[-9, 0], [-7, 1], [2, 1], [5, 0]], off),
        lunge: () => curve([[-3, 0], [-0.3, 1], [1.5, 1], [7, 0]], off),
        swerve: () => curve([[-6, 0], [-4, 1], [2, 1], [5, 0]], off),
        slide: () => curve([[-3, 0], [0, 1], [4, 1], [7, 0]], off),
        block: () => curve([[-4, 0], [-1, 1], [3, 1], [8, 0]], off),
        dive: () => curve([[-3.5, 0], [-0.4, 1], [10, 1], [19, 0]], off),
        fall: () => curve([[0, 0], [4, 1], [15, 1], [26, 0]], off) * risen(act),
        tumble: () => curve([[0, 0], [3.5, 1], [11, 1], [18, 0]], off),
        stumble: () => curve([[-0.5, 0], [1.8, 1], [4, 0.8], [8, 0]], off),
        shove: () => curve([[-2.5, 0], [0, 1], [2, 1], [7, 0]], off),
        point: () => curve([[-3, 0], [0, 1], [9, 1], [14, 0]], off),
        card: () => curve([[-3, 0], [0, 1], [act.to - 5, 1], [act.to, 0]], off),
        joy: () => curve([[0, 0], [4, 1], [36, 1], [42, 0]], off),
        gloom: () => curve([[0, 0], [8, 1], [act.to - 6, 1], [act.to, 0]], off),
      }[act.kind]();
      if (act.kind === "kick") {
        // Which foot: the one on the side the ball is; the right one straight ahead.
        if (act.foot === undefined && off > -4) act.foot = angle(st.heading, looking) < -0.35 ? 0 : 1;
        const kicks = act.foot === undefined ? 1 : act.foot, stands = 1 - kicks, hard = act.power, side = kicks ? 1 : -1;
        // The leg goes back with the knee bent, the thigh leads, the shin whips through and the foot swings on across the body.
        // Short passes with the inside of the foot: a small backswing, the toes turned out. The rest with the instep:
        // the leg goes back with the knee bent, the thigh leads, the shin whips through and the foot swings on across the body.
        out.sway *= 1 - 0.7 * w;
        const inside = act.goal ? 0 : clamp((0.75 - hard) / 0.15, 0, 1);
        limbs(legs, kicks, w, { thigh: curve([[-3.5 - hard, 0], [-1.4, -0.30 - 0.42 * hard], [-0.4, 0.12], [0, 0.40], [1.7, 0.42 + 0.72 * hard], [6, 0.25]], off),
                                knee: curve([[-3.5 - hard, 0.3], [-1.2, 0.55 + 1.2 * hard], [-0.4, 0.95], [0, 0.30], [1.2, 0.10], [3, 0.35], [6, 0.35]], off),
                                out: side * curve([[-1.5, 0.16], [0, 0.08], [1.8, -0.24 * hard], [5, 0]], off),
                                foot: mix(curve([[-3, 0.6], [-1.2, 1.4], [0, 0.85], [2, 0.5 - 0.5 * hard], [6, 0]], off), curve([[-3, 0.5], [-1.2, 0.5], [-0.3, -0.05], [2, -0.1], [6, 0]], off), inside) });
        legs[kicks].open = side * 1.25 * inside * curve([[-2.6, 0], [-0.9, 1], [1.4, 1], [4, 0]], off);
        // The other foot comes down beside the ball and stays there while the body goes over it.
        const vx = (m.vx * cos + m.vy * sin) / rate, vy = (m.vy * cos - m.vx * sin) / rate, at = Math.min(0.5, (act.near || 0.32) - 0.06 - vx * off);
        const drop = HIP_STANDING - 0.045 - 0.05 * hard - ANKLE;
        const stand = reach(at - 0.10, -side * 0.12 - clamp(vy * off, -0.3, 0.3), drop);
        const down = curve([[-2.8, 0], [-1.7, 1], [1.8, 1], [4, 0]], off);
        limbs(legs, stands, down, { thigh: stand.thigh, knee: stand.knee, out: stand.out, foot: 0.75 * hard * clamp((-0.12 - at) / 0.3, 0, 1) });
        out.on[stands] = off > -2 && off < 2.4 && at > -0.42;
        // The other arm goes far out for the balance and swings in front of the chest with the kick.
        const swing = 0.25 + 0.75 * hard;
        limbs(arms, stands, w, { up: curve([[-1.5, -0.55 * swing], [1.5, 0.85 * swing]], off), elbow: 0.45, out: 0.3 + curve([[-1.5, 1.05], [0.3, 0.85], [2, 0.35]], off) * swing,
                                 fore: 0.3 + curve([[-1.5, 0.9], [2, -0.5]], off) * swing });
        limbs(arms, kicks, w, { up: curve([[-1.5, 0.35 * swing], [1.5, -0.8 * swing]], off), elbow: 0.7, out: 0.25 + 0.45 * swing, fore: 0.2 + 0.3 * swing });
        // He leans back and away from the ball, comes over it as he hits it, and a hard kick lifts him off the ground.
        blend(out, "lean", curve([[-1.6, -0.14 * hard], [0, act.goal ? 0.20 : 0.12], [2, act.goal ? 0.28 : 0.12], [4, 0.12]], off), w);
        if (hard > 0.9) out.lift = 0.07 * w * curve([[1.6, 0], [2.6, 1], [4.2, 0]], off) * run;
        blend(out, "twist", side * curve([[-1.5, 0.55 * hard], [1.5, -0.45 * hard]], off), w);
        out.pelvis = mix(out.pelvis, side * curve([[-1.5, 0.45 * hard], [1.5, -0.5 * hard]], off), w);
        out.sway -= curve([[-2.5, 0.05], [-0.8, 0.22], [2, 0.08]], off) * hard * side * w;
        // Eyes on the ball until it has gone.
        out.nod = mix(out.nod, curve([[0.6, 0.55], [3, 0.05]], off), w); out.look *= 1 - curve([[-3, 0], [-1.5, 0.9], [0.6, 0.9], [2.5, 0]], off) * w;
      } else if (act.kind === "touch") {
        // The foot goes to meet the ball and gives way with it; a high one he takes on the thigh or the chest.
        if (act.foot === undefined && off > -2) act.foot = angle(st.heading, looking) < 0 ? 0 : 1;
        const with_ = act.foot === undefined ? 1 : act.foot, side = with_ ? 1 : -1, high = act.high || 0, soft = 1 - 0.6 * run;
        if (high < 0.35) {
          limbs(legs, with_, 0.85 * w * soft, { thigh: curve([[-1.5, 0.5], [0.6, 0.38], [3, 0.2]], off), knee: 0.5, out: 0.12 * side, foot: -0.12 });
          legs[with_].open = side * 0.95 * w * soft;
        } else if (high < 1.05) {
          limbs(legs, with_, w * soft, { thigh: 1.2, knee: 1.35, out: 0.15 * side, foot: 0.4 });
        }
        for (const i of [0, 1]) limbs(arms, i, 0.8 * w, { up: high > 1.05 ? -0.2 : 0.05, elbow: 0.75, out: high > 1.05 ? 0.85 : 0.5, across: 0.2 });
        blend(out, "lean", high > 1.05 ? -0.24 : 0.16, 0.8 * w);
        out.nod = mix(out.nod, 0.5, w);
      } else if (act.kind === "header") {
        if (act.jump > 0.04) out.lift = act.jump * Math.max(0, 1 - (off / 3.8) ** 2);
        const air = act.jump > 0.12 ? w : w * 0.4;
        limbs(legs, 0, air, { thigh: -0.25, knee: 1.0 }); limbs(legs, 1, air, { thigh: 0.2, knee: 0.9 });
        for (const i of [0, 1]) limbs(arms, i, air, { up: 0.15, elbow: 1.0, out: 0.95, fore: 0.7 });
        blend(out, "lean", act.beaten ? 0.05 : curve([[-3, 0], [-1.2, -0.38], [0.6, 0.3], [2.5, 0.25]], off), w);
        out.nod = act.beaten ? 0 : curve([[-1.5, -0.4], [0.5, 1], [3, 0]], off) * w;
        // His forehead to where the ball is.
        const ex = act.ball[0] - m.x - 0.22 * cos, ey = act.ball[1] - m.y - 0.22 * sin, gone = Math.hypot(ex, ey);
        const go = clamp(gone, 0, act.beaten ? 0.25 : 0.65) / Math.max(0.01, gone) * curve([[-5, 0], [-0.4, 1], [1, 1], [6, 0]], off);
        out.step = [ex * go, ey * go];
      } else if (act.kind === "throw") {
        for (const i of [0, 1]) {
          limbs(arms, i, w, { up: curve([[-3, 3.0], [0, 2.7], [2, 1.7]], off), elbow: curve([[-4, 0.3], [-2, 0.9], [0, 0.1]], off), out: 0 });
          arms[i].inward = 0.15 * w;
        }
        limbs(legs, 0, w, { thigh: 0.35, knee: 0.25 }); limbs(legs, 1, w, { thigh: -0.3, knee: 0.2 });
        blend(out, "lean", curve([[-4, 0], [-1.5, -0.3], [1, 0.25]], off), w);
      } else if (act.kind === "lunge") {
        // A standing tackle: down on the bent standing leg, the other one stretched to the ball with the foot across it,
        // the body side-on over it and the arms out. What his leg is too short for he makes up with a step.
        const dx = act.ball[0] - m.x, dy = act.ball[1] - m.y, metres = clamp(Math.hypot(dx, dy), 0.35, 1.7);
        const to = angle(st.heading, Math.atan2(dy, dx)), far = Math.min(metres, 0.8), step = metres - far;
        if (act.foot === undefined) act.foot = to < 0 ? 0 : 1;
        const kicks = act.foot, stands = 1 - kicks, side = kicks ? 1 : -1, down = HIP_STANDING - 0.24;
        const leg = reach(far * Math.cos(to), far * Math.sin(to), down - ANKLE - 0.03), other = reach(-0.16, -side * 0.12, down - ANKLE);
        limbs(legs, kicks, w, { thigh: leg.thigh, knee: leg.knee, out: leg.out, foot: -0.15 });
        limbs(legs, stands, w, { thigh: other.thigh, knee: other.knee, out: other.out, foot: 0.35 });
        limbs(arms, kicks, w, { up: -0.35, elbow: 0.5, out: 0.85 }); limbs(arms, stands, w, { up: 0.55, elbow: 0.7, out: 0.75 });
        blend(out, "lean", 0.34, w); blend(out, "twist", -0.3 * side, w);
        out.nod = mix(out.nod, 0.35, w);
        out.step = [step * w * dx / Math.max(0.01, Math.hypot(dx, dy)), step * w * dy / Math.max(0.01, Math.hypot(dx, dy))];
      } else if (act.kind === "swerve") {
        // `side` is where the other man is: he shifts his weight towards him, then away, one leg stepping wide.
        if (act.side === undefined) act.side = angle(st.heading, Math.atan2(act.man[1] - m.y, act.man[0] - m.x)) > 0 ? 1 : -1;
        const shift = act.side * curve([[-6, 0], [-3.4, 1], [-1.4, 0], [0.4, -1.1], [5, 0]], off), wide = act.side > 0 ? 1 : 0;
        out.sway = clamp(out.sway + 0.26 * shift, -0.42, 0.42);
        blend(out, "twist", 0.4 * shift, w); out.hip -= 0.05 * w;
        for (const i of [0, 1]) blend(arms[i], "out", 0.7, 0.8 * w);
        legs[wide].out += 0.25 * act.side * Math.max(0, shift * act.side) * w;
        legs[1 - wide].out -= 0.25 * act.side * Math.max(0, -shift * act.side) * w;
        out.aside = -act.side * 0.34 * curve([[-2, 0], [0, 1], [3, 0.7], [5, 0]], off);
      } else if (act.kind === "slide") {
        const low = true;
        // Sliding he sits on the folded leg, stretches the other one and props himself up with a hand.
        limbs(legs, 1, w, { thigh: low ? 1.4 : 0.8, knee: low ? 0.1 : 0.25 });
        limbs(legs, 0, w, low ? { thigh: 1.15, knee: 2.45, out: -0.5 } : { thigh: -0.35, knee: 0.65 });
        limbs(arms, 0, w, { up: low ? -1.0 : 0.4, elbow: 0.2, out: low ? 0.5 : 0.7 }); limbs(arms, 1, w, { up: low ? 0.5 : -0.6, elbow: 0.4, out: low ? 1.1 : 0.6 });
        blend(out, "lean", low ? -0.6 : 0.12, w);
        if (low) out.sway -= 0.25 * w;
      } else if (act.kind === "block") {
        // Straight at him: over his head he goes up for it, at his chest he takes it to him, on the ground he gets down behind it.
        const high = act.high === undefined ? 1.1 : act.high, over = clamp((high - 1.5) / 0.6, 0, 1), low = clamp((0.9 - high) / 0.6, 0, 1);
        for (const i of [0, 1]) {
          limbs(arms, i, w, { up: mix(mix(1.2, 2.8, over), 0.75, low), elbow: mix(0.5, 0.2, Math.max(over, low)), out: 0.05 });
          limbs(legs, i, w * (1 - over), { thigh: mix(0.5, i ? 1.5 : 0.35, low), knee: mix(0.9, i ? 1.75 : 1.75, low) });
        }
        if (over) { limbs(legs, 1, w * over, { thigh: 0.9, knee: 1.3 }); limbs(legs, 0, w * over, { thigh: -0.05, knee: 0.15 }); }
        out.lift = Math.max(0, high - 2.25) * Math.max(0, 1 - (off / 3.5) ** 2);
        blend(out, "lean", mix(mix(0.25, 0, over), 0.75, low), w);
      } else if (act.kind === "dive") {
        // `way` is along the pitch's y; he faces up or down the pitch.
        const right = Math.cos(st.heading) >= 0 ? act.way : -act.way;
        const { tip, lift } = dived(act, off), near = right > 0 ? 1 : 0;
        out.tipSide = tip * right; out.lift = lift;
        // Both hands to the ball. He pushes off with the near leg, which stays long; the other knee comes up.
        // Afterwards he gets up over that knee.
        const rise = clamp((off - 10) / 9, 0, 1);
        for (const i of [0, 1]) limbs(arms, i, w, { up: 2.75, elbow: 0.2, out: 0 });
        limbs(legs, near, w, { thigh: mix(-0.15, 0.9, rise), knee: mix(0.12, 1.9, rise) });
        limbs(legs, 1 - near, w, { thigh: curve([[-3, 0.2], [0, 0.95], [4, 0.6], [12, 1.3]], off), knee: curve([[-3, 0.5], [0, 1.35], [4, 0.9], [12, 1.6]], off) });
        blend(out, "lean", curve([[0, -0.08], [4, 0.1], [12, 0.45]], off), w);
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
      } else if (act.kind === "point") {
        limbs(arms, act.right * Math.cos(st.heading) > 0 ? 0 : 1, w, { up: 1.35, elbow: 0.05, out: 0.55 });
      } else if (act.kind === "card") {
        limbs(arms, 1, w, { up: 3.0, elbow: 0.05, out: 0 });
        if (w > 0.2) out.card = act.card;
      } else if (act.kind === "gloom") {
        for (const i of [0, 1]) limbs(arms, i, w * (1 - run), ON_HIPS);
        out.nod = 0.8 * w;
      }
      return settle();
    }

    // No joint moves faster than muscles can, whatever two actions follow each other.
    function calm(st, out) {
      const all = [["", out, LIMITS], ...out.legs.map((leg, i) => ["l" + i, leg, LEG_LIMITS]), ...out.arms.map((arm, i) => ["a" + i, arm, ARM_LIMITS])];
      const was = st.was;
      st.was = {};
      for (const [name, part, limits] of all) {
        for (const key in limits) {
          const most = limits[key] * st.passed, old = was && !st.jumped ? was[name + key] : undefined;
          if (old !== undefined) part[key] = clamp(part[key] || 0, old - most, old + most);
          st.was[name + key] = part[key] || 0;
        }
      }
    }

    // Feet on the ground stay where they came down, however the body above them moves, turns or leans: the leg is
    // worked out again for the place on the grass. When it is lifted the foot comes back to its own path.
    function plant(st, out, x, y, size) {
      const tip = out.tipSide || out.tipAhead, passed = st.passed, fade = Math.exp(-passed / 1.1);
      const sway = out.sway || 0, cs = Math.cos(sway), ss = Math.sin(sway), ch = Math.cos(out.heading), sh = Math.sin(out.heading);
      const bend = 0.45 * (out.lean || 0), tilt = out.tilt || 0, turn = out.pelvis || 0, base = (out.lift || 0) / size + 0.1 / size * Math.abs(ss);
      out.legs.forEach((leg, i) => {
        const side = i ? 1 : -1, g = st.feet[i], y0 = side * HIP;
        // The hip joint and the ankle, in the frame of the leaning body
        const px = -y0 * Math.sin(tilt) * Math.sin(bend), py = y0 * Math.cos(tilt), hx = px * Math.cos(turn) - py * Math.sin(turn);
        const hy = px * Math.sin(turn) + py * Math.cos(turn) + (out.shift || 0), hz = out.hip - y0 * Math.sin(tilt) * Math.cos(bend);
        const o = leg.out || 0, shin = leg.thigh - leg.knee, long = THIGH * Math.cos(leg.thigh) + SHIN * Math.cos(shin);
        const ax = hx + THIGH * Math.sin(leg.thigh) + SHIN * Math.sin(shin), ay = hy + long * Math.sin(o), az = hz - long * Math.cos(o);
        // On the pitch, in metres of a man of BODY height from the place between his feet
        const wy = ay * cs + az * ss, wz = az * cs - ay * ss + base;
        const foot = leg.foot || 0, yaw = out.heading + side * 0.12 + (leg.open || 0), ball = 0.12 * Math.cos(foot) - 0.07 * Math.max(0, Math.sin(foot));
        const now = [x / size + ax * ch - wy * sh + ball * Math.cos(yaw), y / size + ax * sh + wy * ch + ball * Math.sin(yaw), yaw];
        const high = ankleOver(0, foot)[1];
        const on = out.on[i] && !tip && (out.lift || 0) < 0.02 && wz < high + 0.12;
        if (tip || st.jumped) { g.on = false; g.gap = [0, 0, 0, 0]; }
        g.gap = g.gap.map((v) => v * fade);
        if (on) {
          if (!g.on) { g.at = now.map((v, k) => v + g.gap[k]); g.on = true; }
          const dx = g.at[0] - now[0], dy = g.at[1] - now[1], far = Math.hypot(dx, dy), keep = far > 0.30 ? 0.30 / far : 1;
          g.gap = [dx * keep, dy * keep, clamp(angle(yaw, g.at[2]), -0.55, 0.55), high - wz];
          g.at = [now[0] + g.gap[0], now[1] + g.gap[1], yaw + g.gap[2]];
        } else g.on = false;
        if (tip) return;
        if (!on && wz + g.gap[3] < high) g.gap[3] = high - wz;     // never through the grass
        // A leg that swings high goes its own way.
        const [gx, gy, round, gz] = on ? g.gap : g.gap.map((v) => v * clamp((hz - az - 0.35) / 0.2, 0, 1));
        leg.turn = round + (leg.open || 0); leg.flat = on ? 1 : 0;
        if (Math.abs(gx) + Math.abs(gy) + Math.abs(gz) + Math.abs(round) < 1e-4) return;
        // Turning the foot round its ball moves the ankle.
        const tx = now[0] + gx - ball * Math.cos(yaw + round) - x / size, ty = now[1] + gy - ball * Math.sin(yaw + round) - y / size, tz = wz + gz - base;
        const bx = tx * ch + ty * sh, by = -tx * sh + ty * ch;
        Object.assign(leg, reach(bx - hx, by * cs - tz * ss - hy, hz - (by * ss + tz * cs)));
      });
    }

    // At the moment of the kick or the touch the boot is at the ball: the leg is worked out for it, `w` from 0 to 1.
    // `to` is the way the ball goes, `ball` the place where it is hit.
    function strike(p, leg, i, ball, to, w, inside, size) {
      const out = p.pose, side = i ? 1 : -1, sway = out.sway || 0, cs = Math.cos(sway), ss = Math.sin(sway), ch = Math.cos(out.heading), sh = Math.sin(out.heading);
      const bend = 0.45 * (out.lean || 0), tilt = out.tilt || 0, turn = out.pelvis || 0, y0 = side * HIP;
      const px = -y0 * Math.sin(tilt) * Math.sin(bend), py = y0 * Math.cos(tilt);
      const hx = px * Math.cos(turn) - py * Math.sin(turn), hy = px * Math.sin(turn) + py * Math.cos(turn) + (out.shift || 0), hz = out.hip - y0 * Math.sin(tilt) * Math.cos(bend);
      // Behind the ball: with the inside of the foot the ankle is at its height, with the instep above it.
      const back = mix(0.215, 0.16, inside), up = mix(0.10, -0.01, inside), along = 0.05 * inside, yaw = out.heading + side * 1.25;
      const wx = ball[0] - back * Math.cos(to) - along * Math.cos(yaw), wy = ball[1] - back * Math.sin(to) - along * Math.sin(yaw);
      const tx = (wx - p.x) / size, ty = (wy - p.y) / size, tz = (Math.max(0, ball[2]) + 0.11 + up) / size - 0.1 / size * Math.abs(ss) - (out.lift || 0) / size;
      const bx = tx * ch + ty * sh, by = -tx * sh + ty * ch;
      if (Math.hypot(tx, ty) > 1) return;
      const leg2 = reach(bx - hx, by * cs - tz * ss - hy, Math.max(0.3, hz - (by * ss + tz * cs)));
      for (const key of ["thigh", "knee", "out"]) leg[key] = mix(leg[key], leg2[key], w);
    }

    // A dive: how far over he is and how high off the ground. His hands reach about 2.2 m from his feet; at the moment
    // the ball is there they are where it is, or as near as he gets, and then he lands on his side.
    function dived(act, off) {
      const over = clamp(Math.atan2(act.wide, Math.max(0.25, act.high)), 0.35, 1.42);
      const up = clamp(act.high - 2.2 * Math.cos(over), 0.04, 0.55) + 0.06;
      return { tip: curve([[-3.5, 0], [0, over], [3.5, 1.47], [10, 1.47], [18, 0]], off),
               lift: up * curve([[-2.2, 0], [0, 1], [3, 0]], off) };
    }

    // How far each man has to give way so that no two trunks are inside each other: they lean on one another, shoulder
    // against shoulder or chest against back, and each moves by half of what is missing.
    function bodies(players) {
      const ids = Object.keys(players), apart = {}, at = ids.map((pid) => {
        const { x, y, pose: p } = players[pid], c = Math.cos(p.heading), d = Math.sin(p.heading);
        apart[pid] = [0, 0];
        const trunk = (ahead, right) => [x + c * ahead - d * right, y + d * ahead + c * right];
        const sway = Math.sin(p.sway || 0), shift = p.shift || 0;
        return { fallen: p.tipSide || p.tipAhead, face: p.heading + 0.6 * p.twist,
                 parts: [trunk(0.35 * Math.sin(p.lean), 1.3 * sway + shift), trunk(0, 0.95 * sway + shift)] };
      });
      // Half the depth and width of a trunk, seen from the way the other one is.
      const thick = (a, dir) => Math.hypot(0.14 * Math.cos(dir - a.face), 0.215 * Math.sin(dir - a.face));
      for (let i = 0; i < ids.length; i++) {
        for (let k = i + 1; k < ids.length; k++) {
          const a = at[i], b = at[k];
          if (a.fallen || b.fallen || Math.abs(a.parts[1][0] - b.parts[1][0]) > 1 || Math.abs(a.parts[1][1] - b.parts[1][1]) > 1) continue;
          const [ux, uy] = [b.parts[1][0] - a.parts[1][0], b.parts[1][1] - a.parts[1][1]], dir = Math.atan2(uy, ux), c = Math.cos(dir), d = Math.sin(dir);
          const room = Math.min(...[0, 1].map((n) => (b.parts[n][0] - a.parts[n][0]) * c + (b.parts[n][1] - a.parts[n][1]) * d));
          const more = Math.min(0.25, 0.5 * (thick(a, dir) + thick(b, dir) - room));
          if (more <= 0) continue;
          apart[ids[i]][0] -= more * c; apart[ids[i]][1] -= more * d; apart[ids[k]][0] += more * c; apart[ids[k]][1] += more * d;
        }
      }
      return apart;
    }

    // Everybody's place and pose at `fraction` after ticks[idx]; `ball` is where it is drawn.
    // Also moves the ball: into the hands for a throw-in or a catch, and ahead of a man who dribbles.
    function frame(ticks, idx, fraction, ball, carrier) {
      index(ticks);
      const now = ticks[idx].tick + fraction, players = {};
      const spots = {};
      for (const pid of Object.keys(ticks[idx].player_positions || {})) spots[pid] = spot(ticks, idx, fraction, pid);
      for (const pid in spots) {
        const m = spots[pid], pose_ = pose(pid, now, m, ball, rival(pid, spots), ticks[idx].ball_possession);
        // Not into the other man: his leg goes past him, his body does not.
        let step = pose_.step || [0, 0];
        const free = (k) => Object.keys(spots).every((id) => id === pid || Math.hypot(m.x + k * step[0] - spots[id].x, m.y + k * step[1] - spots[id].y) > 0.62);
        if (step[0] || step[1]) step = [1, 0.75, 0.5, 0.25].filter(free).concat(0).slice(0, 1).flatMap((k) => [k * step[0], k * step[1]]);
        calm(state[pid], pose_);
        players[pid] = { x: m.x + step[0], y: m.y + step[1], vx: m.vx, vy: m.vy, pose: pose_ };
      }
      const apart = bodies(players);
      for (const pid in players) {
        const p = players[pid], st = state[pid], much = st.jumped ? 1 : 1 - Math.exp(-st.passed / 0.9);
        st.apart = st.apart.map((v, n) => v + (apart[pid][n] - v) * much);
        p.x += st.apart[0]; p.y += st.apart[1];
        plant(st, p.pose, p.x, p.y, tallOf(pid, now) / BODY);
      }
      const put = (pid, ahead, z, right = 0) => {
        const p = players[pid], h = p.pose.heading;
        return [p.x + Math.cos(h) * ahead - Math.sin(h) * right, p.y + Math.sin(h) * ahead + Math.cos(h) * right, z];
      };
      let at = ball;
      const hold = holds.find((h) => now >= h.from && now < h.until);
      const throwing = throws.find((t) => now >= t.from && now < t.tick);
      if (throwing && players[throwing.pid]) at = put(throwing.pid, 0.05, 2.12 * tallOf(throwing.pid, now) / BODY);
      else if (hold && players[hold.pid]) {
        // First where he got it, then he takes it to his chest and gets up with it.
        const pose_ = players[hold.pid].pose, save = hold.save, off = now - save.tick, flat = save.kind === "dive";
        const chest = ease(clamp(flat ? (off - 6) / 8 : (off - 1) / 5, 0, 1));
        for (const arm of pose_.arms) {
          for (const [key, value] of [["up", 0.55], ["elbow", 1.25], ["out", 0]]) arm[key] = mix(arm[key], value, chest);
          arm.inward = 0.35 * chest;
        }
        const tip = pose_.tipSide || 0, far = mix(2.15, 1.12, chest), taken = flat ? 0 : mix(0.45, 0, chest);
        at = flat ? put(hold.pid, 0.36 * chest + 0.1, Math.max(0.12, far * Math.cos(tip) + pose_.lift), far * Math.sin(tip))
          : put(hold.pid, 0.36 + (save.high > 1.9 ? -0.2 * (1 - chest) : taken), Math.max(0.12, mix(clamp(save.high, 0.15, 2.7), 1.12, chest)));
      } else if (carrier && players[carrier]) {
        // He pushes the ball ahead with every other step; the faster he goes, the further.
        const p = players[carrier], quick = clamp((p.pose.speed - 1.5) / 5, 0, 1);
        const far = 0.38 + 0.12 * quick + 0.5 * quick * (0.5 - 0.5 * Math.cos(TURN * state[carrier].phase));
        const round = angle(p.pose.heading, state[carrier].ball);
        at = put(carrier, far * Math.cos(round), 0,
                 far * Math.sin(round) - 0.24 * p.pose.shield + (p.pose.aside || 0));         // on the foot away from the opponent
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
      // From one man's foot to the other's it rolls: it does not jump.
      const since = now - shown.now, who = at === ball ? null : carrier;
      if (since < 0 || since > 4) slide = { now: -99, gap: [0, 0, 0] };
      else if (who && who !== shown.who && shown.at && Math.hypot(shown.at[0] - at[0], shown.at[1] - at[1]) < 3) {
        slide = { now: shown.now, gap: shown.at.map((v, k) => v - at[k]) };
      }
      const left = who ? Math.exp(-Math.max(0, now - slide.now) / 1.3) : 0;
      if (left > 0.02) at = at.map((v, k) => v + slide.gap[k] * left);
      shown = { now, at, who };
      for (const pid in acts) {
        const act = players[pid] && acts[pid].find((a) => (a.kind === "kick" || a.kind === "touch") && Math.abs(now - a.tick) < 1.6);
        if (!act || act.foot === undefined || act.high > 0.35) continue;
        const p = players[pid], off = now - act.tick, kick = act.kind === "kick";
        if (off <= 0 || !act.hit) act.hit = at.slice();
        const run = clamp((p.pose.speed - 2) / 3, 0, 1);
        const w = kick ? curve([[-1.1, 0], [-0.25, 1], [0.15, 1], [0.9, 0]], off) : (1 - 0.6 * run) * curve([[-1.5, 0], [-0.4, 1], [0.5, 1], [1.5, 0]], off);
        const to = kick && act.aim ? Math.atan2(act.aim[1] - act.hit[1], act.aim[0] - act.hit[0]) : p.pose.heading;
        if (w > 0) strike(p, p.pose.legs[act.foot], act.foot, act.hit, to, w, kick ? (act.goal ? 0 : clamp((0.75 - act.power) / 0.15, 0, 1)) : 1, tallOf(pid, now) / BODY);
      }
      return { players, ball: at };
    }

    return { frame };
  }

  return { create, gait, stride };
})();
