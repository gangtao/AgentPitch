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
  const PRESETS = {
    // yaw 90° looks across the pitch from the near touchline.
    tv:     { yaw: 90, pitch: 21, distance: 38, follow: 1 },
    behind: { yaw: 0,  pitch: 17, distance: 30, follow: 1 },
    high:   { yaw: 90, pitch: 50, distance: 74, follow: 0 },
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
      view.distance = Math.max(8, Math.min(140, view.distance * factor));
    }

    // ── Camera ─────────────────────────────────────────────────────
    function aim(scene, w, h) {
      const { width, height } = scene.field;
      const scale = width / 100;
      // Keep the picture on the pitch when the ball is near an edge.
      const inset = 14 * scale;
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
      cam = { eye, f, right, up, w, h, zoom: 1.15 * Math.max(h, w * 0.5) };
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
      const k = W / 100, m = 5 * k;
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
    // `p.stride` is the distance run so far; it drives the legs so that feet
    // do not slide. `p.tall` is the body height, `p.lift` a jump in metres, `p.dive` −1…1 sideways.
    let labels = [];
    function drawPlayer(ctx, p) {
      const base = project(p.x, p.y, 0);
      if (!base) return;
      const px = base[2];
      if (base[0] < -4 * px || base[0] > cam.w + 4 * px) return;
      const speed = Math.hypot(p.vx, p.vy);
      const dir = speed > 0.3 ? [p.vx / speed, p.vy / speed] : p.facing;
      const run = Math.min(1, speed / 7);
      const swing = Math.sin(p.stride * 2.3) * (0.12 + 0.38 * run) * (speed > 0.3 ? 1 : 0);
      const side = [-dir[1], dir[0]];
      const lift = p.lift || 0, dive = p.dive || 0;
      const size = (p.tall || BODY) / BODY;
      const lean = 0.18 * run;
      // Joint at height z, `fwd` ahead and `out` to the side; a dive tips the
      // whole body over around the feet.
      const joint = (zModel, fwd, out) => {
        const z = zModel * size;
        const tip = Math.abs(dive) * 1.35;
        const zz = lift + z * Math.cos(tip) + 0.15 * Math.abs(dive);
        const over = z * Math.sin(tip) * Math.sign(dive);
        return project(p.x + dir[0] * (fwd + lean * z / 1.8), p.y + dir[1] * (fwd + lean * z / 1.8) + over + 0,
                       Math.max(0.05, zz)) && project(
          p.x + dir[0] * (fwd + lean * z / 1.8) + side[0] * out,
          p.y + dir[1] * (fwd + lean * z / 1.8) + side[1] * out + over,
          Math.max(0.05, zz));
      };
      const limb = (a, b, metres, colour) => {
        if (!a || !b) return;
        ctx.strokeStyle = colour;
        ctx.lineWidth = Math.max(1.2, metres * px);
        ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
      };
      const skin = "#d9a679";
      shadow(ctx, p.x, p.y, 0.45, lift > 0.2 ? 0.25 : 0.4);
      if (p.carrier) {
        ctx.strokeStyle = "rgba(255,255,255,0.8)";
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.ellipse(base[0], base[1], 0.8 * px, 0.8 * px * Math.max(0.15, -cam.f[2]), 0, 0, 2 * Math.PI);
        ctx.stroke();
      }
      ctx.lineCap = "round";
      const hip = joint(0.92, 0, 0), neck = joint(1.5, 0, 0);
      for (const s of [1, -1]) {
        const kick = swing * s;
        const knee = joint(0.5, kick * 0.7 + 0.05, 0.1 * s);
        limb(hip, knee, 0.17, p.shorts);
        limb(knee, joint(Math.max(0.06, -kick * 0.35), kick * 1.1, 0.1 * s), 0.11, p.socks);
      }
      limb(hip, neck, 0.44, p.outline);
      limb(hip, neck, 0.38, p.shirt);
      const reach = p.gk && (dive || lift) ? 1 : 0;
      for (const s of [1, -1]) {
        limb(joint(1.42, 0, 0.2 * s),
             reach ? joint(2.05, 0.1, 0.18 * s) : joint(1.0, -swing * s * 0.9 + 0.08, 0.3 * s),
             0.1, reach ? p.shirt : skin);
      }
      const head = joint(1.68, 0.02, 0);
      if (head) {
        ctx.fillStyle = skin;
        ctx.beginPath(); ctx.arc(head[0], head[1], Math.max(1.6, 0.13 * px), 0, 2 * Math.PI); ctx.fill();
        ctx.fillStyle = p.hair;
        ctx.beginPath(); ctx.arc(head[0], head[1] - 0.03 * px, Math.max(1.4, 0.12 * px), Math.PI, 0); ctx.fill();
      }
      ctx.lineCap = "butt";
      ctx.textAlign = "center";
      if (px > 13 && hip && neck) {
        ctx.fillStyle = p.ink;
        ctx.font = `bold ${Math.round(0.3 * px)}px 'Space Grotesk', sans-serif`;
        ctx.textBaseline = "middle";
        ctx.fillText(p.number, (hip[0] + neck[0]) / 2, (hip[1] + neck[1]) / 2);
      }
      const top = joint(2.0, 0, 0);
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
          const text = scene.ball.z.toFixed(1) + " m";
          ctx.strokeText(text, p[0] + 9, p[1]);
          ctx.fillStyle = "#f2c14b";
          ctx.fillText(text, p[0] + 9, p[1]);
        }
      }
      ctx.restore();
    }

    return { render, orbit, zoom, setPreset, get preset() { return preset; } };
  }

  return { create, PRESETS, DEFAULT_PRESET };
})();
