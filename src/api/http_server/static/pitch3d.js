// 3D match view (issue #129): perspective drawing on a plain 2D canvas, no
// library. tools/match-viewer.html carries an exact copy so that bundled
// replays stay self-contained; tests/unit/field_renderer checks they match.
//
// World coordinates are the engine's: x along the pitch, y across it (larger y
// is nearer to the default camera, as in the flat view), z up, all in metres.
window.Pitch3D = (function () {
  "use strict";

  const NEAR = 0.5;
  const BODY = 1.8;                   // metres the figure below is modelled at
  const GOAL_DEPTH = 2.0;
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const PRESETS = {
    // yaw 90° looks across the pitch from the near touchline.
    // Far away and high up with a long lens, like the main camera in a stadium: the
    // players near the camera are then hardly larger than those on the far side.
    tv:     { yaw: 90, pitch: 24, distance: 80, follow: 1, lens: 2.1 },
    close:  { yaw: 90, pitch: 20, distance: 32, follow: 1, lens: 1 },
    behind: { yaw: 0,  pitch: 20, distance: 52, follow: 1, lens: 1.5 },
    high:   { yaw: 90, pitch: 50, distance: 125, follow: 0, lens: 1.7 },
  };
  const DEFAULT_PRESET = "tv";

  function create() {
    let preset = DEFAULT_PRESET;
    let view = { ...PRESETS[preset] };
    let focus = null;                 // smoothed point the camera looks at
    let cam = null;

    function setPreset(name) {
      if (!PRESETS[name]) return;
      preset = name;
      view = { ...PRESETS[name] };
      focus = null;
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
      // Keep the picture on the pitch when the ball is near an edge.
      const inset = (view.lens > 1.8 ? 26 : 14) * scale;
      const want = view.follow
        ? [Math.max(inset, Math.min(width - inset, scene.ball.x)),
           height / 2 + (scene.ball.y - height / 2) * 0.8]
        : [width / 2, height / 2];
      const ease = focus && !scene.cut ? 1 - Math.exp(-4 * Math.min(0.2, scene.dt || 0)) : 1;
      focus = focus
        ? [focus[0] + (want[0] - focus[0]) * ease, focus[1] + (want[1] - focus[1]) * ease]
        : want;
      const yaw = view.yaw * Math.PI / 180, pitch = view.pitch * Math.PI / 180;
      const d = view.distance * scale;
      const eye = [focus[0] + Math.cos(yaw) * Math.cos(pitch) * d,
                   focus[1] + Math.sin(yaw) * Math.cos(pitch) * d,
                   1 + Math.sin(pitch) * d];
      const f = [focus[0] - eye[0], focus[1] - eye[1], 1 - eye[2]];
      const len = Math.hypot(...f);
      f[0] /= len; f[1] /= len; f[2] /= len;
      // y grows toward the viewer, so the frame is left-handed: right = up × f.
      const flat = Math.hypot(f[0], f[1]) || 1e-6;
      const right = [-f[1] / flat, f[0] / flat, 0];
      const up = [-f[0] * f[2] / flat, -f[1] * f[2] / flat, flat];
      cam = { eye, f, right, up, w, h, zoom: 1.15 * view.lens * Math.max(h, w * 0.5) };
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

    function clip(points, closed) {
      const out = [];
      for (let i = 0; i < points.length; i++) {
        const a = points[i], b = points[(i + 1) % points.length];
        const last = !closed && i === points.length - 1;
        if (a[2] >= NEAR) out.push(a);
        if (!last && (a[2] >= NEAR) !== (b[2] >= NEAR)) {
          const t = (NEAR - a[2]) / (b[2] - a[2]);
          out.push([a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), NEAR]);
        }
      }
      return out;
    }

    function trace(ctx, world, closed) {
      const pts = clip(world.map((p) => toCam(p[0], p[1], p[2] || 0)), closed);
      if (pts.length < 2) return false;
      ctx.beginPath();
      pts.forEach((p, i) => {
        const s = toScreen(p);
        if (i) ctx.lineTo(s[0], s[1]); else ctx.moveTo(s[0], s[1]);
      });
      if (closed) ctx.closePath();
      return true;
    }

    function fill(ctx, world, style) {
      if (trace(ctx, world, true)) { ctx.fillStyle = style; ctx.fill(); }
    }

    // A line with a real width in metres, at least `min` pixels.
    function stroke(ctx, world, style, metres, min) {
      if (!trace(ctx, world, false)) return;
      const mid = world[Math.floor(world.length / 2)];
      const p = project(mid[0], mid[1], mid[2] || 0);
      ctx.strokeStyle = style;
      ctx.lineWidth = Math.max(min, metres * (p ? p[2] : 1));
      ctx.stroke();
    }

    // A painted line on the grass: a strip of real width, never under a pixel.
    function paint(ctx, a, b, style) {
      const len = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      const nx = -(b[1] - a[1]) / len * 0.06, ny = (b[0] - a[0]) / len * 0.06;
      if (!trace(ctx, [[a[0] + nx, a[1] + ny], [b[0] + nx, b[1] + ny],
                       [b[0] - nx, b[1] - ny], [a[0] - nx, a[1] - ny]], true)) return;
      ctx.fillStyle = style; ctx.fill();
      ctx.strokeStyle = style; ctx.lineWidth = 0.8; ctx.stroke();
    }

    // ── Pitch ──────────────────────────────────────────────────────
    function drawPitch(ctx, field) {
      const { width: W, height: H, goalWidth } = field;
      // Circle, boxes and spots have the same size on every full pitch; only small ones shrink them.
      const k = Math.min(1, W / 90), m = 5 * k;
      const sky = ctx.createLinearGradient(0, 0, 0, cam.h);
      sky.addColorStop(0, "#0a1014"); sky.addColorStop(1, "#16211b");
      ctx.fillStyle = sky;
      ctx.fillRect(0, 0, cam.w, cam.h);
      fill(ctx, [[-m, -m], [W + m, -m], [W + m, H + m], [-m, H + m]], "#1a3324");
      for (let i = 0; i < 10; i++) {
        fill(ctx, [[W * i / 10, 0], [W * (i + 1) / 10, 0], [W * (i + 1) / 10, H], [W * i / 10, H]],
             i % 2 ? "#2a5038" : "#254832");
      }
      // Boards behind the far side give the eye a horizon.
      for (const [a, b] of [[[-m, -m], [W + m, -m]], [[-m, H + m], [W + m, H + m]],
                            [[-m, -m], [-m, H + m]], [[W + m, -m], [W + m, H + m]]]) {
        const mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
        const facing = (mid[0] - cam.eye[0]) * cam.f[0] + (mid[1] - cam.eye[1]) * cam.f[1];
        const outside = Math.hypot(cam.eye[0] - W / 2, cam.eye[1] - H / 2) >
                        Math.hypot(mid[0] - W / 2, mid[1] - H / 2);
        const near = (cam.eye[0] - W / 2) * (mid[0] - W / 2) + (cam.eye[1] - H / 2) * (mid[1] - H / 2) > 0;
        if (facing <= 0 || (outside && near)) continue;
        fill(ctx, [[...a, 0], [...b, 0], [...b, 0.9], [...a, 0.9]], "#101a20");
        stroke(ctx, [[...a, 0.9], [...b, 0.9]], "rgba(232,237,241,0.25)", 0, 1);
      }

      const line = "#c9d4cd";
      const draw = (pts) => {
        for (let i = 1; i < pts.length; i++) paint(ctx, pts[i - 1], pts[i], line);
      };
      const arc = (cx, cy, r, from, to) => {
        const pts = [];
        for (let i = 0; i <= 40; i++) {
          const a = from + (to - from) * i / 40;
          pts.push([cx + r * Math.cos(a), cy + r * Math.sin(a)]);
        }
        draw(pts);
      };
      const rect = (x1, y1, x2, y2) => {
        draw([[x1, y1], [x2, y1]]); draw([[x2, y1], [x2, y2]]);
        draw([[x2, y2], [x1, y2]]); draw([[x1, y2], [x1, y1]]);
      };
      rect(0, 0, W, H);
      draw([[W / 2, 0], [W / 2, H]]);
      arc(W / 2, H / 2, 9.15 * k, 0, 2 * Math.PI);
      const g = goalWidth / 2, open = Math.acos((16.5 - 11) / 9.15);
      for (const [x, dir] of [[0, 1], [W, -1]]) {
        rect(x, H / 2 - g - 5.5 * k, x + dir * 5.5 * k, H / 2 + g + 5.5 * k);
        rect(x, H / 2 - g - 16.5 * k, x + dir * 16.5 * k, H / 2 + g + 16.5 * k);
        const facing = dir > 0 ? 0 : Math.PI;
        arc(x + dir * 11 * k, H / 2, 9.15 * k, facing - open, facing + open);
      }
    }

    function drawGoal(ctx, field, x) {
      const y1 = (field.height - field.goalWidth) / 2, y2 = (field.height + field.goalWidth) / 2;
      const back = x === 0 ? -GOAL_DEPTH : x + GOAL_DEPTH;
      const bar = field.crossbar || 2.44;
      const net = "rgba(220,228,234,0.28)";
      for (let i = 0; i <= 12; i++) {
        const y = y1 + (y2 - y1) * i / 12;
        stroke(ctx, [[x, y, bar], [back, y, bar * 0.75], [back, y, 0]], net, 0.02, 0.6);
      }
      for (let i = 0; i <= 4; i++) {
        const z = bar * 0.75 * i / 4;
        stroke(ctx, [[x, y1, z * 1.33], [back, y1, z], [back, y2, z], [x, y2, z * 1.33]], net, 0.02, 0.6);
      }
      ctx.lineCap = "round";
      stroke(ctx, [[x, y1, 0], [x, y1, bar], [x, y2, bar], [x, y2, 0]], "#ffffff", 0.12, 2);
      ctx.lineCap = "butt";
    }

    function shadow(ctx, x, y, radius, alpha) {
      const p = project(x, y, 0);
      if (!p) return;
      const tilt = Math.max(0.12, -cam.f[2]);
      ctx.fillStyle = `rgba(0,0,0,${alpha})`;
      ctx.beginPath();
      ctx.ellipse(p[0], p[1], radius * p[2], radius * p[2] * tilt, 0, 0, 2 * Math.PI);
      ctx.fill();
    }

    // ── Players ────────────────────────────────────────────────────
    // A figure is a small skeleton posed from the player's movement (see
    // createMotion below) and drawn as rounded limbs around a solid trunk.
    // Its own axes are ahead, to the right, and up, in metres for a man of
    // BODY height.
    let labels = [];
    const ring = (radiusSide, radiusAhead) => Array.from({ length: 8 }, (_, i) => {
      const a = i * Math.PI / 4;
      return [Math.cos(a) * radiusAhead, Math.sin(a) * radiusSide];
    });
    const SHOULDERS = ring(0.21, 0.115), WAIST = ring(0.145, 0.1), HIPS = ring(0.165, 0.115);

    function capsule(ctx, a, b, ra, rb, colour) {
      if (!a || !b) return;
      const r1 = Math.max(0.6, ra * a[2]), r2 = Math.max(0.6, rb * b[2]);
      const angle = Math.atan2(b[1] - a[1], b[0] - a[0]);
      ctx.fillStyle = colour;
      ctx.beginPath();
      ctx.arc(a[0], a[1], r1, angle + Math.PI / 2, angle - Math.PI / 2);
      ctx.arc(b[0], b[1], r2, angle - Math.PI / 2, angle + Math.PI / 2);
      ctx.closePath();
      ctx.fill();
    }

    // The outline of a set of screen points (monotone chain).
    function outline(points) {
      const pts = points.filter(Boolean).sort((a, b) => a[0] - b[0] || a[1] - b[1]);
      const half = (list) => {
        const out = [];
        for (const q of list) {
          while (out.length > 1) {
            const a = out[out.length - 2], b = out[out.length - 1];
            if ((b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0]) > 0) break;
            out.pop();
          }
          out.push(q);
        }
        return out.slice(0, -1);
      };
      return pts.length < 3 ? pts : [...half(pts), ...half(pts.reverse())];
    }

    function solid(ctx, points, colour, edge) {
      const pts = outline(points);
      if (pts.length < 3) return;
      ctx.beginPath();
      pts.forEach((q, i) => (i ? ctx.lineTo(q[0], q[1]) : ctx.moveTo(q[0], q[1])));
      ctx.closePath();
      ctx.fillStyle = colour; ctx.fill();
      if (edge) { ctx.strokeStyle = edge; ctx.lineWidth = 1; ctx.stroke(); }
    }

    function drawPlayer(ctx, p) {
      const base = project(p.x, p.y, 0);
      if (!base) return;
      const px = base[2];
      if (base[0] < -4 * px || base[0] > cam.w + 4 * px) return;
      const size = (p.tall || BODY) / BODY;
      const pose = p.pose;
      const ahead = [Math.cos(pose.heading), Math.sin(pose.heading)];
      const right = [-ahead[1], ahead[0]];
      const tipSide = pose.tipSide || 0, tipAhead = pose.tipAhead || 0;
      // Body axes → screen. A dive or a fall tips the whole figure over around the feet.
      const place = (q) => {
        let [f, s, z] = q;
        const roll = tipSide + (pose.sway || 0);
        if (roll) [s, z] = [s * Math.cos(roll) + z * Math.sin(roll), z * Math.cos(roll) - s * Math.sin(roll)];
        if (tipAhead) [f, z] = [f * Math.cos(tipAhead) + z * Math.sin(tipAhead), z * Math.cos(tipAhead) - f * Math.sin(tipAhead)];
        z = Math.max(0.05, Math.abs(tipSide) + Math.abs(tipAhead) > 0.1 ? z + 0.14 * Math.min(1, Math.abs(tipSide) + Math.abs(tipAhead)) : z);
        return project(p.x + (ahead[0] * f + right[0] * s) * size, p.y + (ahead[1] * f + right[1] * s) * size,
                       (pose.lift || 0) + z * size);
      };
      const swing = (from, length, angle, out = 0) => [
        from[0] + Math.sin(angle) * Math.cos(out) * length,
        from[1] + Math.sin(out) * length,
        from[2] - Math.cos(angle) * Math.cos(out) * length];

      // Legs first: the lower foot decides how high the hips are.
      const drop = pose.legs.map((l) => 0.44 * Math.cos(l.thigh) + 0.44 * Math.cos(l.thigh - l.knee));
      const hipZ = Math.max(0.24, Math.max(...drop) + 0.07 + (pose.flight || 0));
      const legs = pose.legs.map((l, i) => {
        const side = i ? 1 : -1;
        const hip = [0, 0.09 * side, hipZ];
        const knee = swing(hip, 0.44, l.thigh, 0.03 * side);
        const ankle = swing(knee, 0.44, l.thigh - l.knee);
        const toe = swing(ankle, 0.17, l.thigh - l.knee * 0.8 + 1.35);
        toe[2] = Math.max(0.03, toe[2]);
        return { hip: hip, knee, ankle, toe };
      });
      const trunk = (up, out) => [Math.sin(pose.lean) * up + out[0], out[1], hipZ + Math.cos(pose.lean) * up];
      const twist = pose.twist || 0;
      const turned = ([f, s]) => [f * Math.cos(twist) - s * Math.sin(twist), f * Math.sin(twist) + s * Math.cos(twist)];
      const arms = pose.arms.map((a, i) => {
        const side = i ? 1 : -1;
        const shoulder = trunk(0.5, turned([0, 0.2 * side]));
        const elbow = swing(shoulder, 0.29, a.up + pose.lean * 0.5, (0.14 + (a.out || 0)) * side);
        // Above the shoulder an elbow bends inwards and up, never outwards.
        const fore = a.fore !== undefined ? a.fore : a.inward ? -a.inward : (a.out || 0) * 0.6;
        const hand = swing(elbow, 0.27, a.up + a.elbow + pose.lean * 0.5, fore * side);
        return { shoulder, elbow, hand };
      });

      shadow(ctx, p.x, p.y, 0.42 + 0.35 * Math.min(1, Math.abs(tipSide) + Math.abs(tipAhead)), pose.lift > 0.2 ? 0.25 : 0.4);
      if (p.carrier) {
        ctx.strokeStyle = "rgba(255,255,255,0.7)";
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.ellipse(base[0], base[1], 0.8 * px, 0.8 * px * Math.max(0.15, -cam.f[2]), 0, 0, 2 * Math.PI);
        ctx.stroke();
      }

      // The limb on the far side goes behind the trunk and is a little darker.
      const away = right[0] * cam.f[0] + right[1] * cam.f[1] > 0 ? 1 : 0;
      const skin = "#d9a679", skinFar = "#b98a61";
      const drawLeg = (i) => {
        const l = legs[i], far = i === away;
        const [hip, knee, ankle, toe] = [l.hip, l.knee, l.ankle, l.toe].map(place);
        const along = (a, b, t) => a.map((v, n) => v + (b[n] - v) * t);
        const hem = place(along(l.hip, l.knee, 0.68)), sock = place(along(l.knee, l.ankle, 0.16));
        capsule(ctx, hem, knee, 0.068, 0.056, far ? skinFar : skin);
        capsule(ctx, knee, sock, 0.056, 0.055, far ? skinFar : skin);
        capsule(ctx, sock, ankle, 0.06, 0.04, far ? p.socksFar : p.socks);
        capsule(ctx, ankle, toe, 0.045, 0.036, p.boots);
        capsule(ctx, hip, hem, 0.1, 0.09, far ? p.shortsFar : p.shorts);
      };
      const drawArm = (i) => {
        const a = arms[i], far = i === away;
        const [shoulder, elbow, hand] = [a.shoulder, a.elbow, a.hand].map(place);
        const cuff = place(a.shoulder.map((v, n) => v + (a.elbow[n] - v) * 0.7));
        const sleeves = p.gk ? elbow : cuff;
        if (!p.gk) capsule(ctx, cuff, elbow, 0.045, 0.04, far ? skinFar : skin);
        capsule(ctx, elbow, hand, 0.042, 0.032, p.gk ? (far ? p.shirtFar : p.shirt) : (far ? skinFar : skin));
        capsule(ctx, shoulder, sleeves, 0.066, 0.056, far ? p.shirtFar : p.shirt);
        if (hand) {
          ctx.fillStyle = p.gk ? "#f4f6f8" : (far ? skinFar : skin);
          ctx.beginPath(); ctx.arc(hand[0], hand[1], Math.max(0.7, (p.gk ? 0.065 : 0.045) * px), 0, 2 * Math.PI); ctx.fill();
        }
      };
      const drawHead = () => {
        const neck = place(trunk(0.52, [0, 0])), nape = place(trunk(0.64, [0.01, 0]));
        capsule(ctx, neck, nape, 0.055, 0.052, skinFar);
        const nod = pose.nod || 0;
        const head = place(trunk(0.75, [0.03 + 0.1 * nod, 0]));
        const crown = place(trunk(0.785, [0.1 * nod - 0.02, 0]));
        if (!head || !crown) return;
        const r = Math.max(1.4, 0.112 * px);
        const disc = (q, radius, colour) => { ctx.fillStyle = colour; ctx.beginPath(); ctx.arc(q[0], q[1], radius, 0, 2 * Math.PI); ctx.fill(); };
        const showsFace = ahead[0] * cam.f[0] + ahead[1] * cam.f[1] < 0.25;
        if (showsFace) { disc(crown, r * 1.04, p.hair); disc(place(trunk(0.735, [0.06 + 0.1 * nod, 0])) || head, r * 0.9, skin); }
        else { disc(head, r, skin); disc(crown, r * 1.05, p.hair); }
      };
      const drawTrunk = () => {
        solid(ctx, [...HIPS.map((o) => place([o[0], o[1], hipZ - 0.05])), ...WAIST.map((o) => place(trunk(0.12, o)))], p.shorts);
        const shirt = [...WAIST.map((o) => place(trunk(0.06, o))), ...SHOULDERS.map((o) => place(trunk(0.47, turned(o)))),
                       ...WAIST.map((o) => place(trunk(0.55, turned([o[0] * 0.6, o[1] * 0.75]))))];
        const lo = place(trunk(0.06, [0, 0])), hi = place(trunk(0.5, [0, 0]));
        if (!lo || !hi) return;
        const shade = ctx.createLinearGradient(hi[0] - 0.2 * px, 0, hi[0] + 0.24 * px, 0);
        shade.addColorStop(0, p.shirt); shade.addColorStop(0.55, p.shirt); shade.addColorStop(1, p.shirtFar);
        solid(ctx, shirt, shade, p.outline);
        if (px > 13) {
          ctx.save();
          ctx.translate((lo[0] + hi[0] * 1.3) / 2.3, (lo[1] + hi[1] * 1.3) / 2.3);
          ctx.rotate(Math.atan2(hi[0] - lo[0], lo[1] - hi[1]));
          ctx.fillStyle = p.ink;
          ctx.textAlign = "center"; ctx.textBaseline = "middle";
          ctx.font = `bold ${Math.round(0.25 * px)}px 'Space Grotesk', sans-serif`;
          ctx.fillText(p.number, 0, 0);
          ctx.restore();
        }
      };
      const near = 1 - away;
      drawArm(away); drawLeg(away); drawLeg(near);
      const headBehind = pose.lean < 0 === (ahead[0] * cam.f[0] + ahead[1] * cam.f[1] < 0) && Math.abs(pose.lean) > 0.5;
      if (headBehind) drawHead();
      drawTrunk();
      if (!headBehind) drawHead();
      drawArm(near);
      const lying = Math.max(Math.abs(tipSide), Math.abs(tipAhead));
      const top = project(p.x, p.y, (pose.lift || 0) + (p.tall || BODY) * Math.max(0.35, Math.cos(lying)) + 0.2);
      if (top) labels.push({ text: p.name || p.number, x: top[0], y: top[1] - 2, px });
    }

    // Everybody gets the same kind of label at every distance: the name, or
    // the shirt number when the roster has no names. Near players come first;
    // a label that would cover another one moves up.
    function drawLabels(ctx) {
      ctx.textAlign = "center";
      ctx.textBaseline = "bottom";
      const placed = [];
      for (const label of labels.sort((a, b) => b.px - a.px)) {
        const size = label.px > 13 ? 10 : 9;
        ctx.font = `500 ${size}px 'Space Grotesk', -apple-system, sans-serif`;
        const half = ctx.measureText(label.text).width / 2 + 1;
        let y = label.y;
        const hit = () => placed.find((o) => Math.abs(o.x - label.x) < o.half + half && Math.abs(o.y - y) < size);
        for (let tries = 0, other; tries < 4 && (other = hit()); tries++) y = other.y - size;
        placed.push({ x: label.x, y, half });
        ctx.lineWidth = 3;
        ctx.strokeStyle = "rgba(0,0,0,0.65)";
        ctx.strokeText(label.text, label.x, y);
        ctx.fillStyle = "rgba(255,255,255,0.95)";
        ctx.fillText(label.text, label.x, y);
      }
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

    function drawBall(ctx, ball) {
      shadow(ctx, ball.x, ball.y, 0.16 + 0.02 * ball.z, 0.5);
      const p = project(ball.x, ball.y, ball.z + 0.11);
      if (!p) return;
      const r = Math.max(3, 0.11 * p[2]);
      const ground = project(ball.x, ball.y, 0);
      if (ball.z > 0.6 && ground) {
        ctx.strokeStyle = "rgba(255,255,255,0.35)";
        ctx.lineWidth = 1;
        ctx.setLineDash([2, 3]);
        ctx.beginPath(); ctx.moveTo(p[0], p[1] + r); ctx.lineTo(ground[0], ground[1]); ctx.stroke();
        ctx.setLineDash([]);
      }
      const shade = ctx.createRadialGradient(p[0] - r * 0.4, p[1] - r * 0.4, r * 0.1, p[0], p[1], r);
      shade.addColorStop(0, "#ffffff"); shade.addColorStop(1, "#b9c2c9");
      ctx.fillStyle = shade;
      ctx.beginPath(); ctx.arc(p[0], p[1], r, 0, 2 * Math.PI); ctx.fill();
      ctx.strokeStyle = "rgba(0,0,0,0.6)"; ctx.lineWidth = 1; ctx.stroke();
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
      for (const p of [...players].sort((a, b) => a.carrier - b.carrier)) {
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
      aim(scene, w, h);
      labels = [];
      ctx.save();
      ctx.lineJoin = "round";
      drawPitch(ctx, scene.field);
      const depth = (x, y) => toCam(x, y, 1)[2];
      const things = scene.players.map((p) => [depth(p.x, p.y), () => drawPlayer(ctx, p)]);
      things.push([depth(scene.ball.x, scene.ball.y) - 0.3, () => {
        drawTrail(ctx, scene.trail);
        drawBall(ctx, scene.ball);
      }]);
      for (const x of [0, scene.field.width]) {
        const outside = x === 0 ? -GOAL_DEPTH : x + GOAL_DEPTH;
        things.push([depth((x + outside) / 2, scene.field.height / 2), () => drawGoal(ctx, scene.field, x)]);
      }
      things.sort((a, b) => b[0] - a[0]);
      for (const [, draw] of things) draw();
      drawLabels(ctx);
      if (scene.ball.z > 0.6) {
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
      radarWindow = null;
      if (scene.radar) drawRadar(ctx, w, h, scene);
      ctx.restore();
    }

    return { render, orbit, zoom, setPreset, radarHit, radarMove, get preset() { return preset; } };
  }


  // ── Movement ─────────────────────────────────────────────────────
  // Turns a recording into poses: which way a player faces, where he is in his
  // stride, and what his body does when he kicks, heads, tackles, throws in,
  // saves, is fouled or has scored. `ticks` are the recorded ticks in order;
  // times are in ticks, `rate` ticks to a second.
  function createMotion({ rate = 10, tallOf = () => BODY, isKeeper = () => false } = {}) {
    let source = null, count = 0, acts = {}, throws = [], holds = [];
    let state = {};                   // what has built up per player: heading and stride

    // Value at `off` on a list of [time, value] corners.
    function curve(corners, off) {
      if (off <= corners[0][0]) return corners[0][1];
      for (let i = 1; i < corners.length; i++) {
        const [t1, v1] = corners[i];
        if (off > t1) continue;
        const [t0, v0] = corners[i - 1];
        const u = (off - t0) / (t1 - t0);
        return v0 + (v1 - v0) * u * u * (3 - 2 * u);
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

    // Position at any moment, without the corners of a path of single ticks.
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
      const a = smooth(idx), b = by(idx + 1) ? smooth(idx + 1) : a;
      const from = by(idx - 2) || by(idx - 1) || here, to = by(idx + 3) || by(idx + 2) || by(idx + 1) || here;
      const span = (by(idx + 3) ? 3 : by(idx + 2) ? 2 : by(idx + 1) ? 1 : 0) + (by(idx - 2) ? 2 : by(idx - 1) ? 1 : 0);
      return { x: a[0] + (b[0] - a[0]) * fraction, y: a[1] + (b[1] - a[1]) * fraction,
               vx: span ? (to[0] - from[0]) / span * rate : 0, vy: span ? (to[1] - from[1]) / span * rate : 0 };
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
      const act = mine.filter((a) => now > a.tick - 9 && now < a.tick + a.to && !(a.kind === "fall" && up(a)))
        .sort((a, b) => Math.abs(now - a.tick) - Math.abs(now - b.tick))[0];
      const off = act ? now - act.tick : 0;

      // Facing: the way he runs, or the ball when he is slow; the target when he kicks.
      const moving = Math.atan2(m.vy, m.vx), looking = Math.atan2(ball[1] - m.y, ball[0] - m.x);
      const turn = (a, b) => Math.atan2(Math.sin(b - a), Math.cos(b - a));
      let want = looking + turn(looking, moving) * clamp((speed - 1.6) / 1.8, 0, 1);
      if (act && act.aim && off > -6 && off < 3 && (act.kind === "kick" || act.kind === "throw")) {
        want = Math.atan2(act.aim[1] - m.y, act.aim[0] - m.x);
      }
      if (act && act.kind === "dive") want = Math.atan2(act.aim[1] - m.y, act.aim[0] - m.x);
      if (act && act.kind === "block") want = looking;
      const st = state[pid] || (state[pid] = { heading: want, phase: 0, touch: 0, dir: 0, x: m.x, y: m.y, now, vx: m.vx, vy: m.vy, ax: 0, ay: 0 });
      // With the ball at his feet there is no direction to look for it: he faces the way he
      // goes, and when he stands he stays as he is.
      const atFeet = Math.hypot(ball[0] - m.x, ball[1] - m.y) < 1.3;
      if (atFeet && !(act && act.aim)) want = speed > 0.8 ? moving : st.heading;
      const passed = now - st.now;
      // Body to body with an opponent; with the ball at his feet he turns his back on him.
      if (close) st.dir = close.dir;
      const touching = close ? close.much : 0;
      st.touch = passed < -0.01 || passed > 6 ? touching : st.touch + (touching - st.touch) * (1 - Math.exp(-Math.max(0, passed) / 1.5));
      const mine_ = Math.hypot(ball[0] - m.x, ball[1] - m.y), his = close ? Math.hypot(ball[0] - close.x, ball[1] - close.y) : 99;
      const shields = mine_ < 1.8 && mine_ < his;
      if (atFeet && shields && close && close.much > 0.4 && speed < 1.2 && !(act && act.aim)) want = close.dir + Math.PI;
      if (passed < -0.01 || passed > 6) { st.heading = want; st.x = m.x; st.y = m.y; st.vx = m.vx; st.vy = m.vy; st.ax = st.ay = 0; } else {
        if (passed > 0) {
          // How hard he brakes, starts or turns, in m/s², without the jitter of single ticks.
          const take = 1 - Math.exp(-passed / 2.5);
          st.ax += ((m.vx - st.vx) / passed * rate - st.ax) * take; st.ay += ((m.vy - st.vy) / passed * rate - st.ay) * take;
          st.vx = m.vx; st.vy = m.vy;
        }
        // Standing, half a turn takes him 0.6 s, with the ball nearly a second; at a run he needs a curve.
        const quick = (act && off > -6 ? 6 : atFeet ? 3.4 : 5.2) / (1 + (atFeet ? 0.15 : 0.12) * speed);
        const most = quick * passed / rate;                   // radians he can turn in that time
        st.heading += clamp(turn(st.heading, want), -most, most);
        const step = Math.min(2, Math.hypot(m.x - st.x, m.y - st.y));
        const forward = Math.cos(turn(st.heading, moving));
        // Two steps cover 1.6 m at a walk and 4.4 m at full speed.
        st.phase += (forward < -0.3 ? -1 : 1) * 2 * Math.PI * step / (0.95 + 0.43 * speed);
        st.x = m.x; st.y = m.y;
      }
      st.now = now;

      const run = clamp((speed - 2) / 3, 0, 1), walk = clamp(speed / 1.2, 0, 1);
      const idle = (1 - walk) * Math.sin(now / rate * 1.7 + pid.charCodeAt(pid.length - 1));
      const near = Math.hypot(ball[0] - m.x, ball[1] - m.y) < 14 ? 0.14 : 0;
      const legs = [], arms = [];
      for (const half of [Math.PI, 0]) {
        const f = st.phase + half, s = Math.sin(f);
        const back = Math.max(0, Math.cos(f));                // the leg that swings forward is bent
        legs.push({ thigh: walk * (0.36 + 0.4 * run) * s + 0.2 * run + near * (1 - run) + 0.02 * idle,
                    knee: 0.08 + 0.12 * run + 2 * near * (1 - run) + walk * (0.5 + 1.2 * run) * back ** 1.2 });
        arms.push({ up: -walk * (0.3 + 0.55 * run) * s + 0.06 + 0.03 * idle, elbow: 0.25 + 1.2 * run + 2.5 * near * (1 - run), out: 0.05 + 0.6 * near });
      }
      const out = { heading: st.heading, speed, legs, arms, lift: 0, flight: 0.06 * run * Math.abs(Math.sin(st.phase)),
                    lean: 0.04 + 0.16 * run + 0.5 * near * (1 - run), twist: walk * (0.1 + 0.16 * run) * Math.sin(st.phase), nod: 0 };
      // He leans into a turn, forward when he starts and back when he stops.
      const cos = Math.cos(st.heading), sin = Math.sin(st.heading), much = 1.1 / 9.8 * clamp((speed - 0.8) / 2, 0, 1);
      out.sway = clamp((st.ay * cos - st.ax * sin) * much, -0.38, 0.38);
      out.lean += clamp((st.ax * cos + st.ay * sin) * much, -0.36, 0.26);
      const blend = (o, key, value, w) => { o[key] = (o[key] || 0) * (1 - w) + value * w; };
      const limbs = (list, i, w, values) => { for (const k in values) blend(list[i], k, values[k], w); };
      if (st.touch > 0.02 && !(act && ["dive", "fall", "tumble", "throw", "joy", "gloom"].includes(act.kind))) {
        // He leans into the other. Whoever has the ball holds him off with an arm, the other has a hand on him.
        const front = Math.cos(turn(st.heading, st.dir)), side = Math.sin(turn(st.heading, st.dir));
        out.sway += 0.2 * st.touch * side;
        out.lean += (front > 0 ? 0.16 : 0.2) * st.touch * front;
        const fight = mine_ < 6 ? st.touch : 0.4 * st.touch;
        for (const i of [0, 1]) {
          const here = clamp(0.5 + (i ? 1 : -1) * side * 1.5, 0, 1) * fight;
          if (shields) limbs(arms, i, here, { up: 0.75 * front, elbow: 0.35, out: 0.45 + 0.5 * Math.abs(side) });
          else limbs(arms, i, 0.8 * here * clamp(1 + front, 0, 1), { up: 0.35 + 0.75 * Math.max(0, front), elbow: 0.7, out: 0.2 + 0.4 * Math.abs(side) });
        }
        // Low and broad, to be hard to push away.
        if (shields) for (const i of [0, 1]) limbs(legs, i, 0.6 * st.touch * (1 - run), { thigh: i ? 0.55 : 0.05, knee: i ? 0.75 : 0.55 });
      }
      out.shield = shields ? st.touch * Math.sin(turn(st.heading, st.dir)) : 0;
      if (!act) return out;
      if (["dive", "fall", "tumble", "stumble", "throw", "header", "joy"].includes(act.kind)) out.sway *= 0.3;
      if (act.kind === "fall" && off > 4 && speed > 2.2) st.up = act;      // he runs on: up at once

      const w = {
        kick: () => curve([[-3.5, 0], [-1.8, 1], [2.5, 1], [6, 0]], off),
        header: () => curve([[-6, 0], [-3.5, 1], [3, 1], [6, 0]], off),
        throw: () => curve([[-9, 0], [-7, 1], [2, 1], [5, 0]], off),
        lunge: () => curve([[-2.5, 0], [0, 1], [2, 1], [6, 0]], off),
        slide: () => curve([[-3, 0], [0, 1], [4, 1], [7, 0]], off),
        block: () => curve([[-4, 0], [-1, 1], [3, 1], [8, 0]], off),
        dive: () => curve([[-4, 0], [-0.5, 1], [7, 1], [16, 0]], off),
        fall: () => curve([[0, 0], [4, 1], [15, 1], [26, 0]], off) * (st.up === act ? 0 : 1),
        tumble: () => curve([[0, 0], [3.5, 1], [11, 1], [18, 0]], off),
        stumble: () => curve([[-0.5, 0], [1.8, 1], [4, 0.8], [8, 0]], off),
        shove: () => curve([[-2.5, 0], [0, 1], [2, 1], [7, 0]], off),
        joy: () => curve([[0, 0], [4, 1], [36, 1], [42, 0]], off),
        gloom: () => curve([[0, 0], [8, 1], [act.to - 6, 1], [act.to, 0]], off),
      }[act.kind]();
      if (act.kind === "kick") {
        // Which foot: the one on the side the ball is; the right one straight ahead.
        const left = turn(st.heading, looking) < -0.35 ? 0 : 1, other = 1 - left, hard = act.power;
        limbs(legs, left, w, { thigh: curve([[-3.5, 0], [-1.4, -0.3 - 0.55 * hard], [0, 0.25], [1.8, 0.35 + 0.85 * hard], [6, 0.2]], off),
                               knee: curve([[-3.5, 0.2], [-1.2, 0.7 + 0.9 * hard], [0, 0.18], [2, 0.12], [6, 0.3]], off) });
        limbs(legs, other, w, { thigh: 0.1, knee: 0.3 });
        limbs(arms, other, w, { up: 0.5 * hard, elbow: 0.5, out: 0.25 + 0.45 * hard });
        limbs(arms, left, w, { up: -0.7 * hard, elbow: 0.5, out: 0.2 + 0.4 * hard });
        blend(out, "lean", act.goal ? 0.1 : -0.12 * hard, w); blend(out, "flight", 0, w); blend(out, "twist", 0.3 * hard * (left ? 1 : -1), w);
      } else if (act.kind === "header") {
        if (act.jump > 0.04) out.lift = act.jump * Math.max(0, 1 - (off / 3.8) ** 2);
        const air = act.jump > 0.12 ? w : w * 0.4;
        limbs(legs, 0, air, { thigh: -0.25, knee: 1.0 }); limbs(legs, 1, air, { thigh: 0.2, knee: 0.9 });
        for (const i of [0, 1]) limbs(arms, i, air, { up: 0.5, elbow: 0.9, out: 0.75 });
        blend(out, "lean", act.beaten ? 0.05 : curve([[-3, 0], [-1.2, -0.38], [0.6, 0.3], [2.5, 0.25]], off), w);
        out.nod = act.beaten ? 0 : curve([[-1.5, -0.4], [0.5, 1], [3, 0]], off) * w;
        blend(out, "flight", 0, w);
      } else if (act.kind === "throw") {
        for (const i of [0, 1]) {
          limbs(arms, i, w, { up: curve([[-3, 3.0], [0, 2.7], [2, 1.7]], off), elbow: curve([[-4, 0.3], [-2, 0.9], [0, 0.1]], off), out: 0 });
          arms[i].inward = 0.15 * w;
        }
        limbs(legs, 0, w, { thigh: 0.35, knee: 0.25 }); limbs(legs, 1, w, { thigh: -0.3, knee: 0.2 });
        blend(out, "lean", curve([[-4, 0], [-1.5, -0.3], [1, 0.25]], off), w);
      } else if (act.kind === "lunge" || act.kind === "slide") {
        const low = act.kind === "slide";
        limbs(legs, 1, w, { thigh: low ? 1.3 : 0.8, knee: low ? 0.12 : 0.25 });
        limbs(legs, 0, w, { thigh: low ? 0.2 : -0.35, knee: low ? 2.0 : 0.65 });
        limbs(arms, 0, w, { up: low ? -0.9 : 0.4, elbow: 0.3, out: 0.7 }); limbs(arms, 1, w, { up: -0.6, elbow: 0.4, out: 0.6 });
        blend(out, "lean", low ? -0.75 : 0.12, w); blend(out, "flight", 0, w);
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
        if (act.way === undefined) act.way = turn(st.heading, act.push);
        const front = Math.cos(act.way), side = Math.sin(act.way), flat = act.kind === "tumble";
        out.tipAhead = (flat ? 1.42 : 0.3) * w * front;
        out.tipSide = (flat ? 1.42 : 0.3) * w * side;
        for (const i of [0, 1]) limbs(arms, i, w, flat ? { up: front > 0 ? 1.9 : 0.5, elbow: 0.6, out: 0.6 } : { up: i ? 0.9 : -0.5, elbow: 0.4, out: 1.15 });
        const step = side > 0 ? 1 : 0;
        limbs(legs, step, w, flat ? { thigh: 0.5, knee: 1.1 } : { thigh: front < -0.3 ? -0.7 : 0.95, knee: 0.55 });
        limbs(legs, 1 - step, w, flat ? { thigh: 0.05, knee: 0.4 } : { thigh: front < -0.3 ? 0.3 : -0.45, knee: 0.5 });
        blend(out, "lean", flat ? 0 : 0.35 * front, w); blend(out, "flight", 0, w);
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
      return out;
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
        at = put(carrier, 0.38 + 0.12 * quick + 0.5 * quick * (0.5 - 0.5 * Math.cos(state[carrier].phase)), 0,
                 -0.24 * p.pose.shield);         // on the foot away from the opponent
        const act = (acts[carrier] || []).find((a) => a.kind === "header" && Math.abs(now - a.tick) < 1);
        if (act) at = ball;
      }
      return { players, ball: at };
    }

    return { frame };
  }

  return { create, createMotion, PRESETS, DEFAULT_PRESET };
})();
