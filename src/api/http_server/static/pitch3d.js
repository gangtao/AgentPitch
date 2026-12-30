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
    // Far away and high up with a long lens, like the main camera in a stadium: the
    // players near the camera are then hardly larger than those on the far side.
    tv:     { yaw: 90, pitch: 22, distance: 80, follow: 1, lens: 2.5, sway: 13 },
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
    const stage = window.Scene3D.create();
    let sharp = 1, slow = 0, fast = 0;          // points of the picture per point of the screen; frames in a row that came late or early

    // A computer without a fast graphics card gets a coarser picture instead of a slide show. It becomes
    // sharp again when the frames come quickly: dragging the timeline looks slow as well.
    function pace(dt) {
      if (!(dt > 0) || dt > 0.5) return;
      slow = dt > 0.055 ? slow + 1 : Math.max(0, slow - 1);
      fast = dt < 0.022 ? fast + 1 : 0;
      if (slow > 12 && sharp > 0.4) { sharp *= 0.7; slow = 0; }
      if (fast > 90 && sharp < 1) { sharp = Math.min(1, sharp / 0.7); fast = 0; }
    }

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
      const lens = 1.15 * view.lens * Math.max(h, w * 0.5), d = view.distance * scale;
      // Keep the picture on the pitch when the ball is near an edge, but always with the goal in it.
      const reach = w / 2 / lens * d;          // metres from the middle of the picture to its edge
      const inset = Math.max(2, Math.min((view.lens > 1.8 ? 26 : 14) * scale, reach * 0.66));
      const want = view.follow
        ? [Math.max(inset, Math.min(width - inset, scene.ball.x)),
           height / 2 + (scene.ball.y - height / 2) * (view.lens > 1.8 ? 0.62 : 0.8)]
        : [width / 2, height / 2];
      const ease = focus && !scene.cut ? 1 - Math.exp(-4 * Math.min(0.2, scene.dt || 0)) : 1;
      focus = focus
        ? [focus[0] + (want[0] - focus[0]) * ease, focus[1] + (want[1] - focus[1]) * ease]
        : want;
      // However fast it is, the ball does not leave the picture.
      if (view.follow && Math.abs(Math.sin(view.yaw * Math.PI / 180)) > 0.7) {
        const ball = Math.max(0, Math.min(width, scene.ball.x));
        focus[0] = Math.max(ball - reach * 0.75, Math.min(ball + reach * 0.75, focus[0]));
      }
      // The television camera stands nearer to the halfway line and turns towards the goals.
      const turn = (view.sway || 0) * Math.sin(view.yaw * Math.PI / 180) * (focus[0] / width - 0.5) * 2;
      const yaw = (view.yaw + turn) * Math.PI / 180, pitch = view.pitch * Math.PI / 180;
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
      cam = { eye, f, right, up, w, h, zoom: lens };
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
    function labelOf(p) {
      const lying = Math.max(Math.abs(p.pose.tipSide || 0), Math.abs(p.pose.tipAhead || 0));
      const top = project(p.x, p.y, (p.pose.lift || 0) + (p.tall || BODY) * Math.max(0.35, Math.cos(lying)) + 0.2);
      if (top) labels.push({ text: p.name || p.number, x: top[0], y: top[1] - (p.carrier ? 9 : 2), px: top[2], carrier: p.carrier, colour: p.shirt });
    }

    // The man on the ball: a mark over his head and a ring around his feet.
    function drawCarrier(ctx, p) {
      const foot = project(p.x, p.y, 0), top = project(p.x, p.y, (p.pose.lift || 0) + (p.tall || BODY) + 0.2);
      if (!foot || !top) return;
      ctx.fillStyle = "#ffd94a"; ctx.strokeStyle = "rgba(0,0,0,0.6)"; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(top[0] - 5, top[1] - 7); ctx.lineTo(top[0] + 5, top[1] - 7); ctx.lineTo(top[0], top[1] - 1); ctx.closePath();
      ctx.fill(); ctx.stroke();
    }

    // Everybody gets the same kind of label at every distance: the name, or
    // the shirt number when the roster has no names. Near players come first;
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
        ctx.lineWidth = 3;
        ctx.strokeStyle = label.carrier ? "rgba(0,0,0,0.8)" : "rgba(0,0,0,0.45)";
        ctx.strokeText(label.text, label.x, y);
        ctx.fillStyle = label.carrier ? "#ffffff" : "rgba(255,255,255,0.72)";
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
      aim(scene, w, h);
      labels = [];
      ctx.save();
      ctx.lineJoin = "round";
      cam.focus = focus; cam.reach = Math.max(18, 0.62 * view.distance * scene.field.width / 100 / Math.max(1, 0.62 * view.lens));
      pace(scene.dt);
      const picture = stage.draw(cam, scene, Math.round(ctx.canvas.width * sharp), Math.round(ctx.canvas.height * sharp));
      if (!picture) {
        ctx.fillStyle = "#16211b"; ctx.fillRect(0, 0, w, h);
        ctx.fillStyle = "#e8edf1"; ctx.font = "500 14px 'Space Grotesk', sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillText(tr("match.no_3d"), w / 2, h / 2);
        ctx.restore();
        return;
      }
      ctx.drawImage(picture, 0, 0, w, h);
      drawTrail(ctx, scene.trail);
      drawHeight(ctx, scene.ball);
      for (const p of [...scene.players].sort((a, b) => toCam(b.x, b.y, 1)[2] - toCam(a.x, a.y, 1)[2])) {
        if (p.team !== "official") labelOf(p);
        if (p.carrier) drawCarrier(ctx, p);
      }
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

    return { render, orbit, zoom, setPreset, radarHit, radarMove, project, get preset() { return preset; } };
  }


  return { create, PRESETS, DEFAULT_PRESET };
})();
