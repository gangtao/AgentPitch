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
//   spin, low          turned round his long axis; 1 when he tips over his hips and not over his feet, as in a fall
//   legs[2], arms[2]   left first. thigh and arm: angle forward from hanging down; knee and
//                      elbow: how far bent; out: sideways away from the body; foot: toes down
//                      fore, across: forearm away from the body, and turned in front of it;
//                      turn, flat: a foot on the ground that does not turn or lean with the body
window.Motion3D = (function () {
  "use strict";

  const FASTEST = 33;                       // metres per second: as fast as a ball is ever drawn
  const BODY = 1.8, THIGH = 0.44, SHIN = 0.44, ANKLE = 0.08;
  const HIP = 0.095;                    // half the distance between the hip joints
  const HIP_STANDING = 0.945;
  const TURN = 2 * Math.PI;
  // Math.hypot guards against numbers no pitch has, and takes several times as long.
  const hypot = (a, b, c = 0) => Math.sqrt(a * a + b * b + c * c);
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  // Where the ball boys sit along a side, in metres; scene3d.js draws them there.
  const boys = (long) => Array.from({ length: Math.max(1, Math.floor((long - 8) / 13) + 1) }, (_, n) => 7 + 13 * n);
  // Which picture of a recording belongs to a moment, with fractions. The numbers jump at half-time, so it is not simply the
  // distance from the first one.
  const placeOf = (ticks, time) => {
    let i = clamp(Math.floor(time - ticks[0].tick), 0, ticks.length - 1);
    while (i > 0 && ticks[i].tick > time) i = Math.max(0, i - Math.max(1, Math.floor(ticks[i].tick - time)));
    return i + clamp(time - ticks[i].tick, 0, 1);
  };
  const mix = (a, b, t) => a + (b - a) * t;
  const ease = (t) => { const u = clamp(t, 0, 1); return u * u * (3 - 2 * u); };
  // Sets off gently and arrives at full speed.
  const ease_in = (t) => { const u = clamp(t, 0, 1); return u * u * (1.6 - 0.6 * u); };
  const angle = (a, b) => Math.atan2(Math.sin(b - a), Math.cos(b - a));

  // A movement runs through its points: it rests only at the ends and where it turns round. The slope at a point between two
  // others, from what comes before (`a` over `wa`) and after it, never so steep that it swings past them.
  const through = (a, b, wa, wb) => (a * b <= 0 ? 0 : 2 * Math.sign(a) * Math.min(Math.abs(a), Math.abs(b), 0.5 * Math.abs((a * wb + b * wa) / (wa + wb))));
  const along = (v0, v1, s0, s1, u) => { const k = 1 - u; return v0 * (1 + 2 * u) * k * k + v1 * (3 - 2 * u) * u * u + s0 * u * k * k - s1 * u * u * k; };

  // Value at x in a table of [x, value, value ...], straight between the rows.
  function table(rows, x) {
    if (x <= rows[0][0]) return rows[0].slice(1);
    for (let i = 1; i < rows.length; i++) {
      if (x > rows[i][0]) continue;
      const a = rows[i - 1], b = rows[i], t = (x - a[0]) / (b[0] - a[0]), out = [];
      for (let k = 1; k < b.length; k++) out.push(mix(a[k], b[k], t));
      return out;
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
                  [2.2, 0.47, 0.44, 0.918, -0.010, -0.20, 0.85],
                  [3.0, 0.37, 0.41, 0.910, -0.026, -0.17, 0.95],
                  [5.0, 0.29, 0.37, 0.900, -0.032, -0.04, 1.10],
                  [7.0, 0.24, 0.33, 0.888, -0.032, 0.12, 1.20],
                  [9.0, 0.21, 0.30, 0.882, -0.030, 0.18, 1.20]];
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
    const far = clamp(hypot(ahead, right, down), 0.2, THIGH + SHIN - 0.004);
    const knee = Math.PI - Math.acos(clamp((THIGH * THIGH + SHIN * SHIN - far * far) / (2 * THIGH * SHIN), -1, 1));
    const inner = Math.acos(clamp((THIGH * THIGH + far * far - SHIN * SHIN) / (2 * THIGH * far), -1, 1));
    const below = hypot(right, down);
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
      if (missing <= 0) break;
      leg.knee += missing * 2.2; leg.thigh += missing * 1.1;
      if (leg.foot > 0) leg.foot *= 1 - 0.15 * Math.min(1, missing / 0.01);
    }
    return leg;
  }

  // How high the sole of a swinging foot is at least, at `u` of the swing.
  const swung = (u, speed, soon = 0.6) => (0.03 + 0.012 * Math.min(speed, 5)) * Math.sin(Math.PI * u) ** soon * clamp(speed, 0, 1);

  const BACK = 0.6;
  const NEARLY = 0.83;                  // metres at which a leg begins to give way

  // One leg of a man who runs straight ahead, at `p` of its stride (0 = touches the ground), as the tables above have it.
  function drawn(p, speed, hip, ground, keys) {
    const [share, front, , , land, push] = ground, travel = stride(speed) * share;
    const footAt = (q) => (q < 0.25 ? mix(land, 0, q / 0.25) : push * ease((q - 0.45) / 0.55));
    // Standing on it, q from 0 to 1.
    const stand = (q) => {
      const foot = footAt(q), [ahead, up] = ankleOver(travel * (front - q) + 0.10, foot);
      return Object.assign(reach(ahead, 0, hip - up), { foot });
    };
    if (p < share) return stand(p / share);
    const u = (p - share) / (1 - share);
    const from = stand(1), to = stand(0), near = 0.04;
    // The slopes with which the leg leaves the ground and comes back to it.
    const leaves = stand(1 - near), lands = stand(near), k = (1 - share) / share / near;
    // Just before it lands he pulls the foot back, or it would hit the grass at full speed: the last point lies on the way
    // that the leg goes on the ground.
    const curve = (key, n) => {
      const off = clamp((from[key] - leaves[key]) * k, -5, 5), on = clamp((lands[key] - to[key]) * k, -8, 8);
      const last = mix(keys[6 + n], to[key] - BACK * (1 - 0.9) * on, clamp(speed / 2, 0, 1));
      return spline([[0, from[key]], [0.28, keys[n]], [0.52, keys[2 + n]], [0.74, keys[4 + n]], [0.9, last], [1, to[key]]], off, on, u);
    };
    return clear({ thigh: curve("thigh", 0), knee: Math.max(0.03, curve("knee", 1)), out: 0,
                   foot: spline([[0, from.foot], [0.25, 0.95], [0.6, 0.35], [0.85, -0.1], [1, land]], 0.5, 0.3, u) }, hip, swung(u, speed));
  }

  // The same stride as the way of the ankle: how far in front of the hip, how high over the ground, and how the foot points.
  // A foot is brought to rest in 20 to 40 ms, so every corner is rounded by about that much. Worked out once, a row for each
  // half metre a second.
  const PHASES = 96, ROUND = 0.014, ways = [];
  function path(row) {
    if (ways[row]) return ways[row];
    const speed = Math.max(0.1, row / 2), ground = table(GROUND, speed), keys = table(SWING, speed), [share, , height, bounce] = ground, raw = [];
    for (let n = 0; n < PHASES; n++) {
      const p = n / PHASES, hip = height + bounce * Math.cos(2 * TURN * (p - share / 2)), leg = drawn(p, speed, hip, ground, keys), shin = leg.thigh - leg.knee;
      raw.push([THIGH * Math.sin(leg.thigh) + SHIN * Math.sin(shin), hip - THIGH * Math.cos(leg.thigh) - SHIN * Math.cos(shin), leg.foot]);
    }
    const wide = ROUND * speed / stride(speed) * PHASES, reach_ = Math.ceil(3 * wide), out = new Float64Array(PHASES * 3);
    for (let n = 0; n < PHASES; n++) {
      let all = 0;
      for (let k = -reach_; k <= reach_; k++) {
        const w = Math.exp(-((k / Math.max(0.3, wide)) ** 2) / 2), v = raw[(n + k + 5 * PHASES) % PHASES];
        all += w; for (const c of [0, 1, 2]) out[3 * n + c] += w * v[c];
      }
      for (const c of [0, 1, 2]) out[3 * n + c] /= all;
    }
    return (ways[row] = out);
  }
  // `c` of that way at phase `p`: 0 ahead, 1 up, 2 foot.
  function along_(way, p, c) {
    const at = p * PHASES, n = Math.floor(at), t = at - n, v = (k) => way[3 * ((n + k + PHASES) % PHASES) + c], a = v(-1), b = v(0), d = v(1), e = v(2);
    return b + 0.5 * t * (d - a + t * (2 * a - 5 * b + 4 * d - e + t * (3 * (b - d) + e - a)));
  }

  // One leg at `p` of its stride. `way` is the direction of the movement against the heading, `side` -1 for the left leg, `hip` the
  // hip height, `ground` the row of the table above for this speed.
  function gaitLeg(p, speed, way, side, hip, width, ground, far, step, lifts = 1) {
    const [share, front, , , land] = ground, cos = Math.cos(way), sin = Math.sin(way);
    const forward = ease((cos - 0.35) / 0.5) * ease(far * 1.6 - 0.6);
    let x = 0, y = side * width, z = 0, foot = 0;
    if (forward > 0) {
      const row = clamp(speed * 2, 0, 19.99), low = path(Math.floor(row)), high = path(Math.floor(row) + 1), t = row - Math.floor(row);
      const ahead = (mix(along_(low, p, 0), along_(high, p, 0), t) + 0.02) * step * far;
      x = ahead * cos - 0.02; y += ahead * sin; z = mix(along_(low, p, 1), along_(high, p, 1), t); foot = mix(along_(low, p, 2), along_(high, p, 2), t);
    }
    if (forward < 1) {
      // Sideways, backwards or on the spot: the foot is lifted a little and put down again, as fast as the ground goes by.
      const travel = stride(speed, way) * step * share * far, u = (p - share) / (1 - share), slope = -(1 - share) / share, air = p >= share;
      const place = travel * (air ? along(front - 1, front, slope, slope, u) : front - p / share), up = air ? Math.sin(Math.PI * u) ** 2 : 0;
      x = mix(place * cos - 0.02, x, forward); y = mix(side * width + place * sin, y, forward);
      z = mix(ANKLE + (0.07 + 0.025 * Math.min(speed, 4)) * up, z, forward); foot = mix(0.35 * up, foot, forward);
    }
    if (p > share) z = ANKLE + (z - ANKLE) * lifts;
    // At its full length a knee would snap: the last centimetres it gives way little by little.
    const down = hip - z, long = hypot(x, y, down), rest = THIGH + SHIN - 0.004 - NEARLY, less = long > NEARLY ? (NEARLY + rest * (1 - Math.exp((NEARLY - long) / rest))) / long : 1;
    return Object.assign(reach(x * less, y * less, down * less), { foot });
  }

  // How much shorter the steps of a defender are, and of a man who stops: he chops, four or five steps a second.
  const SHORT = 0.22, CHOPS = 0.42;
  // And of a man who sets off hard: three, four short steps, and his knees and arms drive.
  const HURRIES = 0.30;

  // What one man's way of running has of its own, each around 0: how he carries his arms, how far his heels come up, whether
  // one arm does more than the other, how much his shoulders roll.
  const PLAIN = { step: 1, arms: 0, bounce: 1, lean: 0, elbow: 0, heels: 0, uneven: 0, rolls: 0, wide: 0 };

  // The whole body at phase `p` of the left foot. `far` shortens the steps: 0 for a man who treads on the spot.
  // `own` is what his steps have of their own, see man(). `low`, 0 to 1: a defender's short steps, with bent knees.
  function gait(p, speed, way, crouch, far = 1, own = PLAIN, low = 0, brake = 0, drive = 0) {
    const ground = table(GROUND, speed), [share, , height, bounce] = ground;
    const [mid, much, elbow, close, wide, across] = table(ARMS, speed);
    const frac = (v) => v - Math.floor(v);
    const run = clamp((speed - 1.8) / 1.6, 0, 1), fast = clamp((speed - 3) / 5, 0, 1), move = clamp(speed / 1.2, 0, 1);
    const aside = Math.abs(Math.sin(way));
    // Highest over the standing leg at a walk, between the steps at a run.
    const hip = height - crouch + bounce * own.bounce * mix(0.5, 1, far) * Math.cos(2 * TURN * (p - share / 2));
    const steps = own.step * (1 - SHORT * low - CHOPS * brake - HURRIES * drive), legs = [], arms = [], on = [], over = [];
    // Stepping sideways he does not cross his legs: one foot goes, the other follows, and they are never closer than a boot.
    const width = mix(mix(0.02, -0.035, run) + 0.07 * aside * (1 - fast), 0.09 + 0.26 * stride(speed, way) * steps * share * far * aside, low);
    for (const i of [0, 1]) {
      const q = frac(p + (i ? 0.5 : 0));
      on.push(q < share); over.push(q < share ? 0 : swung((q - share) / (1 - share), speed, 0.4) * mix(0.5, 1, far));
      const leg = gaitLeg(q, speed, way, i ? 1 : -1, hip, width, ground, far, steps, 1 - 0.45 * brake);
      if (q > share) leg.knee *= 1 + 0.20 * own.heels * Math.sin(Math.PI * (q - share) / (1 - share)) ** 2;
      legs.push(leg);
    }
    // An arm swings with the opposite leg, a little later than it; the elbow opens behind the body and closes in front.
    const swings = (0.4 + 0.6 * Math.max(0, Math.cos(way))) * mix(0.35, 1, far) * (1 + mix(0.55, 0.25, run) * own.arms);
    for (const i of [0, 1]) {
      const swing = Math.cos(TURN * (p + (i ? 0 : 0.5) - 0.87)) * swings * (1 + (i ? 0.22 : -0.22) * own.uneven);
      arms.push({ up: mid + 0.16 * own.elbow * run + much * swing, elbow: elbow * (1 + 0.16 * own.arms + 0.20 * own.elbow) + close * swing, out: wide - 0.05 * own.arms + 0.12 * own.wide * move + 0.05 * run * -swing + 0.08 * aside * move,
                  fore: mix(0.02, -0.05, run), across: across * (1 + 0.45 * swing) });
    }
    const turn = Math.cos(TURN * (p - 0.84)) * far * Math.cos(way);             // the left leg is in front at 1
    return { hip, legs, arms, on, over, pelvis: move * mix(0.08, 0.15, run) * turn, twist: -move * mix(0.07, mix(0.15, 0.22, fast), run) * (1 + 0.6 * own.rolls) * turn,
             tilt: move * mix(0.05, 0.06, run) * (1 + 0.6 * own.rolls) * mix(0.4, 1, far) * Math.sin(TURN * (p - share / 2 + 0.25)), lean: mix(0.025, 0.07, run) + 0.11 * fast + own.lean,
             // Over the foot he stands on.
             shift: move * mix(0.022, 0.012, run) * -Math.cos(TURN * (p - share / 2)) };
  }

  // ── Pose → bones ─────────────────────────────────────────────────
  const SHOULDER = 0.185, UPPER = 0.29, FORE = 0.26;
  // Bones and the point each one turns around, for a man who stands with his arms down: [ahead, right, up].
  const BONES = ["pelvis", "spine", "chest", "head", "thighL", "shinL", "footL", "toeL", "thighR", "shinR", "footR", "toeR",
                 "armL", "foreL", "handL", "armR", "foreR", "handR"];
  const REST = {
    pelvis: [0, 0, 0.96], spine: [0, 0, 1.05], chest: [0, 0, 1.2], head: [0, 0, 1.54],
  };
  for (const [side, s] of [["L", -1], ["R", 1]]) {
    REST["thigh" + side] = [0, s * HIP, 0.96]; REST["shin" + side] = [0, s * HIP, 0.52];
    REST["foot" + side] = [0, s * HIP, 0.08]; REST["toe" + side] = [0.12, s * HIP, 0.03];
    REST["arm" + side] = [0, s * SHOULDER, 1.45]; REST["fore" + side] = [0, s * SHOULDER, 1.45 - UPPER];
    REST["hand" + side] = [0, s * SHOULDER, 1.45 - UPPER - FORE];
  }

  // Rotations are 3 columns: where the body's ahead, right and up point to.
  // Written out, because every picture needs some two thousand of them.
  const mul = (m, n) => [                 // m after n
    m[0] * n[0] + m[3] * n[1] + m[6] * n[2], m[1] * n[0] + m[4] * n[1] + m[7] * n[2], m[2] * n[0] + m[5] * n[1] + m[8] * n[2],
    m[0] * n[3] + m[3] * n[4] + m[6] * n[5], m[1] * n[3] + m[4] * n[4] + m[7] * n[5], m[2] * n[3] + m[5] * n[4] + m[8] * n[5],
    m[0] * n[6] + m[3] * n[7] + m[6] * n[8], m[1] * n[6] + m[4] * n[7] + m[7] * n[8], m[2] * n[6] + m[5] * n[7] + m[8] * n[8]];
  const turned = (m, v) => [m[0] * v[0] + m[3] * v[1] + m[6] * v[2], m[1] * v[0] + m[4] * v[1] + m[7] * v[2], m[2] * v[0] + m[5] * v[1] + m[8] * v[2]];
  const yaw = (a) => [Math.cos(a), Math.sin(a), 0, -Math.sin(a), Math.cos(a), 0, 0, 0, 1];          // to the right
  const forward = (a) => [Math.cos(a), 0, -Math.sin(a), 0, 1, 0, Math.sin(a), 0, Math.cos(a)];      // bending forward
  const sideways = (a) => [1, 0, 0, 0, Math.cos(a), -Math.sin(a), 0, Math.sin(a), Math.cos(a)];     // tipping to the right
  // A limb that hangs down at rest, swung forward by `a` and out to the right by `o`.
  const hanging = (a, o) => {
    const ca = Math.cos(a), sa = Math.sin(a), co = Math.cos(o), so = Math.sin(o);
    return [ca, -sa * so, sa * co, 0, co, so, -sa, -(ca * so), ca * co];
  };

  // Where a limb points that is swung forward by `a` and out to the right by `o`, and the shortest turn from one direction to another.
  const points = (a, o) => [Math.sin(a), Math.cos(a) * Math.sin(o), -Math.cos(a) * Math.cos(o)];
  const swing = (a, b) => {
    const [x, y, z] = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], k = 1 / Math.max(0.02, 1 + a[0] * b[0] + a[1] * b[1] + a[2] * b[2]);
    const c = a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    return [c + k * x * x, k * x * y + z, k * x * z - y, k * x * y - z, c + k * y * y, k * y * z + x, k * x * z + y, k * y * z - x, c + k * z * z];
  };

  // The knee turned out by `a` round the line from the hip to the ankle: the foot stays where it is.
  function swivelled(thigh, shin, a) {
    const n = [0, 1, 2].map((k) => -THIGH * thigh[6 + k] - SHIN * shin[6 + k]), long = hypot(n[0], n[1], n[2]) || 1, [x, y, z] = n.map((v) => v / long), c = Math.cos(a), s = Math.sin(a), d = 1 - c;
    return [c + x * x * d, y * x * d + z * s, z * x * d - y * s, x * y * d - z * s, c + y * y * d, z * y * d + x * s, x * z * d + y * s, y * z * d - x * s, c + z * z * d];
  }

  // How the bones of a man at p.x, p.y are turned and where they are, in metres for a man of BODY height; `all` and
  // `ground` bring that onto the pitch.
  function joints(p) {
    const pose = p.pose, low = pose.low || 0, size = (p.tall || BODY) / BODY;
    const fallen = Math.min(1, Math.abs(pose.tipSide || 0) + Math.abs(pose.tipAhead || 0));
    // The whole body: heading, leaning into a curve, lying on the ground.
    const tipped = mul(forward(pose.tipAhead || 0), mul(sideways((pose.tipSide || 0) + (pose.sway || 0)), yaw(pose.spin || 0))), all = mul(yaw(pose.heading), tipped);
    const about = low * pose.hip, axis = turned(all, [0, 0, about]);
    const ground = [p.x - axis[0] * size, p.y - axis[1] * size,
                    (pose.lift || 0) + (1 - low) * (0.13 * fallen + 0.1 * Math.abs(Math.sin(pose.sway || 0))) + (about - axis[2]) * size];
    const place = {}, turn = {};
    const set = (name, at, m) => { place[name] = at; turn[name] = m; };
    const from = (name, v) => {           // a point given at rest, moved with a bone
      const r = REST[name], p = place[name], d = turned(turn[name], [v[0] - r[0], v[1] - r[1], v[2] - r[2]]);
      return [p[0] + d[0], p[1] + d[1], p[2] + d[2]];
    };
    const lean = pose.lean || 0, twist = pose.twist || 0, bow = pose.bow || 0, roll = pose.roll || 0;
    set("pelvis", [0, pose.shift || 0, pose.hip], mul(yaw(pose.pelvis || 0), mul(forward(lean * 0.45 + bow), sideways(pose.tilt || 0))));
    set("spine", from("pelvis", REST.spine), mul(yaw((pose.pelvis || 0) * 0.4 + twist * 0.4), mul(forward(lean * 0.8 + 0.5 * bow), sideways(-(pose.tilt || 0) * 0.5 + 0.5 * roll))));
    set("chest", from("spine", REST.chest), mul(yaw(twist), mul(forward(lean * 1.12), sideways(-(pose.tilt || 0) * 0.7 + roll))));
    // The head stays level.
    set("head", from("chest", REST.head), mul(yaw((pose.look || 0) + twist * 0.2), forward(0.35 * lean + (pose.nod || 0))));
    ["L", "R"].forEach((side, i) => {
      const leg = pose.legs[i], s = i ? 1 : -1;
      let thigh = hanging(leg.thigh, leg.out || 0), shin = hanging(leg.thigh - leg.knee, leg.out || 0);
      if (leg.swivel) { const m = swivelled(thigh, shin, leg.swivel); thigh = mul(m, thigh); shin = mul(m, shin); }
      set("thigh" + side, from("pelvis", REST["thigh" + side]), thigh);
      set("shin" + side, from("thigh" + side, REST["shin" + side]), shin);
      // On the ground the foot stays where it is while the body turns and leans over it.
      const flat = mul(sideways(-(leg.flat || 0) * (pose.sway || 0)), yaw(s * 0.12 + (leg.turn || 0)));
      const foot = mul(flat, forward(leg.foot || 0));
      set("foot" + side, from("shin" + side, REST["foot" + side]), foot);
      // The toes stay flat while the heel is already up.
      const bent = clamp(leg.foot || 0, 0, 0.55 + 0.4 * (leg.flat || 0)) * clamp(1.6 - Math.abs(leg.knee), 0, 1);
      set("toe" + side, from("foot" + side, REST["toe" + side]), mul(flat, forward((leg.foot || 0) - bent)));

      const arm = pose.arms[i], round = yaw(twist), out_ = arm.out || 0, bend = 0.5 * lean;
      const fore = arm.fore !== undefined ? arm.fore : arm.inward ? -arm.inward : out_ * 0.6;
      // The upper arm swings away from a place in front of him, the furthest from where no arm gets to, and the forearm away from the upper arm, neither turns about itself.
      const upper = points(arm.up - bend * 0.3, out_ * s), below = turned(yaw(-s * (arm.across || 0)), points(arm.up + arm.elbow - bend * 0.3, fore * s));
      const swung = mul(swing(points(0.75, 0.4 * s), upper), hanging(0.75, 0.4 * s));
      set("arm" + side, from("chest", [arm.draw || 0, s * (SHOULDER + (pose.broad || 0)), REST["arm" + side][2] + (arm.raise || 0)]), mul(round, swung));
      set("fore" + side, from("arm" + side, REST["fore" + side]), mul(round, mul(swing(upper, below), swung)));
      set("hand" + side, from("fore" + side, REST["hand" + side]), mul(turn["fore" + side], forward(-0.12)));
    });
    return { all, ground, place, turn, size };
  }

  // The 3×4 matrices of all bones, row by row.
  function skeleton(p, out) {
    const { all, ground, place, turn, size } = joints(p);
    for (let i = 0; i < BONES.length; i++) {
      const name = BONES[i], m = mul(all, turn[name]), at = turned(all, place[name]), rest = turned(m, REST[name]);
      for (let r = 0; r < 3; r++) {
        const o = i * 12 + r * 4;
        out[o] = m[r] * size; out[o + 1] = m[3 + r] * size; out[o + 2] = m[6 + r] * size; out[o + 3] = at[r] * size + ground[r] - rest[r] * size;
      }
    }
    return out;
  }

  // Where a point of the body is on the pitch: `v` is given at rest, as in REST.
  function point({ all, ground, place, turn, size }, name, v) {
    const d = turned(turn[name], v.map((x, k) => x - REST[name][k]));
    return turned(all, place[name].map((x, k) => x + d[k])).map((x, k) => x * size + ground[k]);
  }

  // What can touch the ground, and how thick it is there.
  const TOUCHES = [["head", [0.01, 0, 1.70], 0.10], ["chest", [0, 0.11, 1.38], 0.10], ["chest", [0, -0.11, 1.38], 0.10],
                   ["pelvis", [-0.01, 0.07, 0.93], 0.11], ["pelvis", [-0.01, -0.07, 0.93], 0.11]];
  for (const [side, n] of [["L", -1], ["R", 1]]) {
    TOUCHES.push(["shin" + side, [0.01, n * HIP, 0.52], 0.06], ["shin" + side, [-0.01, n * HIP, 0.12], 0.04], ["foot" + side, [-0.06, n * HIP, 0.035], 0.03],
                 ["toe" + side, [0.16, n * HIP, 0.03], 0.024], ["fore" + side, [0, n * SHOULDER, 1.45 - UPPER], 0.04], ["hand" + side, [0, n * SHOULDER, 0.83], 0.025]);
  }
  const lowest = (frame) => Math.min(...TOUCHES.map(([name, v, r]) => point(frame, name, v)[2] - r * frame.size));

  const armed = (arm, s, bend) => [points(arm.up - bend, (arm.out || 0) * s),
    turned(yaw(-s * (arm.across || 0)), points(arm.up + arm.elbow - bend, (arm.fore !== undefined ? arm.fore : (arm.out || 0) * 0.6) * s))];
  // The arm on this side reaches for a place on the pitch with the palm of the hand; `w` from 0 to 1.
  // The ball of a throw-in: through the air from the ball boy, caught in front of the chest, and up over the head between the
  // hands, which the arms of the throw take there.
  function throwIn(t, p, now, rate) {
    const frame = joints(p), chest = point(frame, "chest", [0.31, 0, 1.24]), c = Math.cos(p.pose.heading), d = Math.sin(p.pose.heading);
    const holds = (at, w) => { for (const i of [0, 1]) grab(p, i, [at[0] - d * (i ? 0.115 : -0.115), at[1] + c * (i ? 0.115 : -0.115), at[2] + 0.10], w); };
    chest[2] -= 0.11;
    if (now < t.gets) {
      const long = Math.max(0.1, t.gets - t.from), u = clamp((now - t.from) / long, 0, 1);
      holds(chest, ease((now - t.gets + 3.6) / 3.2));
      return chest.map((v, k) => mix(t.boy[k], v, u) + (k === 2 ? 4.9 * (long / rate) ** 2 * u * (1 - u) : 0));
    }
    const w = ease((now - t.lifts) / 2.4), palm = (i) => point(frame, i ? "handR" : "handL", [0.02, (i ? 1 : -1) * SHOULDER, 0.82]), l = palm(0), r = palm(1);
    const at = chest.map((v, k) => mix(v, (l[k] + r[k]) / 2 + (k === 2 ? -0.04 : 0), w));
    if (w < 1) holds(at, 1 - w);
    return at;
  }
  function grab(p, i, to, w) {
    const frame = joints(p), { all, ground, place, size } = frame, pose = p.pose, arm = pose.arms[i], s = i ? 1 : -1, palm = FORE + 0.07;
    const from = place["arm" + (i ? "R" : "L")], b = to.map((v, k) => (v - ground[k]) / size);
    const local = [0, 1, 2].map((c) => all[c * 3] * b[0] + all[c * 3 + 1] * b[1] + all[c * 3 + 2] * b[2] - from[c]);
    const d = turned(yaw(-(pose.twist || 0)), local);
    // No shoulder reaches behind the back or far across to the other side; what has gone past is let go.
    d[0] = Math.max(d[0], 0.08); d[1] = s * Math.max(d[1] * s, -0.16);
    const long = hypot(...d) || 1, far = clamp(long, 0.14, UPPER + palm - 0.005);
    const n = d.map((v) => v / long), c = clamp((UPPER * UPPER + far * far - palm * palm) / (2 * UPPER * far), -1, 1);
    // The elbow goes back, outwards and down.
    const pole = [-0.5, 0.6 * s, -0.6], along = pole.reduce((sum, v, k) => sum + v * n[k], 0), off = pole.map((v, k) => v - along * n[k]), wide = hypot(...off) || 1;
    const upper = n.map((v, k) => v * c + off[k] / wide * Math.sqrt(1 - c * c)), fore = n.map((v, k) => (v * far - UPPER * upper[k]) / palm);
    // Part of the way between where the arm points now and there; an arm across the chest is turned back into plain angles.
    const bend = 0.15 * (pose.lean || 0), old = arm.fore !== undefined ? arm.fore : (arm.out || 0) * 0.6;
    const between_ = (a, b) => { const v = a.map((x, k) => mix(x, b[k], w)), n_ = hypot(...v) || 1; return v.map((x) => x / n_); };
    const [u, f] = [between_(points(arm.up - bend, (arm.out || 0) * s), upper), between_(turned(yaw(-s * (arm.across || 0)), points(arm.up + arm.elbow - bend, old * s)), fore)];
    // Above the shoulder he counts on from in front of him.
    aimed(arm, s, bend, u, f);
  }
  function aimed(arm, s, bend, u, f, calm = false) {
    if (calm) return aimedCalm(arm, s, bend, u, f);
    const angles = (v) => { const a = Math.asin(clamp(v[0], -1, 1)); return v[2] > 0 ? [Math.PI - a, Math.atan2(-v[1], v[2])] : [a, Math.atan2(v[1], -v[2])]; };
    const [a1, o1] = angles(u), [a2, o2] = angles(f);
    Object.assign(arm, { up: a1 + bend, elbow: a2 - a1, out: o1 * s, fore: o2 * s, across: 0 });
  }

  // The same with angles that change little when the arm does: a forearm that points ahead is turned across, one that hangs is tipped
  // aside.
  function aimedCalm(arm, s, bend, u, f) {
    const angles = (v) => { const far = hypot(v[1], v[2]); return v[2] > 0 ? [Math.atan2(v[0], -far), Math.atan2(-v[1], v[2])] : [Math.atan2(v[0], far), Math.atan2(v[1], -v[2])]; };
    const turn = ease((hypot(f[0], f[1]) - 0.35) / 0.35) * Math.atan2(f[1], Math.max(0.1, Math.abs(f[0]))) * (f[0] < 0 ? -1 : 1), c = Math.cos(turn), d = Math.sin(turn);
    const [a1, o1] = angles(u), [a2, o2] = angles([f[0] * c + f[1] * d, f[1] * c - f[0] * d, f[2]]);
    Object.assign(arm, { up: a1 + bend, elbow: a2 - a1, out: o1 * s, fore: o2 * s, across: -turn * s });
  }

  // ── Whole sequences: falls, slides, dives ────────────────────────
  // A row is [time, trunk, left leg, right leg, left arm, right arm]:
  //   trunk [tipped ahead, to the right, spin, lean, twist, nod], leg [thigh, knee, out to the right, foot], arm [up, elbow, out, fore].
  // What a row leaves out stays as in the row before.
  const WIDTHS = [6, 4, 4, 4, 4];
  function rows(list) {
    let last = WIDTHS.map((n) => new Array(n).fill(0));
    return list.map(([t, ...parts]) => {
      last = last.map((old, k) => (parts[k] ? parts[k].concat(old.slice(parts[k].length)) : old));
      return [t, last.flat()];
    });
  }
  // The same to the other side
  function mirrored(list) {
    return list.map(([t, v]) => {
      const [trunk, l, r, al, ar] = [[0, 6], [6, 10], [10, 14], [14, 18], [18, 22]].map(([a, b]) => v.slice(a, b)), leg = (x) => [x[0], x[1], -x[2], x[3]];
      return [t, [trunk[0], -trunk[1], -trunk[2], trunk[3], -trunk[4], trunk[5], ...leg(r), ...leg(l), ...ar, ...al]];
    });
  }
  // The values at a time, on smooth curves that never swing past a row.
  function between(list, t) {
    let i = 1;
    while (i < list.length - 1 && t > list[i][0]) i++;
    const [t0, a] = list[i - 1], [t1, b] = list[i], wide = t1 - t0, u = clamp((t - t0) / wide, 0, 1), before = list[i - 2], after = list[i + 1];
    return a.map((v0, k) => {
      const v1 = b[k], d = (v1 - v0) / wide;
      const slope = (d1, d2) => (d1 * d2 <= 0 ? 0 : 2 * d1 * d2 / (d1 + d2));
      const m0 = before ? slope((v0 - before[1][k]) / (t0 - before[0]), d) : 0, m1 = after ? slope(d, (after[1][k] - v1) / (after[0] - t1)) : 0;
      const u2 = u * u, u3 = u2 * u;
      return (2 * u3 - 3 * u2 + 1) * v0 + (u3 - 2 * u2 + u) * wide * m0 + (3 * u2 - 2 * u3) * v1 + (u3 - u2) * wide * m1;
    });
  }

  // From sitting on the grass to his feet: a hand behind him, over one knee.
  const RISE = (t) => [[t, [-0.1, 0, 0, 0.45, 0, 0.1], [2.12, 1.50, -0.10, 0], [1.72, 0.45, 0.12, 0], [-0.45, 0.15, 0.35, 0.25], [1.25, 0.55, 0.1, -0.1]],
                       [t + 4, [0, -0.15, 0, 0.75, -0.25, 0.1], [2.05, 2.45, -0.14, 0.35], [2.15, 1.95, 0.10, 0], [-0.40, 0.12, 0.5, 0.35], [1.0, 0.5, 0.2, 0]],
                       [t + 8, [0.05, 0, 0, 0.85, 0, 0], [1.10, 1.70, -0.05, 0.5], [1.65, 1.65, 0.06, 0], [0.5, 0.6, 0.3, 0.1], [1.0, 0.55, 0.15, 0]],
                       [t + 12, [0, 0, 0, 0.3, 0, 0], [0.1, 0.25, -0.03, 0.1], [0.35, 0.4, 0.04, 0], [0.15, 0.6, 0.2], [0.2, 0.6, 0.2]]];
  // From lying face down: hands under the shoulders, a knee under the body, up.
  const PUSH = (t) => [[t, [1.20, 0, 0, -0.05, 0, -0.35], [1.25, 1.45, -0.05, 1.1], [1.0, 1.35, 0.05, 1.1], [1.2, 0.25, 0.15, 0], [1.2, 0.25, 0.15, 0]],
                       [t + 3, [0.65, 0, 0, 0.35, 0, -0.3], [0.65, 1.75, -0.04, 1.3], [1.95, 1.85, 0.08, 0.1], [1.0, 0.2, 0.2, 0], [0.9, 0.5, 0.2, 0]],
                       [t + 6, [0.25, 0, 0, 0.45, 0, -0.2], [0.25, 1.15, -0.03, 0.9], [1.35, 1.35, 0.05, 0], [0.5, 0.6, 0.3], [-0.2, 0.8, 0.3]],
                       [t + 9, [0.05, 0, 0, 0.25, 0, 0], [0.45, 0.8, -0.03, 0.3], [-0.05, 0.35, 0.03, 0.5], [0.3, 0.9, 0.2], [-0.3, 0.9, 0.2]]];
  // Tripped: the leg that was caught stays behind, the hands go forward, he lands on them, on his chest and his hip.
  const TRIP = [[0, [0.10, 0, 0, 0.2, 0, 0], [-0.35, 0.9, -0.03, 0.9], [0.5, 0.5, 0.03, 0], [0.4, 0.8, 0.4, 0.2], [0.5, 0.8, 0.4, 0.2]],
                [2, [0.50, 0, 0, 0.3, 0, -0.2], [-0.25, 1.15, -0.03, 1.1], [0.45, 0.85, 0.03, 0.4], [1.2, 0.5, 0.45, 0.2], [1.3, 0.5, 0.4, 0.2]],
                [4, [1.10, 0.05, 0, 0.1, 0, -0.4], [0.25, 1.0, -0.03, 1.2], [0.55, 1.1, 0.03, 1.0], [1.45, 0.3, 0.3, 0.2], [1.5, 0.35, 0.3, 0.2]],
                [5.5, [1.40, 0.05, 0.05, -0.1, 0, -0.5], [0.12, 0.45, -0.05, 1.1], [0.2, 0.6, 0.06, 1.1], [1.75, 1.0, 0.55, 0.1], [1.7, 0.9, 0.5, 0.1]],
                [7, [1.50, 0, 0.25, -0.12, 0, -0.4], [0.03, 0.2, -0.08, 1.2], [0.08, 0.35, 0.08, 1.2], [2.1, 1.3, 0.7, 0], [2.0, 1.2, 0.7, 0]]];
  const FALLS = {
    // Up again at once, he wants to run on.
    quick: rows([...TRIP, ...PUSH(10)]),
    // He rolls right round his shoulder and comes up out of the roll.
    roll: rows([...TRIP, [9, [1.50, 0, 1.6, 0.35], [0.7, 1.2, -0.05, 0.6], [0.35, 0.8, 0.05, 0.8], [0.9, 1.6, 0.1, 0], [1.0, 1.4, 0.1, 0]],
                [11, [1.52, 0, 3.3, 0.45, 0, 0.3], [1.0, 1.4], [0.7, 1.1], [0.6, 1.7, 0.2, -0.2], [0.6, 1.6, 0.2, -0.2]],
                [13.5, [1.50, 0, 5.1, 0.25, 0, 0], [0.7, 1.1], [0.4, 0.8], [1.0, 1.4, 0.2, 0], [1.1, 1.3, 0.2, 0]],
                [16, [1.42, 0, 6.2, 0, 0, -0.3], [0.5, 0.9, -0.05, 1.1], [0.3, 0.8, 0.05, 1.1], [1.5, 1.0, 0.4, 0], [1.5, 1.0, 0.4, 0]],
                ...PUSH(19).map((r, k) => [r[0], [r[1][0], r[1][1], 2 * Math.PI, ...r[1].slice(3)], ...r.slice(2)])]),
    // He rolls onto his back and sits up; then he faces the other way.
    sit: rows([...TRIP, [10, [1.50, 0, 1.5, 0.35, 0, 0], [0.75, 1.3, -0.05, 0.6], [0.35, 0.8, 0.05, 0.8], [0.8, 1.5, 0.1, 0], [1.0, 1.4, 0.1, 0]],
               [13.5, [1.52, 0, 3.0, 0.15, 0, 0.25], [0.75, 1.25, -0.1, 0.3], [0.2, 0.4, 0.1, 0.4], [0.35, 1.5, 0.5, -0.2], [0.1, 0.9, 0.7, 0.5]],
               [17, [1.45, 0, Math.PI, 0.2, 0, 0.3], [0.8, 1.3, -0.1, 0.3], [0.25, 0.45, 0.1, 0.4], [0.3, 1.5, 0.5, -0.2], [0.0, 0.7, 0.6, 0.5]],
               [21, [0.55, 0, Math.PI, 0.55, 0, 0.3], [1.6, 1.5, -0.08, 0.2], [1.05, 0.35, 0.1, 0.2], [-0.5, 0.5, 0.45, 0.3], [-0.4, 0.6, 0.45, 0.3]],
               [24, [0.0, 0, Math.PI, 0.5, 0, 0.25], [2.12, 1.5, -0.10, 0], [1.70, 0.45, 0.12, 0], [-0.5, 0.2, 0.35, 0.3], [1.2, 0.55, 0.1, -0.1]]]),
    // Pushed over backwards: he sits down, rolls onto his back and up again.
    back: rows([[0, [-0.12, 0, 0, 0.3, 0, 0.2], [0.55, 0.5, -0.1, -0.2], [0.2, 0.5, 0.1, 0], [0.6, 0.6, 0.8, 0.8], [0.6, 0.6, 0.8, 0.8]],
                [2, [-0.35, 0, 0, 0.55, 0, 0.3], [0.95, 0.95, -0.1, -0.2], [0.75, 1.05, 0.12, 0], [0.1, 0.4, 0.8, 0.6], [0.1, 0.4, 0.8, 0.6]],
                [4, [-0.55, 0, 0, 0.55, 0, 0.35], [1.35, 0.9, -0.1, -0.2], [1.05, 1.0, 0.12, 0], [-0.9, 0.3, 0.5, 0.3], [-0.9, 0.3, 0.5, 0.3]],
                [6, [-1.15, 0, 0, 0.45, 0, 0.45], [1.25, 0.8, -0.12, 0], [0.9, 1.0, 0.14, 0], [-0.7, 0.9, 0.7, 0.4], [-0.7, 0.9, 0.7, 0.4]],
                [8.5, [-1.38, 0, 0, 0.25, 0, 0.4], [0.95, 1.1, -0.12, 0], [0.55, 1.1, 0.14, 0], [0.1, 0.9, 0.9, 0.7], [0.1, 0.9, 0.9, 0.7]],
                [13, [-0.55, 0, 0, 0.5, 0, 0.25], [1.6, 1.5, -0.08, 0], [1.05, 0.35, 0.10, 0], [-0.6, 0.4, 0.45, 0.3], [-0.2, 0.7, 0.4, 0.2]],
                [16, [-0.05, 0, 0, 0.5, 0, 0.2], [2.12, 1.5, -0.10, 0], [1.70, 0.45, 0.12, 0], [-0.4, 0.2, 0.4, 0.3], [0.7, 0.7, 0.15, 0]]]),
    // Over to his right: the arm goes out, hip and shoulder land, and he sits up over the hip.
    side: rows([[0, [0.05, 0.12, 0, 0.15, 0, 0], [0.3, 0.6, 0.15, 0.4], [0.0, 0.5, -0.1, 0.4], [0.3, 0.6, 1.0, 0.8], [0.4, 0.5, 0.8, 0.8]],
                [2, [0.10, 0.50, 0, 0.2, 0, 0.1], [0.55, 0.8, 0.25, 0.3], [0.1, 0.9, -0.05, 0.8], [0.2, 0.5, 1.3, 1.1], [0.35, 0.3, 1.1, 1.0]],
                [4, [0.12, 1.05, 0, 0.25, 0, -0.1], [0.6, 0.8, 0.3, 0.3], [0.35, 1.0, 0, 0.8], [0.3, 0.7, 1.0, 0.7], [0.5, 0.3, 1.2, 1.2]],
                [6, [0.05, 1.42, 0, 0.3, 0.15, -0.1], [0.75, 0.9, 0.2, 0.4], [0.45, 0.9, 0, 0.9], [0.9, 0.7, 0.4, 0.1], [1.5, 0.9, 0.7, 0.4]],
                [9, [0.0, 1.45, 0.1, 0.4, 0.2, 0], [1.0, 1.4, 0.05, 0.5], [0.6, 1.1, 0, 0.9], [0.8, 1.0, 0.2, 0], [1.3, 1.3, 0.5, 0]],
                [13, [-0.25, 0.70, 0.1, 0.5, 0, 0.1], [1.7, 1.6, -0.05, 0.3], [1.3, 0.7, 0.1, 0.4], [0.6, 0.8, 0.3, 0], [-0.1, 0.2, 0.7, 0.6]],
                [16, [-0.10, 0.1, 0, 0.5, 0, 0.2], [2.12, 1.5, -0.10, 0], [1.72, 0.45, 0.12, 0], [-0.4, 0.2, 0.4, 0.3], [1.0, 0.6, 0.2, 0]]]),
  };
  FALLS.left = mirrored(FALLS.side);
  FALLS.sit.end = FALLS.back.end = FALLS.side.end = RISE;

  // A sliding tackle on the left hip: right leg long, the left one folded under him, a hand behind; then over the folded knee to his feet.
  const SLIDE = rows([[-4, [0.05, 0, 0, 0.2, 0, 0.3], [0.1, 0.6, -0.03, 0.3], [0.5, 0.6, 0.03, 0], [-0.3, 0.7, 0.4], [0.5, 0.7, 0.4]],
                      [-2, [-0.35, -0.22, 0, 0.45, 0, 0.35], [0.65, 1.6, -0.6, 1.8], [0.85, 0.4, 0.05, -0.1], [-0.6, 0.3, 0.6, 0.4], [0.6, 0.5, 0.9, 0.6]],
                      [-0.4, [-0.72, -0.36, 0, 0.50, 0.1, 0.4], [0.85, 2.05, -1.25, 3.2], [0.72, 0.14, 0.10, -0.2], [-0.75, 0.15, 0.55, 0.45], [0.5, 0.4, 1.1, 0.9]],
                      [2.5, [-0.80, -0.38, 0, 0.50, 0.1, 0.45], [0.85, 2.15, -1.38, 3.6], [0.72, 0.10, 0.10, -0.1], [-0.75, 0.1, 0.5, 0.4], [0.3, 0.5, 1.0, 0.8]],
                      [5, [-0.42, -0.40, 0, 0.60, 0, 0.2], [1.05, 2.3, -1.1, 3.2], [1.05, 0.35, 0.12, 0], [-0.5, 0.05, 0.6, 0.5], [0.7, 0.6, 0.5, 0.2]],
                      [7.5, [0.05, -0.18, 0, 0.60, 0, 0], [0.45, 1.95, -0.3, 1.7], [1.80, 1.60, 0.08, 0], [-0.1, 0.1, 0.5, 0.4], [0.9, 0.6, 0.3, 0]],
                      [10, [0.22, 0, 0, 0.45, 0, -0.1], [0.25, 1.2, -0.03, 0.9], [1.25, 1.3, 0.05, 0], [0.5, 0.7, 0.3, 0.1], [-0.2, 0.8, 0.3, 0.1]],
                      [13, [0.05, 0, 0, 0.2, 0, 0], [0.4, 0.75, -0.03, 0.2], [0.0, 0.35, 0.03, 0.4], [0.2, 0.9, 0.2], [-0.2, 0.9, 0.2]]]);

  const SLIDE_LEFT = mirrored(SLIDE);
  // On his knees, leaning back, arms wide.
  // Over a man on the ground, in ticks from the moment he is above him: he gets down with the arms back, pushes off, the
  // first knee goes up and over, the second one follows with the heel high, and he lands on the first leg and gives way.
  // time, thigh, knee and foot of the first leg, of the second one, lean, the arms: up, out, elbow.
  const LEAP = [[-4.2, 0.25, 0.50, 0.1, 0.10, 0.55, 0.2, 0.15, -0.30, 0.25, 1.0],
                [-3.0, 0.45, 0.95, 0.0, -0.05, 0.75, 0.3, 0.30, -0.75, 0.35, 0.7],
                [-2.2, 0.85, 1.30, 0.3, -0.42, 0.12, 1.1, 0.12, 0.25, 0.60, 0.9],
                [-1.0, 1.35, 1.40, 0.3, -0.30, 1.15, 1.0, 0.10, 0.45, 0.95, 0.9],
                [0.2, 1.15, 0.75, 0.0, 0.45, 1.85, 0.7, 0.24, 0.25, 1.10, 0.6],
                [1.3, 0.75, 0.30, -0.1, 0.95, 1.60, 0.3, 0.18, 0.00, 0.95, 0.6],
                [2.3, 0.34, 0.24, 0.1, 0.70, 1.15, 0.1, 0.10, -0.15, 0.75, 0.8],
                [3.3, 0.38, 0.80, 0.0, 0.40, 1.05, 0.3, 0.30, -0.30, 0.40, 1.1],
                [5.0, 0.05, 0.40, 0.3, 0.45, 0.80, 0.1, 0.15, -0.25, 0.22, 1.4]];
  const FLIGHT = 2.3;
  const KNEES = rows([[0, [0, 0, 0, 0.1, 0, -0.2], [0.5, 1.0, -0.05, 0.8], [0.7, 1.0, 0.05, 0.6], [-0.1, 0.1, 1.4, 1.5], [-0.1, 0.1, 1.4, 1.5]],
                      [2.5, [-0.22, 0, 0, -0.1, 0, -0.35], [0.25, 1.95, -0.14, 1.4], [0.30, 1.95, 0.14, 1.4], [-0.2, 0.15, 1.45, 1.6], [-0.2, 0.15, 1.45, 1.6]],
                      [8, [-0.05, 0, 0, -0.05, 0, -0.4], [0.12, 1.75, -0.12, 1.4], [0.14, 1.75, 0.12, 1.4], [0.2, 0.3, 2.0, 2.4], [0.2, 0.3, 2.0, 2.4]]]);

  // What a keeper does once he has landed on his right side: he curls round the ball, comes onto his knees and up.
  const LANDED = rows([[0, [0, 1.46, 0, -0.08], [0.95, 1.25, -0.42, 0.8], [0.0, 0.25, 0, 0.9], [2.7, 0.25, 0.0, 0.0], [2.8, 0.2, 0.0, 0.0]],
                       [3, [0, 1.48, 0, 0.10, 0, 0], [1.0, 1.3, -0.28, 0.7], [0.15, 0.4, 0, 0.9], [2.5, 0.5, 0.0, 0.0], [2.6, 0.4, 0.0, 0.0]],
                       [6.5, [0.1, 1.46, 0, 0.45, 0, 0.1], [1.2, 1.5, 0.05, 0.7], [0.7, 1.2, 0, 0.9], [1.3, 1.1, 0.1, 0.0], [1.4, 1.0, 0.1, 0.0]],
                       [10, [0.55, 0.75, 0, 0.45, 0, -0.1], [1.65, 1.6, 0, 0.2], [0.9, 1.85, 0, 1.2], [0.7, 1.1, 0.2, 0.0], [0.9, 0.6, 0.4, 0.2]],
                       [13, [0.35, 0.12, 0, 0.45, 0, -0.2], [1.75, 1.6, -0.05, 0], [0.3, 1.7, 0.03, 1.3], [0.5, 1.2, 0.2, 0.0], [0.5, 1.0, 0.3, 0.1]],
                       [17, [0.05, 0, 0, 0.25, 0, 0], [0.5, 0.7, -0.05, 0], [0.05, 0.4, 0.05, 0.3], [0.4, 1.1, 0.2, 0.0], [0.4, 1.1, 0.2, 0.0]]]);
  const LANDED_LEFT = mirrored(LANDED);
  // Beaten he gets onto his knees, sits there on his heels for a moment and looks at the grass.
  const BEATEN = rows([[0, [0, 1.46, 0, -0.08], [0.95, 1.25, -0.42, 0.8], [0.0, 0.25, 0, 0.9], [2.7, 0.25, 0.0, 0.0], [2.8, 0.2, 0.0, 0.0]],
                       [1.8, [0.05, 1.44, 0, 0.22, 0, 0.35], [1.05, 1.4, -0.26, 0.7], [0.35, 0.8, 0, 0.9], [1.6, 0.95, 0.1, 0.0], [1.9, 0.75, 0.0, 0.0]],
                       [5.5, [0.35, 0.95, 0, 0.45, 0, 0.1], [1.3, 1.9, 0.05, 1.1], [0.9, 1.7, 0, 1.2], [0.9, 0.6, 0.2, 0.0], [1.0, 0.4, 0.3, 0.1]],
                       [8.5, [0.10, 0.12, 0, 0.40, 0, 0.3], [0.95, 2.45, -0.10, 1.4], [0.90, 2.40, 0.10, 1.4], [0.45, 0.5, 0.15, 0.05], [0.45, 0.5, 0.15, 0.05]],
                       [13.5, [0.06, 0, 0, 0.42, 0, 0.4], [0.95, 2.50, -0.12, 1.4], [0.95, 2.50, 0.12, 1.4], [0.40, 0.45, 0.12, 0.05], [0.40, 0.45, 0.12, 0.05]],
                       [17, [0.25, 0, 0, 0.45, 0, 0.1], [1.70, 1.60, -0.05, 0.1], [0.35, 1.75, 0.05, 1.3], [0.6, 0.5, 0.2, 0.0], [0.2, 0.5, 0.2, 0.0]],
                       [21, [0.05, 0, 0, 0.22, 0, 0.1], [0.45, 0.65, -0.05, 0], [0.05, 0.4, 0.05, 0.3], [0.2, 0.7, 0.2, 0.0], [0.1, 0.7, 0.2, 0.0]]]);
  const BEATEN_LEFT = mirrored(BEATEN);

  // The ways to strike a ball. Thigh: how far back, at the ball, how far on; knee: bent, at the ball, afterwards; toes down,
  // foot turned out, leg across the body afterwards; the trunk before, at and after the ball; away from the ball; how deep on the
  // standing leg; how much the hips turn, how much the arms do, and how long before the ball it begins.
  const KICKS = {
    inside: { back: 0.34, hit: 0.36, on: 0.49, bent: 0.75, knee: 0.30, after: 0.22, toes: -0.08, open: 1.28, round: 0.02, lean: [0.06, 0.10, 0.12], away: 0.08, down: 0.05, turn: 0.35, arms: 0.55, long: 0.3 },
    // Played at once as it comes: hardly any backswing, the foot firm and open, and he goes on.
    first: { back: 0.10, hit: 0.40, on: 0.42, bent: 0.55, knee: 0.30, after: 0.24, toes: -0.06, open: 1.28, round: 0.02, lean: [0.05, 0.07, 0.06], away: 0.06, down: 0.06, turn: 0.12, arms: 0.35, long: 0 },
    laces: { back: 0.78, hit: 0.32, on: 1.18, bent: 1.85, knee: 0.36, after: 0.10, toes: 0.95, open: 0.10, round: -0.24, lean: [-0.12, 0.24, 0.30], away: 0.20, down: 0.11, turn: 1.0, arms: 1.0, long: 1 },
    loft: { back: 0.74, hit: 0.46, on: 1.34, bent: 1.50, knee: 0.14, after: 0.08, toes: 0.62, open: 0.50, round: -0.32, lean: [-0.26, -0.40, -0.30], tip: -0.20, away: 0.34, down: 0.08, turn: 1.05, arms: 1.1, long: 1 },
    cross: { back: 0.70, hit: 0.44, on: 1.18, bent: 1.50, knee: 0.18, after: 0.14, toes: 0.45, open: 0.80, round: -0.52, lean: [-0.10, -0.18, -0.02], tip: -0.10, away: 0.38, down: 0.10, turn: 1.35, arms: 1.15, long: 1 },
    chip: { back: 0.30, hit: 0.34, on: 0.52, bent: 1.15, knee: 0.34, after: 0.55, toes: 0.30, open: 0.12, round: 0, lean: [0.10, -0.06, -0.10], away: 0.10, down: 0.09, turn: 0.3, arms: 0.7, long: 0.4 },
    outside: { back: 0.34, hit: 0.36, on: 0.66, bent: 1.15, knee: 0.34, after: 0.30, toes: 0.75, open: -0.55, round: 0.36, lean: [0.08, 0.14, 0.14], away: -0.05, down: 0.06, turn: -0.35, arms: 0.6, long: 0.3 },
  };
  // When the right foot plays the ball, in the phase of the stride: just before it comes down.
  const TOUCH = 0.44;
  // The hands on the hips.
  const SIDE_ON = 0.8;
  // Where hands go while nothing happens near a man: thumbs in the waistband, fiddling with the hem of the shirt, behind the
  // back, arms folded; and what one hand does for a moment: wipe the brow, pull a sleeve straight, scratch the neck.
  const HANDS = {
    hips: { up: -0.35, out: 0.72, elbow: 0.95, fore: -0.80, across: 0 }, belt: { up: -0.12, out: 0.85, elbow: 0.88, fore: -0.11, across: 1.08 },
    hem: { up: 0.15, out: 0.26, elbow: 0.44, fore: 0.57, across: 1.74 }, back: { up: -0.36, out: 0.44, elbow: 0.05, fore: -1.02, across: 0 },
    folded: { up: 0.56, out: 0.20, elbow: 1.18, fore: -0.99, across: 1.76 },
    brow: { up: 1.46, out: 0.17, elbow: 1.77, fore: 0.65, across: 0.52 }, sleeve: { up: 0.91, out: -0.30, elbow: 2.0, fore: 1.40, across: 0.65 }, neck: { up: 1.75, out: 0.95, elbow: 2.05, fore: 0.30, across: 0.45 },
  };
  const RESTS = { up: 0.22, out: 0.26, elbow: -0.20 };
  const ON_KNEES = { up: 0.12, out: -0.05, elbow: 0.05, fore: 0, across: 0 };
  const ON_HIPS = { up: -0.35, out: 0.72, elbow: 0.95, fore: -0.80, across: 0 };

  // How hard a man can get into a turn, in rad/s².
  const SPIN = 42;
  // How hard muscles speed up a joint, in rad/s² (m/s² for places), how quickly a joint that was held up gets to where it
  // should be, in 1/s, and whether it may take the shorter way round.
  const FLOW = [["lean", 45, 11], ["twist", 60, 11], ["sway", 35, 10], ["nod", 40, 11], ["look", 32, 9], ["pelvis", 60, 11], ["tilt", 40, 11], ["shift", 10, 10],
                ["hip", 18, 11], ["lift", 40, 14], ["tipSide", 50, 12], ["tipAhead", 50, 12], ["spin", 60, 12, true], ["low", 60, 14], ["lies", 60, 14], ["bow", 45, 11], ["roll", 40, 11]];
  const HEAVY = 46;
  const LEG_FLOW = [["thigh", 220, 14], ["knee", 650, 15], ["foot", 900, 16], ["out", 160, 13, true], ["swivel", 200, 13]];
  const LEG_SWINGS = LEG_FLOW.map(([key, hard, ...more]) => [key, 2.2 * hard, ...more]);         // in a clip, where nothing jumps
  const ARM_FLOW = [["up", 170, 12], ["elbow", 170, 12], ["out", 140, 12, true], ["fore", 150, 12, true], ["across", 120, 12]];
  const STRUCK = ["thigh", "knee", "out"];
  const LEG = ["thigh", "knee", "out", "foot"];
  const SPINS = FLOW.findIndex((f) => f[0] === "spin"), JOINTS = FLOW.length + 2 * (LEG_FLOW.length + ARM_FLOW.length);

  // ── Who he is ────────────────────────────────────────────────────
  // No two men are built, walk or look the same. All of it follows from `who` alone, so that a man stays the same from
  // picture to picture and from match to match; nothing is known about how he really looks.
  const TALL = { GK: 1.88, DEF: 1.84, MID: 1.79, FWD: 1.81 };         // as in the engine, for whom no height is given
  const SKINS = ["#d9a886", "#cf9a76", "#c08a68", "#a87350", "#7d5238", "#5c3b28"];
  // What a team file can say about him, see docs/config.md.
  const HAIR_COLOURS = { black: "#17120f", dark_brown: "#2b1d14", brown: "#4a3222", blond: "#a88a5c", red: "#7a4227", grey: "#8b8884" }, BUILDS = { slim: -0.8, normal: 0, strong: 0.8 }, BALD = 5;
  const HAIRS = ["#17120f", "#2b1d14", "#1a1a1a", "#4a3222", "#6b4a2b", "#8a6a3a"];
  const known = new Map();
  function man(who, role, metres, look) {
    const key = `${who}|${role}|${metres}|${look ? JSON.stringify(look) : ""}`;
    if (known.has(key)) return known.get(key);
    let seed = 2166136261;
    for (const c of String(who)) seed = Math.imul(seed ^ c.charCodeAt(0), 16777619);
    // An even number from 0 to 1, and one around 0 that is seldom near -1 or 1.
    const even = () => { seed = Math.imul(seed ^ (seed >>> 15), 2246822519) + 0x6d2b79f5 | 0; return ((seed ^ (seed >>> 13)) >>> 0) / 4294967296; };
    const about = () => even() + even() - 1;
    even();
    const tall = metres || (TALL[role] || BODY) + 0.03 * about(), chance = Math.floor(even() * SKINS.length), { skin: tone, hair, beard, build } = look || {}, skin = tone ? tone - 1 : chance;
    const drawn = clamp(0.75 * about() + ({ GK: 0.2, DEF: 0.2, MID: -0.15 }[role] || 0), -1, 1), heavy = BUILDS[build] ?? drawn;
    const made = { tall, heavy, broad: 0.004 + 0.009 * clamp(0.6 * heavy + 0.6 * about(), -1, 1),
                   // Short men take shorter and quicker steps, and everybody has his own.
                   step: clamp(1 + 0.5 * (tall / BODY - 1) + 0.075 * about(), 0.87, 1.13), arms: about(), lean: 0.045 * about(), nod: 0.09 * about(), toes: 0.09 * about(),
                   bounce: 1 + 0.35 * about(), phase: even(), own: 40 * even(),
                   skin: SKINS[skin], hair: HAIRS[Math.floor(even() * (skin > 2 ? 3 : HAIRS.length))], long: Math.floor(even() * 5), beard: [0, 0.5, 0.12, 0, 0.65, 0.22, 0][Math.floor(even() * 7)] };
    // Heavy men carry their arms further out and roll more, light ones pick up their heels.
    const any = () => 2 * even() - 1;
    Object.assign(made, { elbow: any(), heels: clamp(any() - 0.4 * heavy, -1, 1), uneven: about(), rolls: clamp(any() + 0.5 * heavy, -1, 1), wide: clamp(0.8 * any() + 0.6 * heavy, -1, 1) });
    if (HAIR_COLOURS[hair]) made.hair = HAIR_COLOURS[hair];
    if (hair === "none") made.long = BALD;
    if (beard !== undefined) made.beard = beard ? Math.max(0.6, made.beard) : 0;
    known.set(key, made);
    return made;
  }

  // ── Clips ────────────────────────────────────────────────────────
  // Movements that somebody made or that were recorded, clips3d.js: numbers for some 30 pictures a second, each a
  // row of `columns`. A clip begins where the left foot has just come down. `long` seconds, `go` the way he covers, `v0` and `v1` how
  // fast he goes at its ends, against the way he goes at the start; `face` the way he faces; `on`, for each foot, when it stands;
  // `flips`: it ends with the other foot down than it began with.
  function library(from) {
    const SIGNS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/", six = Object.fromEntries([...SIGNS].map((c, i) => [c, i])), text = from.numbers;
    const bytes = new Uint8Array(Math.floor(text.replace(/=+$/, "").length * 6 / 8));
    for (let i = 0, n = 0; n < bytes.length; i += 4) {
      const v = six[text[i]] << 18 | six[text[i + 1]] << 12 | (six[text[i + 2]] || 0) << 6 | (six[text[i + 3]] || 0);
      for (const shift of [16, 8, 0]) if (n < bytes.length) bytes[n++] = v >> shift & 255;
    }
    const all = new Int16Array(bytes.buffer), wide = from.columns.length, at = Object.fromEntries(from.columns.map((c, i) => [c, i]));
    let start = 0;
    const clips = from.clips.map((c) => { const clip = { ...c, on: c.on.map((on) => on.replace(/101/g, "111")), far: /lastditch|stretch/.test(c.name), real: c.name.startsWith("cmu/"), rows: all.subarray(start, start + c.keys * wide), fast: hypot(...c.v0), ends: hypot(...c.v1) }; start += c.keys * wide; return clip; });
    // Row `u` from 0 to 1 of a clip, or its mirror image.
    const TRUNKS = ["hip", "pelvis", "bow", "tilt", "lean", "twist", "roll"], LEGS = ["ahead", "right", "down", "foot", "swivel", "open"], ARMS_ = ["ux", "uy", "uz", "fx", "fy", "fz"];
    const turns = new Set(["pelvis", "tilt", "twist", "roll", "right", "swivel", "open", "uy", "fy"]);
    const plan = [false, true].map((mirror) => {
      const sides = mirror ? ["R", "L"] : ["L", "R"], sign = (k) => (mirror && turns.has(k) ? -1 : 1) / 1000;
      return [...TRUNKS.map((k) => [at[k], sign(k)]), ...sides.flatMap((s) => LEGS.map((k) => [at[k + s], sign(k)])), ...sides.flatMap((s) => ARMS_.map((k) => [at[k + s], sign(k)]))];
    });
    function row(clip, u, mirror, out, w = 1) {
      const t = clamp(u, 0, 1) * (clip.keys - 1), i = Math.min(Math.floor(t), clip.keys - 2), f = t - i, k0 = Math.max(0, i - 1), k3 = Math.min(clip.keys - 1, i + 2), r = clip.rows, order = plan[mirror ? 1 : 0];
      for (let c = 0; c < order.length; c++) {
        const [n, sign] = order[c], a = r[k0 * wide + n], b = r[i * wide + n], d = r[(i + 1) * wide + n], e = r[k3 * wide + n];
        out[c] += w * sign * (b + 0.5 * f * (d - a + f * (2 * a - 5 * b + 4 * d - e + f * (3 * (b - d) + e - a))));
      }
      return out;
    }
    // How far through its swing a foot is, 0 to 1, for each picture, 0 while it stands. At the ends of a clip the swing goes on.
    const swinging = (on, round, least) => Float32Array.from(on, (v, n) => {
      if (v === "1" || !on.includes("1")) return 0;
      const all = on.length, at = (k) => (round ? on[(k % all + all) % all] : on[k]);
      let a = n, b = n;
      while (at(a - 1) === "0") a--;
      while (at(b + 1) === "0") b++;
      if (at(a - 1) === undefined) a = Math.min(a, b - least);
      if (at(b + 1) === undefined) b = Math.max(b, a + least);
      return (n - a + 0.5) / (b - a + 1);
    });
    for (const c of clips) c.air = c.on.map((on) => swinging(on, false, 0.35 * (c.keys - 1) / c.long));
    // How firmly each foot stands, without steps from picture to picture.
    for (const c of clips) if (c.act) c.firm = c.on.map((on) => Float32Array.from(on, (_, n) => [1, 2, 3, 2, 1].reduce((sum, w, k) => sum + w * +on[clamp(n + k - 2, 0, on.length - 1)], 0) / 9));
    // The same, and the way he has covered, at `u` of a clip with the ball.
    const firms = (clip, u, mirror, i) => { const t = clamp(u, 0, 1) * (clip.keys - 1), n = Math.min(Math.floor(t), clip.keys - 2), f = clip.firm[mirror ? 1 - i : i]; return mix(f[n], f[n + 1], t - n); };
    const gone = (clip, u, mirror) => { const t = clamp(u, 0, 1) * (clip.keys - 1), n = Math.min(Math.floor(t), clip.keys - 2); return [0, 1].map((k) => (k && mirror ? -1 : 1) * mix(clip.path[n][k], clip.path[n + 1][k], t - n)); };
    const airs = (clip, u, mirror, i) => clip.air[mirror ? 1 - i : i][Math.round(clamp(u, 0, 1) * (clip.keys - 1))];
    const stands = (clip, u, mirror, i) => clip.on[mirror ? 1 - i : i][Math.round(clamp(u, 0, 1) * (clip.keys - 1))] === "1";
    const faces = (clip, u, mirror) => { const t = clamp(u, 0, 1) * (clip.keys - 1), i = Math.min(Math.floor(t), clip.keys - 2); return (mirror ? -1 : 1) * mix(clip.face[i], clip.face[i + 1], t - i); };
    // Whole strides of steady movement, from one landing of the left foot to the next, for walking and running ahead, backwards and
    // to the right, each for a speed.
    const cycles = { ahead: [], back: [], side: [] }, many = from.rows;
    for (const c of from.cycles) { cycles[c.way].push({ mean: null, ...c, air: c.on.map((on) => swinging(on, true, 0)), rows: all.subarray(start, start + many * wide) }); start += many * wide; }
    // Row at phase `p` of a stride.
    function turn_(cycle, p, mirror, out, w) {
      const q = p + (mirror ? 0.5 : 0), t = (q - Math.floor(q)) * many, i = Math.floor(t), f = t - i, r = cycle.rows, order = plan[mirror ? 1 : 0];
      const k0 = (i + many - 1) % many * wide, k1 = i % many * wide, k2 = (i + 1) % many * wide, k3 = (i + 2) % many * wide;
      for (let c = 0; c < order.length; c++) {
        const [n, sign] = order[c], a = r[k0 + n], b = r[k1 + n], d = r[k2 + n], e = r[k3 + n];
        out[c] += w * sign * (b + 0.5 * f * (d - a + f * (2 * a - 5 * b + 4 * d - e + f * (3 * (b - d) + e - a))));
      }
    }
    const down = (cycle, p, mirror, i) => { const q = p + (mirror ? 0.5 : 0); return cycle.on[mirror ? 1 - i : i][Math.round((q - Math.floor(q)) * many) % many] === "1" ? 1 : 0; };
    const air = (cycle, p, mirror, i) => { const q = p + (mirror ? 0.5 : 0); return cycle.air[mirror ? 1 - i : i][Math.round((q - Math.floor(q)) * many) % many]; };
    // The strides that somebody's movement lies between, with their weights: `way` is where he goes, against where he faces.
    // The fastest stride that was recorded. A sprint is the same one, longer and quicker; see also SPRINT. Sideways and backwards nobody
    // was recorded as fast as that: there his legs are those of the tables, more and more between these speeds.
    const FASTEST_ = 5.0, RUNS = [3.4, 4.8], tabled = (speed, way) => clamp((speed - RUNS[0]) / (RUNS[1] - RUNS[0]), 0, 1) * ease((Math.abs(way) - 0.5) / 0.5);
    // By how much a man at a run goes past where he faces with the same strides, only slanting: he makes no side steps for that.
    const slants = (speed) => 0.5 * ease((speed - 2.2) / 1.6);
    function among(speed, way) {
      const free = slants(speed), a = Math.max(0, Math.abs(way) - free) / (Math.PI / 2 - (Math.abs(way) < Math.PI / 2 ? free : 0)), list = [], sides = a < 1 ? [["ahead", 1 - a], ["side", a]] : [["side", 2 - a], ["back", a - 1]];
      for (const [name, much] of sides) {
        if (much < 0.02) continue;
        const c = cycles[name]; let n = 0;
        while (n < c.length - 2 && speed > c[n + 1].speed) n++;
        const t = clamp((speed - c[n].speed) / (c[n + 1].speed - c[n].speed), 0, 1), mirror = name === "side" && way < 0;
        if (t < 1) list.push([c[n], much * (1 - t), mirror]);
        if (t > 0) list.push([c[n + 1], much * t, mirror]);
      }
      return list;
    }
    // Slower or faster than was recorded he goes partly with the length of his steps and partly with their number.
    const longer = (speed, c) => (c.speed >= FASTEST_ && speed > FASTEST_ ? (speed / FASTEST_) ** 0.43 : clamp((c.way === "ahead" ? speed : Math.min(speed, RUNS[0])) / c.speed, 0.15, 1.8) ** 0.6);
    // Metres with both feet.
    function long(speed, way = 0) {
      let sum = 0;
      const runs = tabled(speed, way);
      for (const [c, w] of among(speed, way)) sum += w * c.long * longer(speed, c);
      return Math.max(0.3, runs ? mix(sum, stride(speed, way), runs) : sum);
    }
    // The middle of what the arms do in a stride.
    for (const way in cycles) for (const c of cycles[way]) c.mean = [false, true].map((mirror) => { const sum = new Float64Array(TRUNKS.length + 2 * (LEGS.length + ARMS_.length)); for (let i = 0; i < 16; i++) turn_(c, i / 16, mirror, sum, 1 / 16); return sum; });
    return { changes: clips.filter((c) => !c.act), shots: clips.filter((c) => c.act === "shot" && !c.real), kicks: clips.filter((c) => c.real), plays: Object.fromEntries(["tap", "pass", "trap", "tackle"].map((kind) => [kind, clips.filter((c) => c.act === kind)])), firms, gone, among, turn: turn_, calm: cycles.ahead[1], down, air, airs, long, longer, RUNS, slants, tabled, row, stands, faces, wide: TRUNKS.length + 2 * (LEGS.length + ARMS_.length), legs: TRUNKS.length, arms: TRUNKS.length + 2 * LEGS.length };
  }

  // ── Recording → poses ────────────────────────────────────────────
  // `ticks` are the recorded ticks in order; times are in ticks, `rate` ticks to a second.
  function create({ rate = 10, tallOf = () => 0, keeper = (pid) => /_0$/.test(pid), whoOf = (pid) => pid, roleOf = () => "", fieldOf = () => null, lookOf = () => null, clips = window.Clips3D || null } = {}) {
    const moves = clips ? library(clips) : null, paced = moves ? moves.long : stride;
    let source = null, count = 0, acts = {}, throws = [], holds = [], rests = [], shots = [], laid = [], falls = [];
    let aside = { now: -99, gap: [0, 0, 0] };      // how far from its recorded place the ball is drawn
    let shown = { now: -99, at: null, who: null }, slide = { now: -99, gap: [0, 0, 0] };    // where it was drawn last, and at whose feet
    let crowd = [];                   // the same as a list, which is quicker to go through
    let men = {};                     // where everybody is recorded to be in this picture
    let downs = [];                   // who lay on the grass or was falling in the last picture, and where
    let state = {};                   // what has built up per player: heading, stride, speed

    // Value at `off` on a list of [time, value] corners.
    function curve(corners, off) {
      const last = corners.length - 1;
      if (off <= corners[0][0]) return corners[0][1];
      if (off >= corners[last][0]) return corners[last][1];
      let i = 1;
      while (off > corners[i][0]) i++;
      const t0 = corners[i - 1][0], v0 = corners[i - 1][1], t1 = corners[i][0], v1 = corners[i][1], wide = t1 - t0, rise = (v1 - v0) / wide, u = (off - t0) / wide;
      const into = i > 1 ? through((v0 - corners[i - 2][1]) / (t0 - corners[i - 2][0]), rise, t0 - corners[i - 2][0], wide) : 0;
      const out = i < last ? through(rise, (corners[i + 1][1] - v1) / (corners[i + 1][0] - t1), wide, corners[i + 1][0] - t1) : 0;
      return along(v0, v1, into * wide, out * wide, u);
    }

    // The referee and his assistants, see _addCrew() in app.js.
    const OFFICIALS = "official_", official = (pid) => String(pid).startsWith(OFFICIALS);

    // Where the ball was stopped, if the recording knows it: then it is not simply where the man is.
    const stoppedAt = (t, man) => {
      const [x, y] = t.ball_position, high = t.ball_height || 0;
      return high > 0.05 || hypot(x - man[0], y - man[1]) > 0.05 ? [x, y, clamp(high, 0.11, 2.9)] : null;
    };

    // Since the ball at a man's feet is a real ball, the recording has it where it is: beside him, rolling, and each touch changes
    // its way. Older recordings have it in the middle of the man who has it, and how it moves there is made up here.
    let real = false, taps = {}, leans = {}, bends = {};
    // Who has it: the nearest man of the side that does.
    function owner_(t, reach = 2) {
      const [x, y] = t.ball_position || [0, 0];
      let who = null, least = reach;
      if (t.ball_possession) for (const pid in t.player_positions) {
        if (!pid.startsWith(t.ball_possession) || pid.includes("~")) continue;
        const d = hypot(t.player_positions[pid][0] - x, t.player_positions[pid][1] - y);
        if (d < least) { least = d; who = pid; }
      }
      return who && { who, away: least };
    }
    const isReal = (ticks) => {
      let had = 0, beside = 0;
      for (const t of ticks) { const o = t.ball_position && owner_(t); if (o) { had += 1; if (o.away > 0.15) beside += 1; } }
      return beside > 0.5 * had;
    };

    // The touches of whoever runs with a real ball: where it changes its way while he has it. And where he has to be for each of
    // them, for a kick and for a first touch, away from where he is recorded: the body comes to the ball, not the ball to him.
    const shoots_ = (a) => a.kind === "kick" && a.aim && ["laces", "loft", "cross"].includes(a.style);
    function touches(ticks) {
      const lean = (pid, tick, x, y) => { const far = hypot(x, y), k = Math.min(1, 0.45 / Math.max(far, 0.01)); (leans[pid] = leans[pid] || []).push([tick, x * k, y * k]); };
      const place = (i, pid) => ((ticks[clamp(i, 0, ticks.length - 1)] || {}).player_positions || {})[pid];
      // `ahead` and `wide`: from where to where in front of him he has it, and how far beside him at most.
      const stands = (i, pid, ball, [from, to], wide, way = null) => {
        const me = place(i, pid), a = place(i - 2, pid), b = place(i + 2, pid);
        if (!me) return null;
        const vx = a && b ? (b[0] - a[0]) / 4 * rate : 0, vy = a && b ? (b[1] - a[1]) / 4 * rate : 0, fast = hypot(vx, vy), dx = ball[0] - me[0], dy = ball[1] - me[1];
        const to_ = way !== null && fast < 2.5 ? way : fast > 0.8 && fast < 12 ? Math.atan2(vy, vx) : Math.atan2(dy, dx), c = Math.cos(to_), s = Math.sin(to_), ahead = dx * c + dy * s, right = dy * c - dx * s;
        const on = ahead - clamp(ahead, from, to), by = right - clamp(right, -wide, wide);
        return { x: on * c - by * s, y: on * s + by * c, right, ahead, fast, way: to_ };
      };
      for (const pid in acts) for (const a of acts[pid]) {
        const i = Math.round(placeOf(ticks, a.tick)), t = ticks[i];
        if (!t || (a.kind !== "kick" && a.kind !== "touch") || a.runs) continue;
        const ball = a.kind === "kick" ? t.ball_position : a.meet || t.ball_position, high = a.high || 0;
        const s = a.kind === "kick" ? stands(i, pid, ball, [0.30, 0.50], 0.22, a.aim ? Math.atan2(a.aim[1] - ball[1], a.aim[0] - ball[0]) : null)
          : stands(i, pid, ball, high > 1.05 ? [0.16, 0.26] : high > 0.68 ? [0.32, 0.44] : [0.22, 0.68], high > 1.05 ? 0.04 : 0.26);
        if (s) lean(pid, a.tick, s.x, s.y);
      }
      for (let i = Math.max(1, lo); i < Math.min(hi, ticks.length - 1); i++) {
        const t = ticks[i], a = ticks[i - 1], b = ticks[i + 1], o = t.ball_possession && a.ball_possession && !(t.ball_height > 0.3) && owner_(t);
        if (!o || t.tick - a.tick !== 1 || b.tick - t.tick !== 1) continue;
        const v = [0, 1].map((k) => (t.ball_position[k] - a.ball_position[k]) * rate), w = [0, 1].map((k) => (b.ball_position[k] - t.ball_position[k]) * rate), fast = hypot(...v), slow = fast > 0.05 ? Math.max(0, 1 - 0.08 / fast) : 0;
        // What it does by itself is no touch: it rolls on a little slower, and a good deal slower as long as it slides after a push.
        const on_ = fast > 0.05 ? (w[0] * v[0] + w[1] * v[1]) / fast - fast : 0, by_ = fast > 0.05 ? Math.abs(w[1] * v[0] - w[0] * v[1]) / fast : 9;
        if (fast > 0.3 && on_ < 0.05 && on_ > -0.48 - 0.0013 * fast * fast && by_ < 0.03 + 0.01 * fast) continue;
        const push = [w[0] - v[0] * slow, w[1] - v[1] * slow];
        if (hypot(...push) < (fast > 1.2 ? 0.2 : 0.45) || hypot(...push) > 9 || (acts[o.who] || []).some((x) => ["kick", "touch", "header", "lunge", "slide", "bar", "dive", "block", "hurl", "throw"].includes(x.kind) && Math.abs(x.tick - t.tick) < 1.6 || (x.tick > t.tick && x.tick < t.tick + 2.6 && x.goal && shoots_(x)))
          || holds.some((h) => h.pid === o.who && t.tick >= h.from && t.tick <= h.until)) continue;
        const run = stands(i, o.who, t.ball_position, [0.15, 0.72], 0.26);
        if (!run) continue;
        // A touch between two ticks shows in both of them: it is one, in the tick in which it shows more.
        const mine = taps[o.who], last = mine && mine[mine.length - 1];
        if (last && t.tick - last.tick < 1.5) {
          if (last.much >= hypot(...push)) continue;
          mine.pop(); leans[o.who].pop();
        }
        const s = stands(i, o.who, t.ball_position, [0.16 + 0.03 * Math.min(run.fast, 6), 0.72], 0.26);
        lean(o.who, t.tick, s.x, s.y);
        // The boot is on the side from which it is pushed; to take the pace off it he puts the sole on it.
        const to = Math.atan2(push[1], push[0]), on = angle(s.way, to), holds_ = Math.abs(on) > 1.9 && s.ahead < 0.5;
        (taps[o.who] = taps[o.who] || []).push({ kind: "tap", tick: t.tick, much: hypot(...push), part: "foot", met: [...t.ball_position, t.ball_height || 0], right: s.right - (Math.abs(s.right) > 0.26 ? s.right - Math.sign(s.right) * 0.26 : 0), hit: [...t.ball_position, 0], there: [...t.ball_position, 0.0],
          to: s.way + clamp(on, -1.3, 1.3), turns: on, sole: holds_, far: clamp((s.fast - 1.5) / 3, 0, 1) * 0.09 });
      }
      for (const pid in leans) leans[pid].sort((a, b) => a[0] - b[0]);
    }
    // How far he is drawn from where he is recorded, for the ball: from one touch to the next without a stop.
    function leaning(pid, now) {
      const list = around.leans[pid];
      if (!list) return null;
      let i = 0;
      while (i < list.length && list[i][0] <= now) i++;
      const a = list[i - 1], b = list[i], LONG = 6;
      const near = a && b && b[0] - a[0] <= 10, at = (k) => {
        if (near) {
          const wide = b[0] - a[0] || 1, z = list[i - 2], y = list[i + 1], sa = z && a[0] - z[0] <= 10 ? (b[k] - z[k]) / (b[0] - z[0]) : 0, sb = y && y[0] - b[0] <= 10 ? (y[k] - a[k]) / (y[0] - a[0]) : 0;
          return along(a[k], b[k], sa * wide, sb * wide, (now - a[0]) / wide);
        }
        return (a ? along(a[k], 0, 0, 0, clamp((now - a[0]) / LONG, 0, 1)) : 0) + (b ? along(0, b[k], 0, 0, clamp((now - b[0] + LONG) / LONG, 0, 1)) : 0);
      };
      return [at(1), at(2)];
    }

    // A real ball between two ticks: straight on over the grass, in the air as a stone flies, and it comes up from where it bounced.
    function flown(ticks, i, u, ball) {
      const t = ticks[i], n = ticks[i + 1], z0 = t.ball_height || 0, z1 = n ? n.ball_height || 0 : 0, dt = 1 / rate;
      const bend = bends[i + 1];
      if (bend) return u < bend.u ? [t.ball_position[0], t.ball_position[1], z0].map((v, k) => mix(v, bend.at[k], u / bend.u)) : [n.ball_position[0], n.ball_position[1], z1].map((v, k) => mix(bend.at[k], v, (u - bend.u) / (1 - bend.u)));
      if (!n || n.tick - t.tick !== 1 || (z0 < 0.02 && z1 < 0.02) || hypot(n.ball_position[0] - t.ball_position[0], n.ball_position[1] - t.ball_position[1]) > 6) return ball;
      const before = ticks[i - 1], fell = before && t.tick - before.tick === 1 ? (z0 - (before.ball_height || 0)) / dt - 4.9 * dt : 0, lands = z0 + fell * dt - 4.9 * dt * dt;
      if (lands < -0.03 && z0 > 0.02) {
        // It hits the grass on the way.
        const hits = clamp((fell + Math.sqrt(fell * fell + 19.6 * z0)) / 9.8 / dt, 0.02, 0.98), s = u * dt;
        if (u < hits) return [ball[0], ball[1], Math.max(0, z0 + fell * s - 4.9 * s * s)];
        const left = (1 - hits) * dt, up = (z1 + 4.9 * left * left) / left, r = s - hits * dt;
        return [ball[0], ball[1], Math.max(0, up * r - 4.9 * r * r)];
      }
      return [ball[0], ball[1], Math.max(0, mix(z0, z1, u) + 4.9 * dt * dt * u * (1 - u))];
    }

    // What everybody does is worked out for the minutes around `at`, and again when play gets near their end. For a whole match
    // it takes longer than a picture may, and the recording of a match that is being played grows every second.
    const BEFORE = 500, AFTER = 900, NEAR = 250;
    let lo = 0, hi = 0;
    function index(ticks, at = null) {
      if (ticks === source && (at === null || ((!lo || at - lo >= NEAR) && (hi - at >= NEAR || (hi === count && count === ticks.length))))) return;
      if (ticks !== source) { state = {}; tangled = {}; }
      const was = ticks === source ? acts : {};
      source = ticks; count = ticks.length; lo = Math.max(0, (at || 0) - BEFORE); hi = Math.min(count, (at || 0) + AFTER); acts = {}; throws = []; holds = []; rests = []; shots = []; laid = []; falls = []; calm = {}; real = isReal(ticks);
      const add = (pid, act) => { (acts[pid] = acts[pid] || []).push(act); };
      const side = (pid) => String(pid).slice(0, 6);
      const place = (i, pid) => { const t = ticks[clamp(i, 0, ticks.length - 1)]; return (t.player_positions || {})[pid]; };
      // How fast he was just before, in m/s, and which way.
      const pace = (i, pid) => {
        const a = place(i - 3, pid), b = place(i, pid), v = a && b ? [(b[0] - a[0]) / 0.3, (b[1] - a[1]) / 0.3] : [0, 0], fast = hypot(...v);
        return fast > 12 ? { fast: 0, way: 0 } : { fast, way: Math.atan2(v[1], v[0]) };
      };
      // How he strikes it: from how fast and how high it goes, how far, and how far it is off the way he runs (`off`, to the right).
      const technique = (i, a, far, off, fast, pid) => {
        const d = a.details || {}, ball_ = (k) => (ticks[clamp(i + k, 0, ticks.length - 1)] || {}).ball_position, [from, to] = [ball_(1), ball_(2)], goal = a.action === "Shoot";
        const hard = from && to ? hypot(to[0] - from[0], to[1] - from[1]) * rate : 15, high = Math.max(...[1, 2, 3, 4, 5].map((k) => (ticks[Math.min(ticks.length - 1, i + k)] || {}).ball_height || 0));
        const lofted = d.loft >= 18 || high > 1.6, wide = Math.abs(off), [, across_] = fieldOf() || [105, 68], flank = at_(i, pid) && Math.abs(at_(i, pid)[1] - across_ / 2) > 0.28 * across_;
        const style = goal ? (lofted && hard < 15 ? "chip" : hard < 15.5 ? "inside" : "laces") : a.action === "Clear" ? (lofted ? "loft" : "laces")
          : lofted ? (far < 17 ? "chip" : flank && wide > 0.6 ? "cross" : "loft") : far > 24 || hard > 18.5 ? "laces" : fast > 3.4 && wide > 0.45 && wide < 1.35 && far < 17 ? "outside" : "inside";
        // `first_time`: he plays it without a touch before it. A pass is a short stab, a shot or a clearance has less wind-up.
        if (d.first_time === true) return { style: a.action === "Pass" && !lofted ? "first" : style, off, hard, first: true };
        return { style, off, hard };
      };
      const at_ = (i, pid) => place(i, pid);
      // How the ball comes to him, and where he goes with it.
      const taken_ = (i, pid) => {
        const a = (ticks[Math.max(0, i - 3)] || {}).ball_position, b = (ticks[Math.max(0, i - 1)] || {}).ball_position, now_ = place(i + 1, pid), next = place(i + 9, pid), v = a && b ? hypot(b[0] - a[0], b[1] - a[1]) / 2 * rate : 8;
        const goes = now_ && next && hypot(next[0] - now_[0], next[1] - now_[1]) > 1 ? Math.atan2(next[1] - now_[1], next[0] - now_[0]) : null;
        return { high: ticks[Math.max(0, i - 1)].ball_height || 0, hard: v, goes };
      };
      // A ball in the air is his in the recording as soon as he can reach it, and then falls to his feet through him, or is
      // there at once. He takes it where it first is within reach, with the thigh or the chest, and it drops from there,
      // unless somebody plays it before.
      const drops = (i, pid) => {
        const high = (k) => (ticks[i + k] && ticks[i + k].ball_height) || 0, gap_ = (k) => { const p = place(i + k, pid), b = (ticks[i + k] || {}).ball_position; return p && b ? [b[0] - p[0], b[1] - p[1]] : null; };
        let k = 0, off = null, then = 0;
        if (real) {
          const b = [-2, -1, 0, 1].map((n) => (ticks[i + n] || {}).ball_position), t = ticks[i];
          if (b.some((v) => !v)) return { high: high(-1) };
          const came = [0, 1].map((n) => b[1][n] - b[0][n]), goes = [0, 1].map((n) => b[3][n] - b[2][n]), dv = [came[0] - goes[0], came[1] - goes[1]], much = dv[0] ** 2 + dv[1] ** 2;
          const u = much > 0.01 ? clamp(((b[2][0] - goes[0] - b[1][0]) * dv[0] + (b[2][1] - goes[1] - b[1][1]) * dv[1]) / much, 0, 1) : 1;
          return { tick: t.tick - 1 + u, high: mix(high(-1), high(0), u), meet: [mix(b[1][0], b[2][0], u), mix(b[1][1], b[2][1], u), mix(high(-1), high(0), u)] };
        }
        if (high(0) > 0.3) {
          for (; k < 7; k++) { off = gap_(k); if (!off || high(k) < 0.3) return {}; if (hypot(...off) < 0.6 && high(k) < 1.5) break; }
          if (k === 7) return {};
          then = high(k);
        } else {
          const a = gap_(-1), b = gap_(-2);
          if (!a || !b || high(-1) < 0.35) return {};
          then = clamp(high(-1) + clamp(high(-1) - high(-2), -1.6, 0.5) - 0.1, 0.12, 1.7);
          if (then < 0.3) return {};
          off = [2 * a[0] - b[0], 2 * a[1] - b[1]];
        }
        const me = place(i + k, pid), near = Math.min(1, 0.6 / Math.max(0.01, hypot(...off))), up = then > 0.95 ? 0.5 : 1.0, tick = ticks[i + k].tick;
        let long = 10 * (up + Math.sqrt(up * up + 2 * 9.8 * then)) / 9.8;
        for (let n = 1; n <= 9; n++) {
          const t = ticks[i + k + n];
          if (!t || (t.actions || []).some((a) => ["Pass", "Shoot", "Clear", "Tackle"].includes(a.action) && a.result && a.result !== "failed")) { long = Math.min(long, n - 0.5); break; }
        }
        const at = [me[0] + off[0] * near, me[1] + off[1] * near, then], from = ticks[i - 1].ball_position;
        falls.push({ pid, tick, until: tick + Math.max(1, long), long: Math.max(1, long), up, from: high(0) > 0.3 ? null : [...from, high(-1)], at });
        return { tick, high: then, meet: at };
      };
      // The ball for a throw-in comes from the nearest ball boy in front of the boards, who throws it to him while the old one
      // stays where it rolled to. In the recording it is at his feet from one tick to the next.
      const given = (i, out) => {
        const [long, wide] = fieldOf() || [105, 68], spot = ticks[i].ball_position, there = (k) => ticks[k] && hypot(ticks[k].ball_position[0] - spot[0], ticks[k].ball_position[1] - spot[1]) < 0.15;
        let j = i;
        while (there(j - 1)) j--;
        const tick = ticks[i].tick, far = spot[1] > wide / 2 ? 1 : -1, boy = [boys(long).reduce((a, b) => (Math.abs(b - spot[0]) < Math.abs(a - spot[0]) ? b : a), 1e9), (far > 0 ? wide : 0) + far * (5.2 * Math.max(0.6, Math.min(1, long / 90)) - 1), 0.6];
        const takes = 5 + 0.55 * hypot(boy[0] - spot[0], boy[1] - spot[1]), gets = Math.max(Math.min(ticks[j].tick + 3, tick - 11), Math.min(out + takes + 1, tick - 7)), old = ticks[Math.max(0, j - 1)].ball_position;
        return { boy, gets, from: Math.max(out + 1, gets - takes), lifts: Math.max(gets + 1, tick - 10), leaves: ticks[j].tick, old: [old[0], old[1], 0] };
      };
      // He gets a ball under control: with foot, thigh or chest, and one that is higher than that with his head, softly.
      const takes = (i, pid) => {
        const act = { kind: "touch", tick: ticks[i].tick, to: 5, ...taken_(i, pid), ...drops(i, pid) }, got = (ticks[i].actions || []).find((a) => a.player_id === pid && a.details && a.details.ball_pickup && a.details.contact_height), high = got && got.details.contact_height;
        if (high) { act.high = high; if (act.meet) act.meet = [act.meet[0], act.meet[1], high]; }
        if (!high || high < 1.6 || !act.meet) return add(pid, act);
        const tall = man(whoOf(pid, act.tick), roleOf(pid), tallOf(pid, act.tick), lookOf(pid, act.tick)).tall;
        add(pid, { kind: "header", soft: true, tick: act.tick, to: 11, jump: Math.max(0, high - tall + 0.12), ball: act.meet, high });
      };
      // For how long after tick `i` nothing calls him away from where he lies. He slides at first, that is not him walking.
      const spare = (i, pid) => {
        const from = place(i + 14, pid);
        for (let k = 4; k < 72; k++) {
          const p = place(i + k, pid), t = ticks[i + k];
          if (!t) return 60;
          if (!from || !p || (k > 14 && hypot(p[0] - from[0], p[1] - from[1]) > 0.9) || (t.actions || []).some((a) => a.player_id === pid && a.action !== "Move" && a.action !== "Hold")) return k;
        }
        return 60;
      };
      // He goes to the ground, pushed or tripped in the direction `push`.
      const down = (i, pid, push) => {
        const { fast, way } = pace(i, pid), to = fast > 1.5 ? way + 0.4 * angle(way, push) : push, tick = ticks[i].tick;
        add(pid, { kind: "fall", tick, to: 60, push: to, fast, spare: spare(i, pid), go: { way: to, far: [[0, 0], [5, 0.35 + 0.13 * fast], [9, 0.45 + 0.2 * fast]], from: 1, until: 60 } });
      };
      const gap = (i, pid) => { const p = place(i, pid), b = (ticks[clamp(i, 0, ticks.length - 1)] || {}).ball_position; return p && b ? hypot(p[0] - b[0], p[1] - b[1]) : 99; };
      const met_ = (i, pid, bounced) => ticks[i].tick - (bounced || gap(i - 1, pid) + 0.1 < gap(i, pid) ? 1 : 0);
      // Who has the ball when somebody goes for it.
      const opponent = (i, pid) => {
        let near = 2, who = null;
        for (const other of Object.keys(ticks[i].player_positions || {})) if (side(other) !== side(pid) && !official(other) && gap(i - 1, other) < near) { near = gap(i - 1, other); who = other; }
        return who;
      };
      // What the referee and the assistant of that half show: how play goes on, and for whom.
      const signals = (i, d) => {
        const t = ticks[i], at = t.player_positions, tick = t.tick, mine = d.restart_team, theirs_ = mine === "team_a" ? "team_b_0" : "team_a_0", own_ = mine && at[mine + "_0"], kind = d.restart_type;
        const spot_ = d.restart_spot || d.position || t.ball_position, on = own_ && at[theirs_] ? (at[theirs_][0] > own_[0] ? 1 : -1) : 1;        // the way that team plays
        const flag = [1, 2].map((k) => OFFICIALS + k).filter((id) => at[id]).sort((a, b) => Math.abs(at[a][0] - spot_[0]) - Math.abs(at[b][0] - spot_[0]))[0], near = flag && Math.abs(at[flag][1] - spot_[1]) < 20;
        const show = (id, after, to, way, up) => id && add(id, { kind: "signal", tick: tick + after, to, up, ...(Array.isArray(way) ? { at: way } : { way }) });
        const along = on > 0 ? 0 : Math.PI;
        if (d.card) add(OFFICIALS + 0, { kind: "card", tick: tick + 26, to: 18, card: d.card === "yellow" ? 1 : 2 });
        if (kind === "free_kick_offside") { show(OFFICIALS + 0, 5, 32, along, 1.5); if (flag) add(flag, { kind: "card", tick: tick + 2, to: 24 }); }
        else if (kind === "penalty_kick") show(OFFICIALS + 0, 4, 20, spot_, -0.25);
        else if (kind === "free_kick_foul") show(OFFICIALS + 0, 5, 16, along, 0.05);
        else if (kind === "corner_kick") { show(OFFICIALS + 0, 5, 14, spot_, 0.5); show(flag, 2, 16, spot_, -0.75); }
        else if (kind === "goal_kick") { show(OFFICIALS + 0, 5, 14, spot_, -0.1); show(flag, 2, 16, spot_, 0); }
        else if (kind === "throw_in") show(near ? flag : OFFICIALS + 0, 2, 16, along, near ? 0.7 : 0.15);
      };
      // At the whistle whoever did it, and one or two near him, say that it was nothing: arms wide, or he turns away with a wave.
      const protests = (i, d) => {
        const { player_positions: at, tick } = ticks[i], who = d.offender_id, me = at[who];
        if (!me) return;
        const mates = Object.keys(at).filter((pid) => pid !== who && side(pid) === side(who) && !keeper(pid) && hypot(at[pid][0] - me[0], at[pid][1] - me[1]) < 9).sort((a, b) => hypot(at[a][0] - me[0], at[a][1] - me[1]) - hypot(at[b][0] - me[0], at[b][1] - me[1])).slice(0, 2);
        [who, ...mates].forEach((pid, n) => {
          const dice = luck(ownNumber(pid) * 0.37, tick);
          if (n && dice > 0.55) return;
          add(pid, { kind: "protest", tick: tick + 5 + 4 * n + Math.round(3 * dice), to: 14 + Math.round(10 * dice), face: OFFICIALS + 0, turns: dice > (n ? 0.4 : 0.6) });
        });
      };
      // Whoever is recorded to stand over a dead ball until he kicks it steps back from it and runs up. For a goal kick the
      // recording leaves the ball where it went out: he brings one and puts it down.
      const runsUp = (i, pid, kick, far) => {
        const here = place(i - 1, pid), tick = ticks[i].tick, still = here && [4, 8, 12, 16, 20, 25].every((k) => { const p = place(i - k, pid); return p && hypot(p[0] - here[0], p[1] - here[1]) < 0.5; });
        const lay = (k) => (ticks[i - k] || {}).ball_position, spot = ticks[i].ball_position, near = (k) => lay(k) && hypot(lay(k)[0] - spot[0], lay(k)[1] - spot[1]);
        const early = keeper(pid) && here && near(4) > 2 && near(8) > 2 && [4, 8, 12].every((k) => { const p = place(i - k, pid); return p && hypot(p[0] - here[0], p[1] - here[1]) < 0.5; });
        const dead = [5, 9, 13, 17].every((k) => ticks[i - k] && !ticks[i - k].ball_possession);
        // A real ball that lies exactly under him has been put there, and he waits for the others.
        let waits = 0;
        if (real) while (waits < 90 && lay(waits + 1) && near(waits + 1) < 0.03 && place(i - 1 - waits, pid) && hypot(place(i - 1 - waits, pid)[0] - spot[0], place(i - 1 - waits, pid)[1] - spot[1]) < 0.15) waits++;
        if (waits < 12 && (!dead || (!early && !(still && near(1) < 0.8 && near(14) < 0.8)))) return;
        const long = far > 22 ? 2.3 : far > 12 ? 1.7 : 1.1, right = luck(man(whoOf(pid, tick), roleOf(pid), tallOf(pid, tick), lookOf(pid, tick)).own, 3) < 0.78 ? 1 : -1;
        const way = Math.atan2(kick.aim[1] - spot[1], kick.aim[0] - spot[0]) + Math.PI + right * 0.55, from = early ? -15 : -23, there = early ? -7.5 : -11.5;
        // He stands behind a real ball and not on it, as soon as he is there.
        const behind = real ? [spot[0] + 0.42 * Math.cos(way) - here[0], spot[1] + 0.42 * Math.sin(way) - here[1]] : [0, 0], came = Math.max(waits, 20), begins = real ? Math.max(from, -came) : from;
        kick.early = Math.max(26, came + 6); kick.runs = true;
        kick.go = { path: (now) => {
          const t = now - tick, by = early ? 0.45 * ease((t + 25) / 6) : 0, out = t < there ? by + (long - by) * ease((t - begins) / (there - begins)) : t < 0 ? long * (1 - ease_in((t + 7) / 7)) : 0, on = real ? 0 : 0.45 * ease(t / 4), much = ease((t + came + 5) / 5) * (1 - ease(t / 6));
          return [Math.cos(way) * out - Math.cos(way) * on + behind[0] * much, Math.sin(way) * out - Math.sin(way) * on + behind[1] * much];
        } };
        if (early) {
          const until = tick - 17, body = [here[0], here[1], 1.1];
          add(pid, { kind: "put", tick: until, to: 6 });
          holds.push({ pid, from: tick - 44, until, lays: spot, save: { kind: "block", tick: tick - 60, at: body } }); laid.push({ from: until, until: tick, at: [spot[0], spot[1], 0] });
        }
      };
      let thrower = null, held = null, struck = -99, lies = lo, free = 0;
      for (let i = lo; i < hi; i++) {
        const t = ticks[i], at = t.player_positions || {};
        // The ball lies there for a free kick or a corner: play has stopped.
        const [bx, by] = t.ball_position || [0, 0], [cx, cy] = (ticks[lies] || t).ball_position || [0, 0];
        if (t.ball_possession || hypot(bx - cx, by - cy) > 0.05 || i === hi - 1) {
          if (t.tick - ticks[lies].tick > 12) rests.push([ticks[lies].tick, t.tick]);
          lies = i;
        }
        // Somebody takes a ball that was on its way: his first touch.
        free = t.ball_possession ? free : free + 1;
        if (t.ball_possession && free) {
          const near = (pid) => hypot(at[pid][0] - bx, at[pid][1] - by);
          const who = Object.keys(at).filter((pid) => side(pid) === t.ball_possession && near(pid) < 1.6).sort((a, b) => near(a) - near(b))[0];
          // Whoever is given it for a throw-in, or stands over it for a kick, takes nothing.
          const lies_ = real && ticks[i - 1] && ticks[i - 1].ball_position && hypot(ticks[i - 1].ball_position[0] - bx, ticks[i - 1].ball_position[1] - by) < 0.02 && !(t.ball_height > 0.05);
          if (who && free > 2 && !keeper(who) && !lies_ && !(thrower && thrower.pid === who)) takes(i, who);
          free = 0;
        }
        for (const a of t.actions || []) {
          const d = a.details || {}, pid = a.player_id, tick = t.tick;
          if (d.stage) for (const { pid: who, ...act } of d.stage) add(who, { ...act });       // what the viewer has them do at a substitution
          if (d.restart_type && at[OFFICIALS + 0]) signals(i, d);
          if (d.restart_taker && thrower) thrower.pid = pid;         // another one has asked for it
          if (d.restart_type) thrower = d.restart_type === "throw_in" && d.kicker_id ? { pid: d.kicker_id, tick } : null;
          if (d.fouled_player && at[d.fouled_player]) {
            const by = at[pid] || at[d.fouled_player], me = at[d.fouled_player];
            const push = Math.atan2(me[1] - by[1], me[0] - by[0]);
            if (d.kept_his_feet) add(d.fouled_player, { kind: "stumble", tick, to: 9, push, go: { way: push, far: [[0, 0], [3, 0.4]], from: 99, until: 0 } });
            else down(i, d.fouled_player, push);
          }
          if (d.advantage === "played" && at[OFFICIALS + 0]) add(OFFICIALS + 0, { kind: "play_on", tick: tick + (d.victim ? 0 : 4), to: 16 });
          // He has remembered the card.
          if (d.cards) d.cards.forEach((c, n) => {
            // Not on the run: when he has got there.
            let tick = t.tick;
            const goes = (k) => { const p = place(i + k, OFFICIALS + 0), q = place(i + k + 2, OFFICIALS + 0); return p && q && hypot(p[0] - q[0], p[1] - q[1]) > 0.16; };
            while (tick < t.tick + 30 && goes(tick - t.tick + 3)) tick++;
            if (at[OFFICIALS + 0]) add(OFFICIALS + 0, { kind: "card", tick: tick + 5 + 22 * n, to: 18, card: c.card === "yellow" ? 1 : 2, face: c.player });
            if (at[c.player] && at[OFFICIALS + 0]) add(c.player, { kind: "protest", tick: tick + 7 + 22 * n, to: 24, face: OFFICIALS + 0 });
          });
          if (d.foul && d.offender_id && at[OFFICIALS + 0]) protests(i, d);
          if (d.brings_the_ball || d.lays_the_ball) {
            // After the whistle: a calm pass with the inside of the foot to where play goes on, and there it is rolled to its place.
            const to = (ticks[Math.min(ticks.length - 1, i + 3)] || t).ball_position, far = hypot(to[0] - bx, to[1] - by);
            if (d.brings_the_ball && far > 0.2) add(pid, { kind: "kick", tick, to: 6, aim: [bx + 4 * (to[0] - bx), by + 4 * (to[1] - by)], power: 0.35, style: "inside", off: 0, calm: true });
            else add(pid, { kind: "touch", tick, to: 5, high: 0, ...(far > 0.2 ? { goes: Math.atan2(to[1] - by, to[0] - bx) } : {}) });
          }
          if (d.knocked) {
            // Pushed off his feet, or nearly: away from the man who ran into him.
            const by = at[d.knocked_by], me = at[pid];
            const push = by && me ? Math.atan2(me[1] - by[1], me[0] - by[0]) : 0;
            const fouled = (t.actions || []).some((b) => b.details && b.details.fouled_player === pid);
            if (!fouled && d.knocked === "down") down(i, pid, push);
            else if (!fouled) add(pid, { kind: "stumble", tick, to: 9, push, go: { way: push, far: [[0, 0], [3, 0.4]], from: 99, until: 0 } });
          }
          if (d.goal_scored) {
            feast(ticks, i, d, pid, add);
          }
          if (d.shot_deflection && !keeper(pid) && at[pid]) {
            // He puts himself in the way: where the ball came past him.
            const [ax, ay] = (ticks[Math.max(0, i - 1)] || t).ball_position || t.ball_position, [mx, my] = at[pid], ex = bx - ax, ey = by - ay;
            const u = clamp(((mx - ax) * ex + (my - ay) * ey) / Math.max(0.01, ex * ex + ey * ey), 0, 1);
            const high = mix(ticks[Math.max(0, i - 1)].ball_height || 0, t.ball_height || 0, u);
            add(pid, { kind: "bar", tick: tick - 1 + u, to: 7, ball: [ax + ex * u, ay + ey * u], high });
          }
          // Where the ball was when he went for it: his foot has to get there.
          const was = (ticks[Math.max(0, i - 1)] || t).ball_position || t.ball_position;
          if (d.first_touch && at[pid] && !(acts[pid] || []).some((b) => (b.kind === "touch" || b.soft) && b.tick > tick - 3)) takes(i, pid);
          if (d.dribble_target) add(d.dribble_target, { kind: "lunge", tick, to: 7, ball: was, poke: 1 });
          // He goes past him: a body swerve to the one side first, then the ball and the man on the other.
          if (d.dribble_result === "success" && !d.first_touch && at[pid] && at[d.dribble_target]) {
            add(pid, { kind: "swerve", tick, to: 5, man: at[d.dribble_target] });
          }
          if (d.restart_type === "goal_kick" && d.position && tick - struck < 15 && shots.length && i > 2) {
            // Just past the post or over the bar: he did not know that when it was struck, and has gone for it as for any other.
            const shot = shots[shots.length - 1], goalie = Object.keys(at).find((who) => keeper(who) && side(who) !== shot.side), [, broad] = fieldOf() || [105, 68];
            const out = Math.abs(d.position[1] - broad / 2) - 3.66;
            if (goalie && out < 2 && !(acts[goalie] || []).some((x) => x.tick > struck && ["dive", "block"].includes(x.kind))) {
              const from = (ticks[Math.max(0, i - Math.round(tick - struck))] || t).ball_position, ball = crossing(ticks, i, at[goalie], goalie), wide = Math.abs(ball.reach);
              if (wide > 0.7 && wide < 4.5 && ball.high < 3.2) {
                ball.reach = Math.sign(ball.reach) * Math.min(wide, 3.2);
                const tries = leads(dive(Math.max(ball.tick, struck + 2.5), ball, from, at[goalie], "failed", true), wide, struck);
                const [hx, hy] = ball.me || at[goalie];
                tries.at = [hx + (from[0] > hx ? 0.35 : -0.35), hy + Math.sign(ball.reach) * Math.min(wide - 0.35, 2.9), clamp(ball.high, 0.11, 2.6)];
                add(goalie, tries);
              } else if (wide <= 0.7 && ball.high < 3.2) {
                // Close to him or just over his head: his hands go there, and not quite to it.
                const [hx, hy] = ball.me || at[goalie], high = clamp(ball.high - 0.25, 0.11, 2.6);
                add(goalie, { kind: "block", tick: ball.tick, to: 8, high, at: [hx + (from[0] > hx ? 0.35 : -0.35), hy + 0.8 * ball.reach, high] });
              }
            }
          }
          if (d.goalkeeper_save && at[pid]) {
            // He faces where the shot comes from until he is up again.
            const before = ticks[Math.max(0, i - 6)].ball_position || t.ball_position;
            const ball = crossing(ticks, i, at[pid], pid), wide = Math.abs(ball.reach);
            // Nobody dives before the ball is struck, and the first moment he only sees it.
            // A ball that beats him goes past his hands, not through them: he is a moment late and two hands short.
            const beats = !!d.goal_scored, near_ = beats ? clamp((2.3 - wide) / 0.8, 0, 1) : 0, when = Math.max(ball.tick, Math.min(tick, struck + 3)) + near_ * (0.5 + 1.1 * clamp((1.3 - wide) / 0.7, 0, 1));
            ball.reach -= near_ * Math.sign(ball.reach) * Math.min(0.42, 0.45 * wide);
            const save = real && !beats && i > 4 ? saves(ticks, i, pid, before, d.goalkeeper_save, struck) : wide > 0.6 ? dive(when, ball, before, at[pid], d.goalkeeper_save, d.goal_scored) : { kind: "block", tick: when, to: 8, high: ball.high };
            if (real && beats && save.kind === "dive") leads(save, wide + 0.4, struck);
            const [hx, hy] = ball.me || at[pid], toBall = before[0] > hx ? 0.35 : -0.35;
            save.at = [hx + toBall, hy + clamp(ball.reach, -3.6, 3.6), clamp(ball.high, 0.11, 2.9)];
            if (beats) save.at[2] = Math.max(0.15, save.at[2] - 0.12);
            add(pid, save);
            // The recording says where his hands stopped it (older ones only that he has it).
            const met = d.goalkeeper_save === "success" && stoppedAt(t, at[pid]);
            if (met) save.at = real ? [met[0], met[1], met[2] + 0.11] : met;
            if (save.hand) save.at = save.hand;
            if (d.goalkeeper_save === "success") held = { pid, from: met || save.hand ? tick : when, until: tick + 90, save };
          } else if (d.in_hands && at[pid]) {
            // Recorded is only that he has it now: where it was going, as near to him as his arms.
            const a = ticks[Math.max(0, i - 2)], b = ticks[Math.max(0, i - 1)], me = at[pid];
            const to = [0, 1].map((k) => 2 * b.ball_position[k] - a.ball_position[k] - me[k]), long = hypot(...to), near = Math.min(1, 0.45 / Math.max(0.01, long));
            const high = clamp(1.6 * (b.ball_height || 0) - 0.6 * (a.ball_height || 0), 0.11, 2.7);
            const met = stoppedAt(t, me);
            const save = { kind: "block", tick, to: 8, high: met ? met[2] : high, at: met || [me[0] + to[0] * near, me[1] + to[1] * near, high] };
            add(pid, save);
            held = { pid, from: tick, until: tick + 90, save };
          }
          if (a.result !== "ok" && a.action !== "Tackle") continue;
          if (d.header) {
            const high = Number.isFinite(d.contact_height) ? d.contact_height : 2.2;
            // He meets it with his forehead, and against an opponent nobody waits for it with both feet on the ground.
            const near = (other, metres) => other !== pid && side(other) !== side(pid)
              && hypot(at[other][0] - at[pid][0], at[other][1] - at[pid][1]) < metres;
            const fight = high > 1.7 && at[pid] && Object.keys(at).some((other) => near(other, 3));
            const jump = (who) => Math.max(fight ? 0.3 : 0, high - man(whoOf(who, tick), roleOf(who), tallOf(who, tick), lookOf(who, tick)).tall + 0.12);
            add(pid, { kind: "header", tick, to: 11, jump: jump(pid), ball: t.ball_position, high });
            // Whoever challenges for it goes up as well.
            if (fight) {
              for (const other of Object.keys(at)) {
                // Nobody is up again before he has landed.
                if (near(other, 2.4) && !(acts[other] || []).some((a) => a.kind === "header" && tick - a.tick < 8)) {
                  // One is a moment early, one too late, and none gets as high as the man who wins it.
                  const how = luck(ownNumber(other) * 0.37, tick), then = tick - 0.7 + 2 * how;
                  add(other, { kind: "header", tick: then, to: 11, jump: (0.55 + 0.3 * luck(ownNumber(other) * 0.61, tick)) * jump(other), beaten: true, ball: t.ball_position });
                }
              }
            }
          } else if (a.action === "Pass" || a.action === "Shoot" || a.action === "Clear") {
            // A shot has no landing point: it goes where the ball is a moment later.
            const later = ticks[Math.min(ticks.length - 1, i + 2)];
            const aim = d.landing_pos || (later.tick <= tick + 3 && later.ball_position) || null;
            const far = aim && at[pid] ? hypot(aim[0] - at[pid][0], aim[1] - at[pid][1]) : 30;
            if (thrower && thrower.pid !== pid) thrower = null;       // somebody else took it
            if (thrower && thrower.pid === pid) {
              add(pid, { kind: "throw", tick, to: 5, aim });
              throws.push({ pid, from: Math.max(thrower.tick + 1, tick - 9), tick, aim, ...(real ? given(i, thrower.tick) : NONE) });
              thrower = null;
            } else if (held && held.pid === pid && far < 30) {
              add(pid, { kind: "hurl", tick, to: 6, aim, rolls: ((ticks[Math.min(ticks.length - 1, i + 2)] || t).ball_height || 0) < 0.7 });      // the keeper throws or rolls it out
              held.until = tick; held.hurl = tick;
            } else {
              const kick = { kind: "kick", tick, to: 6, aim, goal: a.action === "Shoot", power: a.action === "Pass" ? clamp(far / 28, 0.35, 1) : 1, style: "inside", off: 0 };
              const { fast, way } = pace(i, pid), on = place(i + 4, pid), here = at[pid];
              Object.assign(kick, technique(i, a, far, fast > 1.2 && aim ? angle(way, Math.atan2(aim[1] - here[1], aim[0] - here[0])) : 0, fast, pid));
              // Out of a run nobody stands still at once: his swing carries him on a step.
              if (fast > 2 && on && here && hypot(on[0] - here[0], on[1] - here[1]) < 0.16 * fast) {
                kick.go = { way, far: [[-1, 0], [1, 0.12 * fast], [4, 0.22 * fast]], from: 99, until: 0 };
              }
              if (!kick.go && !held) runsUp(i, pid, kick, far);
              add(pid, kick);
              if (held && held.pid === pid) { held.until = tick; held.punt = tick; }
            }
            if (a.action === "Shoot") { struck = tick; shots.push({ tick, side: side(pid) }); }
          } else if (a.action === "Tackle") {
            const me = at[pid], far = me ? hypot(was[0] - me[0], was[1] - me[1]) : 0, { fast } = pace(i, pid);
            // A ball that bounces off him was met a moment before it is written down.
            const met = met_(i, pid, a.result === "blocked"), man_ = opponent(i, pid);
            // Whether he comes from the front, or from the side or behind: there he slides, if he has to. In front he stays on his feet.
            const run_ = man_ && pace(i, man_), front = run_ && run_.fast > 1 && me ? Math.cos(angle(run_.way, Math.atan2(me[1] - at[man_][1], me[0] - at[man_][0]))) : 0;
            const high = ticks[Math.max(0, i - 1)].ball_height || 0;
            // He slides when he comes at speed and the ball is too far for a step, and only if he need not run on with it.
            const later = place(i + 14, pid), next = ticks[Math.min(ticks.length - 1, i + 8)], mate = place(i + 8, pid);
            const stays = me && later && hypot(later[0] - me[0], later[1] - me[1]) < 6
              && !(next.ball_possession === side(pid) && hypot(next.ball_position[0] - mate[0], next.ball_position[1] - mate[1]) < 0.7);
            if (!d.push && stays && (a.result === "foul" ? fast > 1.5 : fast > 3.4 && far > 1 && front < 0.45)) {
              // On his hip he slides on over the grass, the further the faster he came.
              const reach_ = Math.max(0, Math.min(far, 2.4) - 0.95), on_ = clamp(fast * fast / 14, 0.25, 1.5);
              add(pid, { kind: "slide", tick, to: 13, ball: was, go: { way: Math.atan2(was[1] - me[1], was[0] - me[0]), far: [[-3, 0], [0, reach_], [2.5, reach_ + 0.62 * on_], [6.5, reach_ + on_]], from: -0.5, until: 9 } });
            } else if (d.push) add(pid, { kind: "shove", tick, to: 7, ball: was });
            else if (high > 0.9) add(pid, { kind: "touch", tick: met, to: 5, ...taken_(i, pid), high });
            else add(pid, { kind: "lunge", tick: met, to: 7, ball: was, wins: ["controlled", "blocked"].includes(a.result), poke: front > 0.45 && far < 1.25 ? 0 : 1 });
            // Whoever loses the ball at a run does not stop dead: his feet are held up, he goes on over them and catches himself.
            const run = run_ && run_.fast, hurt = man_ && (acts[man_] || []).some((b) => (b.kind === "fall" || b.kind === "stumble") && Math.abs(b.tick - tick) < 12);
            if (["ok", "controlled"].includes(a.result) && run > 2.2 && !hurt && !d.push && high < 0.6) {
              add(man_, { kind: "stumble", tick: tick + 0.5, to: 9, push: run_.way, much: clamp(run / 7, 0.4, 0.95), go: { way: run_.way, far: [[0, 0], [3, 0.05 * run], [7, 0.08 * run]], from: 99, until: 0 } });
            }
          }
        }
        if (held) {
          if (t.ball_possession && t.ball_possession !== side(held.pid)) held.until = Math.min(held.until, t.tick - 1);
          if (t.tick >= held.until || i === hi - 1) { if (held.until > held.from + 2) holds.push(held); held = null; }
        }
      }
      for (const pid in acts) acts[pid] = single(acts[pid]);
      taps = {}; leans = {}; bends = {};
      if (real) { contacts(ticks); touches(ticks); }
      // Whoever is in the middle of something goes on with it: it stays the same thing.
      for (const pid in acts) if (was[pid]) acts[pid] = acts[pid].map((a) => was[pid].find((b) => b.kind === a.kind && b.tick === a.tick) || a);
    }

    // Where between tick i - 1 and tick i a ball that somebody touched there changed its way: `u` from 0 to 1, and the place.
    // `high` is how high it was then, if the recording says so.
    function corner(ticks, i, high, man) {
      const [a, b, c, d] = [-2, -1, 0, 1].map((n) => ticks[i + n]), z = (t) => t.ball_height || 0, here = [...c.ball_position, z(c)];
      if (!a || !b || !d || c.tick - b.tick !== 1 || (high !== undefined && Math.abs(high - z(c)) < 0.025)) return { u: 1, at: here };
      if ((b.actions || []).some((x) => ["Pass", "Shoot", "Clear"].includes(x.action || (x.details || {}).action))) {
        // It has only just been kicked, so nobody knows how it came: it is where, on the way it goes then, it was nearest to him.
        const goes = [0, 1].map((n) => d.ball_position[n] - c.ball_position[n]), long = goes[0] ** 2 + goes[1] ** 2;
        const back = !man || long < 0.01 ? 0 : clamp(((c.ball_position[0] - man[0]) * goes[0] + (c.ball_position[1] - man[1]) * goes[1]) / long, 0, 0.9), at = c.ball_position.slice(0, 2).map((v, n) => v - goes[n] * back);
        return { u: 1 - back, at: [...at, mix(z(c), z(b), back)] };
      }
      if (high !== undefined && Math.abs(high - z(b)) < 0.025) return { u: 0, at: [...b.ball_position, z(b)] };
      const came = [0, 1].map((n) => b.ball_position[n] - a.ball_position[n]), goes = [0, 1].map((n) => d.ball_position[n] - c.ball_position[n]), dv = came.map((v, n) => v - goes[n]), much = dv[0] ** 2 + dv[1] ** 2;
      // It lay still, or was put down somewhere else: then it was touched where it had been.
      if (much < 0.01 || hypot(...came) > 6 || hypot(...goes) > 6) return hypot(...came) < 0.05 && hypot(c.ball_position[0] - b.ball_position[0], c.ball_position[1] - b.ball_position[1]) > 0.3 ? { u: 0, at: [...b.ball_position, z(b)] } : { u: 1, at: here };
      const u = clamp(((c.ball_position[0] - goes[0] - b.ball_position[0]) * dv[0] + (c.ball_position[1] - goes[1] - b.ball_position[1]) * dv[1]) / much, 0, 1);
      const one = came.map((v, n) => b.ball_position[n] + v * u), two = goes.map((v, n) => c.ball_position[n] - v * (1 - u)), fits = hypot(one[0] - two[0], one[1] - two[1]) < 0.5;
      const up = z(b) - z(a) - 0.049, at = one.map((v, n) => (fits ? (v + two[n]) / 2 : mix(b.ball_position[n], c.ball_position[n], u)));
      return { u, at: [...at, high !== undefined ? high : fits ? clamp(z(b) + up * u - 0.049 * u * u, 0, Math.max(z(b), z(c)) + 0.05) : mix(z(b), z(c), u)] };
    }

    // Every contact with the ball that the recording knows: when, where, and with which part of the body. The movement that goes
    // with it is timed to it, and at that moment the part is at the ball: what nobody touches does not change its way.
    function contacts(ticks) {
      const KINDS = { deflect: ["bar", "block", "dive", "touch", "lunge"], head: ["header"], kick: ["kick", "hurl"], pick: ["touch", "header", "lunge", "slide", "bar", "block"], tackle: ["lunge", "slide", "bar"], save: ["dive", "block"] };
      for (let i = Math.max(2, lo); i < Math.min(hi, ticks.length - 1); i++) for (const a of ticks[i].actions || []) {
        const d = a.details || {}, pid = a.player_id, high = Number.isFinite(d.contact_height) ? d.contact_height : undefined;
        if (!acts[pid] && !d.shot_deflection && !d.ball_pickup) continue;
        const brings = !!d.brings_the_ball, plays = brings || (["Pass", "Shoot", "Clear"].includes(a.action || d.action) && (a.result || d.result) === "ok");
        const what = d.shot_deflection ? "deflect" : plays ? (d.header ? "head" : "kick") : d.lays_the_ball || (d.ball_pickup === "success" && !d.in_hands) ? "pick" : (a.action || d.action) === "Tackle" && ["controlled", "blocked", "ok"].includes(a.result || d.result) ? "tackle" : ["blocked", "success"].includes(d.goalkeeper_save) || (d.in_hands && keeper(pid)) ? "save" : null;
        const thrown = (acts[pid] || []).find((b) => b.kind === "throw" && b.tick === ticks[i].tick);
        if (thrown) Object.assign(thrown, { met: [...ticks[i].ball_position, (ticks[i].ball_height || 0) + 0.11], part: "hands" });
        if (!what || thrown) continue;
        const him = (ticks[i].player_positions || {})[pid], { u, at } = (plays || d.lays_the_ball) && high === undefined ? { u: 1, at: [...ticks[i].ball_position, ticks[i].ball_height || 0] } : corner(ticks, i, high, him), tick = ticks[i].tick - 1 + u;
        if (u > 0.04 && u < 0.96) bends[i] = { u, at };
        const list = (acts[pid] || []).filter((b) => KINDS[what].includes(b.kind) && !b.beaten && Math.abs(b.tick - tick) < 1.7).sort((x, y) => Math.abs(x.tick - tick) - Math.abs(y.tick - tick)), part = d.part || (what === "save" ? "hand" : d.header ? "head" : plays || what === "tackle" ? "foot" : high !== undefined || what === "deflect" ? partAt(at[2]) : "foot");
        let act = list[0];
        if (act && act.met) continue;
        if (!act) { act = { kind: "brush", to: 3 }; (acts[pid] = acts[pid] || []).push(act); }
        Object.assign(act, { tick, met: at, part });
        if (act.kind === "header") act.ball = at;
        if (act.kind === "bar") { act.ball = at; act.high = at[2]; }
        if (act.kind === "touch") { act.meet = at; act.high = at[2]; }
      }
    }
    const partAt = (z) => (z < 0.42 ? "foot" : z < 0.85 ? "thigh" : z < 1.4 ? "chest" : "head");

    // One movement at a time: what the recording writes down within a moment as two things is one for the body.
    // At which moment before the contact the leg that plays the ball is to be where in its stride.
    const PLANS = { kick: [-1.7, 0.5], touch: [-0.4, 0.9], lunge: [-0.4, 0.9] };
    const HITS = { kick: 1, header: 1, throw: 1 };
    function single(list) {
      return list.filter((a) => !list.some((b) => b !== a && (
        (a.kind === "touch" || a.kind === "lunge") && ((HITS[b.kind] && !b.beaten && b.tick >= a.tick && b.tick - a.tick <= 2) || (b.kind === "slide" && b.tick - a.tick <= 3 && a.tick - b.tick < 12))
        || (a.kind === "lunge" && b.kind === "lunge" && Math.abs(b.tick - a.tick) <= 2 && (b.wins ? 1 : 0) + b.tick / 1e6 + (list.indexOf(b) < list.indexOf(a) ? 1e-9 : 0) > (a.wins ? 1 : 0) + a.tick / 1e6)
        // What the recording says of a man who is pushed goes before what is made of it here.
        || (a.much && (b.kind === "fall" || (b.kind === "stumble" && !b.much)) && Math.abs(b.tick - a.tick) < 12)
        || (a.beaten && a.kind === "header" && b.kind === "header" && !b.beaten && Math.abs(b.tick - a.tick) < 9))));
    }

    // What each man does around now. A whole match has thousands of actions: they are picked out once in two seconds.
    const NONE = [];
    let around = { spent: [{}, {}], worst: new Set(), taps: {}, leans: {}, mets: {}, from: 0, to: 0, acts: {} };
    const cut = (all, when, from, to) => { const out = {}; for (const pid in all) { const l = all[pid].filter((a) => when(a) > from - 14 && when(a) < to + 14); if (l.length) out[pid] = l; } return out; };
    function pick(now) {
      if (around.of === acts && around.many === count && now >= around.from && now < around.to) return;
      const from = Math.floor(now / 20) * 20, to = from + 20, near = {};
      for (const pid in acts) {
        const l = acts[pid].filter((a) => a.tick < to + (a.early || 12) && Math.max(a.tick + 12, a.tick + a.to) > from);
        if (l.length) near[pid] = l;
      }
      around = { from, to, thrower: real ? throws.find((t) => t.tick > from && t.from - 6 < to) : null, of: acts, many: count, acts: near, taps: cut(taps, (a) => a.tick, from, to), leans: cut(leans, (a) => a[0], from, to), spent: [around.to === from && around.many === count && around.of === acts ? around.spent[1] : spent(from), spent(to)] };
      around.kicks = [];
      for (const pid in around.acts) for (const a of around.acts[pid]) if (a.kind === "kick" && a.tick > from - 8 && a.tick < to) around.kicks.push({ tick: a.tick, pid });
      around.kicks.sort((a, b) => a.tick - b.tick);
      // Everybody's contacts with the ball in these two seconds, all that most pictures need to know: mostly there are none.
      around.mets = {};
      if (real) for (const all of [around.acts, around.taps]) for (const pid in all) for (const a of all[pid]) if (a.met && a.tick > from - 6 && a.tick < to + 6) (around.mets[pid] = around.mets[pid] || []).push(a);
      const now_ = around.spent[0], most = Object.keys(now_).filter((pid) => !official(pid) && !keeper(pid)).sort((a, b) => now_[b] - now_[a]);
      around.worst = new Set(["team_a", "team_b"].flatMap((team) => most.filter((pid) => pid.startsWith(team)).slice(0, 2)));
    }

    // How much the last half minute has taken out of everybody, 0 to 1: hard running does, the more the longer the match goes on.
    function spent(tick) {
      const at = clamp(Math.round(placeOf(source, tick)), 0, source.length - 1), out = {};
      for (let k = 0; k < 30; k++) {
        const a = source[at - 10 * k - 10], b = source[at - 10 * k];
        if (!a || !b || !a.player_positions) break;
        for (const pid in b.player_positions) {
          const p = a.player_positions[pid], q = b.player_positions[pid], v = p ? hypot(p[0] - q[0], p[1] - q[1]) : 0;
          if (v > 3.5 && v < 11) out[pid] = (out[pid] || 0) + (v / 7) ** 3 * (1 - k / 32);
        }
      }
      const late = 0.75 + 0.5 * clamp(at / 9000, 0, 1);
      for (const pid in out) out[pid] = clamp((out[pid] * late - 1.5) / 6, 0, 1);
      return out;
    }
    const winded = (pid, now) => mix(around.spent[0][pid] || 0, around.spent[1][pid] || 0, clamp((now - around.from) / 20, 0, 1));

    // How far a man has run `t` ticks after he set off, at `fast` metres a tick, when he stops after `far` metres; `soft` metres before he slows down.
    function covered(t, fast, far, soft) {
      const s = fast * (t < 5 ? Math.max(0, t) ** 2 / 10 : t - 2.5), brake = Math.max(0, far - soft);
      return s <= brake ? s : far - (far - brake) * Math.exp(-(s - brake) / Math.max(0.01, far - brake));
    }

    // After a goal play stands still in the recording until the kick-off. The scorer runs off to the side, his team-mates
    // run to him, and the others walk back with their hands on their hips.
    function feast(ticks, i, d, keeper_, add) {
      const t = ticks[i], at = t.player_positions, scorer = d.scored_by, team = d.goal_scored, side = (pid) => String(pid).slice(0, 6), tick = t.tick;
      let cut = i + 1;
      const jumps = (n) => Object.keys(at).filter((pid) => { const a = ticks[n].player_positions[pid], b = ticks[n + 1].player_positions[pid]; return a && b && hypot(a[0] - b[0], a[1] - b[1]) > 1.4; }).length;
      while (cut < Math.min(ticks.length - 1, i + 60) && jumps(cut) < 3) cut++;
      const last = ticks[Math.min(cut, ticks.length - 1)].tick + 0.999, home = at[team + "_0"], goal = home && home[0] > (at[scorer] || home)[0] ? -1 : 1;
      // Not into the men around him, and away from the goal: to the side he is on already.
      const from = at[scorer], middle = t.ball_position[1], out = from && Math.abs(from[1] - middle) > 0.6 ? Math.sign(from[1] - middle) : tick % 2 ? 1 : -1;
      const style = (tick + Number(String(scorer).split("_")[2] || 0)) % 3, far = 9, way = Math.atan2(out * 0.92, -0.38 * goal * (from && Math.abs(from[0] - t.ball_position[0]) < 12 ? 1 : -1));
      const end = from && [from[0] + far * Math.cos(way), from[1] + far * Math.sin(way)];
      const run = (start, way_, fast, length, soft) => (now) => { const s = covered(now - tick - start, fast, length, soft); return [Math.cos(way_) * s, Math.sin(way_) * s]; };
      const mates = Object.keys(at).filter((pid) => !official(pid) && side(pid) === team && pid !== scorer && !keeper(pid))
        .sort((a, b) => (end ? hypot(at[a][0] - end[0], at[a][1] - end[1]) - hypot(at[b][0] - end[0], at[b][1] - end[1]) : 0));
      // Who is too far away to get there before the picture changes runs up with those near him, two or three side by side.
      const time = last - tick, meet = Math.max(8, time - 6), late = mates.filter((pid) => end && hypot(at[pid][0] - end[0], at[pid][1] - end[1]) > 0.86 * (time - 7) + 6), packs = {};
      // They meet around the middle between them, each on the side he comes from, while all of them run towards him:
      // as fast as the one with the longest way can, and nobody faster than a man runs.
      const together = (pack) => {
        const mean = (n) => pack.reduce((sum, pid) => sum + at[pid][n], 0) / pack.length, mx = mean(0), my = mean(1), dir = Math.atan2(end[1] - my, end[0] - mx), c = Math.cos(dir), s = Math.sin(dir);
        const across = (pid) => -s * (at[pid][0] - mx) + c * (at[pid][1] - my), row = [...pack].sort((a, b) => across(a) - across(b));
        const ways = row.map((pid, n) => { const off = 1.1 * (n - (row.length - 1) / 2); return { pid, dir, along: c * (mx - at[pid][0]) + s * (my - at[pid][1]), aside: off - across(pid) }; });
        const pace = Math.min(0.62, ...ways.map((w) => Math.sqrt(Math.max(0, 0.72 - (1.5 * w.aside / meet) ** 2)) - 1.5 * Math.max(0, w.along) / meet));
        return ways.map((w) => ({ ...w, pace }));
      };
      while (late.length) {
        const first = late.shift(), gap = (pid) => hypot(at[pid][0] - at[first][0], at[pid][1] - at[first][1]), near = [...late].sort((a, b) => gap(a) - gap(b));
        const ways = [2, 1, 0].map((n) => together([first, ...near.slice(0, n)])).find((w) => w[0].pace > 0.36 || w.length === 1);
        for (const w of ways) { packs[w.pid] = w; if (w.pid !== first) late.splice(late.indexOf(w.pid), 1); }
      }
      for (const pid of Object.keys(at)) {
        if (official(pid)) continue;
        const own = pid.charCodeAt(pid.length - 1), here = at[pid];
        if (packs[pid]) {
          const { dir, along, aside, pace } = packs[pid], c = Math.cos(dir), s = Math.sin(dir), start = 2 + own % 2, path = (now) => {
            const u = clamp((now - tick - start) / meet, 0, 1), much = u * u * (3 - 2 * u), ahead = along * much + covered(now - tick - start, pace, 90, 1.2);
            return [ahead * c - aside * much * s, ahead * s + aside * much * c];
          };
          add(pid, { kind: "joy", tick: tick + start, to: time - start, style: own % 3 ? 0 : 2, go: { path, from: 0 } });
        } else if (keeper(pid) && side(pid) === team) {
          // Nobody is near him: he raises his arms where he is, and comes a few steps out.
          add(pid, { kind: "joy", tick: tick + 3, to: time - 3, style: 0, go: { path: run(6, Math.atan2(0.1, goal), 0.14, 2.2, 1), from: 0 } });
        } else if (side(pid) !== team) {
          // Head down, back to the middle; the keeper first gets up.
          const start = pid === keeper_ ? 27 : 7 + own % 6;
          add(pid, { kind: "gloom", tick: tick + start - 3, to: last - tick - start + 3, hips: own % 3 !== 0,
                     go: pid === keeper_ ? null : { path: run(start, Math.atan2((own % 5 - 2) * 0.25, -goal), 0.10, 6, 1), from: 0 } });
        } else if (pid === scorer) {
          add(pid, { kind: "joy", tick: tick + 1, to: last - tick - 1, style, scorer: true, go: { path: run(2, way, 0.66, far, style === 1 ? 3.2 : 1.6), from: 0 } });
        } else {
          const n = mates.indexOf(pid), ring = way + Math.PI + (n % 2 ? 1 : -1) * Math.ceil(n / 2) * 0.75, start = 2 + own % 4;
          const goal_ = end && n >= 0 ? [end[0] + 0.62 * Math.cos(ring), end[1] + 0.62 * Math.sin(ring)] : null;
          const metres = goal_ ? hypot(goal_[0] - here[0], goal_[1] - here[1]) : 99, near = goal_ !== null;
          // As fast as he has to, to be with him before the picture changes.
          const pace_ = clamp(metres / Math.max(8, last - tick - start - 9), 0.5, 0.86);
          const to = near ? Math.atan2(goal_[1] - here[1], goal_[0] - here[0]) : Math.atan2(0.2, goal);
          add(pid, { kind: "joy", tick: tick + start, to: last - tick - start, style: (own + 1) % 3, end: near && end, go: { path: run(start, to, near ? pace_ : 0.3, near ? metres : 9, 1.2), from: 0 } });
        }
      }
    }

    // A dive for a ball that passes him `ball.reach` metres to the side: a few quick steps if it is too far for a jump.
    function dive(when, ball, aim, me, result, goal) {
      const wide = Math.abs(ball.reach), way = Math.sign(ball.reach), over = clamp(Math.atan2(wide, Math.max(0.25, ball.high)), 0.35, 1.42);
      const steps = clamp(wide - 2.2 * Math.sin(over), 0, 1.3), jump = HIP_STANDING * Math.sin(over);
      // With the ball in his arms he takes his time, after a parry he has to be up again at once.
      const quick = result === "success" ? 1.1 : goal ? 1 : 1.35, to = 3.5 + (goal ? 21 : 17) / quick;
      return { kind: "dive", tick: when, to, way, aim, wide, high: ball.high, over, quick, beaten: !!goal, caught: result === "success",
               go: { way: way * Math.PI / 2, far: [[-7, 0], [-3, steps], [0, steps + jump], [3.5, steps + jump + 0.35], [6, steps + jump + 0.5]], from: -7, until: to - 5 } };
    }

    // How long before he gets there he sets off, in ticks: 1.7 m take him 0.3 s, and stretched out in the air he is after 0.7 s.
    // But not before the ball is struck.
    function leads(save, metres, struck) {
      const T = metres < 0.85 ? 1.6 : metres < 1.7 ? mix(1.6, 3, (metres - 0.85) / 0.85) : mix(3, 7, clamp((metres - 1.7) / 0.9, 0, 1));
      save.lead = clamp(Math.min(T, save.tick - struck - 0.8), 1.6, 7);
      save.go.far = save.go.far.map(([t, v]) => [t < 0 ? t * save.lead / 3 : t, v]);
      if (save.go.from < 0) save.go.from *= save.lead / 3;
      return save;
    }
    // The recording has the place where a hand is at the ball. He gets there standing if he can, or if he is on his way
    // again at once, and else he dives for it from where he is three tenths of a second before.
    function saves(ticks, i, pid, aim, result, struck) {
      const met = result === "blocked" ? corner(ticks, i) : { u: 1, at: [...ticks[i].ball_position, ticks[i].ball_height || 0] }, hand = [met.at[0], met.at[1], met.at[2] + 0.11], when = ticks[i].tick - 1 + met.u;
      const him = (k) => ((ticks[clamp(k, 0, ticks.length - 1)] || {}).player_positions || {})[pid] || ticks[i].player_positions[pid], me = him(i), far = hypot(hand[0] - me[0], hand[1] - me[1]), then = him(i + 6);
      let soon = hypot(then[0] - me[0], then[1] - me[1]) > 0.9 && result === "success";
      for (let k = i + 1; k < Math.min(i + 16, ticks.length); k++) if ((ticks[k].actions || []).some((a) => a.player_id === pid && ["Pass", "Clear"].includes(a.action || (a.details || {}).action))) soon = true;
      if (far < 0.85 || (soon && far < 1.3)) return { kind: "block", tick: when, to: 8, high: met.at[2], at: hand, hand };
      const from = him(i - 3), dx = hand[0] - from[0], dy = hand[1] - from[1], to = Math.atan2(aim[1] - from[1], aim[0] - from[0]), side = dy * Math.cos(to) - dx * Math.sin(to), save = dive(when, { reach: side, high: Math.max(0.1, met.at[2]) }, aim, me, result, null);
      const goes = Math.max(0.1, hypot(dx, dy) - 0.9 * Math.sin(save.over));
      save.way = Math.sign(side) || 1; save.hand = hand;
      Object.assign(save.go, { way: Math.atan2(dy, dx), from: -3, far: [[-3, 0], [0, goes], [3.5, goes + 0.3], [6, goes + 0.4]] });
      return leads(save, far, struck);
    }

    // When the ball was next to the keeper, how far to the side of him and how high. Tick `i` is the one in which
    // it was held or went in, so the last free flight before it is followed to him.
    function crossing(ticks, i, me, pid) {
      const his = (n) => (ticks[n].player_positions || {})[pid] || me;       // he has moved since
      const t = ticks[i], a = ticks[i - 2], b = ticks[i - 1];
      if (!a || !b || !a.ball_position || !b.ball_position) return { tick: t.tick, reach: t.ball_position[1] - me[1], high: t.ball_height || 0 };
      const at = (n) => [...ticks[n].ball_position, ticks[n].ball_height || 0];
      for (let n = i - 1; n > Math.max(1, i - 8); n--) {
        const [from, to] = [at(n - 1), at(n)], dx = to[0] - from[0], me_ = his(n);
        if (Math.abs(dx) < 0.25) break;                // it lies there, or is played across the goal
        const f = (me_[0] - from[0]) / dx;
        if (f < 0) continue;                           // it had passed him by then
        const past = Math.min(f, 2);
        return { tick: ticks[n - 1].tick + past, reach: mix(from[1], to[1], past) - me_[1], me: me_, high: Math.max(0.1, mix(from[2], to[2], past)) };
      }
      return { tick: b.tick, reach: at(i - 1)[1] - me[1], high: at(i - 1)[2] };
    }

    // Weights of the eight ticks around a moment for the place, the speed and the acceleration there. Even the
    // acceleration runs without a step from tick to tick, or he would tremble ten times a second.
    function weights(f) {
      const spline = [[(1 - f) ** 3 / 6, (3 * f ** 3 - 6 * f * f + 4) / 6, (-3 * f ** 3 + 3 * f * f + 3 * f + 1) / 6, f ** 3 / 6],
                      [-((1 - f) ** 2) / 2, (3 * f * f - 4 * f) / 2, (-3 * f * f + 2 * f + 1) / 2, f * f / 2], [1 - f, 3 * f - 2, 1 - 3 * f, f]];
      // How he speeds up is taken a tick ahead: the body leans into it before the feet follow.
      return spline.map((row, kind) => {
        const out = new Array(8).fill(0), soft = kind === 2 ? [0, 0, 4, 8, 4] : [1, 4, 6, 4, 1];
        row.forEach((v, k) => soft.forEach((w, n) => { out[k + n] += v * w / 16; }));
        return out;
      });
    }

    // Where a man is drawn at a tick. Who walks far from the ball is recorded with a stop or a turn every few steps: he is
    // drawn on the calm path between them, at most half a metre away. At a run and near the ball he is where he was recorded.
    const AROUND = 10, BELL = Array.from({ length: 2 * AROUND + 1 }, (_, k) => Math.exp(-(((k - AROUND) / 4.5) ** 2) / 2));
    let calm = {};
    const put_ = (ticks, i, pid) => { const t = ticks[i]; return t && t.player_positions && t.player_positions[pid]; };
    // How calm he may be drawn at tick `i`, 0 to 1, from how fast he goes around it and how near the ball is.
    function ease_(ticks, i, pid, of) {
      if (of.may[i] !== undefined) return of.may[i];
      const here = put_(ticks, i, pid), ball = ticks[i] && ticks[i].ball_position;
      let fast = 0, near = 99;
      if (!here || !ball) return 0;
      for (let k = i - AROUND - 4; k < i + AROUND + 4; k++) {
        const a = put_(ticks, k, pid), b = put_(ticks, k + 1, pid), at = ticks[k] && ticks[k].ball_position;
        if (!a || !b) return (of.may[i] = 0);
        const far = hypot(a[0] - b[0], a[1] - b[1]) * rate;
        if (far > 14) return (of.may[i] = 0);
        if (Math.abs(k - i) < 7) fast = Math.max(fast, far);
        if (at && Math.abs(k - i) < 7) near = Math.min(near, hypot(a[0] - at[0], a[1] - at[1]));
      }
      return (of.may[i] = clamp((4 - fast) / 1.6, 0, 1) * clamp((near - (keeper(pid) ? 14 : 3)) / 4, 0, 1));
    }
    function place_(ticks, i, pid) {
      const here = put_(ticks, i, pid);
      if (!here) return here;
      const of = calm[pid] || (calm[pid] = { may: {}, at: {} });
      if (of.at[i]) return of.at[i];
      let much = 0, all = 0, x = 0, y = 0;
      for (let k = -AROUND; k <= AROUND; k++) {
        const w = BELL[k + AROUND], p = put_(ticks, i + k, pid);
        all += w; much += w * (p ? ease_(ticks, i + k, pid, of) : 0); x += w * (p || here)[0]; y += w * (p || here)[1];
      }
      much *= 1 / all * (ease_(ticks, i, pid, of) > 0 ? 1 : 0);
      const dx = x / all - here[0], dy = y / all - here[1], far = hypot(dx, dy), most = much / (1 + (far / 0.6) ** 2) ** 0.5;
      return (of.at[i] = much > 0 ? [here[0] + dx * most, here[1] + dy * most] : here);
    }

    // Position, speed and acceleration of a man between ticks[idx] and the next one.
    function spot(ticks, idx, by, pid) {
      const at = (i) => place_(ticks, i, pid);
      const near = (a, b) => a && b && hypot(a[0] - b[0], a[1] - b[1]) < 1.4;
      const path = new Array(8), here = at(idx);
      path[3] = here;
      // Placed somewhere else he jumps: the path ends there.
      for (let k = 4; k < 8; k++) { const p = at(idx + k - 3); path[k] = near(p, path[k - 1]) ? p : path[k - 1]; }
      for (let k = 2; k >= 0; k--) { const p = at(idx + k - 3); path[k] = near(p, path[k + 1]) ? p : path[k + 1]; }
      const sum = (w, axis) => { let v = 0; for (let k = 0; k < 8; k++) v += w[k] * path[k][axis]; return v; };
      // Which way he will be going half a second later.
      const p = put_(ticks, idx + 4, pid), q = put_(ticks, idx + 7, pid), will = p && q && hypot(q[0] - p[0], q[1] - p[1]) < 3.4 ? [(q[0] - p[0]) * rate / 3, (q[1] - p[1]) * rate / 3] : [0, 0];
      return { idx, will, x: sum(by[0], 0), y: sum(by[0], 1), vx: sum(by[1], 0) * rate, vy: sum(by[1], 1) * rate, ax: sum(by[2], 0) * rate * rate, ay: sum(by[2], 1) * rate * rate };
    }

    // Where the recording has the ball at a moment.
    function rolls(time) {
      const t = clamp(placeOf(source, time), 0, source.length - 1.001), i = Math.floor(t), a = source[i], b = source[i + 1];
      return [0, 1].map((n) => mix(a.ball_position[n], b.ball_position[n], t - i)).concat(mix(a.ball_height || 0, b.ball_height || 0, t - i));
    }

    // The same for a man, or null when he is not on the pitch.
    function at_(pid, time) {
      const t = placeOf(source, time), idx = clamp(Math.floor(t), 0, source.length - 2);
      return place_(source, idx, pid) ? spot(source, idx, weights(clamp(t - idx, 0, 1)), pid) : null;
    }

    // A man who slides or lies on the grass is drawn where he lies, and one who celebrates where he runs to, though the recording
    // has him somewhere else. Afterwards he makes up for it a little every step.
    function drift(pid, now, m, hasBall) {
      const st = state[pid], rec = [m.x, m.y], mine = around.acts[pid];
      let act = undefined;
      if (mine) for (const a of mine) if (a.go && now > a.tick - (a.early || 8) && now < a.tick + a.to && (!act || a.tick > act.tick)) act = a;
      const passed = st ? now - st.now : -1, fresh = passed < -0.01 || passed > 6 || hypot(rec[0] - st.rec[0], rec[1] - st.rec[1]) > 1.2 * passed + 1;
      let off = st && !fresh ? st.off.slice() : [0, 0];
      const old = off.slice(), go = act && act.go, at = act ? now - act.tick : 0;
      if (go && go.path) off = go.path(now);
      else if (go) {
        const far = (t) => curve(go.far, t), more = far(at) - (fresh ? 0 : far(at - passed));
        if (!fresh && at > go.from && at < go.until) off = off.map((v, k) => v - (rec[k] - st.rec[k]));
        off = [off[0] + more * Math.cos(go.way), off[1] + more * Math.sin(go.way)];
      }
      if (!fresh && passed > 0 && !(go && (go.path || (at > go.far[0][0] && at < Math.max(go.until, go.far[go.far.length - 1][0]))))) {
        const long = hypot(...off), going = hypot(m.vx, m.vy);
        // What he stood away from his place he makes up for on his way, not with a hop.
        const less = Math.min(long, passed / rate * (st.stood ? 0.05 + 0.7 * going : Math.min(clamp(8 - going, 1, 2.6), 0.4 + 3 * long)));
        if (long > 0) off = off.map((v) => v * (1 - less / long));
      }
      // Who stands does not shuffle after every hand's breadth that he is recorded to move.
      const slow = hypot(m.vx, m.vy);
      let pin = st && !fresh && !go && !hasBall ? st.pin : null;
      // He sets off when the next moments take him away, not when he is half a metre behind already.
      const leaves = (from) => [2, 4].some((k) => { const p = place_(source, m.idx + k, pid); return p && hypot(p[0] - from[0], p[1] - from[1]) > 0.45; });
      if (pin && (slow > 0.9 || hypot(rec[0] - pin[0], rec[1] - pin[1]) > 0.45 || leaves(pin))) pin = null;
      else if (!pin && st && !fresh && !go && !hasBall && slow < 0.3 && st.speed < 0.4 && hypot(...old) < 0.12 && !leaves(rec)) pin = [rec[0] + old[0], rec[1] + old[1]];
      if (pin) off = [pin[0] - rec[0], pin[1] - rec[1]];
      m.pin = pin; m.stood = !!pin || (!!st && !fresh && !go && st.stood && hypot(...off) > 0.02);
      const long = hypot(...off);
      if (long > 5 && !(go && go.path)) off = off.map((v) => v * 5 / long);
      m.pull = [0, 0];
      if (!fresh && passed > 0) {
        m.pull = off.map((v, k) => (v - old[k]) / passed * rate);
        for (const [k, a, v] of [[0, "ax", "vx"], [1, "ay", "vy"]]) { m[a] += clamp((m.pull[k] - st.pull[k]) / passed * rate, -3, 3) + (go ? clamp((m.pull[k] - st.pull[k]) / passed * rate, -5, 5) : 0); m[v] += m.pull[k]; }
      } else if (st && !fresh) { m.pull = st.pull; m.vx += m.pull[0]; m.vy += m.pull[1]; }
      m.x += off[0]; m.y += off[1]; m.off = off; m.rec = rec; m.cut = fresh && !!st;
    }

    // The nearest opponent when he is close enough to touch: where he is and how close, 0 to 1.
    function rival(pid, me) {
      if (official(pid)) return null;
      const team = String(pid).slice(0, 6);
      let near = 1.05, other = null, who = null;
      for (let i = 0; i < crowd.length; i++) {
        const it = crowd[i].m, dx = it.x - me.x, dy = it.y - me.y;
        if (dx > near || dx < -near || dy > near || dy < -near || crowd[i].team === team || official(crowd[i].id)) continue;
        const d = hypot(dx, dy);
        if (d < near) { near = d; other = it; who = crowd[i].id; }
      }
      return other && { dir: Math.atan2(other.y - me.y, other.x - me.x), much: clamp((1.05 - near) / 0.35, 0, 1),
                        x: other.x, y: other.y, who };
    }

    // The same number from 0 to 1 every time for the same man and moment.
    const luck = (own, n) => { const v = Math.sin(own * 91.7 + n * 47.3) * 43758.5; return v - Math.floor(v); };

    // Every few seconds he looks over his shoulder for half a second: which side first, or 0. Not when the ball comes to
    // him or he has a man to watch, and rarely at full speed.
    // How much a man without the ball turns to it as he walks or jogs: for some seconds most of the way, then again he just goes.
    function attends(own, now) {
      const n = Math.floor(now / (6 * rate) + 7 * own), dice = luck(own, n + 0.19);
      return dice < 0.3 ? 0 : 0.4 + 0.6 * luck(own, n + 0.43);
    }
    // Somebody has played the ball: his head is up at once, he gets a little lower, and then he goes. Each needs his own time for it.
    function alerted(pid, now, own, away) {
      if (!around.kicks || away > 32 || official(pid)) return 0;
      let last = null;
      for (const k of around.kicks) if (k.tick <= now && k.pid !== pid) last = k;
      return last ? curve([[0, 0], [1.4, 1], [2.8, 0.5], [5, 0]], now - last.tick - 2.5 * luck(own, 3)) * clamp((32 - away) / 12, 0, 1) : 0;
    }
    function glances(pid, now, own, away, speed, act) {
      if (act || official(pid) || away < 7 || speed > 6.5) return 0;
      // Before the ball comes to him he looks over his shoulder once more.
      const comes = (around.acts[pid] || NONE).find((a) => a.kind === "touch" && a.tick - now > 9 && a.tick - now < 16);
      if (comes) return luck(own, comes.tick) < 0.5 ? -1 : 1;
      const long = (away < 35 ? 3.8 : 4.5) * rate, n = Math.floor(now / long + own), at = (now / long + own - n) * long - luck(own, n) * 0.75 * long;
      return at > 0 && at < 6 && (away < 40 || n % 2) ? (luck(own, n + 0.5) < 0.5 ? -1 : 1) : 0;
    }

    // Now and then a hand says something: he wants the ball, or shows a team-mate a runner. Seldom, and for one second.
    function signs(pid, now, m, st, ball, owner, away, speed, act, arms, limbs) {
      const long = 7 * rate, n = Math.floor(now / long + st.own), at = now - (n - st.own + 0.8 * luck(st.own, n + 0.2)) * long, team = String(pid).slice(0, 6);
      if (at < 0 || at > 13 || st.jumped) { if (at > 13 || st.jumped) st.sign = null; return; }
      if (!st.sign || st.sign.n !== n) {
        st.sign = { n, kind: null };
        if (act || at > 2 || !owner || official(pid) || keeper(pid) || st.touch > 0.1 || luck(st.own, n + 0.7) > 0.22) return;
        const others = Object.keys(men).filter((id) => id !== pid && !official(id)), gap = (id) => hypot(men[id].x - m.x, men[id].y - m.y);
        if (owner === team && away > 9 && away < 32 && speed < 6 && !others.some((id) => id.slice(0, 6) !== team && gap(id) < 3.5)) st.sign.kind = "ask";
        else if (owner !== team && away > 10 && away < 45 && speed < 4) {
          // Whoever starts to run near him.
          const runner = others.filter((id) => id.slice(0, 6) !== team && gap(id) > 4 && gap(id) < 18 && hypot(men[id].vx, men[id].vy) > 4.8).sort((a, b) => gap(a) - gap(b))[0];
          if (runner) Object.assign(st.sign, { kind: "show", who: runner });
        }
      }
      const { kind, who } = st.sign;
      if (!kind || act || (who && !men[who])) return;
      const w = curve([[0, 0], [3, 1], [9, 1], [13, 0]], at), to = who ? [men[who].x, men[who].y] : ball, a = angle(st.heading, Math.atan2(to[1] - m.y, to[0] - m.x)), i = a > 0 ? 1 : 0, side = i ? 1 : -1, arm = {};
      if (kind === "show" && Math.abs(a) > 2) return;
      const level = [Math.cos(a), Math.sin(a), 0];
      if (kind === "show") aimed(arm, side, 0, [0.95 * level[0], 0.95 * level[1], -0.3], level);
      // High when he is far, or with the palm low in front of him where he wants it.
      else if (away > 17) aimed(arm, side, 0, [0.42, 0.40 * side, 0.81], [0.12, 0.08 * side, 0.99]);
      else aimed(arm, side, 0, [0.30, 0.25 * side, -0.92], [0.86, 0.22 * side, -0.46]);
      limbs(arms, i, w, arm);
    }

    // How a man stands and walks about while the ball is far away. Everybody has his own ways and keeps to them: which two or three
    // things he does with his hands, for how long, and whether he looks at the grass now and then. It changes every ten or twenty seconds.
    function manners(pid, now, st, own, away, slow, still, calm, arms) {
      const long = (11 + 9 * luck(own, 8)) * rate, n = Math.floor(now / long + own), at = (now / long + own - n) * long;
      if (!st.manner || st.manner.n !== n || st.jumped) {
        const likes = ["hips", "belt", "hem", "back", "hips", "folded", "belt"], one = Math.floor(luck(own, 9) * likes.length), two = (one + 1 + Math.floor(luck(own, 10) * 4)) % likes.length, dice = luck(own, n + 0.31);
        const often = (0.26 + 0.40 * luck(own, 11)) * clamp((away - 10) / 18, 0.4, 1) + (calm ? 0.2 : 0), hands = dice < 0.62 * often ? likes[one] : dice < often ? likes[two] : null;
        // Some rest one hand only.
        const only = (hands === "hips" || hands === "belt") && luck(own, n + 0.47) < 0.45 ? (luck(own, 12) < 0.5 ? 0 : 1) : -1;
        st.manner = { n, hands, only, does: luck(own, n + 0.83) < 0.28 ? ["brow", "sleeve", "neck"][Math.floor(luck(own, n + 0.59) * 3)] : null, with: luck(own, n + 0.71) < 0.7 ? 1 : 0, from: at > 8 ? 99 * rate : (0.25 + 0.4 * luck(own, n + 0.13)) * long,
                      down: luck(own, n + 0.91) < 0.25 ? 1 : 0 };
      }
      const { hands, only, does, from } = st.manner, w = slow * ease((at - 2) / 7) * ease((long - at) / 7);
      if (hands) {
        const k = w * (hands === "folded" || hands === "back" ? still : 1), way = HANDS[hands];
        // His hands lie there as they come, not at the same place as everybody's.
        if (k > 0.001) for (const i of [0, 1]) if (only < 0 || only === i) for (const key in way) arms[i][key] = mix(arms[i][key], way[key] + (RESTS[key] || 0) * (luck(own, 31 + i) - 0.5), k);
      }
      if (does) {
        const k = slow * curve([[0, 0], [5, 1], [12, 1], [18, 0]], at - from), way = HANDS[does], i = st.manner.with;
        if (k > 0.001) for (const key in way) arms[i][key] = mix(arms[i][key], way[key], k);
      }
      return st.manner.down * w;
    }

    // The keeper waits on his toes, with small bounces now and then.
    function bounces(out, legs, now, own, w) {
      const slow = Math.sin(now / rate * 0.9 + own), much = w * clamp((slow + 0.35) / 0.5, 0, 1), wave = Math.sin(now / rate * TURN * 1.9 + own);
      for (const leg of legs) { leg.foot += much * (0.16 + 0.12 * wave); leg.knee += much * 0.07 * (1 - wave); leg.thigh += much * 0.035 * (1 - wave); }
      out.hip += much * (0.012 + 0.018 * wave);
    }

    // Which foot he plays it with. Most are right-footed; across the body he takes the foot on the far side, with the outside
    // of the boot the near one, and never the foot the ball is far away from.
    function kicksWith(act, own, ball, away) {
      const right = luck(own, 3) < 0.78 ? 1 : 0;
      if (away > 0.25 && Math.abs(ball) > 0.9 && Math.abs(ball) < 2.4) return ball > 0 ? 1 : 0;
      if (Math.abs(act.off) > 0.4) return (act.off > 0) === (act.style === "outside") ? 1 : 0;
      return away > 0.25 && Math.abs(ball) > 0.5 ? (ball > 0 ? 1 : 0) : right;
    }

    // For how many ticks a jump of that height goes up.
    const flight = (metres) => clamp(Math.sqrt(2 * Math.max(0, metres) / 9.8) * rate, 1.6, 3.8);

    // How much a man guards the one with the ball, 0 to 1: he is between him and the goal and does not rush at him. So
    // does the whole back line when it drops. Also finds the side to which he opens his hips, `st.opens`.
    function jockeys(pid, m, ball, away, looking, speed, st) {
      const home = men[pid.slice(0, 6) + "_0"], [long, wide] = fieldOf() || [105, 68];
      if (!st || !home || (ball[2] || 0) > 1.6) return 0;
      const goal = [home.x < long / 2 ? 0 : long, wide / 2], back = Math.atan2(goal[1] - m.y, goal[0] - m.x);
      const comes = m.vx * Math.cos(looking) + m.vy * Math.sin(looking), aside = m.vy * Math.cos(looking) - m.vx * Math.sin(looking);
      const guards = clamp((-Math.cos(angle(looking, back)) + 0.1) / 0.4, 0, 1) * clamp((3 - comes) / 1.2, 0, 1) * clamp((away - 1.2) / 0.5, 0, 1);
      const line = away < 9 ? 1 : clamp((34 - away) / 6, 0, 1) * clamp((-comes - 0.7) / 0.6, 0, 1);
      if (guards * line < 0.05) return 0;
      // The side he shows: he stands a little off the line to his goal and leaves the other side open, as a rule the one to
      // the touchline. But who goes sideways opens to where he goes.
      const to = Math.atan2(goal[1] - ball[1], goal[0] - ball[0]), off = (m.y - ball[1]) * Math.cos(to) - (m.x - ball[0]) * Math.sin(to);      // to the right of that line, for one who looks at the goal
      const touch = Math.sign(Math.sin(angle(looking, ball[1] < wide / 2 ? -Math.PI / 2 : Math.PI / 2))) || 1, shown = clamp(off / 0.8, -1, 1);
      const side = 0.9 * clamp(aside / 1.5, -1, 1) * clamp(speed / 1.5, 0, 1) + 0.7 * shown + 0.3 * touch * clamp(Math.abs(ball[1] - wide / 2) / 8, 0, 1);
      if (!st.opens) st.opens = side < 0 ? -1 : 1;
      else if (side * st.opens < -0.55) { if (st.now - st.opened > 9) { st.opens = -st.opens; st.opened = st.now; } }
      return guards * line;
    }

    // The man behind a shirt, worked out again only when somebody else wears it.
    const worn = {};
    function himself(pid, now) {
      const who = whoOf(pid, now), role = roleOf(pid), tall = tallOf(pid, now), look = lookOf(pid, now), last = worn[pid];
      if (last && last.who === who && last.role === role && last.tall === tall && last.look === look) return last.man;
      return (worn[pid] = { who, role, tall, look, man: man(who, role, tall, look) }).man;
    }

    function pose(pid, now, m, ball, close, owner) {
      const speed = hypot(m.vx, m.vy);
      // Who takes a throw-in looks at the ball boy until he has the ball, and then where he will throw it.
      const thrown = around.thrower && around.thrower.pid === pid && now > around.thrower.from - 6 && now < around.thrower.tick ? around.thrower : null;
      if (thrown) ball = now < thrown.gets + 0.5 ? thrown.boy : thrown.aim ? [thrown.aim[0], thrown.aim[1], 0] : ball;
      const mine = around.acts[pid] || NONE, self = himself(pid, now), own = self.own;
      const since = (a) => Math.abs(now - a.tick) + (a.kind === "touch" || a.much ? 2 : (a.kind === "fall" && now > a.tick) || (a.kind === "dive" && now > a.tick) || (a.kind === "slide" && now > a.tick - 4 && now < a.tick + 10) ? -20 : 0);
      let act = undefined, first_ = Infinity;
      if (mine !== NONE) for (const a of mine) if (now > a.tick - 9 && now < a.tick + a.to && a.kind !== "brush") { const s = since(a); if (s < first_) { first_ = s; act = a; } }
      // What he has begun to do with a clip he goes through with, if he is not brought down.
      const begun = state[pid] && state[pid].take && state[pid].take.at && state[pid].take.act;
      if (begun && act && act !== begun && act.kind !== "fall" && mine.includes(begun)) act = begun;
      // A long dive takes him longer than a short one: the way to the ball is spread over the time he has.
      const off = !act ? 0 : act.lead && now < act.tick ? (now - act.tick) * 3.5 / act.lead : now - act.tick;

      // Facing: the way he runs, or the ball when he is slow; the target when he kicks.
      const moving = Math.atan2(m.vy, m.vx), looking = Math.atan2(ball[1] - m.y, ball[0] - m.x);
      const away = hypot(ball[0] - m.x, ball[1] - m.y), atFeet = away < 1.3;
      const side = String(pid).slice(0, 6), theirs = owner && owner !== side;
      // Who stands in the way of a man with the ball never takes his eyes off it: he goes sideways and backwards.
      // A keeper does so whenever the ball can come at his goal.
      const goalie = keeper(pid), watches = official(pid) ? speed < 4.5 : goalie ? away < 32 && owner !== side : theirs && away < 9 && away > 1.3;
      const steps = mine !== NONE && mine.some((a) => a.runs && now > a.tick - a.early && now < a.tick - 7);
      let st = state[pid];
      // At a walk he may turn towards the ball, the faster he goes the less: hips go where he runs, and only shoulders
      // and head turn. Who watches the ball goes backwards, others only a few slow steps.
      const gap = angle(moving, looking), soon = Math.max(speed, hypot(...m.will)), minds = official(pid) || goalie ? 0 : attends(own, now) * clamp((60 - away) / 15, 0.3, 1);
      const free = watches ? 3.2 - 2.4 * ease((speed - 1.4) / 1.8) : Math.max(3.2 - 2.9 * ease((soon - 0.3) / 0.9), 0.3 + 2.4 * minds * (1 - ease((soon - 1) / 2)));
      let back = Math.abs(gap) > (st && st.back ? 1.7 : 2.1) && (watches ? speed : soon) < (steps ? 2.6 : watches ? 3.6 : theirs ? 1.7 + 1.1 * minds : 1.1 + 0.9 * minds) + (st && st.back ? 0.4 : 0);
      // Not to and fro: what he has begun he keeps up for a moment.
      if (st && back !== st.back && (watches ? speed : soon) < 3.6) { if (now > st.backs && now < st.backs + 8) back = st.back; else st.backs = now; }
      let want = back ? moving + Math.PI + clamp(angle(moving + Math.PI, looking), -0.6, 0.6) : moving + clamp(gap, -free, free);
      const faces = goalie || official(pid) || !theirs ? 0 : jockeys(pid, m, ball, away, looking, speed, st);
      // Side-on to the ball: he can go back, to the side and round with the other man without turning his feet first.
      // Too fast for that he turns his hips the way they are open, and looks over his shoulder.
      const drops = Math.abs(gap) > 1.1, quicker = faces > 0.4 && drops && speed > (st && st.runs ? 3.7 : 4.4);
      if (faces > 0.4 && !quicker && (drops || speed < 2.4)) want = looking + st.opens * (away < 9 ? SIDE_ON : 1.15 * SIDE_ON);
      if (quicker) want = moving + clamp(gap, -0.35, 0.35);
      // Who is about to go back the way he came turns side-on while he still brakes.
      const goes = st && st.brake > 0.2 && !watches && !official(pid) && faces <= 0.4 && hypot(...m.will) > 1.5 ? angle(moving, Math.atan2(m.will[1], m.will[0])) : 0;
      if (Math.abs(goes) > 1.3 && speed > 0.5) { if (now > st.rounds + 8) st.round = Math.sign(goes); st.rounds = now; want = moving + st.round * 1.25; }
      // Standing he looks round before he turns his feet.
      if (speed < 0.35 && faces <= 0.4) {
        // Far away nobody stands square to the ball: each at his own angle, and he looks round to it.
        const his = looking + (official(pid) || goalie ? 0 : (theirs ? 0.95 : 0.8) * Math.sin(own * 7) * clamp((away - (theirs ? 8 : 12)) / 8, 0, 1));
        want = st && Math.abs(angle(st.heading, his)) < (st.turning > 0.3 ? 0.15 : 0.6) ? st.heading : his;
      }
      // About to set off he turns that way first.
      if (speed < 0.9 && faces <= 0.4 && !watches && !official(pid) && hypot(...m.will) > 1.5) want = Math.atan2(m.will[1], m.will[0]);
      if (act && act.aim && off > -6 && off < 3 && (act.kind === "kick" || act.kind === "throw")) {
        want = Math.atan2(act.aim[1] - m.y, act.aim[0] - m.x);
        if (act.kind === "kick") {
          if (act.foot === undefined || (off < -3.6 && !st?.jumped)) act.foot = kicksWith(act, own, angle(st ? st.heading : want, looking), away);
          // Nobody turns all the way to where he plays it. A pass goes across the body, for a hard or a high ball he comes
          // from the side and his hips turn into it, with the outside of the boot he hardly turns at all.
          const side_ = act.foot ? 1 : -1, wide = Math.abs(act.off);
          want += side_ * ({ inside: clamp(0.62 * wide, 0.15, 0.8), first: clamp(0.5 + 0.4 * wide, 0.5, 0.95), outside: -clamp(wide, 0.35, 0.85), chip: 0.25 }[act.style] ?? curve([[-1.2, act.style === "cross" ? 0.7 : 0.48], [1.2, 0]], off));
        }
      }
      if (act && act.kind === "touch" && typeof act.goes === "number" && off > -1.5 && off < 5) want = act.goes;
      if (act && act.face && men[act.face] && off > -5 && speed < 2.2) want = Math.atan2(men[act.face].y - m.y, men[act.face].x - m.x) + (act.turns ? 2.4 : 0);
      if (act && act.kind === "board") want = act.way;
      if (act && act.kind === "signal") {
        // He stands so that he can point there without twisting his arm.
        const to = act.at ? Math.atan2(act.at[1] - m.y, act.at[0] - m.x) : act.way, a = angle(looking, to), right_ = pid !== OFFICIALS + 0 ? 1 : a < 0 ? -1 : 1;
        want = to - right_ * clamp(Math.abs(a) * (a * right_ > 0 ? 1 : 0), 0.35, 1.35);
      }
      if (act && act.kind === "dive") want = Math.atan2(act.aim[1] - m.y, act.aim[0] - m.x);
      if (act && ["block", "bar"].includes(act.kind)) want = act.kind === "bar" ? Math.atan2(act.ball[1] - m.y, act.ball[0] - m.x) : looking;
      if (act && act.kind === "hurl" && act.aim) want = Math.atan2(act.aim[1] - m.y, act.aim[0] - m.x);
      if (act && act.kind === "joy" && act.end && hypot(act.end[0] - m.x, act.end[1] - m.y) < 1.6) want = Math.atan2(act.end[1] - m.y, act.end[0] - m.x);
      if (act && act.kind === "joy" && act.scorer) want = speed > 0.8 ? moving : st ? st.heading : moving;
      if (act && act.kind === "header" && off < 1 && away > 0.6) want = looking;
      if (act && (act.kind === "lunge" || act.kind === "slide") && act.ball && off < 2) want = Math.atan2(act.ball[1] - m.y, act.ball[0] - m.x);
      const fresh = () => ({ heading: want, chest: 0, apart: st ? st.apart : [0, 0], feet: [rested(), rested()], phase: self.phase, look: 0, touch: 0, set: 0, ball: want, plant: 0, foot: 0, dir: 0, x: m.x, y: m.y, now,
                             ax: 0, ay: 0, turn: 0, turning: 0, swings: [null, null], past: [0, 0], hand: null, closer: null, aside: null, own, aim: want, backs: -99, speed, free: 8, opens: st ? st.opens : 0, opened: -99, low: 0, brake: 0, drive: 0, stands: 0, bends: false, round: 1, rounds: -99, breath: self.own, gait: Object.assign({}, self) });
      st = st || (state[pid] = fresh());
      st.back = back; st.runs = quicker;
      // With the ball at his feet there is no direction to look for it: he faces the way he
      // goes, and when he stands he stays as he is.
      if (atFeet && !(act && (act.aim || act.kind === "joy" || (act.kind === "touch" && typeof act.goes === "number" && off < 5)))) want = speed > 0.8 ? moving : real && Math.abs(angle(st.heading, looking)) > 0.5 ? looking : st.heading;
      // On the ground nobody turns by himself.
      if (act && ((act.kind === "fall" && off > 0.5) || (act.kind === "slide" && off > -1 && off < 8) || (act.kind === "dive" && off > -2 && off < act.to - 5))) want = st.heading;
      const passed = now - st.now, jumped = passed < -0.01 || passed > 6 || m.cut;
      // Body to body with an opponent; with the ball at his feet he turns his back on him.
      if (close) st.dir = close.dir;
      const touching = close ? close.much : 0, his = close ? hypot(ball[0] - close.x, ball[1] - close.y) : 99;
      const shields = away < 1.8 && away < his;
      if (atFeet && shields && close && close.much > 0.4 && speed < 2 && !(act && act.aim)) want = close.dir + Math.PI + 0.35 * (st.hides > 0 ? 1 : -1);
      st.jumped = jumped; st.passed = Math.max(0, passed);
      // Out of breath he takes shorter steps, his heels and his hands stay lower.
      const tired = official(pid) || goalie ? 0 : winded(pid, now), usual = st.gait;
      usual.step = self.step * (1 - 0.07 * tired); usual.heels = self.heels - 0.7 * tired; usual.elbow = self.elbow - 0.6 * tired;
      if (jumped) st = state[pid] = Object.assign(fresh(), { phase: st.phase, touch: touching, dir: st.dir, jumped, passed: 0, gait: st.gait, breath: st.breath });
      else if (passed > 0) {
        const soft = (ticks) => 1 - Math.exp(-passed / ticks);
        // How hard he brakes, starts or turns, in m/s², without the jitter of single ticks.
        st.ax += (m.ax - st.ax) * soft(1.3); st.ay += (m.ay - st.ay) * soft(1.3);
        st.speed += (speed - st.speed) * soft(1.2);
        st.touch += (touching - st.touch) * soft(1.5); st.breath += (1.7 + 2.6 * tired) * passed / rate;
        // To stop he takes several short steps.
        st.brake += (clamp(-(st.ax * Math.cos(moving) + st.ay * Math.sin(moving)) / 6 - 0.15, 0, 1) * clamp((speed - 0.6) / 1.5, 0, 1) - st.brake) * soft(1);
        st.drive += (clamp((st.ax * Math.cos(moving) + st.ay * Math.sin(moving) - 1.2) / 3, 0, 1) * clamp((6.8 - speed) / 2.2, 0, 1) - st.drive) * soft(1);
        // The nearer the ball, the more he is on his guard, every man in his own measure.
        const guard = theirs && !goalie && !official(pid) ? (0.45 + 0.4 * luck(own, 2)) * clamp((30 - away) / 12, 0, 1) * clamp((3.2 - speed) / 1.2, 0, 1) : 0;
        st.low += (Math.max(guard, faces * clamp((4.4 - speed) / 1, 0, 1) * clamp((11 - away) / 4, 0.35, 1), atFeet && shields ? 0.8 * touching * clamp((3 - speed) / 1.5, 0, 1) : 0) - st.low) * soft(2.5);
        st.set += ((goalie && watches ? clamp((30 - away) / 9, 0, 1) * clamp((4 - speed) / 2, 0, 1) : 0) - st.set) * soft(2.5);
        // Standing, half a turn takes him 0.6 s, with the ball nearly a second; at a run he needs a curve.
        // With the ball he turns with small quick steps, and the ball goes round before his shoulders do.
        const quick = (act && off > -6 ? 6 : atFeet ? 4.6 : 5.2) / (1 + (atFeet ? 0.15 : 0.12) * speed);
        const lead = 9 * passed / rate;
        st.ball += clamp(angle(st.ball, want), -lead, lead);
        // He gets into the turn and out of it again; once he is turning he goes on the same way round.
        // Small changes of mind he lets pass, or he would wag from side to side.
        const calm = act && off > -6 ? 0 : atFeet ? 0.3 : 1;
        st.aim += angle(st.aim, want) * (calm ? soft(calm * mix(4, 2.2, clamp((speed - 2) / 3, 0, 1)) * mix(0.75 + 0.6 * luck(own, 3), 1, clamp((speed - 2) / 2, 0, 1))) : 1);
        let left = angle(st.heading, st.aim);
        const lets = 0.3 * calm * clamp((3.4 - speed) / 1.5, 0, 1);
        if (Math.abs(st.turn) < 0.2 && Math.abs(left) < lets) left = 0;
        if (Math.abs(left) > 2.6 && left * st.turn < -0.5 * Math.abs(left)) left += TURN * Math.sign(st.turn);
        const most = Math.min(quick, 8 * Math.abs(left), Math.sqrt(1.3 * SPIN * Math.abs(left))), gain = SPIN * passed / rate;
        st.turn += clamp(Math.sign(left) * most - st.turn, -gain, gain);
        st.heading += st.turn * passed / rate;
        if (moves) changes(pid, now, m, st, speed, moving, act && off > -7 && off < act.to - 2 && act.kind !== "touch", want, passed, official(pid) || (goalie && watches) || faces > 0.4 || touching > 0.5);
        st.turning += (Math.abs(st.turn) - st.turning) * soft(2);
        const step = Math.min(2, hypot(m.x - st.x, m.y - st.y));
        // Whoever turns on the spot takes small steps.
        st.phase += (step + (0.30 * Math.max(0, st.turning - 0.4) * clamp(1 - speed / 1.5, 0, 1) + (moves ? 0.9 * settling(st, now, speed) * clamp(1 - speed / 1.2, 0, 1) : 0)) * passed / rate) / (st.gait.step * (1 - SHORT * st.low - CHOPS * st.brake - HURRIES * st.drive) * paced(st.speed, speed > 0.3 ? angle(st.heading, moving) : 0));
        // He plans his last steps, a little longer or shorter, so that the right foot arrives: for a kick the other one comes down
        // beside the ball before it, for a touch or a tackle the foot that plays it is just coming forward.
        const tap = real && around.taps[pid] ? around.taps[pid].find((a) => a.tick > now - 0.2) : null;
        if (tap && tap.foot === undefined && tap.tick - now < 6) {
          // With the foot that comes along anyway, and rather with the one on the side of the ball.
          const pace_ = speed / rate / (st.gait.step * paced(st.speed, 0)), off_ = (i) => Math.abs(angle(TURN * (st.phase + pace_ * Math.max(0, tap.tick - now - 0.2)), TURN * (0.92 + i * 0.5))) / TURN;
          // The foot that kicks a moment later is on its way back then, and the one that touched it last has just come down.
          const next = mine.find((a) => a.kind === "kick" && a.foot !== undefined && a.tick > tap.tick && a.tick < tap.tick + 4), last = around.taps[pid].find((a) => a.foot !== undefined && a.tick < tap.tick && a.tick > tap.tick - 20);
          const cost = (i) => (speed > 0.8 ? off_(i) : 0) + 0.8 * Math.max(0, i ? -tap.right : tap.right) + (next && next.foot === i ? 0.5 : 0) + (last && last.foot === i && tap.tick - last.tick > 2.5 ? 0.2 : 0);
          tap.foot = cost(1) < cost(0) ? 1 : 0;
        }
        if (act && PLANS[act.kind] && act.foot !== undefined && off > -10 && off < -0.7 && speed > 0.8) {
          const [when, where] = PLANS[act.kind], left = when - off, pace_ = speed / rate / (st.gait.step * paced(st.speed, 0));
          const miss = left > 0.3 ? angle(TURN * (st.phase + pace_ * left), TURN * (where + (act.foot ? 0.5 : 0))) / TURN : 0;
          st.phase += clamp(miss / Math.max(1, left), -0.3 * pace_, 0.35 * pace_) * passed;
        } else if (tap && tap.foot !== undefined && speed > 0.8) {
          const left = tap.tick - now - 0.2, pace_ = speed / rate / (st.gait.step * paced(st.speed, 0));
          const miss = left > 0.3 ? angle(TURN * (st.phase + pace_ * left), TURN * (0.92 + (tap.foot ? 0.5 : 0))) / TURN : 0;
          st.phase += clamp(miss / Math.max(1, left), -0.3 * pace_, 0.35 * pace_) * passed;
        }
        st.phase -= Math.floor(st.phase);
        if (st.take) st.phase = st.take.phase;
        // The head follows the ball, as far as a neck turns, and the shoulders help. Far from it he looks round now and then.
        const to = angle(st.heading, looking), glance = glances(pid, now, own, away, speed, act);
        const plan = mine.find((a) => a.kind === "kick" && a.aim && now > a.tick - 11 && now < a.tick - 4.2);
        // Before he plays it he looks up to where it is to go, then down at the ball.
        const round = plan ? angle(st.heading, Math.atan2(plan.aim[1] - m.y, plan.aim[0] - m.x)) : glance ? (Math.abs(to) > 0.5 ? -Math.sign(to) : glance) * 1.3 : to;
        const eyes = clamp(round, -1.35, 1.35) * (away > 0.6 || plan ? 1 : 0);
        // Nor does he stare at a ball that he has knocked far ahead: he runs with his head up until he is nearly there.
        const runs_ = real && away > 1.1 && around.taps[pid], far_ = runs_ && runs_.some((a) => a.tick < now - 1 && a.tick > now - 34) && !runs_.some((a) => a.tick >= now - 1 && a.tick < now + 4);
        st.up = (st.up || 0) + ((plan || far_ ? 1 : 0) - (st.up || 0)) * soft(far_ ? 2 : 1.3);
        st.look += (eyes - st.look) * soft(plan ? 1.3 : away < 6 || glance || st.alert > 0.1 ? 1.8 : 3.4);
        const chest = glance ? 0.3 * Math.sign(round) : away > 1 ? clamp(to, -1.5, 1.5) * (Math.abs(to) > 2.4 ? (quicker ? 0.4 : 0.1) : 0.36) * clamp(1.25 - speed / 7, 0.2, 1) : 0;
        st.chest += (chest - st.chest) * soft(3);
        st.x = m.x; st.y = m.y;
      }
      st.now = now; st.off = m.off; st.rec = m.rec; st.pin = m.pin; st.stood = m.stood;
      // In a header, a tackle or a dive he throws himself into it.
      st.force = act && ["header", "lunge", "slide", "bar", "dive"].includes(act.kind) && off > -5 && off < 2.5 ? (act.kind === "dive" ? 2.4 : 1.7) : 1; st.pull = m.pull;

      const v = st.speed, run = clamp((v - 2) / 3, 0, 1), walk = clamp(v / 1.2, 0, 1);
      const stepping = Math.max(v, 1.1 * clamp(st.turning / 3, 0, 1), moves ? 0.8 * settling(st, now, v) : 0);
      // Ready to go when the ball is near, or at his feet.
      const near = atFeet ? 0.10 : 0.12 * clamp((16 - away) / 6, 0, 1);
      st.alert = act || jumped || v > 3.5 ? 0 : alerted(pid, now, own, away);
      const cos = Math.cos(st.heading), sin = Math.sin(st.heading);
      const ahead = st.ax * cos + st.ay * sin, beside = st.ay * cos - st.ax * sin, pull = hypot(ahead, beside);
      // A sharp stop, start or cut: one foot is planted far out against the way he wants to go, the body drops and leans away from it.
      const plants = clamp((pull - 3) / 3.5, 0, 1) * clamp((3.4 - v) / 1.6, 0, 1) * (1 - 0.9 * st.drive * clamp(ahead / Math.max(1, pull), 0, 1) * clamp((v - 0.3) / 0.6, 0, 1));
      if (st.plant < 0.05 && plants > 0.05) {
        // The foot in the air comes down there. Whoever will be on his way back in a second turns to the side that has it outside.
        const free = st.phase < 0.5 ? 1 : 0, p = put_(source, m.idx + 9, pid), q = put_(source, m.idx + 13, pid), away_ = p && q ? [q[0] - p[0], q[1] - p[1]] : [0, 0];
        const returns = !watches && !official(pid) && hypot(...away_) > 0.4 && Math.abs(angle(moving, Math.atan2(away_[1], away_[0]))) > 2;
        if (returns) { st.foot = free; st.round = free ? -1 : 1; st.rounds = now; }
        else st.foot = Math.abs(beside) > 0.35 * pull ? (beside < 0 ? 1 : 0) : free;
      }
      if (!jumped && passed > 0) st.plant += (plants - st.plant) * (1 - Math.exp(-passed / 1.3));
      // Low when he is ready, brakes, turns hard or has the ball at his feet.
      const crouch = clamp(0.35 * near * (1 - run) + (atFeet ? 0.02 : 0) + 0.008 * hypot(Math.max(0.3 * ahead, ahead, -0.4 * ahead), beside) * walk, 0, 0.09) + 0.155 * st.low + 0.05 * st.alert;
      const way = v > 0.3 ? angle(st.heading, moving) : 0, far = clamp(1.25 * v / Math.max(0.2, stepping) - 0.1, 0, 1);
      const moved = gait(st.phase, stepping, way, crouch, far, st.gait, st.low, st.brake, st.drive);
      const { legs, arms } = moved;
      if (real && around.taps[pid]) for (const tap of around.taps[pid]) if (!tap.meets && tap.foot !== undefined && tap.tick - now < 3.2) {
        // How that leg will be when it gets there, without the ball.
        const then = gait(0.92 + (tap.foot ? 0.5 : 0), stepping, way, crouch, far, st.gait, st.low, st.brake, st.drive).legs[tap.foot], k = clamp(v / 1.2, 0, 1);
        tap.meets = STRUCK.map((key) => mix(legs[tap.foot][key], then[key], k));
      }
      // Standing: the weight on one leg for a few seconds, then on the other, breathing.
      const still = 1 - clamp((stepping - 0.1) / 0.7, 0, 1), turns = Math.sin(now / rate * 0.45 + own);
      const weight = turns / (0.25 + Math.abs(turns)) * 1.2 * (1 - 3 * near), breath = Math.sin(st.breath) * (1 + 1.5 * tired);
      const hip = mix(moved.hip, HIP_STANDING - 0.012 - crouch - 0.25 * near, still);
      for (const i of [0, 1]) {
        // The leg without weight stands a little in front, its knee bent.
        const side = i ? 1 : -1, free = clamp(-side * weight, 0, 1);
        const broad = Math.max(near, 0.3 * st.low), stand = reach(0.03 * side + 0.13 * free + 0.2 * near * side + 0.05 * self.uneven * side, side * (0.045 + 0.055 * free + 0.03 * self.wide + 0.6 * broad) - 0.045 * weight, hip - ANKLE - 0.002);
        for (const key of ["thigh", "knee", "out"]) legs[i][key] = mix(legs[i][key], stand[key], still);
        legs[i].foot *= 1 - still;
        moved.on[i] = moved.on[i] || still > (moves && v < 0.15 && pull < 0.5 ? 0.6 : 0.95);
        // Ready: the hands a little in front of the body, away from it.
        const ready = Math.max(near / 0.12 * (1 - run) * (0.35 + 0.65 * still), 0.8 * st.low);
        const arm = arms[i];
        arm.up = mix(arm.up, 0.05 + 0.02 * breath, ready); arm.elbow = mix(arm.elbow, 0.72 + 0.3 * st.low, ready);
        arm.out = mix(arm.out, 0.24 + 0.36 * st.low, ready); arm.across = mix(arm.across, 0.25, ready);
        // Nobody's arms hang straight down and alike.
        const lazy = still * (1 - clamp(ready, 0, 1)) * (goalie ? 0.4 : 1);
        arm.elbow += lazy * (0.10 + 0.45 * luck(own, 21 + i) + 0.10 * Math.sin(0.31 * now / rate + own + 2 * i)); arm.out += lazy * 0.10 * luck(own, 23 + i);
        arm.up += lazy * (0.24 * luck(own, 25 + i) - 0.12); arm.across += lazy * 0.35 * luck(own, 27 + i);
        arms[i].up += 0.015 * breath * still;
        // Sideways and braking he balances with them.
        arms[i].out += clamp(0.035 * Math.abs(beside) + 0.03 * Math.max(0, -ahead), 0, 0.45) * walk;
      }
      // Play has stopped, and the ball is not his business: some put their hands on their hips.
      const calm_ = still * clamp((away - 9) / 3, 0, 1), dead = !calm_ || goalie ? null : act && act.kind === "gloom" ? [act.tick, act.tick + act.to] : rests.find((r) => now > r[0] && now < r[1]);
      // The two of a team who are most out of breath bend down with their hands on their knees, each in his own time, and are up
      // again before play goes on.
      if (passed > 0) { st.stands = v < 0.7 ? st.stands + passed : 0; if (!st.stands || !dead) st.bends = false; else if (!st.bends) st.bends = tired > 0.2 && around.worst.has(pid); }
      const bends_ = dead && st.bends;
      const knees = bends_ ? calm_ * ease((tired - 0.2) / 0.15) * clamp((away - 14) / 6, 0, 1) * ease((st.stands - 2 - 20 * luck(own, 6) ** 2) / 7) * ease((70 - st.stands) / 8) * ease((dead[1] - 5 - now) / 7) : 0;
      const idle = calm_ * (Math.sin(own * 5) > -0.2 ? 1 - knees : 0), rest = idle ? dead : null;
      const hips = rest ? idle * ease((now - rest[0] - 6 - 4 * Math.abs(Math.sin(own))) / 5) * ease((rest[1] - now) / 5) : ease((tired - 0.45) / 0.3) * clamp((2.2 - v) / 0.8, 0, 1) * clamp((away - 14) / 6, 0, 1) * (Math.sin(own * 5) > 0 ? 1 - knees : 0);
      // Whoever is far from the ball and in no hurry.
      const slow = !act && !official(pid) && !goalie && !atFeet ? clamp((2.0 - v) / 0.6, 0, 1) * clamp((away - 12) / 6, 0, 1) * (1 - clamp(2 * st.touch, 0, 1)) * (1 - clamp(2 * st.low, 0, 1)) * (1 - hips) * (1 - knees) : 0;
      const before_ = moves ? arms.map((a) => [a.up, a.elbow, a.out, a.fore]) : null;
      const eyes = manners(pid, now, st, own, away, slow, still, !!dead, arms);
      if (hips > 0) for (const i of [0, 1]) for (const key in ON_HIPS) arms[i][key] = mix(arms[i][key], ON_HIPS[key] + (RESTS[key] || 0) * (luck(own, 31 + i) - 0.5), hips);
      // He leans into a turn with his whole body. When he starts the feet push behind him and the trunk is in line with the
      // leg that pushes; when he stops they are out in front of him, the hips drop and the trunk stays up.
      const much = 1.1 / 9.8 * Math.max(clamp((v - 0.8) / 2, 0, 1), 0.75 * st.plant);
      const inline = (ahead > 0 ? 1.36 : 0.55) * Math.atan(clamp(ahead, -8, 6) / 9.8) * Math.max(clamp((v + 0.35 * Math.max(0, ahead) - 0.6) / 1.4, 0, 1), 0) * (1 - 0.6 * Math.abs(Math.sin(way))), tilts = Math.min(inline, 0.58) * (1 - 0.8 * st.plant);
      legs.forEach((leg, i) => { leg.thigh -= tilts * (tilts < 0 && !moved.on[i] ? 0.55 : 1); });
      const low = mix(hip - (tilts > 0 ? 0.4 : 0.88) * (1 - Math.cos(tilts)) - 0.04 * Math.max(0, -tilts), HIP_STANDING - 0.12, 0.9 * st.plant);
      // The arms drive him off: bent, each against the leg on its side.
      const drive = clamp(inline / 0.4, 0, 1);
      if (drive > 0.02) for (const i of [0, 1]) { arms[i].elbow = mix(arms[i].elbow, 1.4, 0.6 * drive); arms[i].up += 0.4 * drive * (legs[1 - i].thigh - legs[i].thigh); }
      if (Math.abs(tilts) > 0.01) for (const i of [0, 1]) if (!moved.on[i]) clear(legs[i], low, 2.5 * moved.over[i]);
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
        far(foot, 0.46, 0.95 * w); far(1 - foot, -0.10, 0.75 * w);
        for (const i of [0, 1]) { arms[i].out += 0.45 * w; arms[i].elbow = mix(arms[i].elbow, 0.9, 0.6 * w); }
      }
      if (knees > 0) for (const i of [0, 1]) {
        const stand = reach(0.10, (i ? 1 : -1) * 0.13, 0.82 - ANKLE);
        for (const key of ["thigh", "knee", "out"]) legs[i][key] = mix(legs[i][key], stand[key], knees);
        for (const key in ON_KNEES) arms[i][key] = mix(arms[i][key], ON_KNEES[key], knees);
      }
      const lean = moved.lean + 0.9 * knees + tired * (1 - run) * (0.12 + 0.02 * breath) + Math.max(0.9 * near * (1 - run), 0.34 * st.low);
      // He looks at the ball: down at one that is near, and with it at his feet up again now and then.
      const down = Math.atan2(1.6 - ball[2], Math.max(0.5, away));
      const nod = mix(atFeet ? 0.32 + 0.14 * Math.sin(now / rate * 1.3 + own) : clamp(0.62 * down, -0.7, 0.42), -0.02, st.up || 0);
      // In a turn head and shoulders go round first and the hips after them.
      const leads = clamp(angle(st.heading, st.aim), -1.2, 1.2) * (atFeet ? 0.25 : 0.42);
      const out = { heading: st.heading, speed, legs, arms, on: moved.on, over: moved.over, hip: mix(low, 0.82, knees), lift: 0, lean, twist: moved.twist + st.chest + leads, pelvis: moved.pelvis + 0.3 * st.chest,
                    tilt: moved.tilt * (1 - still) - 0.08 * weight * still, shift: moved.shift * (1 - still) + 0.045 * weight * still,
                    look: clamp(st.look - 0.2 * st.chest + 0.4 * leads, -1.35, 1.35) * (1 - 0.75 * eyes), nod: nod - 0.35 * lean + self.nod + 0.12 * tired * (1 - run) + 0.30 * eyes, broad: self.broad, man: self };
      if (real) { const to = leaning(pid, now); if (to) out.step = to; }
      if (st.gap) { const w = curve([[-3.5, 0], [-0.3, 1], [0.4, 1], [6, 0]], now - st.gap.tick); out.step = (out.step || [0, 0]).map((v, n) => v + w * st.gap.by[n]);
        if (now < st.gap.tick) out.push = st.gap.by.map((v) => v * (1 - w) * rate / Math.max(0.5, st.gap.tick - now)); }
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
      out.lean += inline > 0 ? 0.9 * inline : 0.45 * tilts + clamp(ahead * much, -0.34, 0.1) * 0.7 * st.plant;
      if (moves) underneath(st, out, v, way, Math.max(still, st.low, st.set, knees, st.plant, 0), moved, tilts, stepping, far, before_, settling(st, now, v));
      const blend = (o, key, value, w) => { o[key] = (o[key] || 0) * (1 - w) + value * w; };
      const hop = { hopped: 0, flies: 0, rides: 0 };           // how high he is over a man on the ground, and whether he is in the air
      let taken = [0, 0];                  // how much of a leg an action has taken over
      const limbs = (list, i, w, values) => {
        for (const k in values) blend(list[i], k, values[k], w);
        if (list !== legs) { if (values.across === undefined) blend(list[i], "across", 0, w); return; }
        taken[i] = Math.max(taken[i], w);
        if (w > 0.4) out.on[i] = false;
        if (moves) { legs[i].swivel = (legs[i].swivel || 0) * (1 - w); legs[i].open = (legs[i].open || 0) * (1 - w); }
        if (values.out === undefined) blend(legs[i], "out", (i ? 0.03 : -0.03), w);
        if (values.foot === undefined) blend(legs[i], "foot", 0.25 - legs[i].thigh + 0.8 * legs[i].knee, w);
      };
      // One moment of a whole sequence. From here on he can touch the ground with any part of him, see frame().
      const play = (list, t, w) => {
        const v = between(list, t), [tip, side, spin, lean, twist, nod] = v;
        out.low = Math.min(1, 1.6 * w); out.lies = w; out.tipAhead = tip * w; out.tipSide = side * w; out.spin = angle(0, spin) * w;
        blend(out, "lean", lean, w); blend(out, "twist", twist, w); blend(out, "nod", nod, w);
        for (const key of ["look", "sway", "shift", "tilt", "pelvis"]) out[key] *= 1 - w;
        for (const i of [0, 1]) {
          ["thigh", "knee", "out", "foot"].forEach((key, k) => blend(legs[i], key, v[6 + 4 * i + k], w));
          ["up", "elbow", "out", "fore"].forEach((key, k) => blend(arms[i], key, v[14 + 4 * i + k], w));
          blend(arms[i], "across", 0, w); out.on[i] = false;
        }
      };
      // Whatever the legs do now, the lower foot stands on the ground.
      const settle = () => {
        if (moves && out.bow !== undefined) for (const key of ["bow", "roll"]) out[key] *= 1 - Math.max(...taken, out.low || 0);
        if (out.low) return out;
        const w = Math.max(...taken);
        if (!w) return out;
        // A shot knows itself how high the hips are and how they turn.
        const free = w * (1 - (out.keeps || 0));
        out.hip = mix(out.hip, Math.max(0.2, ...legs.map((l) => -sole(l, 0))), free * (1 - hop.flies) * (1 - hop.rides)); out.lift += hop.hopped;
        for (const key of ["pelvis", "tilt"]) out[key] *= 1 - 0.7 * free;
        return out;
      };
      if (st.touch > 0.02 && !(act && ["dive", "fall", "slide", "bar", "hurl", "throw", "joy", "gloom"].includes(act.kind))) {
        // He leans into the other. Whoever has the ball holds him off with an arm, the other has a hand on him.
        const front = Math.cos(angle(st.heading, st.dir)), side = Math.sin(angle(st.heading, st.dir));
        out.sway += (0.2 + 0.05 * run) * st.touch * side; out.twist += 0.18 * run * st.touch * side;
        // Only as far as the other one's shoulder: each half of the gap between them.
        if (close) { const most_ = clamp((hypot(close.x - m.x, close.y - m.y) - 0.44) / 2.7, 0, 0.4); out.sway = side > 0 ? Math.min(out.sway, mix(0.5, most_, Math.abs(side) * st.touch)) : Math.max(out.sway, -mix(0.5, most_, Math.abs(side) * st.touch)); }
        out.lean += (front > 0 ? 0.16 : 0.2) * st.touch * front;
        const fight = away < 6 ? st.touch : 0.4 * st.touch;
        for (const i of [0, 1]) {
          const here = clamp(0.5 + (i ? 1 : -1) * side * 1.5, 0, 1) * fight;
          if (shields) limbs(arms, i, here, { up: 0.75 * front, elbow: mix(0.35, 0.9, run), out: 0.52 + mix(0.45, 0.3, run) * Math.abs(side), fore: 0.55 });
          // Shoulder against shoulder at a run: the elbow stays down between them.
          else if (run > 0.3 && Math.abs(side) > 0.6) limbs(arms, i, 0.8 * here, { up: -0.15, elbow: 1.35, out: 0.22, fore: 0.05, across: 0.2 });
          else limbs(arms, i, 0.8 * here * clamp(1 + front, 0, 1), { up: 0.35 + 0.75 * Math.max(0, front), elbow: 0.7, out: 0.2 + 0.4 * Math.abs(side) });
        }
        // The hand on that side is on the other one: on the chest of a man he keeps from the ball, on the back of one he follows.
        const beside_ = clamp((Math.abs(side) - 0.12) / 0.3, 0, 1), feels = Math.min(1, 2 * fight) * beside_ * (shields ? clamp((front + 0.8) / 0.4, 0, 1) : 0.85 * clamp((front - 0.1) / 0.4, 0, 1));
        if (close && feels > 0.05) out.feels = { who: close.who, arm: side > 0 ? 1 : 0, w: feels, high: shields ? 1.24 : mix(1.2, 1.02, run) };
        // Low and broad, to be hard to push away.
        if (shields) for (const i of [0, 1]) limbs(legs, i, 0.6 * st.touch * (1 - run), { thigh: i ? 0.55 : 0.05, knee: i ? 0.75 : 0.55, out: i ? 0.15 : -0.15 });
      }
      out.shield = shields ? st.touch * Math.sin(angle(st.heading, st.dir)) : 0;
      const busy = act && (["dive", "fall", "slide", "bar"].includes(act.kind) || (["kick", "header"].includes(act.kind) && Math.abs(now - act.tick) < 2));
      if (jumped || busy || (st.leap && now > st.leap.at + 5)) st.leap = null;
      const over_ = speed > 2 && !busy && (!st.leap || now < st.leap.at - 3) ? jumps(pid, m) : null;
      if (over_ !== null) { if (st.leap) st.leap.at = now + over_; else st.leap = { from: now, at: now + Math.max(over_, 1.8), first: st.phase < 0.5 ? 1 : 0 }; }
      if (st.leap) {
        const u = now - st.leap.at, w = ease((now - st.leap.from) / 1.6) * ease((u + 4.2) / 1.2) * ease((5 - u) / 1.9), first = st.leap.first, v = table(LEAP, u);
        limbs(legs, first, w, { thigh: v[0], knee: v[1], foot: v[2] }); limbs(legs, 1 - first, w, { thigh: v[3], knee: v[4], foot: v[5] });
        // The arm on the other side goes with the first knee.
        for (const i of [0, 1]) limbs(arms, i, 0.85 * w, { up: v[7] + (u > -2.6 && u < 2 ? (i === first ? -0.35 : 0.35) : 0), out: v[8], elbow: v[9] });
        blend(out, "lean", v[6], w);
        const high = Math.max(0, 1 - (u / FLIGHT) ** 2);
        hop.hopped = 0.30 * high * w; hop.flies = clamp(high / 0.35, 0, 1);
      }
      const shot = goalie && !(act && off > -2.5) && away < 45 ? shots.find((s_) => s_.side !== side && now > s_.tick - 4 && now < s_.tick + 5) : null;
      if (shot) {
        // He sees him swing his leg: a small hop, and he lands low and broad as the ball is struck, ready for either side.
        const u = now - shot.tick, w_ = ease((u + 4) / 1.5) * ease((5 - u) / 2) * clamp((3.5 - speed) / 1.5, 0, 1), air = Math.max(0, 1 - ((u + 1.3) / 1.1) ** 2), down = curve([[-4, 0.10], [-2.4, 0.13], [-1.6, 0.05], [-0.2, 0.12], [0.8, 0.22], [5, 0.17]], u);
        for (const i of [0, 1]) {
          const sign = i ? 1 : -1, stand = reach(0.08, sign * curve([[-3, 0.16], [0, 0.27]], u), HIP_STANDING - down - ANKLE);
          limbs(legs, i, w_, { thigh: stand.thigh, knee: stand.knee, out: stand.out, foot: 0.12 + 0.5 * air });
          limbs(arms, i, w_, { up: 0.42, elbow: 0.85, out: curve([[-3, 0.35], [0.5, 0.62]], u), fore: 0.25 });
        }
        blend(out, "lean", 0.46, w_); hop.hopped = 0.07 * air * w_; hop.flies = clamp(air / 0.4, 0, 1) * w_;
      } else if (st.set > 0.3 && !act) bounces(out, legs, now, own, st.set * still);
      else if (!act && !official(pid) && st.low > 0.25 && v < 1) bounces(out, legs, now, own, 0.8 * st.low * still);
      signs(pid, now, m, st, ball, owner, away, speed, act, arms, limbs);
      // Somebody pushed him: that tips him whatever else he does meanwhile.
      const pushed = mine !== NONE && mine.find((a) => a.kind === "stumble" && now > a.tick - 9 && now < a.tick + a.to);
      if (pushed && !(act && ["dive", "fall", "slide"].includes(act.kind))) {
        if (pushed.way === undefined || now < pushed.tick - 1) pushed.way = angle(st.heading, pushed.push);
        const tips = 0.3 * (pushed.much || 1) * curve([[-0.5, 0], [2.2, 1], [4.4, 0.75], [7.5, 0]], now - pushed.tick);
        out.tipAhead = tips * Math.cos(pushed.way); out.tipSide = tips * Math.sin(pushed.way);
      }
      if (moves && act && act.goal && shoots_(act) && (act.plan || act.foot !== undefined)) strikes({ pid, act, off, m, st, out, legs, arms, limbs, blend, hop });
      if (act && act.plan && act.taken !== false) { if (act.style && Math.abs(act.plan.clip.way) < 1.6 && (!act.plan.clip.real || KICKS[act.style].tip)) meant(act, off, out, legs, blend);
        // Eyes on the ball until it has gone.
        if (act.plan.at && act.kind !== "lunge") { const w = curve([[-3.4, 0], [-1.6, 1], [0.8, 1], [3, 0]], off); out.nod = mix(out.nod, 0.5, w); out.look *= 1 - 0.9 * w; }
        return settle(); }         // a clip has it
      if (!act) return settle();
      if (["dive", "stumble", "throw", "header", "joy", "bar"].includes(act.kind)) out.sway *= 0.3;

      acting({ act, off, now, pid, m, ball, st, self, own, looking, away, speed, run, walk, cos, sin, out, legs, arms, limbs, blend, play, hop, knees });
      return settle();
    }

    // What kind of ball it will be shows in a clip's shot as well: the laces or the inside of the foot, over the ball to keep it down,
    // leaning back with the whole body to get it up.
    function meant(act, off, out, legs, blend) {
      const k = KICKS[act.style], side = act.foot ? 1 : -1, w = curve([[-3.4, 0], [-1.6, 1], [1.8, 1], [5, 0]], off);
      // The men who were recorded kept it low: to get it up they lean back as well, and the rest stays theirs.
      const real = act.plan.clip.real, much = real ? 0.65 : 1;
      if (!real) blend(legs[act.foot], "open", side * k.open, w);
      // Toes down for the laces, as the place of the ankle at the ball is worked out.
      if (!real) blend(legs[act.foot], "foot", k.toes, curve([[-1.8, 0], [-0.4, 1], [0.8, 1], [2.6, 0]], off));
      if (shoots_(act)) blend(out, "lean", curve([[-3, 0.08], [-1.4, much * k.lean[0]], [0, much * k.lean[1]], [2, much * k.lean[2]], [5, 0.1]], off), 0.7 * w);
      if (k.tip) out.tipAhead = much * k.tip * curve([[-3, 0], [-1, 0.7], [0.4, 1], [2, 0.8], [5, 0]], off);
    }

    // A shot: the clip whose run-up, turn and place of the ball are nearest to what the recording will have, begun so that the
    // foot is at the ball when it is struck.
    function shoots(pid, now, m, st, speed, moving) {
      const act = around.acts[pid] && around.acts[pid].find((a) => shoots_(a) && a.goal && a.tick - now > 1 && a.tick - now < 5.6);
      if (!act || act.taken === false) return;
      if (!act.plan) {
        const then = at_(pid, act.tick);
        if (!then) return;
        const lean = leaning(pid, act.tick) || [0, 0], ball = rolls(act.tick), x = ball[0] - then.x - lean[0], y = ball[1] - then.y - lean[1], to = Math.atan2(act.aim[1] - ball[1], act.aim[0] - ball[0]), way = speed > 1 ? moving : st.heading;
        let least = Infinity;
        for (const clip of moves.shots) for (const mirror of [false, true]) for (const slow of [0.9, 1, 1.15, 1.35]) {
          const s = mirror ? -1 : 1, heading = to - s * clip.way, c = Math.cos(heading), d = Math.sin(heading), from = act.tick - clip.touch * slow * rate;
          if (from < now - 0.1) continue;
          const miss = hypot(x * c + y * d - clip.ball[0], y * c - x * d - s * clip.ball[1]), turns = Math.abs(angle(way + s * (clip.face[Math.round(clip.touch / clip.long * (clip.keys - 1))] - clip.face[0]), heading)), foot = clip.side === (mirror ? 1 : 0) ? 0 : 1;
          const cost = 1.2 * miss + 0.5 * turns + 0.22 * Math.abs(speed - clip.fast) + 1.2 * (1 - clip.power) + 0.6 * Math.abs(Math.log(slow)) + (kicksWith(act, st.own, angle(st.heading, to), 0) === foot ? 0 : 0.25) + 0.06 * (from - now) + 2.5 * Math.max(0, 0.27 - clip.touch * slow);
          if (cost < least) { least = cost; act.plan = { clip, mirror, slow, from, heading, foot, cost }; }
        }
        if (!act.plan || least > 2.6) { act.taken = false; return; }
      }
      const plan = act.plan;
      if (now < plan.from - 0.05) return;
      const { clip, mirror } = plan, long = clip.long * plan.slow, by = clip.touch / clip.long, face0 = moves.faces(clip, 0, mirror), at = TOUCHED + (mirror ? 0.5 : 0);
      act.foot = plan.foot; act.taken = true;
      st.take = { clip, mirror, long, u: (now - plan.from) / rate / long, heading: st.heading, last: st.heading, face0, rest: clamp(angle(st.heading + moves.faces(clip, by, mirror) - face0, plan.heading), -1.3, 1.3), by, from: at, phase: at, steps: clip.flips ? 1 : 2, act };
      // How that leg is at the ball in the clip: what the recording wants otherwise is made up for on the way there.
      const then = moves.row(clip, by, mirror, new Float64Array(moves.wide)), a = moves.legs + 6 * plan.foot, r = reach(then[a], then[a + 1], then[a + 2]);
      act.meets = [r.thigh, r.knee, r.out];
    }

    // Everything else he does with the ball, in the same way: the clip that is nearest to how he comes, where the ball is against him,
    // where it goes, how he goes on, and with which foot he is down at the time.
    const PLAYS = { tap: "tap", kick: "pass", touch: "trap", lunge: "tackle" }, STRETCHED = [0.85, 1, 1.15, 1.3, 1.5, 1.7];
    function handles(pid, now, m, st, speed, moving) {
      const near = (a) => PLAYS[a.kind] && a.taken === undefined && a.tick - now > 0.5 && a.tick - now < 4.2 && !(a.kind === "touch" && (a.high || 0) > 0.5) && !(a.kind === "kick" && (!a.aim || (!["inside", "first"].includes(a.style) && (a.goal || !shoots_(a)))));
      const act = [...(around.acts[pid] || NONE), ...(around.taps[pid] || NONE)].filter(near).sort((a, b) => a.tick - b.tick)[0];
      // About to kick it he is busy with that.
      if (act && act.kind === "tap" && (around.acts[pid] || NONE).some((a) => a.kind === "kick" && a.tick > act.tick && a.tick < act.tick + 5)) { act.taken = false; return; }
      if (!act || (st.take && (!st.take.act || st.take.act.tick > now - 0.5))) return;
      if (!act.plan) {
        const then = at_(pid, act.tick), later = at_(pid, act.tick + 3.5), ends_ = {};
        if (!then || !later) return;
        // Running straight on he touches it in his stride, see touches().
        if (act.kind === "tap" && speed > 1.2 && Math.abs(angle(moving, Math.atan2(later.vy, later.vx))) < 0.4 && Math.abs(hypot(later.vx, later.vy) - speed) < 2) { act.taken = false; return; }
        const after = (t) => { const k = Math.round(t); return ends_[k] || (ends_[k] = at_(pid, k) || later); };
        const lean = leaning(pid, act.tick) || [0, 0], ball = act.met || act.meet || (act.ball ? [...act.ball, 0] : rolls(act.tick)), x = ball[0] - then.x - lean[0], y = ball[1] - then.y - lean[1], runs = speed > 1, way = runs ? moving : st.heading;
        const goes = hypot(later.vx, later.vy) > 1 ? Math.atan2(later.vy, later.vx) : null, to = act.kind === "kick" ? Math.atan2(act.aim[1] - ball[1], act.aim[0] - ball[0]) : act.kind === "lunge" ? Math.atan2(y, x) : goes === null ? st.heading : goes;
        const pace_ = speed / (st.gait.step * paced(st.speed, 0)), before = rolls(act.tick - 1), comes = Math.atan2(ball[1] - before[1], ball[0] - before[0]), rolling = hypot(ball[0] - before[0], ball[1] - before[1]) > 0.15;
        // A man who strikes it hard does so as he was recorded, and so is a long pass played.
        const hard = act.kind === "kick" && shoots_(act), all = hard ? [...moves.kicks, ...moves.shots] : act.kind === "kick" && act.style === "inside" && act.power > 0.6 ? [...moves.plays.pass, ...moves.kicks] : moves.plays[PLAYS[act.kind]];
        let least = Infinity;
        for (const clip of all) for (const mirror of [false, true]) for (const slow of STRETCHED) {
          const s = mirror ? -1 : 1, from = act.tick - clip.touch * slow * rate, late = clip.real ? Math.max(0, now - from) / rate : 0;
          // Of a long run-up he leaves out the beginning.
          if (from + late * rate < now - 0.1 || (clip.real && late > clip.touch * slow - 0.25) || Math.abs(ball[2] + 0.11 - clip.ball[2]) > 0.3) continue;
          const at = clip.touch / clip.long, turns = moves.faces(clip, at, mirror), heading = to - s * clip.way, c = Math.cos(heading), d = Math.sin(heading), e = Math.cos(way), f = Math.sin(way);
          const off = [x * c + y * d - clip.ball[0] + (act.kind === "lunge" ? 0.1 : 0), y * c - x * d - s * clip.ball[1]], miss = hypot(off[0], off[1]), base = clip.fast > 1.2 ? way : st.heading - moves.faces(clip, 0, mirror), turn = Math.abs(angle(base + turns, heading));
          const begins = Math.abs(angle(st.heading, base + moves.faces(clip, 0, mirror))), over = after(from + clip.long * slow * rate), ends = hypot(over.vx * e + over.vy * f - clip.v1[0] / slow, over.vy * e - over.vx * f - s * clip.v1[1] / slow), to_ = hypot(over.vx, over.vy) > 1.2 ? Math.atan2(over.vy, over.vx) : null, foot = clip.side === (mirror ? 1 : 0) ? 0 : 1;
          const step = runs ? Math.abs(angle(TURN * (st.phase + pace_ * (from - now) / rate), TURN * (TOUCHED + (mirror ? 0.5 : 0)))) / TURN : 0;
          const cost = 1.1 * miss + 2 * Math.max(0, Math.abs(ball[2] + 0.11 - clip.ball[2]) - 0.05) + 0.5 * turn + 0.4 * begins + 0.16 * Math.abs(speed - clip.fast / slow) + 0.1 * ends + (to_ === null ? 0.1 : 0.4) * Math.abs(angle(heading + moves.faces(clip, 1, mirror) - turns, to_ === null ? to : to_)) + 0.35 * Math.abs(Math.log(slow)) + 1.1 * step + 0.05 * Math.max(0, from - now) + 0.5 * late + (hard && !clip.real ? 0.45 : 0) + (!hard && clip.real ? 0.2 : 0) + (clip.fast < 1.2 ? 0.45 * Math.max(0, hypot(then.vx, then.vy) - 1.5) : 0) + (turn > 1.2 || miss > 0.9 ? 1 : 0) + (act.kind !== "lunge" && clip.far ? 0.45 : 0) + 2.5 * Math.max(0, (act.kind === "tap" ? 0.1 : 0.2) - clip.touch * slow)
            + (act.kind === "kick" && kicksWith(act, st.own, angle(st.heading, to), 0) !== foot ? 0.15 : 0) + (clip.comes !== undefined && rolling ? 0.15 * Math.abs(angle(heading + s * clip.comes, comes)) : 0);
          if (cost < least) { least = cost; act.plan = { clip, mirror, slow, from, heading, foot, cost, base, at: [then.x + lean[0], then.y + lean[1]], off: [off[0] * c - off[1] * d, off[0] * d + off[1] * c] }; }
        }
        if (!act.plan || least > LEAST[act.kind]) { act.taken = false; return; }
      }
      const plan = act.plan;
      if (now < plan.from - 0.05) return;
      const { clip, mirror } = plan, long = clip.long * plan.slow, by = clip.touch / clip.long, face0 = moves.faces(clip, 0, mirror), at = TOUCHED + (mirror ? 0.5 : 0);
      // His feet are somewhere else than the clip has them, and there is no time to get there: then it is done without.
      const set = clamp((now - st.passed - plan.from) / rate / long, 0, 1), first = moves.row(clip, set, mirror, new Float64Array(moves.wide)), last = st.join && !st.join.fresh ? st.join.last : first, away = [0, 6].map((k) => hypot(...[0, 1, 2].map((c) => first[moves.legs + k + c] - last[moves.legs + k + c])));
      if (Math.max(...away) > (clip.real ? 0.45 + 1.6 * (act.tick - now) / rate : 0.25 + 1.6 * clip.touch * plan.slow)) { act.taken = false; act.plan = null; return; }
      act.foot = plan.foot; act.taken = true;
      st.take = { clip, mirror, long, u: set, heading: st.heading, last: st.heading, face0: set > 0 ? moves.faces(clip, set, mirror) : face0, rest: 0, set, by, from: at, phase: at, steps: clip.flips ? 1 : 2, act, at: plan.at };
      st.take.rest = clamp(angle(st.heading + moves.faces(clip, by, mirror) - st.take.face0, plan.heading), -1.3, 1.3);
      const hard_ = clip.real || clip.act === "shot", far = hypot(...plan.off), most = act.kind === "lunge" ? 1.3 : act.kind === "tap" ? 0 : hard_ ? 0.1 : 0.35;
      if (most && far > 0.01) st.gap = { tick: act.tick, by: plan.off.map((v) => v * Math.min(1, most / far)) };
      const then = moves.row(clip, by, mirror, new Float64Array(moves.wide)), a = moves.legs + 6 * plan.foot, r = reach(then[a], then[a + 1], then[a + 2]);
      act.meets = [r.thigh, r.knee, r.out];
    }
    const LEAST = { tap: 1.1, kick: 1.9, touch: 1.7, lunge: 1.9 };
    // He goes faster or slower than the clip, which is as it is at the moment of the contact: how far a foot on the ground is from
    // where the clip has it, in front of him and to the right, `later` seconds from now.
    function behind(st, m, later) {
      const take = st.take, c = Math.cos(st.heading), d = Math.sin(st.heading), u = take.u + later / take.long, face = moves.faces(take.clip, take.u, take.mirror), e = Math.cos(face), f = Math.sin(face);
      const now = moves.gone(take.clip, u, take.mirror), then = moves.gone(take.clip, take.by, take.mirror), p = [then[0] - now[0], then[1] - now[1]], q = [take.at[0] - m.x - m.vx * later, take.at[1] - m.y - m.vy * later];
      return [clamp(q[0] * c + q[1] * d - p[0] * e - p[1] * f, -0.4, 0.22), clamp(q[1] * c - q[0] * d - p[1] * e + p[0] * f, -0.25, 0.25)];
    }

    // The clip that a man plays. Running on, his steps are one of the loops, in the phase the recording gives. When the next
    // moments take him another way, or stop him, or set him going, the clip is looked for that comes nearest to how he goes
    // now, where he will be when it is over, how fast and facing where: the recording is known in advance.
    const SPEEDS = [0.85, 1, 1.2, 1.45], TOUCHED = clips && clips.touched || 0.14;       // how much longer a clip may take; the phase in which clips begin
    function changes(pid, now, m, st, speed, moving, busy, want, passed, other) {
      let take = st.take;
      if (!take || !take.act || take.act.kind === "tap") shoots(pid, now, m, st, speed, moving);
      if (st.take === take) handles(pid, now, m, st, speed, moving);
      take = st.take;
      if (take) {
        take.u += passed / rate / take.long;
        const u = Math.min(1, take.u), face = moves.faces(take.clip, u, take.mirror) - take.face0;
        st.heading = take.heading + face + take.rest * ease((u - (take.set || 0)) / ((take.by || 1) - (take.set || 0)));
        st.turn = clamp(angle(take.last, st.heading) / Math.max(0.001, passed / rate), -9, 9); take.last = st.heading; st.aim = st.heading; st.turning = 0;
        if (take.at) { const lean = leaning(pid, now) || [0, 0], he = { x: m.x + lean[0], y: m.y + lean[1], vx: m.vx, vy: m.vy }; take.behind = behind(st, he, 0); take.soon = behind(st, he, 0.01);
          // The ball is played and he goes on, or stops, where the clip does not: the rest of it is not his.
          if (take.u > take.by + 0.1 / take.long && hypot(...take.behind) > 0.28) take.u = 1; }
        take.phase = take.from + (take.steps / 2) * u; take.phase -= Math.floor(take.phase);
        if (take.u < 1 && (take.act || (!busy && !other))) return;
        st.phase = take.phase; st.take = null; if (take.clip.ends < 1.6) st.took = now;
      }
      if (busy || other) { st.half = -1; return; }
      // At the end of a step, or any time while he stands.
      const half = Math.floor((st.phase - TOUCHED + 1) * 2) % 2, idle = speed < 1.1;
      if (!idle && half === st.half) return;
      st.half = half;
      if (speed < 1.1 ? hypot(...m.will) < 2 : speed < 2.3) return;
      const mirror = !idle && half === 1, way = idle ? st.heading : moving, c = Math.cos(way), d = Math.sin(way), future = {};
      const then = (long) => {
        const key = Math.round(long * rate * 2) / 2;
        if (future[key] === undefined) { const p = at_(pid, now + key); future[key] = p ? { go: [(p.x - m.rec[0]) * c + (p.y - m.rec[1]) * d, (p.y - m.rec[1]) * c - (p.x - m.rec[0]) * d], v: [p.vx * c + p.vy * d, p.vy * c - p.vx * d], fast: hypot(p.vx, p.vy), way: Math.atan2(p.vy, p.vx) } : null; }
        return future[key];
      };
      const faced = idle ? 0 : angle(way, st.heading);
      // What it costs to run on. Who stops ends up facing where he means to look, he does not turn his back on it.
      let best = null, least = Infinity;
      const plain = then(0.3);
      if (!plain) return;
      for (const clip of moves.changes) {
        // What is between how fast the clip sets off and how fast he goes is made up for by time.
        if (idle ? clip.fast > 1.8 : clip.fast < 2.5 || speed / clip.fast < 0.6 || speed / clip.fast > 1.3) continue;
        for (const mirrored of idle ? [false, true] : [mirror]) for (const slow of SPEEDS) {
          const long = clip.long * slow, p = then(long), s = mirrored ? -1 : 1;
          if (!p) continue;
          // His feet stand only when he covers what the clip covers, or nearly: what is left is made up for by longer or shorter steps.
          const wide = idle ? 1 : hypot(...p.go) / Math.max(0.3, hypot(...clip.go));
          if (wide < 0.75 || wide > 1.25) continue;
          const miss = hypot(p.go[0] - clip.go[0], p.go[1] - s * clip.go[1]), ends = hypot(p.v[0] - clip.v1[0], p.v[1] - s * clip.v1[1]);
          const starts = idle ? 0 : Math.abs(speed - clip.fast), face0 = s * clip.face[0], face1 = s * clip.face[clip.keys - 1];
          const to = p.fast > 1.6 ? angle(way, p.way) : null;
          const cost = miss / clip.long * 0.22 + 0.22 * ends + 0.10 * starts + 0.5 * Math.abs(angle(faced, face0)) + (to === null ? 0.15 + 0.35 * Math.abs(angle(angle(way, want), face1)) : 0.55 * Math.abs(angle(to, face1))) + 0.8 * Math.abs(Math.log(slow));
          if (cost < least) { least = cost; best = { clip, mirror: mirrored, long, wide, to: p.fast > 1.6 ? p.way : null, ends: p.fast }; }
        }
      }
      // The same for running on as he runs, through the same moments.
      const p = then(best ? best.long : 0.3), on = (best ? best.long : 0.3);
      const stays = hypot(p.go[0] - speed * on, p.go[1]) / on * 0.22 + hypot((p.v[0] > speed && !idle ? 0.05 : 0.22) * (p.v[0] - speed), 0.22 * p.v[1]) + 0.5 * Math.abs(faced) + (p.fast > 1.6 ? 0.55 * Math.abs(angle(way, p.way)) : 0.15 + 0.35 * Math.abs(angle(st.heading, want)));
      if (!best || least > 0.85 * stays - 0.10) return;
      const face0 = moves.faces(best.clip, 0, best.mirror), total = moves.faces(best.clip, 1, best.mirror) - face0, end = best.to === null ? st.heading + total : best.to;
      const steps = best.clip.flips ? 1 : 2, from = TOUCHED + (best.mirror ? 0.5 : 0);
      st.take = { clip: best.clip, mirror: best.mirror, long: best.long, wide: best.wide, u: 0, heading: st.heading, last: st.heading, face0, rest: clamp(angle(st.heading + total, end), -1, 1), from, phase: from, steps, cost: least };
    }

    // After a hard stop he does not stand still at once: for half a second he is low, his feet apart, and treads until his weight is over them.
    const settling = (st, now, v) => (st.took === undefined ? 0 : curve([[0, 1], [2.5, 0.9], [7, 0]], now - st.took) * clamp((2 - v) / 0.8, 0, 1));

    // Whatever has moved his legs last, no boot is under the grass: the ankle comes up by as much as is missing, over the same place.
    function above(p, st) {
      const pose = p.pose;
      if (pose.low > 0.2 || Math.abs(pose.sway || 0) > 0.5) return;
      let frame = joints(p);
      for (const i of [0, 1]) for (let n = 0; n < 3; n++) {
        const leg = pose.legs[i], side = i ? "R" : "L", y = (i ? 1 : -1) * HIP;
        const low = Math.min(point(frame, "toe" + side, [0.17, y, 0.006])[2], point(frame, "foot" + side, [-0.06, y, 0.005])[2], point(frame, "foot" + side, [0.12, y, 0.005])[2]);
        if (low > -0.008) break;
        const shin = leg.thigh - leg.knee, long = THIGH * Math.cos(leg.thigh) + SHIN * Math.cos(shin), o = leg.out || 0;
        const to = reach(THIGH * Math.sin(leg.thigh) + SHIN * Math.sin(shin), long * Math.sin(o), long * Math.cos(o) + (low + 0.006) / frame.size);
        Object.assign(leg, to); frame = joints(p);
      }
    }

    // The clip's pose in place of the one from the tables. What the man does on top of moving is laid over it afterwards.
    // The ankles of those who were recorded are higher over the grass than ours are.
    const LOWER = 0.022, SPRINT = [0.05, 0.11, 0.02], bump = (x) => Math.exp(-x * x);
    const mixed = moves ? new Float64Array(moves.wide) : null, calm_ = moves ? new Float64Array(moves.wide) : null, ahead_ = moves ? new Float64Array(moves.wide) : null;
    function underneath(st, out, v, way, less, moved, drives, stepping, far, before_, settles_) {
      const take = st.take;
      // It comes and goes gently: a change that sets off at full speed shows as a jerk of the hands.
      const gently = (key, to, quick) => {
        const at = st[key] || (st[key] = [to, 0]), e = Math.exp(-quick * st.passed), far_ = at[0] - to, k = at[1] + quick * far_;
        if (st.jumped) { at[0] = to; at[1] = 0; } else { at[0] = to + (far_ + k * st.passed) * e; at[1] = (at[1] - quick * k * st.passed) * e; }
        return clamp(at[0], 0, 1);
      };
      const w = gently("under", take ? 1 : 1 - less, take ? 2.2 : 1.3), lone = gently("lone", take ? 1 : 0, 1.3);
      out.clip = take ? take.clip.name : w > 0.5 ? (stepping > moves.RUNS[1] ? "run" : Math.abs(way) > 0.8 ? "aside" : "stride") : w > 0.01 ? "between" : "";
      if (w < 0.01) { if (st.join) st.join.fresh = true; return; }
      let on;
      // How much of his legs comes from the tables: no stride was recorded at a run that fast.
      const runs = take ? 0 : moves.tabled(stepping, way), list = take ? null : moves.among(stepping, way);
      // His steps are longer or shorter than the recorded ones, and shorter when he stops or is on his guard.
      const usual = take ? 1 : st.gait.step * (1 - SHORT * st.low - CHOPS * st.brake - HURRIES * st.drive) * far;
      // A foot that is about to be lifted does not come down any more.
      let wider = 0, down = [0, 0], real_ = 0, air = [0, 0];
      if (!take) for (const [c, much, mirror] of list) if (c.long) { wider += much * moves.longer(stepping, c); real_ += much; for (const i of [0, 1]) { const early = 0.055 * clamp((stepping - 5) / 3, 0, 1); down[i] += much * Math.min(moves.down(c, st.phase + (st.feet[i].on ? 0 : 0.6 * early), mirror, i), moves.down(c, st.phase + (st.feet[i].on ? early : 0.08), mirror, i)); air[i] += much * swung(moves.air(c, st.phase, mirror, i), stepping, c.way === "ahead" && c.speed > 2.2 ? 1.6 : 0.4); } }
      // Hardly moving, his feet stand under his hips and not on one line.
      const apart = take ? 0 : 0.055 * clamp((1.3 - v) / 0.8, 0, 1) * (1 - Math.abs(Math.sin(way))) + 0.05 * settles_;
      const wide = take ? 1 : real_ ? usual * wider / real_ : usual;
      const loose = take ? 0 : clamp((2.35 + 0.55 * st.gait.elbow * -1 - v) / 0.6, 0, 1) * clamp((v - 0.9) / 0.5, 0, 1) * clamp(Math.cos(way) * 1.5, 0, 1);
      const sprint = take ? 0 : Math.max(0.9 * st.drive * clamp((v - 0.5) / 1, 0, 1), clamp((stepping - 4.6) / 3.4, 0, 1.2)) * (1 - runs) * Math.max(0, Math.cos(way));
      const slant = take ? 0 : clamp(way, -moves.slants(stepping), moves.slants(stepping)) * (Math.abs(way) < Math.PI / 2 ? 1 : 0);
      const swings_ = take ? 1 : clamp(1 + 0.7 * st.gait.arms - 0.25 * (st.gait.rolls < -0.4 ? 1 : 0), 0.35, 1.6) + 0.25 * sprint;
      // The pose `later` seconds from now.
      const posed = (later, to) => {
        to.fill(0);
        if (take) {
          moves.row(take.clip, take.u + later / take.long, take.mirror, to);
          for (const k of [0, 6]) { to[moves.legs + k] *= take.wide || 1; to[moves.legs + k + 1] *= Math.min(1, take.wide || 1); }
          if (take.behind) for (const i of [0, 1]) { const firm = moves.firms(take.clip, take.u + later / take.long, take.mirror, i), by = later ? take.soon : take.behind; to[moves.legs + 6 * i] += firm * by[0]; to[moves.legs + 6 * i + 1] += firm * by[1]; }
          return to;
        }
        for (const [c, much, mirror] of list) moves.turn(c, st.phase + later * v / paced(stepping, way), mirror, to, much);
        // The quick walk was recorded in a hurry. Who is in none lets his arms hang, one up to a jog, another only when he strolls.
        if (loose > 0.01) { calm_.fill(0); moves.turn(moves.calm, st.phase + later * v / paced(stepping, way), false, calm_, 1); for (let k = moves.arms; k < moves.wide; k++) to[k] = mix(to[k], calm_[k], loose); }
        // And one swings them more than another one.
        // The upper arms swing wider or less; the forearms stay as recorded, or the hands would whip round.
        if (swings_ !== 1) for (let k = moves.arms; k < moves.wide; k++) { let mean = 0; for (const [c, much, mirror] of list) mean += much * c.mean[mirror ? 1 : 0][k]; if ((k - moves.arms) % 6 < 3) to[k] = mean + swings_ * (to[k] - mean); }
        // The faster, the higher the heel comes up behind him and the knee in front. In the first steps the knee is driven forward.
        const first = take ? 0 : st.drive * clamp((v - 0.5) / 1, 0, 1) * clamp((5.5 - v) / 2, 0, 1) * (1 - runs) * Math.max(0, Math.cos(way));
        if (sprint > 0) for (const i of [0, 1]) {
          const q = st.phase + later * v / paced(stepping, way) + 0.5 * i, u = q - Math.floor(q), a = moves.legs + 6 * i;
          to[a] += 0.22 * first * bump((u - 0.72) / 0.22); to[a + 2] -= 0.08 * first * bump((u - 0.72) / 0.22);
          to[a] += SPRINT[0] * sprint * bump((u - 0.64) / 0.2); to[a + 2] -= sprint * (SPRINT[1] * bump((u - 0.58) / 0.2) + SPRINT[2] * bump((u - 0.42) / 0.1));
        }
        for (const k of [0, 6]) { to[moves.legs + k] *= wide; to[moves.legs + k + 1] = to[moves.legs + k + 1] * Math.min(1.3, wide) + (k ? apart : -apart); }
        if (slant) for (const k of [0, 6]) { const a = moves.legs + k; to[a + 1] += to[a] * Math.sin(slant); to[a] *= Math.cos(slant); }
        return to;
      };
      posed(0, mixed);
      st.strides = !take && v > 3.4 && runs < 0.5;
      // The foot he stands on when a clip begins stays down if the clip has it down a moment later.
      const soon = take && take.u * take.long < 0.08 ? 0.08 / take.long : 0;
      on = [0, 1].map((i) => (take ? moves.stands(take.clip, take.u, take.mirror, i) || (soon > 0 && st.feet[i].on && moves.stands(take.clip, soon, take.mirror, i)) : runs > 0.5 ? moved.on[i] : down[i] > 0.5 * real_));
      // From one clip into the next: what is between them at that moment goes out softly, at the speed it has.
      const o = st.join || (st.join = { clip: null, last: new Float64Array(moves.wide), fast: new Float64Array(moves.wide), off: new Float64Array(moves.wide), pull: new Float64Array(moves.wide), fresh: true }), key = take || "loop", seconds = st.passed / rate;
      if (st.jumped || o.fresh) { o.off.fill(0); o.pull.fill(0); o.fast.fill(0); o.last.set(mixed); o.fresh = false; }
      else if (seconds > 0) {
        if (o.clip !== key) {
          if (take && take.at && o.feet) o.feet.forEach(([at, fast], n) => { const c = moves.legs + 6 * (n >> 2) + n % 4; o.last[c] = mix(o.last[c], at, o.runs); o.fast[c] = mix(o.fast[c], fast, o.runs); });
          o.ball = !take && !!o.clip.at;
          posed(0.01, ahead_);
          const most = take && take.at ? 6 : 12;
          for (let c = 0; c < mixed.length; c++) { o.off[c] = o.last[c] + o.fast[c] * seconds - mixed[c]; o.pull[c] = clamp(o.fast[c] - (ahead_[c] - mixed[c]) / 0.01, -most, most); }
        } else {
          const quick = 15, e = Math.exp(-quick * seconds);
          for (let c = 0; c < mixed.length; c++) { const k = o.pull[c] + quick * o.off[c]; o.off[c] = (o.off[c] + k * seconds) * e; o.pull[c] = (o.pull[c] - quick * k * seconds) * e; }
        }
        for (let c = 0; c < mixed.length; c++) { mixed[c] += o.off[c]; o.fast[c] = (mixed[c] - o.last[c]) / seconds; o.last[c] = mixed[c]; }
      }
      o.clip = key;
      if (!take && runs > 0) {
        // The legs of a run come from the tables: a clip with the ball sets off from where those are, and what is left of it goes out of them.
        const before = o.feet; o.feet = []; o.runs = runs;
        for (const i of [0, 1]) {
          const leg = out.legs[i], a = moves.legs + 6 * i, shin = leg.thigh - leg.knee, long = THIGH * Math.cos(leg.thigh) + SHIN * Math.cos(shin), side = leg.out || 0, at = [THIGH * Math.sin(leg.thigh) + SHIN * Math.sin(shin), long * Math.sin(side), long * Math.cos(side), leg.foot || 0];
          if (o.ball) {
            const one = reach(at[0], at[1], at[2]), two = reach(at[0] + o.off[a], at[1] + o.off[a + 1], at[2] + o.off[a + 2]);
            for (const k of ["thigh", "knee", "out"]) leg[k] += runs * (two[k] - one[k]);
            leg.foot += runs * o.off[a + 3];
            for (const k of [0, 1, 2, 3]) at[k] += o.off[a + k];
          }
          o.feet.push(...at.map((v, k) => [v, before && seconds > 0 ? (v - before[4 * i + k][0]) / seconds : 0]));
        }
      } else o.feet = null;
      // A clip with the ball leads him from head to foot: nothing of the formulas goes on top of it.
      const more = gently("laid", take && take.at ? 0 : 1, 2.5);
      const [hip, pelvis, bow, tilt, lean, twist, roll] = mixed, set = (o, key, value) => { o[key] = mix(o[key] || 0, value, w); };
      const legs_ = w * (1 - runs); out.hip = mix(out.hip, hip - LOWER - (drives > 0 ? 0.4 : take ? 0 : 0.8) * (1 - Math.cos(drives)) + (take ? 0 : 0.04 * Math.min(0, drives)) - 0.075 * settles_ - (take ? 0.04 * st.plant : 0), legs_); set(out, "pelvis", pelvis + more * 0.3 * st.chest);
      // With the legs of the tables goes their pelvis: they come down where that has them.
      out.tilt = mix(out.tilt, tilt * (1 + 0.5 * (1 - lone) * st.gait.rolls), legs_);
      const sways = 1 + 0.5 * (1 - lone) * st.gait.rolls;
      out.twist = mix(out.twist, twist * (1 + 0.6 * (1 - lone) * st.gait.rolls) + more * (1 - 0.5 * lone) * st.chest, w);
      // The runners who were recorded were in no hurry: he leans forward a little more, and more still while he gets faster.
      const hurries = take ? 0 : clamp((v - 2.6) / 1.5, 0, 1) * (1 - runs) * (0.045 + 0.07 * st.drive) * Math.max(0, Math.cos(way));
      out.lean = mix(out.lean, lean + hurries + more * (st.gait.lean + clamp(out.lean - moved.lean, -0.3 * (1 - 0.5 * lone), 0.4)) + 0.12 * settles_, w); out.bow = bow * w; out.roll = roll * sways * w; out.shift *= 1 - legs_; out.sway *= 1 - (1 - 0.4 * more) * lone * w;
      // He strikes harder than the clips do: the leg goes further back before it comes.
      if (take && take.act && take.clip.act === "shot" && !take.clip.real) {
        const off = (take.u - take.by) * take.long * rate, more = curve([[-2.6, 0], [-1.25, 1], [-0.35, 0.25], [0, 0]], off) * clamp(take.act.power, 0.4, 1), a = moves.legs + 6 * take.act.foot;
        mixed[a] -= 0.20 * more; mixed[a + 2] -= 0.16 * more; mixed[a + 3] += 0.3 * more;
      }
      // For a long pass the leg comes from further back than in the clip and goes on further, for a short one less, and least when he
      // plays it as it comes.
      else if (take && take.clip.act === "pass" && take.act.foot !== undefined) {
        const off = (take.u - take.by) * take.long * rate, long = clamp((take.act.power - 0.35) / 0.5, 0, 1), first = take.act.style === "first", a = moves.legs + 6 * take.act.foot;
        const back = curve([[-2.8, 0], [-1.3, 1], [-0.35, 0.25], [0, 0]], off) * (first ? -2 : long), on = curve([[0, 0], [1.3, 1], [3, 0]], off) * (first ? -0.5 : mix(-1.5, 1, long));
        mixed[a] += 0.16 * on - 0.13 * back; mixed[a + 2] -= 0.07 * (back + on);
      }
      const bend = 0.15 * out.lean;
      // Setting off, his feet push behind him; stopping they are out in front of him, half of it by what the clip of a stop has itself.
      const tips_ = [0, 1].map((i) => (drives > 0 ? drives : drives * (take ? 0.5 : on[i] ? 1 : 0.55)) * (take && take.at ? 0.3 * more : 1));
      // A leg that swings is not behind him as far as one that pushes.
      if (drives > 0 && !take) for (const i of [0, 1]) tips_[i] *= 1 - 0.6 * ease((hip - mixed[moves.legs + 6 * i + 2] - 0.16) / 0.3);
      // Stopping hard, a foot leaves the grass before it is far behind him and goes to the next step.
      if (drives < -0.25 && legs_ > 0.5) for (const i of [0, 1]) if (mixed[moves.legs + 6 * i] < -0.3) on[i] = false;
      for (const i of [0, 1]) {
        const a = moves.legs + 6 * i, ahead = mixed[a], far = hypot(ahead, mixed[a + 1], mixed[a + 2]), most = THIGH + SHIN - 0.012, leg = out.legs[i];
        // What is too far for a leg it reaches with the heel up, lower over the ground.
        // A leg that swings forward to land does not snap straight: the last centimetres it gives way.
        const rest = THIGH + SHIN - 0.004 - NEARLY, k = st.strides && far > NEARLY ? (NEARLY + rest * (1 - Math.exp((NEARLY - far) / rest))) / far : far > most ? most / far : 1, r = reach(ahead * k, mixed[a + 1] * k, mixed[a + 2] * k);
        // Setting off he leans forward with his whole body, which no clip knows.
        if (legs_ > 0) for (const key of ["thigh", "knee", "out"]) leg[key] = mix(leg[key] || 0, r[key] - (key === "thigh" ? tips_[i] : 0), legs_);
        leg.foot = mix(leg.foot || 0, mixed[a + 3], legs_); leg.swivel = mixed[a + 4] * w * (1 - 0.5 * runs); leg.open = mixed[a + 5] * legs_;
        if (w > 0.5) { out.on[i] = on[i]; if (runs < 0.5) out.over[i] = on[i] ? 0 : take ? swung(moves.airs(take.clip, take.u, take.mirror, i), v, 0.4) : air[i] / (real_ || 1) * mix(0.5, 1, far); }
        // Hands that have something else to do, on the hips or behind the back, stay there.
        const own_ = before_[i], free = 1 - (1 - lone) * clamp(4 * (Math.abs(out.arms[i].up - own_[0]) + Math.abs(out.arms[i].elbow - own_[1]) + Math.abs(out.arms[i].fore - own_[3])), 0, 1) * clamp((2.4 - v) / 0.6, 0, 1), wa = w * free;
        const b = moves.arms + 6 * i, now_ = armed(out.arms[i], i ? 1 : -1, bend), to = [0, 3].map((n, n_) => { const q = [0, 1, 2].map((c) => mix(now_[n_][c], mixed[b + n + c], wa)), long = hypot(...q) || 1; return q.map((x) => x / long); });
        aimed(out.arms[i], i ? 1 : -1, bend, to[0], to[1], true);
        // How he carries them is his own, in a clip too; so is how tired they hang.
        const own = st.gait, arm = out.arms[i], much = wa * (1 - 0.6 * lone) * more;
        arm.elbow *= 1 + much * (0.16 * own.arms + 0.20 * own.elbow + (i ? 0.10 : -0.10) * own.uneven);
        arm.out += much * (0.12 * own.wide - 0.05 * own.arms) * clamp(v / 1.2, 0, 1);
        arm.up += much * 0.16 * own.elbow * clamp((v - 1.8) / 1.6, 0, 1);
      }
    }

    // A hard shot at goal, made to be seen from the stand: a long last step low over the grass with the kicking leg far behind him and the
    // other arm thrown back, a moment in which everything is stretched, then the whip, the leg up to the height of his chest, a
    // hop off the standing foot, and down on the foot that kicked, a step further on. Larger than men do it, in the same order.
    function strikes({ pid, act, off, m, st, out, legs, arms, limbs, blend, hop }) {
      const kicks = act.plan ? act.plan.foot : act.foot, stands = 1 - kicks, side = kicks ? 1 : -1, hard = clamp(act.power, 0.5, 1), w = curve([[-4.8, 0], [-3.2, 1], [5.0, 1], [7.8, 0]], off);
      if (w <= 0) return;
      const cos = Math.cos(st.heading), sin = Math.sin(st.heading), up = act.style === "laces" ? 0 : 1;
      for (const key of ["bow", "roll", "shift", "tilt"]) out[key] = (out[key] || 0) * (1 - w);
      limbs(legs, kicks, w, { thigh: hard * curve([[-4.8, 0.10], [-3.0, -0.60], [-1.45, -0.98], [-0.45, 0.02], [0, 0.38], [1.0, 1.15], [2.1, 1.66], [3.5, 1.56], [5.2, 0.75], [6.8, 0.30]], off),
                              knee: curve([[-4.8, 0.55], [-3.0, 0.80], [-1.35, 1.92], [-0.5, 1.45], [0, 0.50], [0.7, 0.10], [2.3, 0.10], [3.6, 0.36], [5.2, 0.62], [6.8, 0.35]], off),
                              out: side * curve([[-3, 0.15], [-1.4, 0.34], [0, 0.10], [2.0, -0.34], [4.5, 0]], off), foot: curve([[-3, 0.6], [-1.3, 0.95], [0, 0.9], [2.4, 0.8], [4.6, 0]], off) });
      act.meets = [hard * 0.38, 0.50, side * 0.10];
      // The other foot comes down beside the ball. For that he gets there a little early, and slows down over it.
      if (!act.way_) {
        const b = rolls(act.tick), to = Math.atan2(act.aim[1] - b[1], act.aim[0] - b[0]), c = Math.cos(to), d = Math.sin(to), fast = hypot(m.vx, m.vy);
        const beside = [b[0] - 0.10 * c + side * 0.30 * d, b[1] - 0.10 * d - side * 0.30 * c];
        // Not where the ball rolls through on its way there.
        const from = rolls(act.tick - 1.5), ux = from[0] - b[0], uy = from[1] - b[1], long = hypot(ux, uy), x_ = beside[0] - b[0], y_ = beside[1] - b[1], off_ = long > 0.15 ? (y_ * ux - x_ * uy) / long : 1, more = x_ * ux + y_ * uy > 0 ? Math.max(0, 0.26 - Math.abs(off_)) * (off_ < 0 ? -1 : 1) / long : 0;
        beside[0] -= uy * more; beside[1] += ux * more;
        // How far the ball is ahead and to the right of him at a moment, less what it should be.
        const gap = (time, ahead, right) => { const p = at_(pid, time), by = leaning(pid, time) || [0, 0], x = p ? b[0] - p.x - by[0] : 0, y = p ? b[1] - p.y - by[1] : 0; return p ? [clamp(x * c + y * d - ahead, -0.45, 0.6), clamp(y * c - x * d - right, -0.5, 0.5)] : [0, 0]; };
        const comes = gap(act.tick - 1.7, 0.55, side * 0.16), hits = gap(act.tick, 0.38, side * 0.16), then = at_(pid, act.tick + 1), runs = clamp((then ? hypot(then.vx, then.vy) : fast) / 2.5 - 0.5, 0, 1), brakes = Math.min(0.08, 0.5 / Math.max(1, fast)) * runs, less = [brakes * (m.vx * c + m.vy * d) - 0.25 * (1 - runs), brakes * (m.vy * c - m.vx * d)];
        act.way_ = { c, d, beside, hits, runs, on: [0, 1].map((k) => [[-5.5, 0], [-1.7, comes[k]], [0, hits[k]], [2.8, hits[k] - less[k]], [6, (k ? 0.6 : 1) * hits[k] - less[k]], [14, 0]]) };
      }
      const { c, d, beside, hits, on, runs } = act.way_, [far, wide] = on.map((list) => curve(list, off)), was = out.step || [0, 0], left = Math.max(0.05, -off / rate);
      out.step = [was[0] + far * c - wide * d, was[1] + far * d + wide * c];
      if (off < 0) { const u = (hits[0] - far) / left, v = (hits[1] - wide) / left; out.push = [u * c - v * d, u * d + v * c]; }
      // Once it is down the leg is worked out for where it stands, and for where he was drawn a picture ago: others and the ball move him too.
      out.base = [m.x + out.step[0], m.y + out.step[1]];
      const foot = st.feet[stands], [fx, fy] = foot.on && off > -1.9 ? [foot.at[0] - 0.12 * cos, foot.at[1] - 0.12 * sin] : beside, more = st.more || [0, 0], ex = fx - m.x - out.step[0] - more[0], ey = fy - m.y - out.step[1] - more[1], at = clamp(ex * cos + ey * sin, -0.5, 0.56), next_ = ey * cos - ex * sin, next = clamp(next_, -0.44, 0.44), tips = -side * curve([[-3.4, 0.04], [-1.2, 0.26], [0, 0.33], [1.6, 0.24], [4, 0.04]], off), hip = curve([[-4.8, 0.90], [-2.8, 0.87], [-1.7, 0.80], [0, 0.82], [1.5, mix(0.84, 0.90, runs)], [3, mix(0.88, 0.93, runs)], [7, 0.92]], off);
      // The body leans, so the place on the grass is worked out in the leaning body.
      const cs = Math.cos(tips), ss = Math.sin(tips), up_ = ANKLE - 0.1 * Math.abs(ss), stand = reach(at, next * cs - up_ * ss - (stands ? HIP : -HIP), hip - next * ss - up_ * cs);
      const fly = { thigh: curve([[-4.4, -0.1], [-3.0, 0.75], [-2.0, 0.62], [1.6, -0.35], [3.2, -0.42], [5, -0.2]], off), knee: curve([[-4.4, 0.7], [-3.0, 1.0], [-2.0, 0.25], [1.6, 0.3], [3.2, 0.95], [5, 0.9]], off) };
      // Who did not run up to it stays on that foot.
      const down = curve([[-2.4, 0], [-1.7, 1], [1.3, 1], [2.2, 1 - runs]], off);
      limbs(legs, stands, w, { thigh: mix(fly.thigh, stand.thigh, down), knee: mix(fly.knee, stand.knee, down), out: mix(-side * 0.05, stand.out, down), foot: mix(0.5, 0, down) });
      out.on[stands] = w > 0.6 && off > -1.8 && off < (runs < 0.3 ? 6 : 1.5) && at > -0.44 && Math.abs(next_) < 0.42;
      // Arms, shoulders and hips against each other.
      limbs(arms, stands, w, { up: curve([[-4, 0.1], [-1.5, -0.55], [0, 0.20], [1.7, 1.0], [4, 0.3]], off), elbow: 0.28, out: curve([[-4.4, 0.4], [-2.2, 1.40], [-0.5, 1.30], [1.8, 0.35], [5, 0.3]], off), fore: curve([[-2, 1.2], [0, 0.8], [1.8, -0.5]], off) });
      limbs(arms, kicks, w, { up: curve([[-3.4, 0.1], [-1.5, 0.75], [1.6, -0.95], [4.2, -0.2]], off), elbow: 0.65, out: curve([[-3, 0.3], [0, 0.65], [2, 0.8], [5, 0.3]], off), fore: 0.35 });
      const opens = curve([[-4, 0.05], [-1.5, 0.60], [0, 0.05], [1.9, -0.62], [5, 0]], off);
      // Against the way the ball goes, whichever way he runs.
      const faces = clamp(angle(st.heading, Math.atan2(d, c)), -0.6, 0.6);
      blend(out, "pelvis", faces + side * opens, w); blend(out, "twist", faces + side * -0.72 * opens, w);
      for (const i of [0, 1]) { const a = arms[i], sign = i === stands ? 1 : -1; a.raise = w * (0.035 * clamp(a.out, 0, 1) + 0.02); a.draw = w * sign * curve([[-3.5, 0], [-1.5, -0.05], [1.7, 0.06], [4.5, 0]], off); }
      blend(out, "lean", curve([[-4, 0.1], [-1.6, -0.24 - 0.1 * up], [0, 0.07 - 0.45 * up], [1.5, 0.28 - 0.3 * up], [3.4, 0.24], [6, 0.12]], off), w);
      out.sway = mix(out.sway, tips, w); out.hip = mix(out.hip, hip, w); out.keeps = w;
      out.nod = mix(out.nod, curve([[-3.4, 0.1], [-1.8, 0.5], [0.8, 0.5], [2.6, -0.05]], off), w); out.look *= 1 - w;
      const high = Math.max(0, 1 - ((off - 2.9) / 1.6) ** 2);
      hop.hopped = Math.max(hop.hopped, 0.13 * high * runs * w); hop.flies = Math.max(hop.flies, clamp(high / 0.4, 0, 1) * runs * w);
    }

    // What he does with the ball or his body on top of how he moves. It stands apart from pose(): most men do nothing of the kind
    // at a given moment, and a function as long as both together is never compiled to fast code.
    function acting({ act, off, now, pid, m, ball, st, self, own, looking, away, speed, run, walk, cos, sin, out, legs, arms, limbs, blend, play, hop, knees }) {
      let w = {
        kick: () => { const { long } = KICKS[act.style]; return act.first ? curve([[-2.6, 0], [-1.3, 1], [1.2, 1], [3.8, 0]], off) : curve([[-3.4 - long, 0], [-1.9 - 0.4 * long, 1], [1.6 + long, 1], [5 + 1.5 * long, 0]], off); },
        header: () => { const T = flight(act.jump); return curve([[-T - 3.2, 0], [-T - 1.4, 1], [T + 1.3, 1], [T + 4, 0]], off); },
        touch: () => curve([[-4.4, 0], [-0.8, 1], [0.8, 1], [5, 0]], off),
        throw: () => curve([[-9, 0], [-5, 1], [2, 1], [5, 0]], off),
        lunge: () => curve([[-3, 0], [-0.3, 1], [1.5, 1], [7, 0]], off),
        swerve: () => curve([[-6, 0], [-4, 1], [2, 1], [5, 0]], off),
        slide: () => curve([[-5, 0], [-0.8, 1], [9, 1], [13, 0]], off),
        bar: () => curve([[-3.5, 0], [-0.8, 1], [1.5, 1], [7, 0]], off),
        hurl: () => curve([[-6, 0], [-4, 1], [2, 1], [6, 0]], off),
        block: () => curve([[-4, 0], [-1, 1], [3, 1], [8, 0]], off),
        dive: () => curve([[-4.2, 0], [-0.6, 1], [act.to - 4, 1], [act.to, 0]], off),
        fall: () => curve([[0, 0], [1.5, 1], [(act.end || 57) - 3, 1], [act.end || 60, 0]], off),
        stumble: () => curve([[-0.5, 0], [1.8, 1], [5, 0.8], [9, 0]], off),
        put: () => curve([[-7, 0], [-2.5, 1], [0.5, 1], [6, 0]], off),
        shove: () => curve([[-2.5, 0], [0, 1], [2, 1], [7, 0]], off),
        protest: () => curve([[-4, 0], [0, 1], [act.to - 6, 1], [act.to, 0]], off),
        clap: () => curve([[-3, 0], [0, 1], [act.to - 4, 1], [act.to, 0]], off),
        warm: () => curve([[-2, 0], [0, 1], [act.to - 3, 1], [act.to, 0]], off),
        slap: () => curve([[-4, 0], [-0.5, 1], [0.5, 1], [4, 0]], off),
        board: () => curve([[-4, 0], [2, 1], [act.to - 5, 1], [act.to, 0]], off),
        play_on: () => curve([[-3, 0], [0.5, 1], [act.to - 5, 1], [act.to, 0]], off),
        signal: () => curve([[-3, 0], [0, 1], [act.to - 5, 1], [act.to, 0]], off),
        card: () => curve([[-3, 0], [0, 1], [act.to - 5, 1], [act.to, 0]], off),
        joy: () => curve([[0, 0], [4, 1], [act.to - 1, 1], [act.to, 0.8]], off),
        gloom: () => curve([[0, 0], [8, 1], [act.to, 1]], off),
      }[act.kind]();
      if (act.kind === "kick") {
        if (act.foot === undefined) act.foot = kicksWith(act, own, angle(st.heading, looking), away);
        const kicks = act.foot, stands = 1 - kicks, side = kicks ? 1 : -1, k = KICKS[act.style] || KICKS.inside, hard = act.power, long = k.long;
        // The leg goes back with the knee bent, the thigh leads, the shin whips through; how far it swings on is what one sees
        // from afar: a pass stops short, a shot ends high in front of him, a lofted ball wraps round it.
        out.sway *= 1 - 0.7 * w;
        const back = k.back * mix(0.75, 1, hard) * (act.first ? 0.6 : 1), on = k.on * mix(0.75, 1, hard), at_once = act.first && off < 0 ? 1.4 * off : off;
        limbs(legs, kicks, w, { thigh: curve([[-3.2 - long, 0.05], [-1.5, -back], [-0.45, mix(-back, k.hit, 0.72)], [0, k.hit], [1.6, on], [2.6, on * 0.9], [6, 0.2]], at_once),
                                knee: curve([[-3.2 - long, 0.35], [-1.3, k.bent], [-0.45, k.bent * 0.72], [0, k.knee], [1.1, k.after], [2.6, k.after + 0.15], [6, 0.35]], at_once),
                                out: side * curve([[-1.5, 0.16], [0, 0.07], [1.8, k.round], [5, 0]], off),
                                foot: curve([[-3, 0.5], [-1.3, mix(k.toes, 0.9, 0.5)], [-0.3, k.toes], [1.4, k.toes], [6, 0]], at_once) });
        act.meets = [k.hit, k.knee, side * 0.07];
        legs[kicks].open = side * k.open * curve([[-2.8, 0], [-0.9, 1], [1.3, 1], [4, 0]], off) * w;
        // The other foot comes down beside the ball and stays there while the body goes over it.
        if (act.beside === undefined || off < -1.6) {
          const b = act.hit || shown.at || ball, to_ = act.aim ? Math.atan2(act.aim[1] - b[1], act.aim[0] - b[0]) : st.heading;
          act.beside = [b[0] - 0.07 * Math.cos(to_) + side * 0.25 * Math.sin(to_), b[1] - 0.07 * Math.sin(to_) - side * 0.25 * Math.cos(to_)];
        }
        const ex = act.beside[0] - m.x, ey = act.beside[1] - m.y, at = clamp(ex * cos + ey * sin, -0.5, 0.5), next_ = clamp(ey * cos - ex * sin, -0.34, 0.34);
        const drop = HIP_STANDING - 0.04 - k.down - ANKLE;
        const stand = reach(at - 0.06, next_, drop);
        const down = curve([[-3, 0], [-1.8, 1], [1.8, 1], [4, 0]], off) * (act.first ? 1 - 0.7 * run : 1);
        limbs(legs, stands, down, { thigh: stand.thigh, knee: stand.knee, out: stand.out, foot: 0.75 * long * clamp((-0.12 - at) / 0.3, 0, 1) });
        out.on[stands] = off > -2 && off < 2.4 && at > -0.42;
        // The other arm goes far out before he hits it, for the balance, and swings in front of the chest with the kick.
        const swing = k.arms, early = curve([[-6.5, 0], [-3.2, 1], [2.5, 1], [6.5, 0]], off);
        limbs(arms, stands, early, { up: curve([[-4, 0.1], [-1.5, -0.55 * swing], [1.5, 0.85 * swing]], off), elbow: 0.45, out: 0.3 + curve([[-5, 0.35], [-2.2, 1.1], [0.3, 0.9], [2, 0.35]], off) * swing,
                                     fore: 0.3 + curve([[-2.2, 0.9], [2, -0.5]], off) * swing });
        limbs(arms, kicks, w, { up: curve([[-1.5, 0.35 * swing], [1.5, -0.8 * swing]], off), elbow: 0.7, out: 0.25 + 0.45 * swing, fore: 0.2 + 0.3 * swing });
        // Over the ball to keep it down, leaning back to get it up, and always a little away from it.
        blend(out, "lean", curve([[-3, 0.08], [-1.4, k.lean[0]], [0, k.lean[1]], [2, k.lean[2]], [5, 0.1]], off), w);
        // To get it up he falls back with his whole body, over the heel of the standing foot.
        if (k.tip) out.tipAhead = k.tip * curve([[-3, 0], [-1, 0.7], [0.4, 1], [2, 0.8], [5, 0]], off);
        if (act.style === "laces" && hard > 0.8) out.lift = 0.07 * w * curve([[1.6, 0], [2.6, 1], [4.2, 0]], off) * run;
        const turn = k.turn;
        blend(out, "twist", side * curve([[-1.8, 0.55 * turn], [1.5, -0.5 * turn]], off), w);
        out.pelvis = mix(out.pelvis, side * curve([[-1.8, 0.45 * turn], [1.5, -0.55 * turn]], off), w);
        out.sway -= curve([[-2.8, 0.05], [-0.9, 1], [1.2, 0.8], [3, 0.2]], off) * k.away * side * w;
        // Eyes on the ball until it has gone.
        out.nod = mix(out.nod, curve([[-3.4, 0.1], [-1.8, 0.55], [0.8, 0.55], [3, 0.0]], off), w); out.look *= 1 - curve([[-4, 0], [-2.2, 0.95], [0.8, 0.9], [2.5, 0]], off);
      } else if (act.kind === "touch") {
        // The foot goes to meet the ball and gives way with it; standing he takes a slow one under his sole, a high one on
        // the thigh or the chest. If he goes on to the side he takes it across his body, and turns with it.
        const round = typeof act.goes === "number" ? angle(st.heading, act.goes) : 0, turns = Math.abs(round) > 0.55 ? clamp(Math.abs(round) / 1.4, 0, 1) : 0;
        const right_ = away * Math.sin(angle(st.heading, looking));
        // He runs so that he has the ball in front of him then, not under him: up to a step he hangs back or hurries for it.
        if (!real && !act.spot) {
          const then = at_(pid, act.tick) || m, came = rolls(act.tick - 3), b = act.meet || rolls(act.tick), pace_ = hypot(then.vx, then.vy);
          const to = pace_ > 1 ? Math.atan2(then.vy, then.vx) : Math.atan2(came[1] - then.y, came[0] - then.x), c = Math.cos(to), d = Math.sin(to);
          const dx = b[0] - then.x, dy = b[1] - then.y, front = dx * c + dy * d, right = dy * c - dx * d;
          const part = !act.meet || act.high < 0.68 ? 0.34 + 0.03 * Math.min(pace_, 5) : act.high < 1.05 ? 0.36 : 0.20, wide = act.meet && act.high > 1.05 ? 0.03 : 0.2;
          const on = clamp(front - part, -0.5, act.meet ? 0.5 : 0.25), by = right - clamp(right, -wide, wide), most = act.meet || b[2] <= 0.6 ? 1 : 0;
          act.spot = [(on * c - clamp(by, -0.4, 0.4) * d) * most, (on * d + clamp(by, -0.4, 0.4) * c) * most];
        }
        const there = curve([[-6, 0], [-0.5, 1], [0.5, 1], [5, 0]], off);
        if (!real) out.step = [act.spot[0] * there, act.spot[1] * there];
        if (act.foot === undefined || (off < -1.2 && !act.sole)) act.foot = Math.abs(right_) > 0.28 || !turns ? (right_ < 0 ? 0 : 1) : round > 0 ? 0 : 1;
        const with_ = act.foot === undefined ? 1 : act.foot, side = with_ ? 1 : -1, high = act.high || 0, soft = 1 - 0.45 * run;
        if (act.sole === undefined && off > -3) act.sole = high < 0.15 && act.hard < 9 && speed < 1.4 && !turns;
        const his = legs[with_], lifted = clamp(high / 0.5, 0, 1), lies_ = act.meet ? Math.acos(clamp((1.115 - high) / 0.34, 0.05, 0.42)) : 1.45;
        act.meets = act.sole ? [0.72, 0.75, 0.05 * side]
          : [mix(his.thigh, 0.53 + 0.58 * lifted, 0.95 * soft), mix(his.knee, 0.42 + 0.6 * lifted, 0.95 * soft), mix(his.out, side * mix(0.12, -0.1 * turns, 0.5), 0.95 * soft)];
        if (act.sole) {
          limbs(legs, with_, w, { thigh: 0.72, knee: 0.75, out: 0.05 * side, foot: -0.35 });
        } else if (high < 0.68) {
          // A little off the ground to meet it, then back with it.
          const lifts = clamp(high / 0.5, 0, 1);
          limbs(legs, with_, 0.95 * w * soft, { thigh: curve([[-2.2, 0.42 + 0.55 * lifts], [-0.2, 0.55 + 0.6 * lifts], [1.2, 0.22 + 0.4 * lifts], [3.5, 0.1]], off), knee: curve([[-2.2, 0.5 + 0.6 * lifts], [0, 0.42 + 0.6 * lifts], [1.4, 0.55 + 0.4 * lifts]], off), out: side * mix(0.12, -0.1 * turns, ease((off + 0.5) / 2)), foot: -0.12 });
          legs[with_].open = side * mix(1.05, 0.5, lifts) * w * soft;
          limbs(legs, 1 - with_, 0.6 * w * (1 - run), { thigh: 0.22, knee: 0.42, out: -0.06 * side });
        } else if (high < 1.05) {
          limbs(legs, with_, w * soft, { thigh: lies_ * curve([[-2.4, 0.7], [-0.2, 1], [1.4, 0.72], [4, 0.3]], off), knee: curve([[-2, 1.2], [0, 1.35], [2, 1.0]], off), out: 0.12 * side, foot: 0.4 });
          // On the other leg he gets down as far as the ball is too low for it.
          const stand = reach(-0.04, -0.12 * side, HIP_STANDING - clamp(1.0 - high, 0, 0.2) - ANKLE);
          if (act.meet) limbs(legs, 1 - with_, w * soft * (1 - run), { thigh: stand.thigh, knee: stand.knee, out: stand.out });
        } else for (const i of [0, 1]) limbs(legs, i, 0.8 * w * (1 - run), { thigh: 0.35, knee: 0.75, out: (i ? 1 : -1) * 0.1 });
        const chest_ = high >= 1.05;
        for (const i of [0, 1]) limbs(arms, i, 0.85 * w, { up: chest_ ? -0.35 : 0.05, elbow: chest_ ? 0.95 : 0.75, out: chest_ ? 0.95 : i === with_ ? 0.45 : 0.7, across: chest_ ? 0 : 0.2 });
        if (act.meet && high >= 1.05) {
          const missing = high - (high > 1.6 ? self.tall - 0.13 : 1.30 * self.tall / BODY), T = flight(missing);
          if (missing > 0.04) { out.lift += missing * Math.max(0, 1 - (off / T) ** 2); hop.flies = Math.max(hop.flies, clamp((1 - (off / T) ** 2) / 0.4, 0, 1) * clamp(missing / 0.15, 0, 1)); }
          else for (const i of [0, 1]) { const stand = reach((i ? 1 : -1) * 0.1, (i ? 1 : -1) * 0.14, HIP_STANDING + Math.max(-0.3, missing) - ANKLE); limbs(legs, i, w * (1 - run), { thigh: stand.thigh, knee: stand.knee, out: stand.out }); }
        }
        // The chest goes out to meet it and gives way.
        blend(out, "lean", chest_ ? curve([[-2.5, -0.1], [-0.3, -0.36], [1.4, 0.02], [3.5, 0.12]], off) : 0.18, 0.9 * w);
        // The shoulders go first where he turns to.
        if (turns) { out.twist += 0.4 * Math.sign(round) * turns * curve([[-3, 0], [-0.5, 1], [2, 0.6], [5, 0]], off); out.sway += 0.13 * Math.sign(round) * turns * curve([[-2, 0], [0.5, 1], [4, 0]], off); }
        out.nod = mix(out.nod, chest_ ? 0.45 : 0.52, w);
      } else if (act.kind === "header") {
        // T ticks up and T down, as long as a jump of that height takes. Before it he gets down and swings his arms back,
        // on the way up they come forward and out; he arches, snaps forward with the hit, and gives way when he lands.
        const jump = act.jump > 0.12 ? act.jump : 0, T = flight(jump), first = act.first === undefined ? (act.first = st.phase < 0.5 ? 1 : 0) : act.first;
        if (jump) {
          const u = off / T, one = act.run === undefined ? (act.run = run) : act.run;
          // One path for the hips from the crouch to the landing: they leave the ground as fast as the jump needs and come down
          // as fast, so nothing starts or stops at once. The legs on the ground stand under it.
          const quick = 2 * jump / T, dip = 0.6 * quick, sink = 0.65 * quick, top = HIP_STANDING + 0.05;
          const high = Math.abs(u) <= 1 ? jump * (1 - u * u)
            : u < 0 ? off < -T - 1.2 ? -dip * ease((off + T + 3.6) / 2.4) : along(-dip, 0, 0, quick * 1.2, (off + T + 1.2) / 1.2)
            : off < T + 1.3 ? along(0, -sink, -quick * 1.3, 0, (off - T) / 1.3) : -sink * (1 - ease((off - T - 1.3) / 2.7));
          hop.rides = w; out.lift = w * (top + high - out.hip);
          // Out of a run he takes off from one foot and the other knee goes up, from standing from both.
          const legs_ = (i) => {
            const up = i === first ? one : 0;
            limbs(legs, i, w, { thigh: curve([[-T - 3, 0.15], [-T - 1.2, 0.75], [-T, mix(-0.12, 0.9, up)], [-0.5 * T, mix(-0.28, 1.1, up)], [-0.12 * T, mix(-0.42, 0.35, up)], [0.35 * T, mix(0.30, 0.42, up)], [T, 0.26], [T + 1.3, 0.66], [T + 3.5, 0.12]], off),
                                knee: curve([[-T - 3, 0.3], [-T - 1.2, 1.3], [-T, mix(0.10, 1.2, up)], [-0.5 * T, mix(0.85, 1.35, up)], [-0.12 * T, mix(1.25, 1.0, up)], [0.35 * T, 0.6], [T, 0.3], [T + 1.3, 1.15], [T + 3.5, 0.3]], off),
                                foot: curve([[-T - 1.2, 0.1], [-T, 0.95], [0, 0.9], [0.7 * T, 0.4], [T, 0.15], [T + 1.3, 0]], off), out: (i ? 1 : -1) * 0.08 });
          };
          const firm = w * (1 - ease((T - Math.abs(off)) / 0.6 + 0.4));
          for (const i of [0, 1]) {
            legs_(i);
            const leg = legs[i], free = i !== first ? 0 : one;
            // The knee that goes up first has already left the ground, on landing both are under him.
            const bears = firm * (off < 0 ? 1 - free * ease((off + T + 1.2) / 0.8) : 1);
            if (bears < 0.01) continue;
            const foot = leg.foot || 0, ahead = THIGH * Math.sin(leg.thigh) - SHIN * Math.sin(leg.knee - leg.thigh);
            const stand = reach(ahead, (i ? 1 : -1) * 0.12, out.hip + out.lift - ankleOver(0, foot)[1]);
            limbs(legs, i, bears, { thigh: stand.thigh, knee: stand.knee, out: stand.out });
          }
          for (const i of [0, 1]) limbs(arms, i, w, { up: curve([[-T - 3, 0], [-T - 1.2, -0.85], [-T, 0.35], [-0.5 * T, 0.75], [0, 0.1], [T, -0.05], [T + 1.3, 0.25], [T + 3.5, 0]], off),
                                                      elbow: curve([[-T - 1.2, 0.5], [-0.5 * T, 1.2], [0, 1.1], [T, 0.7]], off),
                                                      out: curve([[-T - 1.2, 0.35], [-T, 0.4], [-0.4 * T, 0.95], [0.5 * T, 0.95], [T + 1.3, 0.55], [T + 3.5, 0.2]], off), fore: curve([[-T, 0.1], [-0.4 * T, 0.65], [T, 0.3]], off) });
          hop.flies = clamp((1 - u * u) / 0.3, 0, 1);
          // Beside another man the near arm feels for him and keeps him off, bent and not above the shoulder, and he leans against him.
          const lean_ = st.touch * w * Math.sin(angle(st.heading, st.dir)), near_ = lean_ > 0 ? 1 : 0;
          limbs(arms, near_, clamp(1.5 * Math.abs(lean_), 0, 0.85), { up: 0.35, elbow: 1.15, out: 0.95, fore: 0.35 });
          out.sway += 0.16 * lean_;
        } else {
          // One that comes lower than his forehead he goes down for.
          const drop = clamp(self.tall - 0.12 - (act.high || 9), 0, 0.32) + 0.03;
          for (const i of [0, 1]) {
            const stand = reach((i === first ? 1 : -1) * 0.16, (i ? 1 : -1) * 0.12, HIP_STANDING - drop - ANKLE);
            limbs(legs, i, w * (1 - run), { thigh: stand.thigh, knee: stand.knee, out: stand.out });
            limbs(arms, i, 0.6 * w, { up: curve([[-3, -0.4], [0, 0.1]], off), elbow: 0.9, out: 0.65, fore: 0.4 });
          }
        }
        blend(out, "lean", act.beaten ? curve([[-T - 1.2, jump ? 0.3 : 0], [-T, 0.05], [T, 0.05], [T + 1.3, 0.25]], off)
          // To take the ball down he does not hit it: he leans back under it, and neck and trunk give way.
          : act.soft ? curve([[-T - 2.5, 0], [-T - 1.2, jump ? 0.28 : 0], [-0.5 * T, -0.10], [0, -0.13], [0.9, -0.27], [T + 0.5, -0.05], [T + 1.6, 0.22], [T + 4, 0.05]], off)
          : curve([[-T - 2.5, 0], [-T - 1.2, jump ? 0.32 : 0], [-0.45 * T, -0.34], [-0.15 * T, -0.38], [0.6, 0.3], [T, 0.2], [T + 1.3, 0.3], [T + 3.5, 0.05]], off), w);
        out.nod = act.beaten ? 0 : act.soft ? curve([[-3, -0.25], [-0.2, -0.30], [1, -0.42], [2.5, 0.35], [5, 0.45], [8, 0.2]], off) * w : curve([[-1.5, -0.4], [0.5, 1], [3, 0]], off) * w;
        // His forehead to where the ball is. In the air nobody changes his way: he flies straight on past that place, and what
        // that is away from the recording he makes up on the ground before and after.
        const fly = act.fly || (act.fly = [-T, 0, T].map((t) => at_(pid, act.tick + t) || m));      // he may only just have come on
        const [up, mid, down] = fly, far_ = hypot(down.x - up.x, down.y - up.y) < 2.4 * T ? 1 : 0;
        const part_ = act.soft ? 0.04 : 0.12, ex = act.ball[0] - mid.x - part_ * cos, ey = act.ball[1] - mid.y - part_ * sin, gone = hypot(ex, ey), part = clamp(gone, 0, act.beaten ? 0.25 : 0.65) / Math.max(0.01, gone);
        act.goes = ["x", "y"].map((at) => (down[at] - up[at]) / (2 * T) * far_);
        out.step = [["x", "vx", ex * part, m.x], ["y", "vy", ey * part, m.y]].map(([at, fast, gap, here], n) => {
          const v = act.goes[n], is = (t) => mid[at] + gap + v * t;
          if (off < -T) return along(0, is(-T) - up[at], 0, (v - up[fast] / rate) * 5, clamp((off + T + 5) / 5, 0, 1));
          if (off > T) return along(is(T) - down[at], 0, (v - down[fast] / rate) * 7, 0, clamp((off - T) / 7, 0, 1));
          return is(off) - here;
        });
      } else if (act.kind === "throw") {
        for (const i of [0, 1]) {
          // Up over his head, back behind it with bent elbows, and over the top: the arms follow the ball.
          if (real) limbs(arms, i, w, { up: curve([[-9, 1.0], [-7.6, 1.9], [-6, 2.65], [-3.8, 2.9], [-2, 3.1], [0, 2.85], [1.4, 1.9], [5, 0.7]], off), elbow: curve([[-9, 1.1], [-7.6, 1.0], [-6, 0.75], [-3.8, 0.8], [-2, 1.2], [0, 0.3], [2, 0.12], [5, 0.4]], off), out: 0 });
          else limbs(arms, i, w, { up: curve([[-3, 3.0], [0, 2.7], [2, 1.7]], off), elbow: curve([[-4, 0.3], [-2, 0.9], [0, 0.1]], off), out: 0 });
          arms[i].inward = 0.15 * w;
        }
        limbs(legs, 0, w, { thigh: 0.35, knee: 0.25 }); limbs(legs, 1, w, { thigh: -0.3, knee: 0.2 });
        blend(out, "lean", curve([[-4, 0], [-1.5, -0.3], [1, 0.25]], off), w);
      } else if (act.kind === "lunge") {
        // Down on the bent standing leg, what his legs are too short for he makes up with a step. Head-on he blocks it:
        // the inside of the foot, the weight over the ball. Otherwise he pokes it away: a long leg, the toes first, the body stays back.
        const seen = off <= 0 && shown.at ? shown.at : act.hit || act.ball, late = ease((off + 2.6) / 1.6);
        const dx = mix(act.ball[0], seen[0], late) - m.x, dy = mix(act.ball[1], seen[1], late) - m.y, poke = act.poke || 0;
        const metres = clamp(hypot(dx, dy), 0.35, 2.3), to = angle(st.heading, Math.atan2(dy, dx)), far = clamp(metres, 0.45, mix(0.62, 0.86, poke)), step = Math.min(metres, hypot(dx, dy)) - far;
        if (act.foot === undefined || off < -1.6) act.foot = Math.abs(to) < 0.1 && act.foot !== undefined ? act.foot : to < 0 ? 0 : 1;
        const kicks = act.foot, stands = 1 - kicks, side = kicks ? 1 : -1, down = HIP_STANDING - mix(0.20, 0.25, poke);
        const leg = reach(far * Math.cos(to), far * Math.sin(to), down - ANKLE - 0.03), other = reach(mix(-0.10, -0.22, poke), -side * mix(0.15, 0.10, poke), down - ANKLE);
        limbs(legs, kicks, w, { thigh: leg.thigh, knee: leg.knee, out: leg.out, foot: mix(-0.15, 0.25, poke) });
        legs[kicks].open = side * mix(1.15, 0.35, poke) * w;
        limbs(legs, stands, w, { thigh: other.thigh, knee: other.knee, out: other.out, foot: mix(0.2, 0.45, poke) });
        limbs(arms, kicks, w, { up: mix(-0.25, -0.55, poke), elbow: 0.6, out: mix(0.55, 0.8, poke) }); limbs(arms, stands, w, { up: mix(0.3, 0.6, poke), elbow: 0.8, out: mix(0.6, 0.75, poke) });
        blend(out, "lean", mix(0.36, 0.16, poke), w); blend(out, "twist", -0.3 * side, w);
        out.nod = mix(out.nod, 0.35, w);
        out.step = [step * w * dx / Math.max(0.01, hypot(dx, dy)), step * w * dy / Math.max(0.01, hypot(dx, dy))];
      } else if (act.kind === "swerve") {
        // `side` is where the other man is: he shifts his weight towards him, then away, one leg stepping wide.
        if (act.side === undefined) act.side = angle(st.heading, Math.atan2(act.man[1] - m.y, act.man[0] - m.x)) > 0 ? 1 : -1;
        const shift = act.side * curve([[-6, 0], [-3.4, 1], [-1.4, 0], [0.4, -1.1], [5, 0]], off), wide = act.side > 0 ? 1 : 0;
        out.sway = clamp(out.sway + 0.26 * shift, -0.42, 0.42);
        blend(out, "twist", 0.4 * shift, w); out.hip -= 0.05 * w;
        for (const i of [0, 1]) blend(arms[i], "out", 0.7, 0.8 * w);
        legs[wide].out += 0.25 * act.side * Math.max(0, shift * act.side) * w;
        legs[1 - wide].out -= 0.25 * act.side * Math.max(0, -shift * act.side) * w;
        // Every other time his foot goes round the ball first, from the inside out, and only then he goes.
        if (Math.round(act.tick) % 2) {
          const u = clamp((off + 5.6) / 3.2, 0, 1), over_ = Math.sin(Math.PI * u);
          if (over_ > 0) limbs(legs, wide, 0.9 * over_ * (1 - 0.4 * run), { thigh: 0.72 + 0.15 * over_, knee: 0.62, out: act.side * mix(-0.30, 0.42, ease(u)), foot: 0.35 });
        }
        out.aside = -act.side * 0.34 * curve([[-2, 0], [0, 1], [3, 0.7], [5, 0]], off);
      } else if (act.kind === "slide") {
        // The leg on the side of the ball goes to it.
        if (act.foot === undefined) act.foot = angle(st.heading, Math.atan2(act.ball[1] - m.y, act.ball[0] - m.x)) < -0.1 ? 0 : 1;
        play(act.foot ? SLIDE : SLIDE_LEFT, off, w);
      } else if (act.kind === "bar") {
        // A shot or a pass he gets in the way of. Low: a long leg across, the arms behind his back; high: he turns away from it in a jump.
        const dx = act.ball[0] - m.x, dy = act.ball[1] - m.y, metres = hypot(dx, dy), to = angle(st.heading, Math.atan2(dy, dx));
        if (act.foot === undefined) act.foot = Math.abs(to) > 0.15 ? (to < 0 ? 0 : 1) : ownNumber(pid) % 2;
        const with_ = act.foot, side = with_ ? 1 : -1, high = clamp((act.high - 0.7) / 0.4, 0, 1), far = clamp(metres, 0.4, 0.92), drop = HIP_STANDING - 0.17;
        const leg = reach(far * Math.cos(to), far * Math.sin(to) + 0.06 * side, drop - ANKLE - clamp(act.high, 0, 0.6)), other = reach(-0.12, -side * 0.14, drop - ANKLE);
        limbs(legs, with_, w * (1 - high), { thigh: leg.thigh, knee: leg.knee, out: leg.out, foot: -0.2 });
        legs[with_].open = side * 0.9 * w * (1 - high);
        limbs(legs, 1 - with_, w * (1 - high), { thigh: other.thigh, knee: other.knee, out: other.out, foot: 0.25 });
        if (high) {
          limbs(legs, with_, w * high, { thigh: 1.05, knee: 1.5, out: -0.15 * side }); limbs(legs, 1 - with_, w * high, { thigh: -0.1, knee: 0.5 });
          out.lift = 0.28 * high * Math.max(0, 1 - (off / 2.4) ** 2);
          blend(out, "twist", -0.75 * side, w * high); out.look += 0.5 * side * w * high;
        }
        for (const i of [0, 1]) limbs(arms, i, w, high ? { up: 0.55, elbow: 1.5, out: 0.15, fore: -0.25 } : { up: -0.62, elbow: 0.75, out: 0.38, fore: -0.45 });
        blend(out, "lean", high ? 0.05 : 0.22, w); out.nod = mix(out.nod, high ? 0.3 : 0.35, w);
        const step = clamp(metres - far, 0, 1.1) * w;
        out.step = [step * dx / Math.max(0.01, metres), step * dy / Math.max(0.01, metres)];
      } else if (act.kind === "hurl" && act.rolls) {
        // He rolls it out: the left foot steps forward, he gets down on it, the arm swings back and goes low past the knee.
        limbs(arms, 1, w, { up: curve([[-5, 0.4], [-3.2, -0.75], [-1.8, -0.7], [0, 0.95], [1.6, 1.7], [4, 0.6]], off), elbow: curve([[-5, 0.8], [-3, 0.25], [0, 0.05], [2, 0.3]], off), out: 0.14, fore: 0.05 });
        limbs(arms, 0, w, { up: curve([[-4, 0.5], [-1.8, 0.7], [1, -0.2]], off), elbow: 0.6, out: curve([[-4, 0.3], [-1, 0.75], [3, 0.4]], off) });
        limbs(legs, 0, w, { thigh: curve([[-5, 0.2], [-2.6, 0.95], [-1.4, 1.15], [1, 1.25], [4, 0.4]], off), knee: curve([[-5, 0.4], [-2.6, 0.95], [-1.4, 1.2], [1, 1.45], [4, 0.6]], off), foot: curve([[-3, -0.2], [-1.4, 0]], off) });
        limbs(legs, 1, w, { thigh: curve([[-3.5, 0], [-1.2, -0.42], [1, -0.35], [4, 0.2]], off), knee: curve([[-3.5, 0.4], [-1.2, 0.85], [1, 1.15], [4, 0.6]], off), foot: curve([[-3, 0.1], [-1, 1.0], [2, 0.9], [4, 0.2]], off) });
        blend(out, "twist", curve([[-4.5, 0], [-2.4, 0.4], [0.4, -0.15], [3, 0]], off), w); blend(out, "lean", curve([[-4.5, 0.1], [-2, 0.55], [0, 0.95], [1.5, 0.9], [4.5, 0.15]], off), w);
        out.nod = mix(out.nod, curve([[-3, 0.1], [0, -0.55], [3, -0.2]], off), w);
      } else if (act.kind === "hurl") {
        // The keeper throws it out: the right arm goes back, over the top and down across him; the left foot steps forward.
        limbs(arms, 1, w, { up: curve([[-4, -0.6], [-2.2, -1.1], [-0.8, 1.9], [0, 2.5], [2, 0.9]], off) + 0, elbow: curve([[-4, 0.9], [-1.5, 0.45], [0, 0.15], [2, 0.3]], off), out: curve([[-4, 0.4], [-1.6, 1.15], [0, 0.35], [2, 0]], off), fore: curve([[-4, 0.3], [-1.6, 1.2], [0, 0.3], [2, -0.3]], off) });
        limbs(arms, 0, w, { up: curve([[-3.5, 0.6], [-1.5, 1.35], [1, -0.5]], off), elbow: 0.35, out: 0.35 });
        limbs(legs, 0, w, { thigh: curve([[-4, 0.2], [-1.8, 0.75], [0, 0.5]], off), knee: curve([[-4, 0.4], [-1.8, 0.55], [0, 0.35]], off) });
        limbs(legs, 1, w, { thigh: curve([[-2, 0], [0, -0.45], [3, 0.2]], off), knee: curve([[-2, 0.35], [0, 0.45], [2, 0.8]], off), foot: curve([[-2, 0.1], [0, 0.9]], off) });
        blend(out, "twist", curve([[-4, 0.1], [-1.8, 0.75], [0.4, -0.35], [3, -0.3]], off), w); blend(out, "lean", curve([[-3, -0.05], [-1.5, -0.14], [1, 0.38]], off), w);
        out.nod = mix(out.nod, 0, w);
      } else if (act.kind === "block") {
        // Straight at him: over his head he goes up for it, at his chest he takes it to him, on the ground he gets down behind it.
        const high = act.high === undefined ? 1.1 : act.high, over = clamp((high - 1.5) / 0.6, 0, 1), low = clamp((0.9 - high) / 0.6, 0, 1);
        for (const i of [0, 1]) {
          limbs(arms, i, w, { up: mix(mix(1.2, 2.8, over), 0.75, low), elbow: mix(0.5, 0.2, Math.max(over, low)), out: 0.05 });
          limbs(legs, i, w * (1 - over), { thigh: mix(0.5, i ? 1.5 : 0.35, low), knee: mix(0.9, i ? 1.75 : 1.75, low) });
        }
        if (over) { limbs(legs, 1, w * over, { thigh: 0.9, knee: 1.3 }); limbs(legs, 0, w * over, { thigh: -0.05, knee: 0.15 }); }
        out.lift = clamp(high - 2.15, 0, 0.5) * Math.max(0, 1 - (off / 2.8) ** 2);
        blend(out, "lean", mix(mix(0.25, 0, over), 0.75, low), w);
      } else if (act.kind === "dive") {
        // `way` is along the pitch's y; he faces up or down the pitch.
        if (!act.right || off < -3) act.right = Math.cos(st.heading) >= 0 ? act.way : -act.way;
        const right = act.right, landed = (off - 3.5) * act.quick;
        if (landed > 0) { play(act.beaten ? (right > 0 ? BEATEN : BEATEN_LEFT) : right > 0 ? LANDED : LANDED_LEFT, landed, w); return out; }
        const { tip, high } = dived(act, off), near = right > 0 ? 1 : 0;
        out.tipSide = tip * right; out.low = Math.min(1, 1.6 * w); out.lies = ease((off + 3.5) / 2.6); out.air = high;
        for (const key of ["look", "tilt", "shift", "pelvis", "sway"]) out[key] *= 1 - w;
        out.nod = mix(out.nod, 0, w);
        // Both hands to the ball. He pushes off with the near leg, which stays long; the other knee comes up.
        for (const i of [0, 1]) limbs(arms, i, w, act.lead && off < 3
          // First the arms: from in front of him they are out in a tenth of a second, and the push of the legs comes after them.
          ? { up: curve([[-0.5, 0.45], [0.7, 1.4], [2.4, 2.75]], now - act.tick + act.lead), elbow: curve([[-0.5, 1.0], [0.8, 0.55], [2, 0.15]], now - act.tick + act.lead), out: curve([[-0.5, 0.4], [2, 0]], now - act.tick + act.lead) }
          : { up: curve([[-3.5, 0.45], [-1.7, 1.25], [-0.2, 2.75]], off), elbow: curve([[-3.5, 1.0], [-1.7, 0.9], [-0.2, 0.15]], off), out: curve([[-3.5, 0.4], [-0.5, 0]], off) });
        // For a ball along the ground there is no time to jump: the near leg folds under him and he falls on his side.
        const flat = clamp((0.75 - act.high) / 0.45, 0, 1) * (act.wide < 2.3 ? 1 : 0.4);
        limbs(legs, near, w, { thigh: curve([[-3, 0.65], [-1.7, 0.75], [-0.4, mix(-0.12, 1.05, flat)], [3.5, mix(0, 0.8, flat)]], off), knee: curve([[-3, 1.1], [-1.7, 1.3], [-0.4, mix(0.14, 1.75, flat)], [3.5, mix(0.25, 1.1, flat)]], off), foot: 0.9 });
        limbs(legs, 1 - near, w, { thigh: curve([[-3.6, 0.5], [-0.6, mix(1.15, 0.3, flat)], [3.5, 0.95]], off), knee: curve([[-3.6, 0.9], [-0.6, mix(1.55, 0.6, flat)], [3.5, 1.25]], off), out: (near ? -1 : 1) * curve([[-3.6, 0.1], [-0.4, mix(0.55, 0.35, flat)], [3.5, 0.42]], off), foot: 0.8 });
        blend(out, "lean", -0.08, w);
      } else if (act.kind === "fall") {
        if (!act.list) { fallen(act, angle(st.heading, act.push), pid); act.down = st.lies > 0.5; }
        // Whoever is down already stays down.
        if (act.down && off < 5) w = 1;
        // Off his feet he goes at his own pace; he is up when he has to be.
        const t = off < 6 ? off : 6 + (off - 6) * act.quick;
        if (t < act.turn) play(act.list, t, w);
        else {
          // He has turned over and sits: from now on he faces the other way.
          if (act.flips && st.flipped !== act) { st.flipped = act; st.heading += Math.PI; out.heading = st.heading; if (st.flow) st.flow.last[SPINS] -= Math.PI; }
          play(act.rise, t, w);
        }
        if (t > act.turn && t < act.turn + act.stays) out.look = clamp(angle(st.heading, looking), -1, 1) * 0.8;
      } else if (act.kind === "stumble") {
        // Off balance in the direction he was pushed; he catches himself with two quick steps and flying arms.
        if (act.way === undefined) act.way = angle(st.heading, act.push);
        const front = Math.cos(act.way), side = Math.sin(act.way);
        w *= act.much || 1;
        for (const i of [0, 1]) limbs(arms, i, w, { up: 0.75 * Math.sin(off * 0.95 + (i ? 0 : Math.PI)) + 0.2, elbow: 0.5, out: 1.0 + 0.2 * Math.cos(off * 1.1) });
        const step = side > 0 ? 1 : 0, first = curve([[-0.5, 0], [1.4, 1], [3.6, 0]], off), second = curve([[2.2, 0], [4.2, 0.8], [7, 0]], off);
        const catches = (i, w2) => limbs(legs, i, w2, { thigh: front < -0.3 ? -0.55 : 0.85, knee: 0.55, out: 0.45 * side });
        catches(step, first); limbs(legs, 1 - step, 0.8 * first, { thigh: front < -0.3 ? 0.3 : -0.4, knee: 0.55 });
        catches(1 - step, second); limbs(legs, step, 0.8 * second, { thigh: front < -0.3 ? 0.2 : -0.3, knee: 0.5 });
        blend(out, "lean", 0.35 * front, w);
      } else if (act.kind === "put") {
        // He goes down with the ball and leaves it on the grass.
        for (const i of [0, 1]) { const stand = reach(i ? 0.18 : -0.02, (i ? 1 : -1) * 0.14, 0.70 - ANKLE); limbs(legs, i, w, { thigh: stand.thigh, knee: stand.knee, out: stand.out }); }
        blend(out, "lean", 1.05, w); out.nod = mix(out.nod, 0.1, w);
      } else if (act.kind === "shove") {
        for (const i of [0, 1]) limbs(arms, i, w, { up: 1.35, elbow: 0.25, out: 0.1 });
        blend(out, "lean", 0.3, w);
      } else if (act.kind === "joy") {
        const hop = Math.abs(Math.sin(off * (act.scorer ? 0.85 : 0.7))) * (1 - walk), style = act.style;
        const there = act.end ? clamp(1 - (hypot(act.end[0] - m.x, act.end[1] - m.y) - 0.9) / 1.2, 0, 1) * w : 0;
        if (style === 0) {                                  // both arms up in a V, elbows a little bent
          for (const i of [0, 1]) limbs(arms, i, w, { up: 0.12, elbow: 0, out: 2.35 + 0.1 * hop, fore: 2.75 });
        } else if (style === 1) {                           // arms out like wings
          for (const i of [0, 1]) limbs(arms, i, w, { up: -0.1, elbow: 0.1, out: 1.5 + 0.16 * Math.sin(off * 0.45 + (i ? 0 : Math.PI)), fore: 1.7 });
          out.sway += 0.12 * Math.sin(off * 0.45) * w * walk;
        } else {                                            // one fist in the air, pumping
          limbs(arms, 1, w, { up: 0.2, elbow: 0.1, out: 2.45, fore: 2.95 - 0.35 * Math.abs(Math.sin(off * 0.7)) });
          limbs(arms, 0, w, { up: 0.1, elbow: 1.5, out: 0.25, fore: 0.1 });
        }
        for (const i of [0, 1]) if (hop) limbs(legs, i, w * (1 - hop) * (1 - walk), { thigh: 0.3, knee: 0.6 });
        out.lift = (act.scorer ? 0.3 : 0.16) * hop * w * (1 - there);
        blend(out, "lean", act.scorer && style === 1 ? 0.12 : 0, w);
        out.nod = mix(out.nod, -0.15, w); out.look *= 1 - 0.7 * w;
        if (act.scorer && style === 1) {
          // The last metres on his knees, the arms wide open.
          const knees = curve([[13.5, 0], [15.5, 1]], off);
          if (knees > 0) play(KNEES, off - 13.5, knees);
        }
        if (there > 0) {
          // He throws his arms round him.
          for (const i of [0, 1]) limbs(arms, i, there, { up: 1.25, elbow: 0.55, out: 0.5, fore: 0.05 });
          blend(out, "lean", 0.22, there);
        }
      } else if (act.kind === "play_on") {
        // Both arms sweep up in front of him, the palms open: play on.
        for (const i of [0, 1]) limbs(arms, i, w, { up: curve([[-3, 0.2], [1.5, 1.55], [act.to - 5, 1.35]], off), elbow: 0.10, out: 0.16, fore: 0.10, across: 0 });
      } else if (act.kind === "signal") {
        // The assistant has the flag in his right hand, the referee takes the arm on that side.
        const a = angle(st.heading, act.at ? Math.atan2(act.at[1] - m.y, act.at[0] - m.x) : act.way), i = pid !== OFFICIALS + 0 || a > 0 ? 1 : 0, arm = {}, flat = Math.cos(act.up);
        const to = [Math.cos(a) * flat, Math.sin(a) * flat, Math.sin(act.up)];
        aimed(arm, i ? 1 : -1, 0, to, to);
        limbs(arms, i, w, arm);
        out.nod = mix(out.nod, 0, w);
      } else if (act.kind === "clap") {
        // Over his head, for the crowd.
        const open = Math.abs(Math.sin(off * 0.95));
        for (const i of [0, 1]) limbs(arms, i, w, { up: 2.72, elbow: 0.38, out: 0.10 + 0.34 * open, fore: 0.02 + 0.30 * open });
        out.nod = mix(out.nod, -0.15, w);
      } else if (act.kind === "warm") {
        // He shakes his legs out: small hops on the spot, then he pulls a heel up.
        const half = act.to * 0.55, u = (off / 3.4) % 1;
        if (off > 0 && off < half) {
          out.lift = 0.17 * w * 4 * u * (1 - u);
          for (const i of [0, 1]) { limbs(legs, i, w, { thigh: 0.20 + 0.10 * (1 - 4 * u * (1 - u)), knee: 0.42 + 0.16 * (1 - 4 * u * (1 - u)), foot: 0.35 * 4 * u * (1 - u) }); limbs(arms, i, w, { up: 0.10, elbow: 0.85, out: 0.28, fore: 0.1 }); }
        } else if (off >= half) {
          const v = w * curve([[half, 0], [half + 3, 1], [act.to - 3, 1], [act.to, 0]], off), i = own > 0 ? 1 : 0;
          limbs(legs, i, v, { thigh: -0.12, knee: 2.15, foot: 0.7 }); limbs(arms, i, v, { up: -0.62, elbow: 0.25, out: 0.08 }); limbs(arms, 1 - i, v, { up: 0.3, elbow: 0.6, out: 0.7 });
          out.on[i] = false;
        }
      } else if (act.kind === "slap") {
        limbs(arms, 1, w, { up: curve([[-4, 0.3], [-0.6, 1.45], [0.4, 1.35], [4, 0.2]], off), elbow: 0.45, out: 0.12, fore: -0.1 });
      } else if (act.kind === "board") {
        for (const i of [0, 1]) limbs(arms, i, w, { up: 2.25, elbow: 0.32, out: 0.30, fore: 0.18 });
        out.board = w;
      } else if (act.kind === "protest") {
        // Palms up and shoulders raised, a second time a little less; or one hand waves it all away over the shoulder.
        const calm = w * (1 - 0.7 * run), beat = 0.5 + 0.5 * Math.cos(Math.min(off, 14) * 0.62), high = (n) => 0.45 + 0.35 * beat + 0.08 * Math.sin(own * 5 + n);
        if (act.turns) limbs(arms, own > 0 ? 1 : 0, calm, { up: 0.5 + 0.9 * beat, elbow: 0.9 - 0.6 * beat, out: 0.35, fore: 0.2 });
        else for (const i of [0, 1]) limbs(arms, i, calm, { up: high(i), elbow: 0.75 - 0.3 * beat, out: 0.55, fore: 0.75 });
        out.nod = mix(out.nod, act.turns ? 0.25 : -0.05, w); out.look += (act.turns ? 0 : 0.14 * Math.sin(off * 1.1)) * w;
      } else if (act.kind === "card") {
        limbs(arms, 1, w, { up: 3.0, elbow: 0.05, out: 0 });
        if (w > 0.2) out.card = act.card;
      } else if (act.kind === "gloom") {
        if (act.hips) for (const i of [0, 1]) limbs(arms, i, w * (1 - run) * (1 - knees), ON_HIPS);
        // He looks at the grass in front of him, now and then up again.
        out.nod = mix(out.nod, 0.24 + 0.12 * Math.sin(now / rate * 0.9 + own), w); out.look *= 1 - 0.6 * w;
      }
    }

    // No joint is thrown from one pose into another, whatever two actions follow each other. A joint follows its pose as fast
    // as muscles speed it up; what the pose asks for beyond that is made up for within a few tenths of a second.
    // `f` holds for each joint where its pose was last, how fast it follows, how far it is behind and how fast it catches up.
    function follow(f, n, to, seconds, strength, quick, turns) {
      if (f.fresh) f.last[n] = to;
      else if (seconds > 0) {
        let more = to - f.last[n] - f.speed[n] * seconds;
        if (turns) more -= TURN * Math.round(more / TURN);
        const most = strength * seconds * seconds;
        // Nothing to catch up with, as nearly always.
        if (!f.late[n] && !f.lag[n] && more <= most && more >= -most) { f.speed[n] += more / seconds; f.last[n] = to; return to; }
        const can = clamp(more, -most, most);
        f.speed[n] += can / seconds; f.late[n] -= more - can; f.last[n] = to;
        const pull = -quick * quick * f.late[n] - 2 * quick * f.lag[n];
        if (Math.abs(pull) > 0.6 * strength && seconds < 0.1) { f.lag[n] += Math.sign(pull) * 0.6 * strength * seconds; f.late[n] += f.lag[n] * seconds; }
        else {
          const c = f.lag[n] + quick * f.late[n], e = Math.exp(-quick * seconds);
          f.late[n] = (f.late[n] + c * seconds) * e; f.lag[n] = (f.lag[n] - quick * c * seconds) * e;
        }
        // What is left of it nobody sees; without an end to it nothing would ever be nothing again.
        if (Math.abs(f.late[n]) < 1e-6 && Math.abs(f.lag[n]) < 1e-4) { f.late[n] = 0; f.lag[n] = 0; }
      }
      return to + f.late[n];
    }
    const follower = (n) => ({ last: new Float64Array(n), speed: new Float64Array(n), late: new Float64Array(n), lag: new Float64Array(n), fresh: true });

    function flows(f, n, o, list, seconds, force) {
      for (let i = 0; i < list.length; i++, n++) {
        const way = list[i], key = way[0], value = follow(f, n, o[key] || 0, seconds, way[1] < 50 ? way[1] * force : way[1], way[2], way[3]);
        if (value || key in o) o[key] = value;
      }
      return n;
    }
    function flow(st, out) {
      if (!st.flow || st.jumped) st.flow = follower(JOINTS);
      const seconds = st.passed / rate;
      let n = flows(st.flow, 0, out, FLOW, seconds, st.force);
      for (let i = 0; i < 2; i++) n = flows(st.flow, n, out.legs[i], (st.take && st.take.at) || st.strides ? LEG_SWINGS : LEG_FLOW, seconds, 1);
      if (!moves) for (let i = 0; i < 2; i++) n = flows(st.flow, n, out.arms[i], ARM_FLOW, seconds, 1);
      st.flow.fresh = false;
    }

    // The same for the place on the pitch.
    function glide(st, x, y) {
      if (!st.glide || st.jumped) st.glide = follower(2);
      const at = [x, y].map((to, n) => follow(st.glide, n, to, st.passed / rate, 16 * st.force, 7 * st.force ** 0.5, false));
      st.glide.fresh = false;
      return at;
    }

    // Feet on the ground stay where they came down, however the body above them moves, turns or leans: the leg is worked
    // out again for the place on the grass. Once lifted, the joints go back to their own way as fast as they were moving.
    // Metres at which a leg begins to give way, and at which the heel comes up and by how much; how softly a foot keeps off the grass.
    const HEEL = 0.82, HEELS = 4, SOFT = 0.03, FIRM = 0.05;
    // `at` is where the foot is held; `more` what the joints of the leg and the heel are away from the pose, and how fast that changes.
    const rested = () => ({ on: false, at: null, turn: 0, above: [0, 0], more: [0, 0, 0, 0], fast: [0, 0, 0, 0], runs: null, far: 0, across: 0, lost: false, up: 0 });
    // Held, let go or kept off the grass: no leg changes its speed between two pictures by more than a leg can.
    function settles(leg, g, seconds, free = 1, shins = false) {
      // A foot that stands is held harder: at a sprint the leg turns about it at 8 rad/s.
      // Little by little: a leg takes the weight of a landing, it does not stop dead.
      g.firm = moves && g.on ? Math.min(1, (g.firm || 0) + seconds / FIRM) : 0;
      const held = free * (1 + (shins ? 1.5 : 3) * ease(g.firm - 0.25)), quick = 45 + 35 * ease(g.firm - 0.25);
      if (!g.runs) g.runs = follower(6);
      const shin = leg.thigh - leg.knee;
      leg.thigh = follow(g.runs, 0, leg.thigh, seconds, 300 * (shins ? Math.min(1, held) : held), quick, false);
      leg.knee = leg.thigh - follow(g.runs, 1, shin, seconds, (shins ? 540 : 480) * held, quick, false);
      leg.foot = follow(g.runs, 2, leg.foot || 0, seconds, 800 * held, quick, false);
      leg.out = follow(g.runs, 3, leg.out || 0, seconds, 200 * held, quick, false);
      leg.turn = follow(g.runs, 4, leg.turn || 0, seconds, 250, 30, false);
      leg.flat = clamp(follow(g.runs, 5, leg.flat, seconds, 3000, 40, false), 0, 1);
      g.runs.fresh = false;
    }
    function plant(st, out, x, y, size) {
      const tip = out.tipSide || out.tipAhead, seconds = st.passed / rate, free = st.take && st.take.at ? 2.2 : 1;
      st.more = out.base ? [x - out.base[0], y - out.base[1]] : null;
      const sway = out.sway || 0, cs = Math.cos(sway), ss = Math.sin(sway), ch = Math.cos(out.heading), sh = Math.sin(out.heading);
      const bend = 0.45 * (out.lean || 0) + (out.bow || 0), tilt = out.tilt || 0, turn = out.pelvis || 0, base = (out.lift || 0) / size + 0.1 / size * Math.abs(ss);
      out.legs.forEach((leg, i) => {
        const side = i ? 1 : -1, y0 = side * HIP;
        if (st.jumped) st.feet[i] = rested();
        const g = st.feet[i];
        // The hip joint and the ankle, in the frame of the leaning body
        const px = -y0 * Math.sin(tilt) * Math.sin(bend), py = y0 * Math.cos(tilt), hx = px * Math.cos(turn) - py * Math.sin(turn);
        const hy = px * Math.sin(turn) + py * Math.cos(turn) + (out.shift || 0), hz = out.hip - y0 * Math.sin(tilt) * Math.cos(bend);
        const ankle = () => {
          const o = leg.out || 0, shin = leg.thigh - leg.knee, long = THIGH * Math.cos(leg.thigh) + SHIN * Math.cos(shin);
          return [hx + THIGH * Math.sin(leg.thigh) + SHIN * Math.sin(shin), hy + long * Math.sin(o), hz - long * Math.cos(o)];
        };
        const height = ([, ay, az]) => az * cs - ay * ss + base;
        // A foot that has just played the ball comes down where that has brought it, and there it stands: it is not drawn over
        // the grass back to where it would have been.
        const by = real && !st.jumped ? st.swings[i] : null, played = by && STRUCK.map((key, n) => by.last[n] + by.late[n]);
        if (by) STRUCK.forEach((key, n) => { leg[key] = (leg[key] || 0) + played[n]; });
        // A foot he can no longer reach he takes with him, until the next step.
        if (!out.on[i]) g.lost = false;
        else if (g.on && (g.far > 0.95 || g.across > 0.14 || (moves && g.off > (out.clip === "run" || out.keeps > 0.5 ? 0.4 : 0.24)))) g.lost = true;
        // With clips he puts that foot down again quickly, instead of dragging it along.
        if (moves && g.lost) out.over[i] = Math.max(out.over[i], 0.05);
        // A boot that still flies forward does not stand yet.
        const flies = moves && !g.on && g.goes > (out.clip === "run" ? 5.8 : 3);
        const on = out.on[i] && !g.lost && !flies && !tip && (out.lift || 0) < 0.02 && height(ankle()) < ankleOver(0, leg.foot || 0)[1] + 0.12;
        if (by && !on) STRUCK.forEach((key, n) => { leg[key] -= played[n]; });
        if (by && on !== g.on && seconds > 0.03) g.runs = null;
        else if (by && on !== g.on && g.runs) {
          const way = on ? 1 : -1, fast = STRUCK.map((key, n) => by.speed[n] + by.lag[n]), { last, speed } = g.runs;
          last[0] += way * played[0]; last[1] += way * (played[0] - played[1]); last[3] += way * played[2];
          speed[0] += way * fast[0]; speed[1] += way * (fast[0] - fast[1]); speed[3] += way * fast[2];
        }
        const posed = LEG.map((key) => leg[key] || 0);
        if (!on) {
          const e = Math.exp(-14 * seconds);
          LEG.forEach((key, k) => {
            const c = g.fast[k] + 14 * g.more[k];
            g.more[k] = (g.more[k] + c * seconds) * e; g.fast[k] = (g.fast[k] - 14 * c * seconds) * e;
            leg[key] = posed[k] + g.more[k];
          });
          g.turn *= Math.exp(-15 * seconds);
        }
        // Who is falling holds no foot any more: what was held goes out softly.
        if (tip) { leg.turn = g.turn; leg.flat = 0; g.on = false; settles(leg, g, seconds, free, st.strides); return; }
        // On the pitch, in metres of a man of BODY height
        const [ax, ay, az] = ankle(), wy = ay * cs + az * ss, wz = height([ax, ay, az]);
        const foot = leg.foot || 0, toes = side * (out.man ? out.man.toes : 0), yaw = out.heading + side * 0.12 + toes + (leg.open || 0), dip = Math.sin(foot);
        const ball = 0.12 * Math.cos(foot) - 0.07 * Math.max(0, dip), high = ankleOver(0, foot)[1];
        const now = [x / size + ax * ch - wy * sh + ball * Math.cos(yaw), y / size + ax * sh + wy * ch + ball * Math.sin(yaw)];
        if (moves) { g.goes = g.was && seconds > 0 ? hypot(now[0] - g.was[0], now[1] - g.was[1]) / seconds : 0; g.was = now; }
        // Never through the grass, not even with the toes of a boot that points down, and a foot that swings does not skim it.
        const clears = ANKLE * Math.cos(foot) + (st.strides ? 0.018 : 0.02) + 0.9 * out.over[i] - Math.min(0.07 * dip, -0.13 * dip, -0.19 * dip + 0.09 * Math.max(0, dip));
        const short = clears - wz, up = short > SOFT ? short : short > -SOFT ? (short + SOFT) ** 2 / (4 * SOFT) : 0;
        let gx = 0, gy = 0, gz = up;
        if (on) {
          // A foot that is still above the grass comes down to it, it does not drop.
          if (!g.on) {
            g.at = [now[0], now[1], yaw + g.turn]; g.above = [Math.max(st.strides ? -0.03 : 0, wz + (real ? g.up || 0 : 0) - high), 0];
          }
          const e = Math.exp(-40 * seconds), c = g.above[1] + 40 * g.above[0];
          g.above = [(g.above[0] + c * seconds) * e, (g.above[1] - 40 * c * seconds) * e];
          const dx = g.at[0] - now[0], dy = g.at[1] - now[1], keep = Math.min(1, 0.30 / Math.max(0.01, hypot(dx, dy)));
          g.off = hypot(dx, dy);
          [gx, gy, gz] = [dx * keep, dy * keep, high + g.above[0] - wz]; g.turn = clamp(angle(yaw, g.at[2]), -0.55, 0.55);
          g.at = [now[0] + gx, now[1] + gy, yaw + g.turn];
          // How far it is on the wrong side of him: when his hips have turned past it he steps round.
          g.across = -side * ((g.at[1] - y / size) * ch - (g.at[0] - x / size) * sh);
        }
        leg.turn = g.turn + toes + (leg.open || 0); leg.flat = on ? 1 : 0;
        if (on || up) {
          // Turning the foot round its ball moves the ankle, and so does a heel that comes up.
          const aims = (pitch) => {
            const long = 0.12 * Math.cos(pitch) - 0.07 * Math.max(0, Math.sin(pitch));
            const tx = now[0] + gx - long * Math.cos(yaw + g.turn) - x / size, ty = now[1] + gy - long * Math.sin(yaw + g.turn) - y / size;
            const tz = wz + gz - base + ankleOver(0, pitch)[1] - high, bx = tx * ch + ty * sh, by = -tx * sh + ty * ch;
            return [bx - hx, by * cs - tz * ss - hy, hz - (by * ss + tz * cs)];
          };
          // A leg that is nearly straight gives way little by little: at its full length the knee would snap.
          // One that a clip has as straight as that stays so when it lands.
          const nearly = moves && out.clip !== "run" ? clamp(hypot(ax - hx, ay - hy, az - hz), NEARLY, THIGH + SHIN - 0.015) : NEARLY;
          const bends = (to) => {
            const far = hypot(...to), rest = THIGH + SHIN - 0.004 - nearly, less = far > nearly ? (nearly + rest * (1 - Math.exp((nearly - far) / rest))) / far : 1;
            return reach(to[0] * less, to[1] * less, to[2] * less);
          };
          let to = aims(foot);
          if (on) {
            const wants = HEELS * (hypot(...to) - HEEL) * (moves && out.clip !== "run" ? ease(-to[0] / 0.25) : 1), room = 1.35 - foot;
            if (wants > 0 && to[0] < 0 && room > 0.01) { leg.foot = foot + room * (1 - Math.exp(-wants / room)); to = aims(leg.foot); }
            g.far = hypot(...to); Object.assign(leg, bends(to));
          } else {
            const from = bends([to[0], to[1] + up * ss, to[2] + up * cs]), there = bends(to);         // without and with it
            for (const key of STRUCK) leg[key] += there[key] - from[key];
          }
        }
        if (on) {
          LEG.forEach((key, k) => {
            const more = leg[key] - posed[k];
            if (seconds > 0) g.fast[k] = g.on ? clamp((more - g.more[k]) / seconds, -12, 12) : 0;
            g.more[k] = more;
          });
        }
        g.on = on; g.up = on ? 0 : up;
        if (moves) out.on[i] = on;
        settles(leg, g, seconds, free, st.strides);
        // Whatever was late, no boot goes through the grass.
        if (moves && !on && sole(leg, hz + base) < -0.02) clear(leg, hz + base, -0.02);
      });
    }

    // At the moment of the kick or the touch the boot is at the ball: the leg is worked out for it, `w` from 0 to 1.
    // `to` is the way the ball goes, `ball` the place where it is hit.
    // The angles of leg `i` with which the boot is at `ball`, or null: out of reach.
    function boot(p, i, ball, to, inside, over = false, longer = 0) {
      const frame = joints(p), { all, ground, place, size } = frame, side = i ? 1 : -1, hip = place["thigh" + (i ? "R" : "L")];
      // Behind the ball: with the inside of the foot the ankle is at its height, with the instep above it.
      const back = over ? 0.07 : longer + mix(0.205, 0.16, Math.max(0, inside)), up = over ? 0.20 : mix(0.10, -0.01, Math.abs(inside)), beside = 0.05 * inside, toes = p.pose.heading + side * 1.25;
      const at = [ball[0] - back * Math.cos(to) - beside * Math.cos(toes), ball[1] - back * Math.sin(to) - beside * Math.sin(toes), Math.max(0, ball[2]) + 0.11 + up];
      if (real && !over) {
        // As he holds that boot now: so far that its skin is at the ball, and not in it or short of it.
        const key = i ? "R" : "L", ankle = point(frame, "foot" + key, [0, side * HIP, ANKLE]), centre = [ball[0], ball[1], Math.max(0, ball[2]) + 0.11];
        const rods = SKIN.foot.slice(0, 2).map(([one, a, two, b, thick]) => [point(frame, one + key, [a[0], side * HIP, a[1]]).map((v, k) => v - ankle[k]), point(frame, two + key, [b[0], side * HIP, b[1]]).map((v, k) => v - ankle[k]), thick]);
        for (let n = 0; n < 2; n++) {
          let least = Infinity, way = null;
          for (const [a, b, thick] of rods) {
            const e = b.map((v, k) => v - a[k]), u = clamp(e.reduce((s, v, k) => s + v * (centre[k] - at[k] - a[k]), 0) / (e[0] ** 2 + e[1] ** 2 + e[2] ** 2), 0, 1), to_ = e.map((v, k) => centre[k] - at[k] - a[k] - v * u), far_ = Math.max(0.01, hypot(...to_)), miss = far_ - thick - 0.11;
            if (miss < least) { least = miss; way = to_.map((v) => v / far_ * miss); }
          }
          for (const k of [0, 1, 2]) at[k] += way[k];
        }
      }
      const b = at.map((v, k) => (v - ground[k]) / size), d = [0, 1, 2].map((c) => all[c * 3] * b[0] + all[c * 3 + 1] * b[1] + all[c * 3 + 2] * b[2] - hip[c]);
      const far = hypot(...d), less = Math.min(1, 0.875 / far);
      if (far > 1.8 || d[2] > -0.05) return null;
      const leg = reach(d[0] * less, d[1] * less, -d[2] * less);
      return { angles: STRUCK.map((key) => leg[key]), sure: ease((1.8 - far) / 0.75) };
    }
    const NOTHING = [0, 0, 0];
    const bring = (p, i, by) => { (p.pose.hits || (p.pose.hits = [null, null]))[i] = by; };
    function strike(p, leg, i, ball, to, w, inside, over = false) {
      const need = boot(p, i, ball, to, inside, over);
      if (need) bring(p, i, STRUCK.map((key, n) => (need.angles[n] - leg[key]) * w * need.sure));
    }

    // The contact with the ball that is nearest in time, `long` ticks away at most.
    function contactOf(pid, now, long) {
      let act = null, least = long;
      const list = around.mets[pid];
      if (list) for (const a of list) if (Math.abs(now - a.tick) < least) { least = Math.abs(now - a.tick); act = a; }
      return act;
    }
    // Whatever pushed him aside, he goes to the ball: at the contact it is within reach of the part that plays it.
    const REACH = { foot: [0.14, 0.72, 0.30], thigh: [0.26, 0.46, 0.14], chest: [0.20, 0.30, 0.08], hand: [0.25, 0.62, 0.40], hands: [-0.05, 0.55, 0.08] };      // and `hands`: at a throw-in they let it go in front of him, and he stays outside
    function nearer(p, st, act, now) {
      let to = [0, 0];
      if (act && st.jumped) act.short = null;
      if (act && REACH[act.part] && !(p.pose.low > 0.4) && act.kind !== "dive" && (now >= act.tick || hypot(act.met[0] - p.x, act.met[1] - p.y) < 1.5 + 1.2 * (act.tick - now))) {
        const off = now - act.tick;
        if (off <= 0 || !act.short) {
          const left = Math.max(0, -off) / rate, dx = act.met[0] - p.x - p.vx * left, dy = act.met[1] - p.y - p.vy * left, c = Math.cos(p.pose.heading), d = Math.sin(p.pose.heading), [near, most_, wide] = REACH[act.part], far = act.part === "foot" ? Math.min(most_, 0.53 + 0.035 * p.pose.speed) : most_;
          const ahead = dx * c + dy * d, right = dy * c - dx * d, on = ahead - clamp(ahead, near, far), by = right - clamp(right, -wide, wide), most = Math.min(1, 0.9 / Math.max(0.01, hypot(on, by))), soon = act.short ? 1 - Math.exp(-st.passed / 0.5) : 1, was = act.short || [0, 0];
          act.short = [mix(was[0], (on * c - by * d) * most, soon), mix(was[1], (on * d + by * c) * most, soon)];
        }
        const w = curve([[-4, 0], [-0.4, 1], [0.4, 1], [4.4, 0]], off);
        to = [act.short[0] * w, act.short[1] * w];
      } else if (!st.closer) return;
      if (!st.closer || st.jumped) st.closer = follower(2);
      to = to.map((v, n) => follow(st.closer, n, v, st.passed / rate, 30, 20, false)); st.closer.fresh = false;
      p.x += to[0]; p.y += to[1];
      if (!act && hypot(...to) < 0.003) st.closer = null;
    }

    // What is still missing between the part of the body that plays the ball and the ball, however he got there, the leg or the
    // trunk makes up for: at the moment of the contact skin is on leather. Before it he goes there, afterwards it goes out again.
    function touchesIt(p, st, act, off) {
      if (act.part === "hands") return;
      const part = act.part, leg_ = part === "foot" || part === "thigh", sided = leg_ || part === "hand", out = part === "hand" ? SHOULDER : HIP;
      if (part !== "hand" && p.pose.low > 0.6) return;
      if (off <= 0.02 || !act.adds) {
        const ball = [act.met[0], act.met[1], act.met[2] + 0.11], left = Math.max(0, -off) / rate, aim = [ball[0] - p.vx * left, ball[1] - p.vy * left, ball[2]];        // how far he still goes until then
        const first = lacks(p, act, part, sided, out, aim);
        if (!first) return;
        const leg = leg_ ? bent(first, p) : null, l = leg && p.pose.legs[first.which];
        let rest = null;
        if (leg) {
          // A long way is not a straight one for a leg: once more from there. What it cannot reach the hips have to go.
          const was = STRUCK.map((key) => l[key] || 0), put_ = () => STRUCK.forEach((key, n) => { l[key] = was[n] + leg[n]; });
          if (first.least > 0.08) {
            put_();
            const more = lacks(p, { foot: first.which }, part, true, out, aim), then = bent(more, p);
            then.forEach((v, n) => { leg[n] = clamp(leg[n] + v, -1.3, 1.3); }); leg.left = then.left;
            STRUCK.forEach((key, n) => { l[key] = was[n]; });
          }
          // A leg that is straight and still too high above it gets there when he is nearer.
          const long = hypot(...leg.left), dx = aim[0] - p.x, dy = aim[1] - p.y, nearer_ = Math.min(0.35, 1.15 * Math.max(0, -leg.left[2])) / Math.max(0.3, hypot(dx, dy)), less = Math.min(1, 0.3 / Math.max(0.01, hypot(leg.left[0], leg.left[1])));
          if (long > 0.03) rest = [leg.left[0] * less + dx * nearer_, leg.left[1] * less + dy * nearer_].map((v) => v * (1 - 0.02 / long));
          if (nearer_ * hypot(dx, dy) > 0.04) {
            // And from there the leg goes down to it.
            for (let n = 0; n < 2; n++) {
              put_();
              const then = bent(lacks(p, { foot: first.which }, part, true, out, [aim[0] - rest[0], aim[1] - rest[1], aim[2]]), p);
              then.forEach((v, k) => { leg[k] = clamp(leg[k] + v, -1.3, 1.3); });
            }
            STRUCK.forEach((key, n) => { l[key] = was[n]; });
          }
        }
        act.adds = { which: first.which, leg, rest, way: first.way, high: first.from[2] };
      }
      // In a clip the leg is still on its way then, and swing() brings it to the ball: only a remainder is left for the last moment.
      const w = curve(act.adds.leg || part === "hand" ? [[act.plan && act.plan.at && part === "foot" ? -0.35 : -0.8, 0], [-0.1, 1], [0.12, 1], [1.8, 0]] : [[-2.8, 0], [-0.2, 1], [0.2, 1], [3, 0]], off), { which, leg, rest, way, high } = act.adds;
      if (leg) {
        const l = p.pose.legs[which];
        STRUCK.forEach((key, n) => { l[key] = (l[key] || 0) + w * leg[n]; });
        if (rest) { const slow = curve([[-1, 0], [-0.1, 1], [0.12, 1], [2, 0]], off); p.rest = rest.map((v) => slow * v); }
        return;
      }
      // The trunk turns about his hips.
      // A keeper in the air: the whole man.
      if (part === "hand") { p.x += w * way[0]; p.y += w * way[1]; p.pose.lift = Math.max(Math.min(0, p.pose.lift || 0), (p.pose.lift || 0) + w * way[2]); return; }
      const c = Math.cos(p.pose.heading), d = Math.sin(p.pose.heading), arm = Math.max(0.25, high - 0.95);
      p.pose.lean = (p.pose.lean || 0) + w * clamp((way[0] * c + way[1] * d) / arm, -0.4, 0.4); p.pose.sway = (p.pose.sway || 0) + w * clamp((way[1] * c - way[0] * d) / arm, -0.4, 0.4);
    }
    // How far that part is from the ball, where it is nearest: `way` is what is missing between skin and leather.
    function lacks(p, act, part, sided, out, aim) {
      const frame = joints(p);
      let best = null;
      for (const i of sided ? (part !== "hand" && act.foot !== undefined ? [act.foot] : [0, 1]) : [0]) for (const [one, a, two, b, thick] of SKIN[part]) {
        const name = (n) => (sided ? n + (i ? "R" : "L") : n), side = (v) => (sided ? [v[0], (i ? 1 : -1) * out, v[1]] : v), q = point(frame, name(one), side(a)), w = point(frame, name(two), side(b)), d = w.map((v, k) => v - q[k]);
        const u = clamp(d.reduce((s, v, k) => s + v * (aim[k] - q[k]), 0) / Math.max(1e-6, d.reduce((s, v) => s + v * v, 0)), 0, 1), on = q.map((v, k) => v + d[k] * u), to = aim.map((v, k) => v - on[k]), far = hypot(...to), miss = far - thick - 0.11;
        if (!best || miss < best.least) best = { frame, least: miss, from: on, which: i, low: one !== "thigh", way: to.map((v) => v / Math.max(0.01, far) * miss * Math.min(1, 0.6 / Math.max(0.01, Math.abs(miss)))) };
      }
      return best;
    }
    // The skin of a man as rods with a thickness, in the frame of each bone: along and up for the legs, whole places for the trunk.
    const SKIN = { hand: [["hand", [0.02, 0.86], "hand", [0.02, 0.76], 0.045]], foot: [["foot", [-0.05, 0.05], "foot", [0.08, 0.045], 0.045], ["toe", [0.08, 0.045], "toe", [0.16, 0.035], 0.035], ["shin", [0, 0.42], "shin", [0, 0.1], 0.048]],
                   thigh: [["thigh", [0, 0.88], "thigh", [0, 0.54], 0.075], ["shin", [0, 0.5], "shin", [0, 0.42], 0.055]],
                   chest: [["pelvis", [0.01, 0, 0.95], "chest", [0.01, 0, 1.38], 0.13]], head: [["head", [0.01, 0, 1.70], "head", [0, 0, 1.63], 0.098]] };
    // By how much thigh, knee and leg turn so that the point `at` of leg `i` moves by `way`: as little as does it.
    function bent({ frame, which: i, from: at, way, low }, p) {
      const y = (i ? 1 : -1) * HIP, key = i ? "R" : "L", hip = point(frame, "thigh" + key, [0, y, HIP_STANDING]), knee = point(frame, "shin" + key, [0, y, HIP_STANDING - THIGH]), c = Math.cos(p.pose.heading), d = Math.sin(p.pose.heading);
      const seen = (v) => [v[0] * c + v[1] * d, v[1] * c - v[0] * d, v[2]], h = seen(at.map((v, k) => v - hip[k])), n = seen(at.map((v, k) => v - knee[k])), to = seen(way);
      const J = [[-h[2], 0, h[0]], low ? [n[2], 0, -n[0]] : [0, 0, 0], [0, -h[2], h[1]]];
      // (J Jt + a little) x = to, and the angles are Jt x.
      const M = [0, 1, 2].map((a) => [0, 1, 2].map((b) => J.reduce((s, row) => s + row[a] * row[b], 0) + (a === b ? 0.004 : 0)));
      const det = (m) => m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]), all = det(M);
      const x = [0, 1, 2].map((k) => det(M.map((row, a) => row.map((v, b) => (b === k ? to[a] : v)))) / all);
      const turns = J.map((row) => clamp(row.reduce((s, v, k) => s + v * x[k], 0), -0.9, 0.9)), short = to.map((v, k) => v - J.reduce((s, row, n) => s + row[k] * turns[n], 0));
      turns.left = [short[0] * c - short[1] * d, short[0] * d + short[1] * c, short[2]];
      return turns;
    }

    // A hand on the trunk of the man beside him, as far as the arm reaches. It goes there and comes back in a few tenths of a second.
    function touchesHim(p, st, players) {
      const now = p.pose.feels, h = st.hand || (st.hand = { ...now, w: 0, high: now.high, fast: 0 }), other = players[h.who];
      let w = 0;
      const same = now && now.who === h.who && now.arm === h.arm;
      if (other && !(other.pose.low > 0.3)) {
        // Where his trunk is at that height, and the shoulder of this one: close enough without working out all their bones.
        const trunk = (q, right, high) => {
          const c = Math.cos(q.pose.heading), d = Math.sin(q.pose.heading), up = high - 0.95, ahead = up * Math.sin(q.pose.lean || 0), by = right + (q.pose.shift || 0) + up * Math.sin(q.pose.sway || 0);
          return [q.x + c * ahead - d * by, q.y + d * ahead + c * by, high + q.pose.hip - HIP_STANDING + (q.pose.lift || 0)];
        };
        const chest = trunk(other, 0, h.high), from = trunk(p, (h.arm ? 1 : -1) * SHOULDER, 1.42);
        const dx = from[0] - chest[0], dy = from[1] - chest[1], far = Math.max(0.01, hypot(dx, dy)), skin = 0.17, long = hypot(far - skin, from[2] - chest[2]);
        h.at = [chest[0] + dx / far * skin - p.x, chest[1] + dy / far * skin - p.y, chest[2]];
        if (same) w = now.w * clamp((0.8 - long) / 0.25, 0, 1);
      }
      if (now) h.high += (now.high - h.high) * (1 - Math.exp(-st.passed / 2));
      // Towards `w` as a spring goes that does not swing.
      const s = Math.min(st.passed, 5) / rate, k = 11, c = h.fast + k * (h.w - w), e = Math.exp(-k * s);
      h.fast = (h.fast - k * c * s) * e; h.w = w + (h.w - w + c * s) * e;
      if (st.jumped || !h.at || (h.w < 0.02 && !same)) { st.hand = null; return; }
      grab(p, h.arm, [h.at[0] + p.x, h.at[1] + p.y, h.at[2]], h.w);
    }

    // The leg that kicks or takes a ball is on its way to it long before: what the pose lacks at the moment of contact (`meets`
    // is how the leg will be then) is known early and goes along with the whole swing. Only the last centimetres are corrected late.
    function swing(p, st, act, off, to, w, inside, over) {
      const leg = p.pose.legs[act.foot], ahead = clamp(-off, 0, 3) / rate, from = act.by || NOTHING;
      if (act.kind !== "tap" && (off <= 0 || !act.there)) {
        const here = rolls(act.tick + Math.min(0, off)), there = rolls(act.tick);
        act.there = act.hit.map((v, n) => Math.max(n > 1 ? 0.11 : -99, v + there[n] - here[n]));
      }
      const then = [act.there[0] - p.vx * ahead, act.there[1] - p.vy * ahead, act.there[2]];
      const need = off <= 0.25 ? boot(p, act.foot, then, to, inside, over, act.far) : null;
      if (need && off <= 0) {
        // He makes up his mind in a tenth of a second, not from one picture to the next.
        const soon = act.by ? 1 - Math.exp(-st.passed / 0.7) : 1;
        act.by = need.angles.map((v, n) => mix(from[n], clamp(v - act.meets[n], -0.9, 0.9) * need.sure, soon));
      }
      // In a clip the leg still swings back then: it is put right for the ball only as it comes through.
      const late = need ? curve(act.plan && act.taken ? [[-0.4, 0], [0, 1], [0.25, 1]] : [[-1.3, 0], [-0.3, 1], [0.25, 1]], off) : 0, early = w;
      const by = act.by || NOTHING, go = by.map((v) => v * early);
      if (late) STRUCK.forEach((key, n) => { go[n] += late * need.sure * (need.angles[n] - leg[key] - go[n]); });
      act.last = late ? go.map((v, n) => v - by[n] * early) : act.last;
      // What was corrected at the last moment fades with the follow-through.
      if (!late && off > 0 && act.last) { const less = curve([[0.25, 1], [2.6, 0]], off); act.last.forEach((v, n) => { go[n] += v * less; }); }
      bring(p, act.foot, go);
    }

    // Between two touches he runs after the ball: a boot on its way past it goes beside it, not through it.
    function passes(p, st, ball, list, now) {
      const c = Math.cos(p.pose.heading), d = Math.sin(p.pose.heading), dx = ball[0] - p.x, dy = ball[1] - p.y, far = dx * c + dy * d, close = !(ball[2] > 0.25 || far > 1.1 || far < -0.5 || Math.abs(dy * c - dx * d) > 0.6);
      if (!close && !st.aside) return;
      const has = st.aside || (st.aside = [0, 0, 0, 0]), s = Math.min(3, st.passed) / rate, e = Math.exp(-38 * s);
      let frame = null, any = false;
      for (const i of [0, 1]) {
        const leg = p.pose.legs[i];
        let to = 0;
        // Most of the time that foot is nowhere near it, and when it plays the ball it has to be there.
        if (!close || st.jumped || Math.abs(THIGH * Math.sin(leg.thigh) + SHIN * Math.sin(leg.thigh - leg.knee) + 0.05 - far) > 0.42 || list.some((a) => a.foot === i && now > a.tick - 1.3 && now < a.tick + 0.9)) st.past[i] = 0;
        else {
          frame = frame || joints(p);
          const side = i ? 1 : -1, key = i ? "R" : "L", heel = point(frame, "foot" + key, [-0.05, side * HIP, 0.05]), toe = point(frame, "toe" + key, [0.15, side * HIP, 0.05]);
          const ahead = (v) => (v[0] - ball[0]) * c + (v[1] - ball[1]) * d, right = (v) => (v[1] - ball[1]) * c - (v[0] - ball[0]) * d, from = ahead(heel), u = clamp(-from / Math.max(0.05, ahead(toe) - from), 0, 1);
          // It goes aside before it is beside the ball, not when it is in it.
          const room = 0.205 ** 2 - Math.max(0, Math.abs(mix(from, ahead(toe), u)) - 0.14) ** 2 - (mix(heel[2], toe[2], u) - ball[2] - 0.11) ** 2, beside = mix(right(heel), right(toe), u);
          if (room > 0) {
            const by = st.past[i] || (st.past[i] = beside * side > -0.09 ? side : -side);
            to = by * Math.min(Math.max(0, Math.sqrt(room) - beside * by), 0.24) / 0.85;
          } else st.past[i] = 0;
        }
        const k = 2 * i, x = has[k] - to, v = has[k + 1] + 38 * x;
        has[k] = to + (x + v * s) * e; has[k + 1] = (has[k + 1] - 38 * v * s) * e;
        leg.out = (leg.out || 0) + has[k];
        if (Math.abs(has[k]) > 0.002 || to) any = true;
      }
      if (!any) st.aside = null;
    }

    // The legs that play the ball leave their way and come back to it without a jerk.
    function swings(p, st) {
      p.pose.legs.forEach((leg, i) => {
        const to = (p.pose.hits && p.pose.hits[i]) || null, f = st.jumped ? null : st.swings[i];
        if (!to && !f) { st.swings[i] = null; return; }
        const by = f || (st.swings[i] = Object.assign(follower(3), { fresh: st.jumped }));
        const go = STRUCK.map((key, n) => follow(by, n, to ? to[n] : 0, st.passed / rate, (n === 1 ? 900 : 400) * (p.pose.soft ? 0.7 : 1), p.pose.soft ? 23 : 28, false));
        if (!real || !st.feet[i].on) STRUCK.forEach((key, n) => { leg[key] += go[n]; });
        by.fresh = false;
        if (!to && go.every((v, n) => Math.abs(v) < 0.004 && Math.abs(by.lag[n]) < 0.1)) st.swings[i] = null;
      });
    }

    // How he falls, once it is known which way he faces.
    function fallen(act, way, pid) {
      const front = Math.abs(way) < 1.05, behind = Math.abs(way) > 2.2, kind = front ? (act.spare < 24 ? "quick" : act.fast > 4.2 || ownNumber(pid) % 3 === 0 ? "roll" : act.spare < 38 ? "quick" : "sit") : behind ? "back" : "side";
      const list = FALLS[kind], last = list[list.length - 1][0];
      act.list = kind === "side" && way < 0 ? FALLS.left : list;
      act.turn = 99; act.stays = 0; act.flips = kind === "sit";
      let long = last;
      if (list.end) {
        act.stays = clamp(act.spare - last - 14, 0, 14); act.turn = last; long = last + act.stays + 12;
        act.rise = rows(list.end(last + act.stays));
      }
      act.quick = clamp((long - 6) / Math.max(6, act.spare - 7), 1, 1.9);
      act.end = 6 + (long - 6) / act.quick; act.to = act.end; act.go.until = act.end - 5;
    }
    const ownNumber = (pid) => pid.charCodeAt(pid.length - 1);

    // A dive: how far over he is and how high his hips are. His hands reach about 2.2 m from his feet; at the moment
    // the ball is there they are where it is, or as near as he gets, and then he lands on his side.
    function dived(act, off) {
      const over = act.over, up = clamp(act.high - 2.2 * Math.cos(over), 0.04, 0.55) + 0.06, tip = curve([[-3.5, 0], [0, over], [3.5, 1.46]], off);
      return { tip, high: HIP_STANDING * Math.cos(tip) + 0.13 * Math.min(1, tip) + up * curve([[-2.2, 0], [0, 1], [3, 0]], off) };
    }

    // In how many ticks he is above a man who lies in his way, or null: at a run he jumps over him.
    function jumps(pid, m) {
      const vx = m.vx / rate, vy = m.vy / rate;
      let first = 99, last = -99;
      for (const { pid: other, lying } of downs) {
        if (other === pid || hypot(m.x - lying[1][0], m.y - lying[1][1]) > 4.5) continue;
        for (const [a, b] of [[lying[0], lying[1]], [lying[1], lying[2]], [lying[1], lying[3]]]) {
          const ex = b[0] - a[0], ey = b[1] - a[1], long = Math.max(0.01, ex * ex + ey * ey);
          for (let t = 0; t <= 5; t += 0.5) {
            const x = m.x + t * vx, y = m.y + t * vy, u = clamp(((x - a[0]) * ex + (y - a[1]) * ey) / long, 0, 1);
            if (hypot(x - a[0] - u * ex, y - a[1] - u * ey) < 0.3) { first = Math.min(first, t); last = Math.max(last, t); }
          }
        }
      }
      return last < 0 ? null : (first + last) / 2;
    }

    // Nobody stands in a man who lies on the grass: he keeps a foot's length away from the line of his body and his legs.
    function over(lying, p, apart) {
      let most = 0, way = null;
      for (const [a, b] of [[lying[0], lying[1]], [lying[1], lying[2]], [lying[1], lying[3]]]) {
        const ex = b[0] - a[0], ey = b[1] - a[1], u = clamp(((p.x - a[0]) * ex + (p.y - a[1]) * ey) / Math.max(0.01, ex * ex + ey * ey), 0, 1);
        const dx = p.x - a[0] - u * ex, dy = p.y - a[1] - u * ey, d = hypot(dx, dy), long = hypot(ex, ey) || 1;
        if (0.58 - d > most) { most = 0.58 - d; way = d > 0.03 ? [dx / d, dy / d] : [-ey / long, ex / long]; }
      }
      if (way) { apart[0] += most * way[0]; apart[1] += most * way[1]; }
    }

    // How far each man has to give way so that no two trunks are inside each other: they lean on one another, shoulder
    // against shoulder or chest against back, and each moves by half of what is missing.
    // Knee, shins and ankle of both legs of a man as he was drawn last.
    function legsOf(st) {
      if (st.legsOf === st.last) return st.legsAt;
      const j = joints(st.last), at = (v) => turned(j.all, v).map((x, k) => x * j.size + j.ground[k]), out = [];
      for (const s of ["L", "R"]) {
        const thigh = at(j.place["thigh" + s]), knee = at(j.place["shin" + s]), ankle = at(j.place["foot" + s]);
        out.push(thigh.map((v, k) => mix(v, knee[k], 0.6)), knee, knee.map((v, k) => mix(v, ankle[k], 0.35)), knee.map((v, k) => mix(v, ankle[k], 0.7)), ankle);
      }
      st.legsOf = st.last; st.legsAt = out;
      return out;
    }
    // Two men whose legs were in each other in the last picture go apart by that much, and only little by little together again.
    let tangled = {};
    function tangle(one, two, passed) {
      const key = one + two, a = state[one], b = state[two], had = (tangled[key] || 0) * Math.exp(-passed / 5);
      let near = 0.3;
      if (a.last && b.last && !a.jumped && !b.jumped) {
        const p = legsOf(a), q = legsOf(b);
        let least = near * near;
        for (const u of p) for (const v of q) { const x = u[0] - v[0], y = u[1] - v[1], z = u[2] - v[2], d = x * x + y * y + z * z; if (d < least) least = d; }
        near = Math.sqrt(least);
      }
      return (tangled[key] = Math.min(0.35, had + Math.max(0, 0.26 - near) * Math.min(1, passed / 0.4)));
    }

    function bodies(players) {
      const falls = [], ids = Object.keys(players), apart = {}, at = ids.map((pid) => {
        const { x, y, pose: p } = players[pid], c = Math.cos(p.heading), d = Math.sin(p.heading);
        apart[pid] = [0, 0];
        const trunk = (ahead, right) => [x + c * ahead - d * right, y + d * ahead + c * right];
        const sway = Math.sin(p.sway || 0), shift = p.shift || 0;
        const tips = Math.abs(p.tipSide || 0) + Math.abs(p.tipAhead || 0), down = p.low > 0.6 && tips > 0.45 ? joints(players[pid]) : null;
        const lying = down && [["head", REST.head], ["pelvis", REST.pelvis], ["footL", REST.footL], ["footR", REST.footR]].map(([bone, v]) => point(down, bone, v));
        if (p.low > 0.2 && tips > 0.2) falls.push({ pid, lying: lying || [[x, y], [x, y], [x, y], [x, y]] });
        return { lying, broad: Math.max(state[pid].low || 0, clamp(state[pid].touch || 0, 0, 1) * 0.6), fallen: p.tipSide || p.tipAhead, runs: clamp((hypot(players[pid].vx, players[pid].vy) - 0.8) / 2.6, 0, 1), head: p.heading, face: p.heading + 0.6 * p.twist,
                 parts: [trunk(0.35 * Math.sin(p.lean), 1.3 * sway + shift), trunk(0, 0.95 * sway + shift)] };
      });
      // Half the depth and width of a trunk, seen from the way the other one is.
      const thick = (a, dir, runs) => hypot((0.14 + 0.32 * runs + 0.09 * a.broad) * Math.cos(dir - a.face), (0.215 + 0.04 * runs + 0.09 * a.broad) * Math.sin(dir - a.face));
      downs = falls;
      for (let i = 0; i < ids.length; i++) {
        for (let k = i + 1; k < ids.length; k++) {
          const a = at[i], b = at[k];
          if (!a.lying !== !b.lying) { over(a.lying || b.lying, players[ids[a.lying ? k : i]], apart[ids[a.lying ? k : i]]); continue; }
          if (a.fallen || b.fallen || Math.abs(a.parts[1][0] - b.parts[1][0]) > 1 || Math.abs(a.parts[1][1] - b.parts[1][1]) > 1) continue;
          const [ux, uy] = [b.parts[1][0] - a.parts[1][0], b.parts[1][1] - a.parts[1][1]], dir = Math.atan2(uy, ux), c = Math.cos(dir), d = Math.sin(dir);
          const room = Math.min(...[0, 1].map((n) => (b.parts[n][0] - a.parts[n][0]) * c + (b.parts[n][1] - a.parts[n][1]) * d));
          // At a run they need room for their strides, and the one behind gives way.
          const runs = a.runs * b.runs * Math.max(0, Math.cos(a.head - b.head)), more = Math.min(0.5 + 0.15 * runs, thick(a, dir, runs) + thick(b, dir, runs) - room + (a.lying || room > 1 ? 0 : tangle(ids[i], ids[k], state[ids[i]].passed || 0)));
          if (more <= 0) continue;
          const mine = 0.5 + 0.35 * runs * Math.cos(dir - a.head), his = 1 - mine;
          apart[ids[i]][0] -= more * mine * c; apart[ids[i]][1] -= more * mine * d; apart[ids[k]][0] += more * his * c; apart[ids[k]][1] += more * his * d;
        }
      }
      return apart;
    }

    // Everybody's place and pose at `fraction` after ticks[idx]; `ball` is where it is drawn.
    // Also moves the ball: into the hands for a throw-in or a catch, and ahead of a man who dribbles.
    function frame(ticks, idx, fraction, ball, carrier) {
      index(ticks, idx);
      const now = ticks[idx].tick + fraction, players = {};
      pick(now);
      if (real) {
        ball = flown(ticks, idx, fraction, ball);
        const o = owner_(ticks[idx]);
        carrier = o && o.who;
      }
      const spots = {};
      const by = weights(fraction);
      for (const pid of Object.keys(ticks[idx].player_positions || {})) spots[pid] = spot(ticks, idx, by, pid);
      for (const pid in spots) drift(pid, now, spots[pid], pid === carrier);
      men = spots; crowd = Object.keys(spots).map((id) => ({ id, team: id.slice(0, 6), m: spots[id] }));
      for (const pid in spots) {
        const m = spots[pid], pose_ = pose(pid, now, m, ball, rival(pid, m), ticks[idx].ball_possession);
        // Not into the other man: his leg goes past him, his body does not.
        let step = pose_.step || [0, 0];
        const long = step[0] ** 2 + step[1] ** 2;
        if (long > 1e-6) {
          let k = 1;
          for (const id in spots) {
            const o = players[id] || spots[id], dx = m.x - o.x, dy = m.y - o.y, to = dx * step[0] + dy * step[1];
            if (id === pid || to >= 0) continue;
            const out = dx * dx + dy * dy - 0.62 * 0.62, meets = to * to - long * out;
            if (meets > 0) k = Math.min(k, Math.max(0, (-to - Math.sqrt(meets)) / long));
          }
          step = [k * step[0], k * step[1]];
        }
        const push = pose_.push || [0, 0];
        players[pid] = { x: m.x + step[0], y: m.y + step[1], vx: m.vx + push[0], vy: m.vy + push[1], pose: pose_ };
      }
      const apart = bodies(players);
      for (const pid in players) {
        const p = players[pid], st = state[pid], much = st.jumped ? 1 : 1 - Math.exp(-st.passed / 0.9);
        st.apart = st.apart.map((v, n) => v + (apart[pid][n] - v) * much);
        [p.x, p.y] = glide(st, p.x + st.apart[0], p.y + st.apart[1]);
        p.tall = p.pose.man.tall;
        flow(st, p.pose);
        // At a header his forehead is at the ball: whatever is still missing the whole man makes up for.
        const header = around.acts[pid] && around.acts[pid].find((a) => a.kind === "header" && a.high && Math.abs(now - a.tick) < 5);
        if (header || st.brow) {
          let to = [0, 0, 0];
          if (header && header.goes) {
            // Where it will be when the ball comes, as he flies now; afterwards what was missing goes out again.
            const off = now - header.tick, T = flight(header.jump), brow = point(joints(p), "head", [0.19, 0, 1.74]), w = curve([[-T, 0], [-0.4, 1], [0.4, 1], [T + 1, 0]], off);
            if (off < 0.2 || !header.miss) {
              // On the way his head goes back and snaps forward: that much is not missing.
              const snaps = header.soft ? curve([[-2, 0.08], [0, 0], [0.4, 0.04]], off) : curve([[-2, 0.15], [-1.1, 0.23], [-0.4, 0.12], [0.4, -0.13]], off), h = p.pose.heading, high = curve([[-2, -0.14], [-0.4, -0.07], [0.4, 0.09]], off);
              const miss = [Math.cos(h), Math.sin(h)].map((v, n) => header.ball[n] - brow[n] + header.goes[n] * off - v * snaps), most = Math.min(1, 0.4 / Math.max(0.01, hypot(...miss)));
              const now_ = [miss[0] * most, miss[1] * most, clamp(header.high - (header.jump > 0.12 ? header.jump : 0) * Math.min(1, off / T) ** 2 - brow[2] - high, -0.15, 0.2)], soon = header.miss ? 1 - Math.exp(-st.passed / 0.5) : 1;
              header.miss = now_.map((v, n) => mix(header.miss ? header.miss[n] : 0, v, soon));
            }
            to = header.miss.map((v) => v * w);
          }
          if (!st.brow || st.jumped) st.brow = follower(3);
          to = to.map((v, n) => follow(st.brow, n, v, st.passed / rate, 45, 18, false)); st.brow.fresh = false;
          p.x += to[0]; p.y += to[1]; p.pose.lift = Math.max(Math.min(0, p.pose.lift), p.pose.lift + to[2]);
          if (!header && hypot(...to) < 0.003) st.brow = null;
        }
        if (real && (around.mets[pid] || st.closer)) nearer(p, st, contactOf(pid, now, 4.5), now);
        // Fallen, sliding or in a dive he lies on whatever is lowest.
        const lies = clamp(p.pose.lies || 0, 0, 1), above = p.pose.lift || 0;
        st.lies = lies;
        p.pose.low = p.pose.low < 0.01 ? 0 : clamp(p.pose.low || 0, 0, 1);
        if (p.pose.low) { p.pose.lift = 0; p.pose.lift = mix(above, Math.max(-lowest(joints(p)), (p.pose.air || 0) - p.pose.hip), lies); }
        if (!st.height || st.jumped) st.height = follower(1);
        // Nobody goes down faster than he falls, and the ground stops him softly.
        p.pose.lift = follow(st.height, 0, p.pose.lift || 0, st.passed / rate, HEAVY, 16, false);
        st.height.fresh = false;
        // The foot that is about to play the ball leaves the ground for that.
        const tap = real && around.taps[pid] && around.taps[pid].find((a) => now > a.tick - 1.3 && now < a.tick + 0.05);
        if (tap && tap.foot !== undefined) p.pose.on[tap.foot] = false;
        plant(st, p.pose, p.x, p.y, p.tall / BODY);
      }
      for (const pid in players) if (players[pid].pose.feels || state[pid].hand) touchesHim(players[pid], state[pid], players);
      const put = (pid, ahead, z, right = 0) => {
        const p = players[pid], h = p.pose.heading;
        return [p.x + Math.cos(h) * ahead - Math.sin(h) * right, p.y + Math.sin(h) * ahead + Math.cos(h) * right, z];
      };
      let at = ball;
      const hold = holds.find((h) => now >= h.from && now < h.until);
      // Straight at him: his hands are on their way before the ball is there, and stop it in front of his body, not in it.
      const front = (p, v) => {
        const c = Math.cos(p.pose.heading), d = Math.sin(p.pose.heading), dx = v[0] - p.x, dy = v[1] - p.y, ahead = Math.max(dx * c + dy * d, v[2] < 0.5 ? 0.5 : 0.38), right = clamp(dy * c - dx * d, -0.4, 0.4);
        return [p.x + ahead * c - right * d, p.y + ahead * d + right * c, v[2]];
      };
      const comes = !hold && holds.find((h) => h.save.kind === "block" && !h.lays && now >= h.from - 2.6 && now < h.from), taker = comes && players[comes.pid];
      if (taker) {
        const to = front(taker, comes.save.at), c = Math.cos(taker.pose.heading), d = Math.sin(taker.pose.heading), w = ease((now - comes.from + 2.6) / 2.4);
        for (const i of [0, 1]) { const s = (i ? 1 : -1) * 0.115; grab(taker, i, [to[0] - d * s, to[1] + c * s, Math.max(0.12, to[2])], w); }
      }
      const lay = laid.find((l) => now >= l.from && now < l.until);
      const throwing = throws.find((t) => now >= t.from && now < t.tick);
      const down = lay || hold ? null : falls.find((f) => now > f.tick - (f.from ? 1 : 0) && now < f.until), under = down && players[down.pid];
      if (lay) at = lay.at;
      else if (under && now <= down.tick) at = down.from.map((v, k) => mix(v, down.at[k], now - down.tick + 1));
      else if (under) {
        // From where he took it, up a little and down to his feet, and along with him.
        const t = (now - down.tick) / down.long, s = (now - down.tick) / rate, foot = put(down.pid, 0.42, 0);
        if (!down.off) down.off = [down.at[0] - under.x, down.at[1] - under.y];
        at = [0, 1].map((k) => mix((k ? under.y : under.x) + down.off[k], foot[k], ease(t))).concat(Math.max(0, mix(down.at[2] + down.up * s - 4.9 * s * s, 0, ease((t - 0.6) / 0.4))));
      }
      else if (throwing && players[throwing.pid] && real) at = throwIn(throwing, players[throwing.pid], now, rate);
      else if (throwing && players[throwing.pid]) {
        // He has it at his chest and lifts it over his head.
        const up = ease((now - throwing.from) / 4);
        const p_ = players[throwing.pid], stands = clamp((p_.pose.hip + (p_.pose.lift || 0)) / HIP_STANDING, 0.3, 1.2) * clamp(1 - (p_.pose.low || 0) * 0.4, 0, 1);
        at = put(throwing.pid, mix(0.3, 0.05, up), mix(1.15, 2.12, up) * stands * p_.tall / BODY);
      }
      else if (hold && players[hold.pid]) {
        // First where he got it, then with his hands, then he takes it to his chest and gets up with it.
        const p = players[hold.pid], save = hold.save, off = now - save.tick, flat = save.kind === "dive", left = hold.until - now;
        const frame_ = joints(p), chest = ease(flat ? (off - 5) / 5 : (off - 0.5) / 4), at_ = (flat || hold.lays ? save.at : front(p, save.at)).map((v, k) => (k < 2 ? v : Math.max(0.12, v) - 0.11));
        const palm = (i) => point(frame_, i ? "handR" : "handL", [0.02, (i ? 1 : -1) * SHOULDER, 0.82]), l = palm(0), r = palm(1);
        const hands = l.map((v, k) => (v + r[k]) / 2 - (k === 2 ? 0.11 : 0)), body = point(frame_, "chest", [0.25, 0, 1.28]);
        body[2] -= 0.11;
        at = at_.map((v, k) => mix(mix(v, hands[k], flat ? ease((off - 0.3) / 2) : 0), body[k], chest));
        if (hold.hurl) at = at.map((v, k) => mix(r[k] + (k === 2 ? -0.05 : 0), v, ease((left - 3.2) / 1.5)));
        // For a long kick he lets it fall in front of his foot.
        const falls = hold.punt ? ease((2.6 - left) / 2.6) : 0;
        if (hold.lays) at = at.map((v, k) => mix(v, k < 2 ? hold.lays[k] : 0, ease((3.6 - left) / 3.6)));
        if (falls) at = [...put(hold.pid, 0.42, 0).slice(0, 2).map((v, k) => mix(at[k], v, falls)), mix(at[2], 0.35, falls * falls)];
        at[2] = Math.max(0, at[2]);
        const c = Math.cos(p.pose.heading), d = Math.sin(p.pose.heading), hold_ = Math.max(chest, flat ? 0 : 1) * (1 - ease(falls * 3));
        for (const i of [0, 1]) {
          const s = (i ? 1 : -1) * 0.115, w = hold_ * (hold.hurl ? ease((left - (i ? 4.2 : 3)) / 1.5) : 1);
          if (w > 0) grab(p, i, [at[0] - d * s - 0.02 * c, at[1] + c * s - 0.02 * d, at[2] + 0.09], w);
        }
      } else if (real) {
        // He comes to the ball, it does not come to him.
      } else if (carrier && players[carrier] && falls.some((f) => f.pid === carrier && now <= f.tick && now > f.tick - 8)) {
        at = ball.slice();           // his already in the recording, but still on its way down to him
      } else if (carrier && players[carrier]) {
        // Small touches in the rhythm of his steps: slow with every step, fast only with every other, and the ball runs further ahead.
        const p = players[carrier], st = state[carrier], v = p.pose.speed, quick = clamp((v - 1.5) / 5, 0, 1), tight = clamp((4.5 - st.free) / 2.5, 0, 1), every = clamp((v - 2.4) / 1.6, 0, 1) * (1 - 0.85 * tight);
        const since = (u) => u - Math.floor(u), rolls = (u) => 6.75 * u * (1 - u) ** 2, one = since(st.phase - TOUCH), two = since(2 * (st.phase - TOUCH));
        // Near a man he touches it with every step and keeps it close, with room in front of him he knocks it on and runs after it.
        const space = clamp((st.free - 5) / 6, 0, 1), far = 0.40 + 0.08 * quick * (1 - tight) + 0.09 * clamp(v, 0, 1) * rolls(two) * (1 - every) + (0.12 + (0.45 + 0.45 * space) * quick) * every * rolls(one);
        const round = angle(p.pose.heading, st.ball);
        // On the side away from the nearest opponent.
        let man = null, gap = 2.6;
        for (const pid in players) {
          const d = hypot(players[pid].x - p.x, players[pid].y - p.y);
          if (pid.slice(0, 6) !== carrier.slice(0, 6) && !official(pid) && d < gap) { gap = d; man = players[pid]; }
        }
        // How much room he has ahead of him, without the jitter of a moment.
        let room = 12;
        for (const pid in players) {
          if (pid.slice(0, 6) === carrier.slice(0, 6) || official(pid)) continue;
          const q = players[pid], d = hypot(q.x - p.x, q.y - p.y), ahead_ = Math.cos(angle(p.pose.heading, Math.atan2(q.y - p.y, q.x - p.x)));
          room = Math.min(room, d * (ahead_ > 0.3 ? 1 : 1.8));
        }
        st.free = mix(st.free, room, 1 - Math.exp(-st.passed / 5));
        const hides = man ? -0.13 * clamp((2.6 - gap) / 1.2, 0, 1) * Math.sin(angle(p.pose.heading, Math.atan2(man.y - p.y, man.x - p.x))) : 0;
        st.hides = mix(st.hides || 0, hides, 1 - Math.exp(-st.passed / 3));
        const foot = 0.05 * Math.sin(TURN * (st.phase - TOUCH + 0.25)) * (1 - 0.4 * every);
        at = put(carrier, far * Math.cos(round), 0,
                 far * Math.sin(round) + foot + st.hides - 0.24 * p.pose.shield + (p.pose.aside || 0));
        // The foot is there when he touches it. Turning on the spot he drags it round under his sole.
        const turns = ease((Math.abs(round) - 0.7) / 0.5) * clamp((2.6 - v) / 1.2, 0, 1), busy = (around.acts[carrier] || NONE).some((a) => now > a.tick - 3.5 && now < a.tick + 3);
        if (!busy && !p.pose.low) {
          const near = (i) => { const u = since(st.phase - TOUCH + (i ? 0 : 0.5)), d = Math.min(u, 1 - u); return clamp(v / 0.8, 0, 1) * (i ? 1 : 1 - every) * (1 - ease((d - 0.01) / 0.17)); };
          for (const i of [0, 1]) {
            const w = near(i) * (1 - turns);
            if (w > 0.01) { p.pose.legs[i].foot = mix(p.pose.legs[i].foot, 0.15, w); strike(p, p.pose.legs[i], i, at, p.pose.heading, 0.9 * w, 0.4); }
          }
          const i = Math.abs(round) > 2.6 ? 1 : round > 0 ? 1 : 0;
          if (turns > 0.01) { p.pose.legs[i].foot = mix(p.pose.legs[i].foot, 0.1, turns); strike(p, p.pose.legs[i], i, at, p.pose.heading, turns, 0, true); }
        }
        const act = (around.acts[carrier] || NONE).find((a) => a.kind === "header" && Math.abs(now - a.tick) < 1);
        if (act) at = ball;
        // The rules say whether he has taken it over the line. As long as they do not, part of it is still on the paint.
        const pitch = at !== ball && fieldOf();        // its length and width
        if (pitch) at = [clamp(at[0], -0.1, pitch[0] + 0.1), clamp(at[1], -0.1, pitch[1] + 0.1), at[2]];
      }
      if (real && at !== ball && !lay) {
        // It leaves his hands where the recording has it then.
        const until = throwing ? throwing.tick : hold.until, there = rolls(until), w = hold && hold.lays ? 0 : throwing ? ease((now - until + 1.5) / 1.4) : ease((now - until + 2.5) / 2.4);
        if (w > 0 && hypot(there[0] - at[0], there[1] - at[1]) < 3) at = at.map((v, k) => mix(v, there[k], w));
      }
      // Drawn at his foot and recorded under his body: once he has kicked it, it comes back to its path in a moment.
      const passed = now - aside.now, still = passed >= 0 && passed < 4;
      const gap = at === ball ? [0, 0, 0] : at.map((v, k) => v - ball[k]);
      const less = Math.exp(-Math.max(0, passed) / 1.6);
      if (!real && at === ball && still && hypot(...aside.gap) > 0.02) {
        for (const k of [0, 1, 2]) gap[k] = aside.gap[k] * less;
        at = ball.map((v, k) => v + gap[k]);
      }
      aside = { now, gap };
      // From one man's foot to the other's it rolls: it does not jump.
      const since = now - shown.now, who = at === ball ? null : carrier;
      if (since < 0 || since > 4) slide = { now: -99, gap: [0, 0, 0] };
      else if (who && who !== shown.who && shown.at && hypot(shown.at[0] - at[0], shown.at[1] - at[1]) < 3) {
        slide = { now: shown.now, gap: shown.at.map((v, k) => v - at[k]) };
      }
      const before = shown;
      const left = who && !real ? Math.exp(-Math.max(0, now - slide.now) / 1.3) : 0;
      if (left > 0.02) at = at.map((v, k) => v + slide.gap[k] * left);
      // Whatever was put together above, no ball goes faster than a hard shot. Further away it is another ball.
      const time = (now - before.now) / rate;
      if ((!real || at !== ball) && before.at && time > 0 && time < 0.4 && !(throwing && now - throwing.from < 1)) {       // for the throw-in he is given one
        const way = at.map((v, k) => v - before.at[k]), flat = hypot(way[0], way[1]), most = FASTEST * time;
        if (flat < 8 && (flat > most || Math.abs(way[2]) > most / 2)) {
          const share = Math.min(1, most / Math.max(flat, 1e-6)), high = clamp(way[2], -most / 2, most / 2);
          at = [before.at[0] + way[0] * share, before.at[1] + way[1] * share, before.at[2] + high];
        }
      }
      // How fast it moves, to know a little ahead where a boot will meet it.
      const fast = before.at && time > 0 && time < 0.4 ? [0, 1].map((k) => clamp((at[k] - before.at[k]) / time, -35, 35)) : [0, 0];
      shown = { now, at, who, fast: before.fast ? fast.map((v, k) => mix(before.fast[k], v, 0.6)) : fast };
      for (const pid in players) {
        const list = around.acts[pid] || NONE, rolls_ = real && around.taps[pid];
        if (list === NONE && !rolls_) continue;
        const near = list.filter((a) => Math.abs(now - a.tick) < 3.2), save = near && near.find((a) => (a.kind === "dive" || a.kind === "block") && a.at);
        if (save) {
          // His hands are where the ball is; what he cannot hold he turns away with the upper hand if it is far or high.
          const p = players[pid], off = now - save.tick, one = save.kind === "dive" && !save.caught && (save.wide > 1.7 || save.high > 1.4);
          const w = curve([[-2.2, 0], [-0.5, 1], [0.4, 1], [2, 0]], off), upper = p.pose.tipSide > 0 ? 0 : 1;
          const at_ = save.at;
          for (const i of [0, 1]) if (w > 0 && (!one || i === upper)) grab(p, i, [at_[0], at_[1] + (i ? 1 : -1) * (one ? 0 : 0.1) * Math.cos(p.pose.heading) * Math.cos(p.pose.tipSide || 0), save.at[2] + (one ? 0 : 0.1 * Math.abs(Math.sin(p.pose.tipSide || 0)) * (i === upper ? 1 : -1))], w);
        }
        // Of a touch and the kick after it the nearer one has the legs.
        const low = { bar: 0.7, touch: 0.68 }, long = { bar: 2.4, slide: 2.4, kick: 3.2, touch: 3.2, lunge: 3.2, tap: 2.8 };
        if (rolls_) for (const a of rolls_) if (a.meets && Math.abs(now - a.tick) < 2.8) near.push(a);
        const all = near.filter((a) => long[a.kind] && Math.abs(now - a.tick) < long[a.kind] && a.foot !== undefined && !(a.high > (low[a.kind] || 0.35)))
          .sort((a, b) => Math.abs(now - a.tick) - Math.abs(now - b.tick));
        // With a real ball the one foot is still on its way back when the other one goes to it.
        for (const act of real ? [0, 1].map((foot) => all.find((a) => a.foot === foot)) : all.slice(0, 1)) {
          if (!act) continue;
          const p = players[pid], off = now - act.tick, kick = act.kind === "kick";
          if (act.kind !== "tap" && (off <= 0 || !act.hit)) {
            act.hit = at.slice();
            // Who does not win it does not touch it either: his foot comes a hand's breadth short.
            if (real && act.kind === "lunge" && !act.wins) {
              const dx = p.x - at[0], dy = p.y - at[1], back = Math.min(1, 0.24 / Math.max(0.01, hypot(dx, dy)));
              act.hit[0] += dx * back; act.hit[1] += dy * back;
            }
          }
          const run = clamp((p.pose.speed - 2) / 3, 0, 1);
          const tackle = ["lunge", "bar", "slide"].includes(act.kind);
          if (tackle && off < 0 && act.kind === "bar") act.hit = [...act.ball, act.high];
          // A clip swings its leg itself and is put right only on the last stretch.
          const w = act.plan && act.taken ? curve(act.plan.at ? [[-2.8, 0], [-0.3, 1], [0.3, 1], [2.6, 0]] : [[-1.2, 0], [-0.25, 1], [0.3, 1], [1.8, 0]], off) : act.kind === "tap" ? curve([[-2.8, 0], [-0.35, 1], [0.2, 1], [2.4, 0]], off) : tackle ? curve([[-3.2, 0], [-0.9, 1], [0.6, 1], [3.2, 0]], off) * (act.kind === "bar" ? 1 : clamp((1.05 - act.hit[2]) / 0.4, 0, 1)) : (kick || real ? 1 : 0.9 - 0.2 * run) * curve([[-3.1, 0], [-0.4, 1], [0.4, 1], [3.1, 0]], off);
          const to = act.kind === "tap" ? act.to : kick && act.aim ? Math.atan2(act.aim[1] - act.hit[1], act.aim[0] - act.hit[0]) : tackle ? Math.atan2(act.hit[1] - p.y, act.hit[0] - p.x) : p.pose.heading;
          if (off < -0.9) act.last = null;
          p.pose.soft = !kick;              // only a kick is thrown at the ball with all a leg has
          const inside = kick ? { inside: 1, first: 1, chip: 0.25, loft: 0.3, cross: 0.5, laces: 0, outside: -0.6 }[act.style] : act.kind === "lunge" ? 1 - 0.8 * (act.poke || 0) : act.sole ? 0 : act.kind === "tap" ? clamp(0.25 - (act.foot ? 1 : -1) * 1.2 * Math.sin(act.turns), -0.7, 1) : 1;
          if (w > 0 && act.meets) swing(p, state[pid], act, off, to, w, inside, !!act.sole);
          else if (w > 0) strike(p, p.pose.legs[act.foot], act.foot, act.hit, to, w, inside);
        }
      }
      for (const pid in players) {
        const p = players[pid], st = state[pid];
        swings(p, st); st.last = p;
        if (!keeper(pid) && !moves) continue;
        // However the ball comes to him, his arms take their time: they set off, go and stop as arms do.
        const bend = 0.15 * (p.pose.lean || 0);
        if (!st.palms || st.jumped) st.palms = follower(12);
        p.pose.arms.forEach((arm, i) => {
          let late = 0;
          const to = armed(arm, i ? 1 : -1, bend).map((v, k) => {
            const now_ = v.map((x, c) => follow(st.palms, i * 6 + k * 3 + c, x, st.passed / rate, !moves || keeper(pid) ? 260 : 120, !moves || keeper(pid) ? 24 : 18, false));
            late = Math.max(late, hypot(now_[0] - v[0], now_[1] - v[1], now_[2] - v[2]));
            now_[1] += (i ? 1 : -1) * Math.max(0, 0.7 - hypot(...now_));        // from down there to up here an arm goes round the side
            const long = hypot(...now_) || 1;
            return now_.map((x) => x / long);
          });
          if (late > 1e-4) aimed(arm, i ? 1 : -1, bend, ...to, !!moves);
        });
        st.palms.fresh = false;
      }
      if (real) for (const pid in around.taps) if (players[pid]) passes(players[pid], state[pid], at, around.taps[pid], now);
      // One touch may still go out of his leg while the next one comes into it.
      if (real) for (const pid in around.mets) if (players[pid]) for (const a of around.mets[pid]) {
        const off = now - a.tick;
        if (off > -3 && off < 3 && (a.part === "chest" || a.part === "head" || (off > -1.4 && off < 2))) touchesIt(players[pid], state[pid], a, off);
      }
      // The step that his leg was too short for: a man makes it, he is not put there from one picture to the next.
      for (const pid in players) {
        const p = players[pid], st = state[pid];
        if (!p.rest && !st.rests) continue;
        if (!st.rests || st.jumped) { st.rests = follower(2); st.rests.fresh = false; }
        const by = [0, 1].map((n) => follow(st.rests, n, p.rest ? p.rest[n] : 0, st.passed / rate, 90, 30, false));
        p.x += by[0]; p.y += by[1];
        if (!p.rest && hypot(...by) < 0.002) st.rests = null;
      }
      if (moves) for (const pid in players) above(players[pid], state[pid]);
      // The ball is drawn between two recorded places. When somebody takes it or wins it, it touches his boot: what is still
      // missing, at most a foot's length, it makes up for on its way there.
      if (!real) for (const pid in around.acts) {
        const p = players[pid], act = p && around.acts[pid].find((a) => (a.kind === "touch" || (a.kind === "lunge" && a.wins)) && a.foot !== undefined && now > a.tick - 1.8 && now < a.tick + 2.4);
        if (!act || (act.high || 0) > 0.68 || (around.acts[pid].some((a) => a.kind === "kick" && Math.abs(now - a.tick) < 2.5))) continue;
        const frame_ = joints(p), side = act.foot ? "R" : "L", y = act.foot ? HIP : -HIP, b = [at[0], at[1], at[2] + 0.11];
        const gap = [["toe" + side, [0.12, y, 0.05]], ["foot" + side, [0.05, y * 0.6, 0.06]]].map(([bone, v]) => point(frame_, bone, v).map((q, k) => q - b[k])).sort((u, v) => hypot(...u) - hypot(...v))[0];
        const far = hypot(...gap), much = Math.min(0.32, Math.max(0, far - 0.12)) / Math.max(far, 0.01) * curve([[-1.8, 0], [-0.3, 1], [0.5, 1], [2.4, 0]], now - act.tick);
        at = at.map((v, k) => (k < 2 ? v + much * gap[k] : Math.max(0, v + (v > 0.05 ? much * gap[k] : 0))));
        shown.at = at;
        break;
      }
      // The ball that went out lies where it is until play has gone on.
      const out = real && throws.length ? throws.find((t) => t.old && now >= t.from && now < t.tick + 25) : null, spare = !out ? null : now < out.leaves - 1 ? ball : out.old;
      // The camera goes from there to the man who takes it, and not to the ball boy and back.
      const taker_ = out && now < out.gets + 1 ? players[out.pid] : null, turns_ = taker_ ? ease((now - out.from) / 9) : 0;
      return { players, ball: at, held: !!(hold || throwing || lay), spare, watch: taker_ && spare ? [mix(spare[0], taker_.x, turns_), mix(spare[1], taker_.y, turns_), 0] : null };       // in somebody's hands, or put there by hand
    }

    // Is the ball at a man's feet recorded where it is? Older recordings have it in the middle of him.
    return { frame, real: (ticks) => { index(ticks); return real; } };
  }

  return { create, gait, stride, man, skeleton, BONES, REST, mul };
})();
