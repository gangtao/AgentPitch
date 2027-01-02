// The 3D match view (issue #129): the camera, and what is written over the picture: names, the
// path of the ball, the small map. scene3d.js draws the picture itself, motion3d.js moves the
// players. tools/match-viewer.html carries an exact copy of all three so that bundled replays
// stay self-contained; tests/unit/field_renderer checks they match.
//
// World coordinates are the engine's: x along the pitch, y across it (larger y
// is nearer to the default camera, as in the flat view), z up, all in metres.
window.Pitch3D = (function () {
  "use strict";

  const NEAR = 0.5;
  const BODY = 1.8;                   // metres the figure below is modelled at
  const PRESETS = {
    // yaw 90° looks across the pitch from the near touchline.
    // Far away, not high, with a long lens, like the main camera in a stadium: the players near
    // the camera are then hardly larger than those on the far side. `fixed`: how far it stays
    // on its place at the halfway line and turns after the play; 0 is a camera on rails.
    // `reads`: a cameraman who sees what comes next, see frames(). `wide` is the same camera with a steady hand.
    tv:     { yaw: 90, pitch: 15, distance: 100, follow: 1, lens: 3.2, fixed: 0.8, lead: 0.7, reads: true },
    wide:   { yaw: 90, pitch: 15, distance: 100, follow: 1, lens: 3.2, fixed: 0.8, lead: 0.7 },
    close:  { yaw: 90, pitch: 20, distance: 32, follow: 1, lens: 1 },
    behind: { yaw: 0,  pitch: 20, distance: 52, follow: 1, lens: 1.5 },
    high:   { yaw: 90, pitch: 50, distance: 125, follow: 0, lens: 1.7 },
  };
  const DEFAULT_PRESET = "tv";
  // How tall a man is in the television picture, as a share of its height: with long passes on, in midfield, near a goal. At the 2014
  // World Cup it was some 9 %, mostly 7 to 11 %: worked out from the lenses and the place of the main camera in Theiner et al., arXiv 2110.11107.
  const LEAD = 0.5, QUICK = 3, HOLD = 0.82, WAITS = 3, EDGES = 5, SOON = [1, 1, 1, 0.9], REACH = 30, KICK_OFF = 24;
  const TALL = { far: 0.063, usual: 0.11, near: 0.135 };

  // How good the picture is, best first: how many of the canvas's points are drawn, and whether shadows and crowd are
  // `plain` (one lamp instead of four, people without faces). `dots`: points of the canvas for each point of the page. On a
  // fine screen fewer points hardly show, so they go first; below one for each point of the page the picture gets blurry.
  function qualities(dots) {
    const list = [];
    for (const [points, plain] of [[2, false], [1.5, false], [1.5, true], [1, true], [0.75, true], [0.5, true]]) {
      const sharp = Math.min(1, points / dots), before = list[list.length - 1];
      if (!before || before.sharp !== sharp || before.plain !== plain) list.push({ sharp, plain });
    }
    return list;
  }

  // Chooses one of `count` qualities (0 is the best) from the time between pictures: call it with the milliseconds since the
  // last one, or with 0 when playback was interrupted. A slow machine is noticed within a second. Nobody can see here how
  // busy the graphics card is, so going back up is a try: if it fails, the next one comes later and later. And if even
  // the cheapest picture comes no faster, drawing is not what takes the time (a browser that saves power shows 30 pictures a
  // second whatever they cost): then the picture stays good.
  function pacer(count) {
    const SLOW = 24, FINE = 19, WAIT = 6000, LONGEST = 240000;
    let level = 0, times = [], sum = 0, gap = false, skip = 0;
    let usual = 0, fell = null, calm = 0, wait = WAIT, tried = -1;       // tried: for how long it has held out since it went up, -1: it did not
    const go = (to) => { level = Math.max(0, Math.min(count - 1, to)); skip = 2; calm = 0; };
    function judge(ms, long) {
      const slow = ms > Math.max(SLOW, usual * 1.2);
      if (usual && ms < usual * 0.75) usual = 0;
      if (!slow) {
        fell = null;
        if (tried >= 0) { tried += long; if (tried > 5000) tried = -1; }
        calm = ms <= Math.max(FINE, usual * 1.1) ? calm + long : 0;
        if (level && calm >= wait) { go(level - 1); tried = 0; }
      } else if (tried >= 0) {
        tried = -1; wait = Math.min(LONGEST, wait * 2);
        go(level + 1);
      } else if (level < count - 1) {
        fell = fell || { level, ms };
        go(level + (ms > 400 ? 3 : ms > 90 ? 2 : 1));
      } else {
        usual = ms;
        if (fell && ms > fell.ms * 0.8) go(fell.level);
        fell = null;
      }
    }
    return (ms) => {
      // A long gap is a hidden page or a computer that was busy, unless they come one after the other.
      const long = ms > 1000, broken = !(ms > 0) || long && !gap;
      gap = long;
      if (broken) { times = []; sum = 0; return level; }
      if (skip > 0) { skip--; return level; }
      times.push(ms); sum += ms;
      if (times.length >= 8 && sum >= 600 || times.length >= 2 && sum >= 1200) {
        // The one in the middle: single slow pictures say nothing.
        const middle = times.sort((a, b) => a - b)[(times.length - 1) >> 1], long_ = sum;
        times = []; sum = 0;
        judge(middle, long_);
      }
      return level;
    };
  }

  // Who is named over his head: "all", "few" (the man on the ball and up to three near it) or "none". Names come and
  // go softly: somebody keeps his for a moment, and one who has it already is preferred, so that they do not flicker.
  function namesOver() {
    const NEAR_BALL = 13, MOST = 4, STAYS = 0.9, FADE = 0.35;       // metres, men, seconds of the match
    const known = new Map();                        // id → { asked: when he was last one of the few, seen: 0 to 1 }
    let last = null, was = null;
    return (players, ball, time, mode) => {
      const past = last === null ? -1 : time - last, jump = past < 0 || past > 1 || mode !== was;
      last = time; was = mode;
      if (jump) known.clear();
      const men = players.filter((p) => p.team !== "official");
      const far = (p) => (p.carrier ? -99 : Math.hypot(p.x - ball.x, p.y - ball.y) - (known.get(p.id)?.asked === last - past ? 2.5 : 0));
      const few = new Set(mode === "all" ? men : mode === "none" ? [] : men.filter((p) => far(p) < NEAR_BALL).sort((a, b) => far(a) - far(b)).slice(0, MOST));
      for (const p of men) {
        const one = known.get(p.id) || { asked: -99, seen: 0 }, on = few.has(p) || !jump && mode === "few" && time - one.asked < STAYS;
        if (few.has(p)) one.asked = time;
        one.seen = jump ? +on : Math.max(0, Math.min(1, one.seen + (on ? past : -past) / FADE));
        known.set(p.id, one);
      }
      return new Map(men.map((p) => [p.id, known.get(p.id).seen]));
    };
  }

  // Where a replay is filmed from: { eye, side }, in metres. From behind the goal, over the net, on the side the shot
  // did not come from; or low from the near touchline, level with the edge of the box.
  // `men`: where they are at the shot; the camera moves along until nobody stands right in front of it.
  function angleOf(replay, field, men = []) {
    const goal = replay.side ? field.width : 0, out = replay.side ? 1 : -1, mid = field.height / 2;
    const behind = Math.abs(goal - replay.at[0]) > 15 || replay.tick % 2 === 0;
    const away = replay.at[1] > mid ? -1 : 1;
    if (behind) return { kind: "behind", side: replay.side, eye: [goal + out * 13, mid + away * 5, 4.6] };
    const place = (x) => [x, field.height + 5, 2.6], first = goal - out * Math.min(17, field.width * 0.2);
    // How much of the way to the shot and to the goal men hide: the nearer to the camera, the bigger they are.
    const hidden = (eye) => [replay.at, [goal, mid]].reduce((sum, to) => {
      const dx = to[0] - eye[0], dy = to[1] - eye[1], long = Math.hypot(dx, dy);
      return sum + men.reduce((more, p) => {
        const along = ((p[0] - eye[0]) * dx + (p[1] - eye[1]) * dy) / long, off = Math.abs((p[0] - eye[0]) * dy - (p[1] - eye[1]) * dx) / long;
        return along > 0.5 && along < 0.8 * long && off < 0.6 + 0.12 * along ? more + 6 / along : more;
      }, 0);
    }, 0);
    const eyes = [0, 3, -3, 6, -6, 9].map((step) => place(first - out * step));
    return { kind: "side", side: replay.side, eye: eyes.reduce((best, eye) => (hidden(eye) < hidden(best) - 0.3 ? eye : best)) };
  }

  function create() {
    let preset = DEFAULT_PRESET;
    let view = { ...PRESETS[preset] };
    let focus = null;                 // smoothed point the camera looks at
    let tight = 1, tighten = 0;       // how far the television camera has zoomed in, and how fast it does
    let pan = [0, 0], play = null;    // how fast that point moves; the ball: where, how fast, when
    let cam = null;
    const stage = window.Scene3D.create();
    let works = false;                // a picture came out of it
    let pace = null, choice = [], dots = 0, quality = { sharp: 1, plain: false };        // see pacer()

    function setPreset(name) {
      if (!PRESETS[name]) return;
      preset = name;
      view = { ...PRESETS[name] };
      focus = null;
    }

    // While a replay runs, the camera stands at `angle` (see angleOf); null: back to where it was.
    let angle = null, look = null, before = null;
    function film(next) {
      if (next && !angle) before = { focus, pan, play };
      if (!next && angle) ({ focus, pan, play } = before);
      angle = next; look = null;
    }

    // Fixed on its place it turns after the ball, keeps the goal in mind and zooms with what there is to see.
    function aimReplay(scene, w, h) {
      const { ball, field } = scene, time = scene.time || 0, { eye } = angle;
      const goal = [angle.side ? field.width : 0, field.height / 2], far = Math.hypot(ball.x - goal[0], ball.y - goal[1]);
      const want = [ball.x + (goal[0] - ball.x) * 0.3, ball.y + (goal[1] - ball.y) * 0.3, 1.5 + ball.z * 0.4];
      const away = Math.hypot(want[0] - eye[0], want[1] - eye[1]);
      // How many metres the picture shows across, there where it looks; from behind both posts stay in it.
      want.push(Math.max(angle.kind === "behind" ? Math.min(17, 9.2 * away / Math.max(1, Math.abs(goal[0] - eye[0]))) : 0, Math.min(15, 7 + 0.4 * far)));
      const ease = look ? 1 - Math.exp(-4.5 * Math.max(0, Math.min(0.3, time - look.time))) : 1;
      look = { time, at: want.map((v, i) => (look ? look.at[i] + (v - look.at[i]) * ease : v)) };
      const f = look.at.slice(0, 3).map((v, i) => v - eye[i]), len = Math.hypot(...f), flat = Math.hypot(f[0], f[1]) / len;
      for (const i of [0, 1, 2]) f[i] /= len;
      cam = { eye, f, right: [-f[1] / flat, f[0] / flat, 0], up: [-f[0] * f[2] / flat, -f[1] * f[2] / flat, flat], w, h,
        zoom: Math.min(w, h * 1.5) * len / look.at[3], focus: look.at.slice(0, 2), reach: 26 };
    }

    // What has to be in the television picture: the ball, where it comes down, whoever can be played next and, near a goal, the goal
    // and who waits in front of it. Returns where to look and how many points a metre gets.
    let hand = null;                  // who attacks, how fast the ball is, how near the camera is to be and since when it could be nearer
    function frames(scene, ball, goal, far, w, h, time, past, cut, ahead, there) {
      const { width, height } = scene.field, scale = width / 100, soft = (v) => { const t = Math.max(0, Math.min(1, v)); return t * t * (3 - 2 * t); };
      if (cut || !hand) hand = { side: null, v: [0, 0, 0], at: [ball.x, ball.y, ball.z], k: 0, since: time, comes: false, knows: 0 };
      const now = [ball.x, ball.y, ball.z], ease = past > 0 ? 1 - Math.exp(-past / 0.12) : 0;
      if (past > 0) hand.v = hand.v.map((v, n) => v + (Math.max(-40, Math.min(40, (now[n] - hand.at[n]) / past)) - v) * ease);
      hand.at = now;
      // In a recording the next seconds are known; in a match that is being played they are not, and then he leaves himself more room.
      const soon = scene.soon || [], knows = hand.knows = soon.length === SOON.length ? 1 : Math.max(0, hand.knows - past / 20), edges = EDGES + 2.5 * (1 - knows) + 6 * Math.max(0, w / h - 1.8);
      const owner = scene.players.find((p) => p.carrier);
      if (owner && owner.team !== "official") hand.side = owner.team;
      const keeper = scene.players.find((p) => p.gk && p.team === hand.side), [vx, vy, vz] = hand.v, way = keeper ? (keeper.x < width / 2 ? 1 : -1) : Math.sign(vx);
      // Where it comes down, or how far it rolls in a second.
      const flies = ball.z > 0.4 ? Math.min(3.2, (vz + Math.sqrt(Math.max(0, vz * vz + 19.6 * ball.z))) / 9.8) * 0.85 : 0.9;
      const lands = Math.max(0, Math.min(width, ball.x + vx * flies)), lies = Math.max(0, Math.min(height, ball.y + vy * flies));
      // Once it is on its way only those near that place count.
      const struck = soft((Math.hypot(vx, vy) - 9) / 6);
      let low = Math.min(ball.x, lands), high = Math.max(ball.x, lands);
      const take = (x, much) => { const to = ball.x + (x - ball.x) * much; low = Math.min(low, to); high = Math.max(high, to); };
      const box = soft((36 * scale - far * scale) / 12), wide = scene.setPiece ? 44 : REACH - 16 * knows;
      for (const p of scene.players) {
        if (p.team !== hand.side || p.gk || p.carrier) continue;
        const dx = p.x - ball.x, on = dx * way, away = Math.hypot(dx, p.y - ball.y);
        // Who is ahead of the ball counts from farther away than who is behind it.
        take(p.x, Math.max((1 - struck) * soft((wide + 8 * soft(on / 12) - 9 * soft(-on / 8) - away) / 9), box * soft((24 - Math.hypot(p.x - goal[0], p.y - goal[1])) / 8), soft((18 - Math.hypot(p.x - lands, p.y - lies)) / 6)));
      }
      take(goal[0] - Math.sign(goal[0] - width / 2) * (4.5 - 2.5 * knows), box);
      soon.forEach((x, n) => take(Math.max(0, Math.min(width, x)), SOON[n]));
      // Kick-off: both teams are to be seen, one on either side of the line.
      if (Math.hypot(ball.x - width / 2, ball.y - height / 2) < 0.6 && Math.hypot(vx, vy) < 1) for (const to of [-KICK_OFF, KICK_OFF]) { low = Math.min(low, width / 2 + to * scale); high = Math.max(high, width / 2 + to * scale); }
      const tall = (share) => share * h / BODY, fits = w / (high - low + 2 * edges), usual = TALL.usual - 0.022 * (1 - knows);
      // A narrow picture shows more metres and smaller men.
      const least = Math.min(tall(TALL.far - 0.004 * (1 - knows)), w / 26), most = Math.min(tall(usual + (TALL.near - usual) * Math.max(box, scene.setPiece && far < 45 ? 0.8 : 0)), w / 17);
      // A ball at the touchline is far below or above the middle of the picture, where the camera looks, and so is one on the flag.
      const aside = Math.abs(ball.y - height / 2) * (1 - 0.55 * (1 - there)), k = Math.max(least, Math.min(most, fits, 0.45 * h / (0.33 * aside + 2)));
      // Wider at once, nearer only when there has been room for a while, and then all the way: no pumping.
      if (!hand.k || cut || k < hand.k * 0.97) { hand.k = k; hand.comes = false; hand.since = time; }
      else if (k < hand.k * (hand.comes ? 1.03 : 1.14)) { hand.comes = false; hand.since = time; }
      else if (time - hand.since > WAITS) { hand.comes = true; hand.k += (k * 0.98 - hand.k) * (1 - Math.exp(-past / 0.6)); }
      const half = w / hand.k / 2, spare = Math.max(0, half - edges - (high - low) / 2);
      // Ahead of the play, as far as everybody stays in the picture.
      const mid = (low + high) / 2 + Math.max(-spare, Math.min(spare, LEAD * ahead));
      // At somebody's feet it is in the middle half of the picture, on a long way it may be near the edge. Nearer to the camera the picture is narrower.
      const goes = Math.max(struck, soon.length > 1 ? soft((Math.abs(soon[1] - ball.x) - 10) / 12) : 0), hold = half * (0.5 + (HOLD - 0.5) * goes - 0.2 * Math.max(0, 2 * ball.y / height - 1));
      return { k: hand.k, x: Math.max(ball.x - hold, Math.min(ball.x + hold, mid)) };
    }

    function orbit(dx, dy) {
      view.yaw = (view.yaw + dx * 0.35 + 360) % 360;
      view.pitch = Math.max(4, Math.min(85, view.pitch + dy * 0.25));
    }

    function zoom(factor) {
      view.distance = Math.max(8, Math.min(240, view.distance * factor));
    }

    // ── Camera ─────────────────────────────────────────────────────
    function aim(scene, w, h) {
      const { width, height } = scene.field;
      const scale = width / 100;
      // A substitution is shown from near by, in the television view only.
      const stage = view.lead ? scene.stage || null : null;
      const ball = stage ? { x: stage.at[0], y: stage.at[1], z: 0 } : scene.watch ? { x: scene.watch[0], y: scene.watch[1], z: 0 } : scene.ball, time = scene.time || 0, past = play ? time - play.time : 0, gone = play ? Math.hypot(ball.x - play.x, ball.y - play.y) : 0;
      // It runs on match time: fast and slow playback show the same picture. A ball put on its spot is a new scene.
      const cut = !focus || scene.cut || (play && !!play.stage !== !!stage) || past < 0 || past > 1 || gone > Math.max(8, 60 * past);
      const steps = cut ? 0 : Math.ceil(past * 60), step = past / (steps || 1);
      // The television camera comes nearer when play does come near a goal, and for a corner or a free kick.
      const goal = [ball.x < width / 2 ? 0 : width, height / 2], far = Math.hypot(ball.x - goal[0], (ball.y - goal[1]) * 0.7) / scale;
      const near = Math.max(0, Math.min(1, (40 - far) / 22));
      let close = stage ? 2.7 : !view.lead ? 1 : 0.95 + 0.27 * Math.max(near * near * (3 - 2 * near), scene.setPiece && far < 45 ? 0.9 : 0);
      const old = cut ? 0 : play.speed, now = past > 0 ? (ball.x - play.x) / past : old;
      play = { x: ball.x, y: ball.y, time, stage: !!stage, speed: old + (now - old) * (1 - Math.exp(-Math.max(0, past) / 0.4)) };       // a jump back would make it endless
      // Room in front of the ball in the direction of play
      const ahead = Math.max(-9, Math.min(9, play.speed * (view.lead || 0)));
      // At a corner or a free kick near the goal, what counts is in front of it.
      const there = view.lead && scene.setPiece && far < 45 ? 0.35 : 0;
      const shot = view.reads && !stage ? frames(scene, ball, goal, far, w, h, time, Math.max(0, past), cut, ahead, there) : null;
      if (shot) close = shot.k * 100 * scale / (1.15 * view.lens * Math.max(h, w * 0.5));
      if (cut) { tight = close; tighten = 0; }
      const hurry = shot ? (close < tight ? 2.2 : 1.1) : 1.6;
      for (let i = 0; i < steps; i++) { tighten += (hurry * hurry * (close - tight) - 2 * hurry * tighten) * step; tight += tighten * step; }
      const lens = 1.15 * view.lens * tight * Math.max(h, w * 0.5), d = view.distance * scale;
      // Keep the picture on the pitch when the ball is near an edge, but always with the goal in it.
      const reach = w / 2 / lens * d;          // metres from the middle of the picture to its edge
      const inset = Math.max(2, Math.min((view.lens > 1.8 ? 26 : 14) * scale, reach * 0.66));
      const want = stage ? [ball.x, ball.y] : view.follow
        ? [Math.max(inset, Math.min(width - inset, shot ? shot.x : ball.x + ahead + (goal[0] - ball.x) * there * 0.5)),
           height / 2 + (ball.y - height / 2) * (view.lens > 1.8 ? 0.55 : 0.8) * (1 - there)]
        : [width / 2, height / 2];
      if (cut) { focus = want; pan = [0, 0]; }
      // An operator's hand: it starts and stops gently, and small touches of the ball leave it still.
      const quick = shot ? QUICK : view.lead ? 2.8 : 5, still = view.lead ? 1.6 : 0.3;
      for (let i = 0; i < steps; i++) {
        focus = focus.map((at, c) => {
          const off = want[c] - at, pull = off * off * off / (off * off + still * still);
          pan[c] += (quick * quick * pull - 2 * quick * pan[c]) * step;
          return at + pan[c] * step;
        });
      }
      // However fast it is, the ball does not leave the picture.
      if (view.follow && Math.abs(Math.sin(view.yaw * Math.PI / 180)) > 0.7) {
        const x = Math.max(0, Math.min(width, ball.x)), held = Math.max(x - reach * 0.75, Math.min(x + reach * 0.75, focus[0]));
        if (held !== focus[0]) { focus[0] = held; pan[0] = Math.max(-40, Math.min(40, play.speed)); }
      }
      // The television camera stays on its place at the halfway line and turns, unless the viewer
      // has come nearer or walked around: then it follows the play.
      const yaw = view.yaw * Math.PI / 180, pitch = view.pitch * Math.PI / 180;
      const stay = (view.fixed || 0) * Math.sin(yaw) ** 2 * Math.max(0, Math.min(1, (view.distance - 35) / 65));
      const eye = [focus[0] + Math.cos(yaw) * Math.cos(pitch) * d - stay * (focus[0] - width / 2),
                   focus[1] + Math.sin(yaw) * Math.cos(pitch) * d - stay * (focus[1] - height / 2),
                   1 + Math.sin(pitch) * d];
      const f = [focus[0] - eye[0], focus[1] - eye[1], 1 - eye[2]];
      const len = Math.hypot(...f);
      f[0] /= len; f[1] /= len; f[2] /= len;
      // y grows toward the viewer, so the frame is left-handed: right = up × f.
      const flat = Math.hypot(f[0], f[1]) || 1e-6;
      const right = [-f[1] / flat, f[0] / flat, 0];
      const up = [-f[0] * f[2] / flat, -f[1] * f[2] / flat, flat];
      // It zooms in a little on what is farther away.
      cam = { eye, f, right, up, w, h, zoom: lens * (len / d) ** 0.7 };
    }

    // World → camera space: [sideways, upward, depth].
    function toCam(x, y, z) {
      const dx = x - cam.eye[0], dy = y - cam.eye[1], dz = z - cam.eye[2];
      return [dx * cam.right[0] + dy * cam.right[1],
              dx * cam.up[0] + dy * cam.up[1] + dz * cam.up[2],
              dx * cam.f[0] + dy * cam.f[1] + dz * cam.f[2]];
    }

    function toScreen(c) {
      const s = cam.zoom / c[2];
      return [cam.w / 2 + c[0] * s, cam.h * 0.46 - c[1] * s, s];
    }

    // Screen point and pixels per metre there, or null behind the camera.
    function project(x, y, z) {
      const c = toCam(x, y, z);
      return c[2] < NEAR ? null : toScreen(c);
    }

    // ── Over the picture ───────────────────────────────────────────
    let labels = [];
    const named = namesOver();
    function labelOf(p, seen) {
      if (seen < 0.02) return;
      const lying = Math.max(Math.abs(p.pose.tipSide || 0), Math.abs(p.pose.tipAhead || 0));
      const top = project(p.x, p.y, (p.pose.lift || 0) + (p.tall || BODY) * Math.max(0.35, Math.cos(lying)) + 0.2);
      if (top) labels.push({ text: p.name || p.number, x: top[0], y: top[1] - (p.carrier ? 9 : 2), px: top[2], carrier: p.carrier, seen, colour: p.shirt });
    }

    // The man on the ball: a mark over his head and a ring around his feet.
    function drawCarrier(ctx, p) {
      const foot = project(p.x, p.y, 0), top = project(p.x, p.y, (p.pose.lift || 0) + (p.tall || BODY) + 0.2);
      if (!foot || !top) return;
      ctx.fillStyle = "#ffd94a"; ctx.strokeStyle = "rgba(0,0,0,0.6)"; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(top[0] - 5, top[1] - 7); ctx.lineTo(top[0] + 5, top[1] - 7); ctx.lineTo(top[0], top[1] - 1); ctx.closePath();
      ctx.fill(); ctx.stroke();
    }

    // The same kind of label at every distance: the name, or the shirt number
    // when the roster has no names. Near players come first;
    // a label that would cover another one moves up.
    function drawLabels(ctx) {
      ctx.textAlign = "center";
      ctx.textBaseline = "bottom";
      const placed = [];
      for (const label of labels.sort((a, b) => !!b.carrier - !!a.carrier || b.px - a.px)) {
        const size = label.carrier ? 13 : label.px > 13 ? 10 : 9;
        ctx.font = `${label.carrier ? 700 : 500} ${size}px 'Space Grotesk', -apple-system, sans-serif`;
        const half = ctx.measureText(label.text).width / 2 + 1;
        let y = label.y;
        const hit = () => placed.find((o) => Math.abs(o.x - label.x) < o.half + half && Math.abs(o.y - y) < size);
        for (let tries = 0, other; tries < 4 && (other = hit()); tries++) y = other.y - size;
        placed.push({ x: label.x, y, half });
        ctx.globalAlpha = label.seen;
        ctx.lineWidth = 3;
        ctx.strokeStyle = label.carrier ? "rgba(0,0,0,0.8)" : "rgba(0,0,0,0.45)";
        ctx.strokeText(label.text, label.x, y);
        ctx.fillStyle = label.carrier ? "#ffffff" : "rgba(255,255,255,0.72)";
        ctx.fillText(label.text, label.x, y);
      }
      ctx.globalAlpha = 1;
    }

    function drawTrail(ctx, trail) {
      for (let i = 1; i < trail.length; i++) {
        const a = project(...trail[i - 1]), b = project(...trail[i]);
        if (!a || !b) continue;
        ctx.strokeStyle = `rgba(255,255,255,${0.45 * i / trail.length})`;
        ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
      }
    }

    // How high the ball is: a dotted line down to the grass.
    function drawHeight(ctx, ball) {
      const p = project(ball.x, ball.y, ball.z), ground = project(ball.x, ball.y, 0);
      if (ball.z < 0.6 || !p || !ground) return;
      ctx.strokeStyle = "rgba(255,255,255,0.35)"; ctx.lineWidth = 1;
      ctx.setLineDash([2, 3]);
      ctx.beginPath(); ctx.moveTo(p[0], p[1]); ctx.lineTo(ground[0], ground[1]); ctx.stroke();
      ctx.setLineDash([]);
    }

    // ── Radar ──────────────────────────────────────────────────────
    // The whole pitch from above in a small window, because the camera shows only a part of it.
    // `scene.radar` is false or { at: [across, down], folded }, where `at` is the place
    // in the view from 0 to 1. Folded, only a small tab is left.
    const RIM = 5, EDGE = 9 + RIM, FOLD = 16;
    let radarWindow = null;          // where it was drawn last, for radarHit and radarMove

    function radarBox(w, h, field, radar) {
      const wide = radar.folded ? 34 : Math.round(Math.min(Math.max(124, w * (w < 620 ? 0.3 : 0.17)), 210, w - 24));
      const high = radar.folded ? 12 : Math.round(wide * field.height / field.width);
      const top = radar.folded ? 0 : FOLD - RIM;       // room for the button above the pitch
      const free = [w - wide - 2 * EDGE, h - high - top - 2 * EDGE];
      const [u, v] = (radar.at || [0.5, 1]).map((a) => Math.min(1, Math.max(0, a)));
      return { x: Math.round(EDGE + u * free[0]), y: Math.round(EDGE + top + v * free[1]), w: wide, h: high, top, free, k: wide / field.width };
    }

    // What of the small window is at this point of the view: "fold", "move" or null.
    function radarHit(x, y) {
      const b = radarWindow;
      if (!b || x < b.x - RIM || x > b.x + b.w + RIM || y < b.y - RIM - b.top || y > b.y + b.h + RIM) return null;
      return b.folded || (x > b.x + b.w + RIM - FOLD - 8 && y < b.y + 4) ? "fold" : "move";
    }

    // The place after the window was dragged by (dx, dy).
    function radarMove(at, dx, dy) {
      const [u, v] = at || [0.5, 1], free = radarWindow ? radarWindow.free : [1, 1];
      const inside = (a) => Math.min(1, Math.max(0, a));
      return [inside(u + dx / Math.max(1, free[0])), inside(v + dy / Math.max(1, free[1]))];
    }

    // Where the ray through a point of the screen meets the grass.
    function ground(sx, sy) {
      const a = (sx - cam.w / 2) / cam.zoom, b = (cam.h * 0.46 - sy) / cam.zoom;
      const ray = [0, 1, 2].map((i) => cam.f[i] + a * cam.right[i] + b * cam.up[i]);
      const far = ray[2] < -0.004 ? Math.min(400, -cam.eye[2] / ray[2]) : 400;      // above the horizon: far away
      return [cam.eye[0] + ray[0] * far, cam.eye[1] + ray[1] * far];
    }

    function drawRadar(ctx, w, h, scene) {
      const { field, ball, players } = scene;
      const box = radarWindow = Object.assign(radarBox(w, h, field, scene.radar), { folded: !!scene.radar.folded });
      const k = box.k, X = (x) => box.x + x * k, Y = (y) => box.y + y * k;
      ctx.save();
      ctx.beginPath();
      ctx.rect(box.x - RIM, box.y - RIM - box.top, box.w + 2 * RIM, box.h + 2 * RIM + box.top);
      ctx.fillStyle = "rgba(9,24,17,0.52)"; ctx.fill();
      if (box.folded) {
        ctx.strokeStyle = "rgba(255,255,255,0.4)"; ctx.lineWidth = 1; ctx.stroke();
        ctx.font = "600 11px 'JetBrains Mono', monospace";
        ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillStyle = "#ffffff"; ctx.fillText(tr("match.map"), box.x + box.w / 2, box.y + box.h / 2 + 1);
        ctx.restore();
        return;
      }
      // Grip in the middle, the button to fold it on the right
      const bar = box.y - RIM - box.top / 2 + 2;
      ctx.strokeStyle = "rgba(255,255,255,0.45)"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(box.x + box.w / 2 - 10, bar); ctx.lineTo(box.x + box.w / 2 + 10, bar); ctx.stroke();
      ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(box.x + box.w - 9, bar); ctx.lineTo(box.x + box.w, bar); ctx.stroke();
      ctx.save();
      ctx.beginPath(); ctx.rect(box.x - RIM, box.y - RIM, box.w + 2 * RIM, box.h + 2 * RIM);
      ctx.clip();
      // The part of the pitch that the camera shows.
      const view_ = [[0, 0], [w, 0], [w, h], [0, h]].map(([x, y]) => ground(x, y));
      ctx.beginPath();
      view_.forEach(([x, y], i) => (i ? ctx.lineTo(X(x), Y(y)) : ctx.moveTo(X(x), Y(y))));
      ctx.closePath();
      ctx.fillStyle = "rgba(255,255,255,0.10)"; ctx.fill();
      ctx.strokeStyle = "rgba(255,255,255,0.38)"; ctx.lineWidth = 1; ctx.stroke();
      ctx.restore();
      // Lines
      ctx.strokeStyle = "rgba(255,255,255,0.5)"; ctx.lineWidth = 1;
      ctx.strokeRect(X(0), Y(0), box.w, box.h);
      ctx.beginPath(); ctx.moveTo(X(field.width / 2), Y(0)); ctx.lineTo(X(field.width / 2), Y(field.height)); ctx.stroke();
      ctx.beginPath(); ctx.arc(X(field.width / 2), Y(field.height / 2), 9.15 * k, 0, 2 * Math.PI); ctx.stroke();
      const deep = Math.min(16.5, field.width / 5), broad = Math.min(40.3, field.height * 0.7);
      for (const x of [0, field.width - deep]) ctx.strokeRect(X(x), Y((field.height - broad) / 2), deep * k, broad * k);
      ctx.fillStyle = "rgba(255,255,255,0.85)";
      for (const x of [-0.9, field.width]) ctx.fillRect(X(x), Y((field.height - field.goalWidth) / 2), Math.max(2, 0.9 * k), field.goalWidth * k);
      // Players, the man on the ball last
      const r = Math.max(2.6, 1.35 * k);
      for (const p of players.filter((p) => p.team !== "official").sort((a, b) => a.carrier - b.carrier)) {
        ctx.beginPath(); ctx.arc(X(p.x), Y(p.y), r, 0, 2 * Math.PI);
        ctx.fillStyle = p.shirt; ctx.fill();
        ctx.strokeStyle = p.outline; ctx.lineWidth = 1; ctx.stroke();
        if (!p.carrier) continue;
        ctx.beginPath(); ctx.arc(X(p.x), Y(p.y), r + 2.5, 0, 2 * Math.PI);
        ctx.strokeStyle = "#f2c14b"; ctx.lineWidth = 1.6; ctx.stroke();
      }
      ctx.beginPath(); ctx.arc(X(ball.x), Y(ball.y), Math.max(2, 0.8 * k), 0, 2 * Math.PI);
      ctx.fillStyle = "#ffe27a"; ctx.fill();
      ctx.strokeStyle = "rgba(0,0,0,0.85)"; ctx.lineWidth = 1; ctx.stroke();
      ctx.restore();
    }

    function render(ctx, w, h, scene) {
      if (angle) aimReplay(scene, w, h); else aim(scene, w, h);
      labels = [];
      ctx.save();
      ctx.lineJoin = "round";
      if (!angle) cam.focus = view.lens > 1.8 ? [focus[0], scene.field.height / 2] : focus;
      if (!angle) cam.reach = Math.max(18, 0.62 * view.distance * scene.field.width / 100 / Math.max(1, 0.62 * view.lens));
      if (ctx.canvas.width / w !== dots) { dots = ctx.canvas.width / w; choice = qualities(dots); pace = pacer(choice.length); }
      quality = choice[pace(scene.flow || 0)];
      // Nobody stands in front of a low camera.
      if (angle) scene = { ...scene, players: scene.players.filter((p) => Math.hypot(p.x - cam.eye[0], p.y - cam.eye[1]) > 9) };
      const picture = stage.draw(cam, scene, Math.round(ctx.canvas.width * quality.sharp), Math.round(ctx.canvas.height * quality.sharp), quality.plain);
      works = !!picture;
      if (!picture) {
        ctx.fillStyle = "#16211b"; ctx.fillRect(0, 0, w, h);
        ctx.fillStyle = "#e8edf1"; ctx.font = "500 14px 'Space Grotesk', sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillText(tr("match.no_3d"), w / 2, h / 2);
        ctx.restore();
        return;
      }
      ctx.drawImage(picture, 0, 0, w, h);
      radarWindow = null;
      if (angle) { ctx.restore(); return; }        // nothing is written over a replay
      // From high above, the names say more than the shirts.
      const seen = named(scene.players, scene.ball, scene.time || 0, scene.names === "few" && preset === "high" ? "all" : scene.names || "all");
      drawTrail(ctx, scene.trail);
      if (!scene.held) drawHeight(ctx, scene.ball);
      for (const p of [...scene.players].sort((a, b) => toCam(b.x, b.y, 1)[2] - toCam(a.x, a.y, 1)[2])) {
        if (p.team !== "official") labelOf(p, seen.get(p.id));
        if (p.carrier) drawCarrier(ctx, p);
      }
      drawLabels(ctx);
      if (scene.ball.z > 0.6 && !scene.held) {
        const p = project(scene.ball.x, scene.ball.y, scene.ball.z + 0.11);
        if (p) {
          ctx.font = "600 11px 'JetBrains Mono', monospace";
          ctx.textAlign = "left"; ctx.textBaseline = "middle";
          ctx.lineWidth = 3; ctx.strokeStyle = "rgba(0,0,0,0.65)";
          const text = tr("stats.metres", { n: scene.ball.z.toFixed(1) });
          ctx.strokeText(text, p[0] + 9, p[1]);
          ctx.fillStyle = "#f2c14b";
          ctx.fillText(text, p[0] + 9, p[1]);
        }
      }
      if (scene.radar) drawRadar(ctx, w, h, scene);
      ctx.restore();
    }

    return { render, warm: () => stage.warm(), orbit, zoom, setPreset, film, radarHit, radarMove, project, get preset() { return preset; }, get works() { return works; }, get quality() { return quality; } };
  }


  return { create, angleOf, namesOver, qualities, pacer, PRESETS, DEFAULT_PRESET };
})();
