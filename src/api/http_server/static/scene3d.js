// The 3D match view in WebGL: players, pitch, goals, ball and stadium. pitch3d.js holds the
// camera and what is written over the picture, motion3d.js the poses. No library, no files:
// every shape is computed here. tools/match-viewer.html carries an exact copy;
// tests/unit/field_renderer checks it.
//
// World coordinates are the engine's: x along the pitch, y across it towards the
// default camera, z up, in metres. Seen from above y grows downwards.
window.Scene3D = (function () {
  "use strict";

  const HIP = 0.095, SHOULDER = 0.185;
  const UPPER = 0.29, FORE = 0.26;
  const GOAL_DEPTH = 2.0, NEAR = 0.5, FAR = 700;
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const mix = (a, b, t) => a + (b - a) * t;

  // What a point of the body is made of. The shader gets one colour for each.
  const SKIN = 0, SHIRT = 1, SHORTS = 2, SOCKS = 3, BOOTS = 4, HAIR = 5, GLOVES = 6, TRIM = 7, SOLE = 8, SLEEVE = 9;

  // ── The body ─────────────────────────────────────────────────────
  // One man of 1.80 m, standing with his arms down: [ahead, right, up] from the ground
  // between his feet. Bones and the point each one turns around.
  const { BONES, REST, mul, skeleton } = window.Motion3D;
  const B = Object.fromEntries(BONES.map((name, i) => [name, i]));

  // The face of a man who is near: how much further out than the plain egg of a head a point at `z` and `s` metres from the
  // middle lies. An invented average face, nobody's portrait.
  const bump = (v, at, wide) => Math.exp(-(((v - at) / wide) ** 2));
  const step = (a, b, v) => { const u = clamp((v - a) / (b - a), 0, 1); return u * u * (3 - 2 * u); };
  function face_(p) {
    const [x, y, z] = p, s = Math.abs(y), front = step(0.012, 0.058, x);
    if (z < 1.53 || z > 1.78) return p;
    // The nose: from between the eyes down to its tip, with wings beside it
    const down = clamp((1.700 - z) / 0.050, 0, 1), under = step(1.6345, 1.6450, z);
    let out = front * under * (z < 1.702 ? 1 : 0) * (0.004 + 0.0185 * down ** 1.3) * bump(s, 0, mix(0.0068, 0.0092, down)) + front * 0.0062 * bump(z, 1.6460, 0.0058) * bump(s, 0.0120, 0.0046);
    // Brows, eyes that lie deep with a lid over them, cheekbones, a hollow under them, lips and a chin
    out += front * (0.0042 * bump(z, 1.7060, 0.0075) * bump(s, 0.028, 0.024) - 0.0085 * bump(z, 1.6890, 0.0100) * bump(s, 0.0300, 0.0135) + 0.0042 * bump(z, 1.6880, 0.0068) * bump(s, 0.0310, 0.0105)
      + 0.0016 * bump(z, 1.6945, 0.0022) * bump(s, 0.0310, 0.0115)
      + 0.0040 * bump(z, 1.6630, 0.0110) * bump(s, 0.0470, 0.0150) - 0.0034 * bump(z, 1.6340, 0.0130) * bump(s, 0.0460, 0.0130)
      + 0.0046 * bump(z, 1.6240, 0.0036) * bump(s, 0, 0.0170) + 0.0052 * bump(z, 1.6140, 0.0040) * bump(s, 0, 0.0145) - 0.0020 * bump(z, 1.6193, 0.0013) * bump(s, 0, 0.0200)
      - 0.0034 * bump(z, 1.6030, 0.0050) * bump(s, 0, 0.0200) + 0.0058 * bump(z, 1.5830, 0.0110) * bump(s, 0, 0.0180) - 0.0012 * bump(z, 1.6310, 0.0040) * bump(s, 0, 0.0030));
    const wide = 0.0022 * bump(z, 1.6640, 0.0130) * step(0.0, 0.05, x) - 0.0030 * bump(z, 1.7150, 0.0140) * step(0.015, 0.05, x) + 0.0028 * bump(z, 1.6000, 0.0130) * step(-0.02, 0.02, x) * step(0.030, 0.045, s);
    return [x + out, y + Math.sign(y) * wide, z];
  }

  // `coarse`: about a quarter of the corners, for men who are small in the picture. `close`: a face, fingers and studs, for those
  // who fill it.
  function bodyMesh(coarse = false, close = false) {
    const pos = [], bone = [], weight = [], kind = [], index = [];
    // A tube through rings { at: [x, y, z], a: half depth, b: half width, w: weights, m: material, back,
    // slope: how much lower the front is, wave: folds of loose cloth }.
    // `axis` "z": rings lie flat; "x": they stand upright, as along a shoe. Between two rings
    // `fine` more are put in on a smooth curve.
    function tube(rings, around, fine, { axis = "z", square = 2, caps = [true, true], hard = false, shape = null, crowd = 0 } = {}) {
      if (close && !shape && around > 8) { around = Math.round(around * 0.7) * 2; fine += 1; }
      if (coarse) { around = Math.max(6, Math.round(around * 0.3) * 2); fine = 1; }
      const list = [];
      const cat = (p0, p1, p2, p3, t) => 0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3);
      for (let i = 0; i < rings.length - 1; i++) {
        const [p0, p1, p2, p3] = [rings[Math.max(0, i - 1)], rings[i], rings[i + 1], rings[Math.min(rings.length - 1, i + 2)]];
        for (let k = 0; k < fine; k++) {
          const t = k / fine, val = (f) => (hard ? mix(f(p1), f(p2), t) : cat(f(p0), f(p1), f(p2), f(p3), t));
          const w = {};
          for (const [name, much] of Object.entries(p1.w)) w[name] = (w[name] || 0) + much * (1 - t);
          for (const [name, much] of Object.entries(p2.w)) w[name] = (w[name] || 0) + much * t;
          list.push({ at: [0, 1, 2].map((n) => val((p) => p.at[n])), a: Math.max(0.001, val((p) => p.a)), b: Math.max(0.001, val((p) => p.b)),
                      back: val((p) => p.back || 0), slope: val((p) => p.slope || 0), wave: val((p) => p.wave || 0), w, m: p1.m });
        }
        // Where the material changes the ring is there twice, so that the border is a clean line.
        if (p2.m !== p1.m) list.push(Object.assign({ back: 0 }, p2, { m: p1.m }));
      }
      list.push(Object.assign({ back: 0 }, rings[rings.length - 1]));
      const start = pos.length / 3;
      const put = (p, r) => {
        pos.push(...p); kind.push(r.m);
        const top = Object.entries(r.w).sort((x, y) => y[1] - x[1]).slice(0, 2), sum = top.reduce((n, e) => n + e[1], 0);
        bone.push(B[top[0][0]], B[(top[1] || top[0])[0]]);
        weight.push(top[0][1] / sum, top[1] ? top[1][1] / sum : 0);
      };
      for (const r of list) {
        for (let k = 0; k < around; k++) {
          // `crowd`: more corners in front than at the back.
          const u = 2 * Math.PI * k / around, t = u - crowd * Math.sin(u), c = Math.cos(t), s = Math.sin(t);
          const pc = Math.sign(c) * Math.abs(c) ** (2 / square), ps = Math.sign(s) * Math.abs(s) ** (2 / square);
          // `back` makes the rear half deeper than the front, like a calf.
          const fold = 1 + (r.wave || 0) * (Math.sin(5 * t + 1) + 0.6 * Math.sin(8 * t + 4 * r.at[2] * 9)), depth = r.a * (c < 0 ? 1 + r.back : 1) * fold;
          put(axis === "z" ? (shape || ((p) => p))([r.at[0] + pc * depth, r.at[1] + ps * r.b * fold, r.at[2] - (r.slope || 0) * pc * depth]) : [r.at[0], r.at[1] + ps * r.b, r.at[2] + pc * r.a], r);
        }
      }
      // Which way round the corners go so that every face looks outwards
      const along = axis === "z" ? 2 : 0, rising = list[list.length - 1].at[along] > list[0].at[along] === (axis === "z");
      const face = (a, b, c) => (rising ? index.push(a, b, c) : index.push(a, c, b));
      for (let i = 0; i < list.length - 1; i++) {
        for (let k = 0; k < around; k++) {
          const a = start + i * around + k, b = start + i * around + (k + 1) % around;
          face(a, b, a + around); face(b, b + around, a + around);
        }
      }
      for (const end of [0, 1]) {
        if (!caps[end]) continue;
        const r = end ? list[list.length - 1] : list[0], centre = pos.length / 3, from = start + (end ? list.length - 1 : 0) * around;
        put(r.at, r);
        for (let k = 0; k < around; k++) (end ? face(centre, from + k, from + (k + 1) % around) : face(centre, from + (k + 1) % around, from + k));
      }
    }

    // Shirt: broad at the shoulders, hanging loosely over the shorts.
    const P = { pelvis: 1 }, PS = { pelvis: 0.5, spine: 0.5 }, S = { spine: 1 }, SC = { spine: 0.5, chest: 0.5 }, C = { chest: 1 };
    tube([
      { at: [0.004, 0, 0.915], a: 0.118, b: 0.163, w: P, m: SHIRT, wave: 0.02, back: 0.08 },
      { at: [0.006, 0, 0.900], a: 0.147, b: 0.186, w: P, m: SHIRT, wave: 0.025, back: 0.08 },
      { at: [0.006, 0, 0.945], a: 0.143, b: 0.181, w: P, m: SHIRT, wave: 0.02, back: 0.06 },
      { at: [0.004, 0, 1.02], a: 0.125, b: 0.163, w: PS, m: SHIRT, wave: 0.012 },
      { at: [0.004, 0, 1.09], a: 0.114, b: 0.157, w: S, m: SHIRT, wave: 0.006 },
      { at: [0.006, 0, 1.18], a: 0.121, b: 0.173, w: SC, m: SHIRT },
      { at: [0.010, 0, 1.28], a: 0.134, b: 0.190, w: C, m: SHIRT },
      { at: [0.004, 0, 1.36], a: 0.133, b: 0.199, w: C, m: SHIRT },
      { at: [-0.006, 0, 1.415], a: 0.119, b: 0.200, w: C, m: SHIRT },
      { at: [-0.012, 0, 1.455], a: 0.098, b: 0.170, w: C, m: SHIRT, slope: 0.05 },
      { at: [-0.014, 0, 1.483], a: 0.082, b: 0.118, w: C, m: SHIRT, slope: 0.15 },
      { at: [-0.012, 0, 1.499], a: 0.075, b: 0.086, w: C, m: TRIM, slope: 0.28 },
      { at: [-0.010, 0, 1.510], a: 0.070, b: 0.076, w: C, m: TRIM, slope: 0.32 },
      { at: [-0.010, 0, 1.500], a: 0.060, b: 0.064, w: C, m: TRIM, slope: 0.32 },
    ], 28, 2, { square: 2.3, caps: [false, false] });
    // Neck and head: jaw, cheeks, brow, crown.
    const H = { head: 1 }, N = { chest: 0.5, head: 0.5 };
    tube([
      { at: [-0.016, 0, 1.462], a: 0.070, b: 0.098, w: C, m: SKIN },
      { at: [-0.015, 0, 1.495], a: 0.061, b: 0.072, w: C, m: SKIN },
      { at: [-0.013, 0, 1.535], a: 0.055, b: 0.0565, w: N, m: SKIN },
      { at: [-0.014, 0, 1.61], a: 0.060, b: 0.0555, w: H, m: SKIN },
    ], 14, 2, { caps: [false, false] });
    tube([
      { at: [0.054, 0, 1.566], a: 0.014, b: 0.016, w: H, m: SKIN },
      { at: [0.044, 0, 1.574], a: 0.041, b: 0.034, w: H, m: SKIN },
      { at: [0.026, 0, 1.600], a: 0.069, b: 0.0535, w: H, m: SKIN },
      { at: [0.012, 0, 1.634], a: 0.085, b: 0.0660, w: H, m: SKIN },
      { at: [0.006, 0, 1.668], a: 0.091, b: 0.0735, w: H, m: SKIN },
      { at: [0.000, 0, 1.690], a: 0.0935, b: 0.0735, w: H, m: SKIN },
      { at: [0.000, 0, 1.722], a: 0.096, b: 0.0755, w: H, m: SKIN },
      { at: [-0.004, 0, 1.755], a: 0.093, b: 0.074, w: H, m: SKIN },
      { at: [-0.006, 0, 1.783], a: 0.074, b: 0.060, w: H, m: SKIN },
      { at: [-0.006, 0, 1.798], a: 0.040, b: 0.034, w: H, m: SKIN },
      { at: [-0.006, 0, 1.802], a: 0.004, b: 0.004, w: H, m: SKIN },
    ], close ? 64 : 22, close ? 7 : 2, { square: close ? 2.04 : 2.15, ...(close ? { shape: face_, crowd: 0.58 } : {}) });
    // Nose
    if (!close) tube([
      { at: [0.090, 0, 1.640], a: 0.004, b: 0.007, w: H, m: SKIN },
      { at: [0.093, 0, 1.647], a: 0.016, b: 0.0145, w: H, m: SKIN },
      { at: [0.092, 0, 1.660], a: 0.013, b: 0.0095, w: H, m: SKIN },
      { at: [0.088, 0, 1.690], a: 0.007, b: 0.007, w: H, m: SKIN },
    ], 8, 2);
    // Hair lies over the skull; the shader lifts it by the length of the hair.
    tube([
      { at: [-0.030, 0, 1.612], a: 0.040, b: 0.050, w: H, m: HAIR },
      { at: [-0.014, 0, 1.640], a: 0.063, b: 0.068, w: H, m: HAIR },
      { at: [-0.006, 0, 1.670], a: 0.083, b: 0.0742, w: H, m: HAIR },
      { at: [-0.002, 0, 1.700], a: 0.0935, b: 0.0755, w: H, m: HAIR },
      { at: [-0.004, 0, 1.728], a: 0.0965, b: 0.0775, w: H, m: HAIR },
      { at: [-0.004, 0, 1.758], a: 0.0975, b: 0.0775, w: H, m: HAIR },
      { at: [-0.006, 0, 1.787], a: 0.079, b: 0.0635, w: H, m: HAIR },
      { at: [-0.006, 0, 1.803], a: 0.043, b: 0.036, w: H, m: HAIR },
      { at: [-0.006, 0, 1.808], a: 0.004, b: 0.004, w: H, m: HAIR },
    ], 20, close ? 4 : 2, { square: 2.15, caps: [false, true] });
    // Shorts: the seat
    tube([
      { at: [0, 0, 0.785], a: 0.05, b: 0.05, w: P, m: SHORTS },
      { at: [-0.002, 0, 0.81], a: 0.098, b: 0.120, w: P, m: SHORTS, back: 0.06 },
      { at: [-0.002, 0, 0.86], a: 0.108, b: 0.156, w: P, m: SHORTS, back: 0.12 },
      { at: [0, 0, 0.93], a: 0.098, b: 0.150, w: P, m: SHORTS, back: 0.08 },
      { at: [0, 0, 0.99], a: 0.090, b: 0.138, w: P, m: SHORTS },
    ], 22, 2, { square: 2.3 });

    for (const [side, s] of [["L", -1], ["R", 1]]) {
      const T = { ["thigh" + side]: 1 }, TP = { ["thigh" + side]: 0.45, pelvis: 0.55 }, K = { ["thigh" + side]: 0.5, ["shin" + side]: 0.5 };
      const T7 = { ["thigh" + side]: 0.82, ["shin" + side]: 0.18 }, L7 = { ["thigh" + side]: 0.15, ["shin" + side]: 0.85 };
      const L = { ["shin" + side]: 1 }, A = { ["shin" + side]: 0.5, ["foot" + side]: 0.5 }, F = { ["foot" + side]: 1 }, FT = { ["foot" + side]: 0.5, ["toe" + side]: 0.5 };
      const O = { ["toe" + side]: 1 }, y = s * HIP;
      // Leg: thigh, knee, calf. From the sock on it is a little thicker.
      tube([
        { at: [0.008, y, 0.78], a: 0.088, b: 0.084, w: T, m: SKIN },
        { at: [0.012, y, 0.70], a: 0.090, b: 0.086, w: T, m: SKIN, back: -0.08 },
        { at: [0.012, y, 0.63], a: 0.079, b: 0.076, w: T, m: SKIN, back: -0.05 },
        { at: [0.010, y, 0.575], a: 0.066, b: 0.064, w: T7, m: SKIN },
        { at: [0.013, y, 0.525], a: 0.062, b: 0.059, w: K, m: SKIN, back: -0.12 },
        { at: [0.006, y, 0.480], a: 0.054, b: 0.055, w: L7, m: SKIN },
        { at: [0.002, y, 0.430], a: 0.050, b: 0.051, w: L, m: SKIN },
      ], 16, 2, { caps: [false, false] });
      tube([
        { at: [0.003, y, 0.452], a: 0.046, b: 0.047, w: L, m: TRIM },
        { at: [0.003, y, 0.464], a: 0.0585, b: 0.0590, w: L, m: TRIM },
        { at: [0.002, y, 0.440], a: 0.0565, b: 0.0580, w: L, m: SOCKS, back: 0.08 },
        { at: [-0.001, y, 0.385], a: 0.054, b: 0.0595, w: L, m: SOCKS, back: 0.36 },
        { at: [-0.002, y, 0.335], a: 0.052, b: 0.0575, w: L, m: SOCKS, back: 0.40 },
        { at: [-0.002, y, 0.265], a: 0.046, b: 0.047, w: L, m: SOCKS, back: 0.20 },
        { at: [-0.004, y, 0.180], a: 0.038, b: 0.036, w: L, m: SOCKS, back: 0.05 },
        { at: [-0.006, y, 0.115], a: 0.038, b: 0.034, w: A, m: SOCKS },
        { at: [-0.006, y, 0.065], a: 0.042, b: 0.034, w: F, m: SOCKS },
      ], 14, 2, { caps: [false, false] });
      // Leg of the shorts, open at the bottom
      tube([
        { at: [0.000, y * 0.90, 0.90], a: 0.080, b: 0.066, w: P, m: SHORTS },
        { at: [0.000, y * 1.0, 0.84], a: 0.102, b: 0.088, w: TP, m: SHORTS, back: 0.10 },
        { at: [0.004, y * 1.05, 0.78], a: 0.115, b: 0.100, w: T, m: SHORTS, back: 0.06, wave: 0.006 },
        { at: [0.008, y * 1.08, 0.70], a: 0.114, b: 0.105, w: T, m: SHORTS, wave: 0.018 },
        { at: [0.010, y * 1.10, 0.640], a: 0.116, b: 0.108, w: T, m: SHORTS, wave: 0.028 },
        { at: [0.010, y * 1.10, 0.628], a: 0.114, b: 0.106, w: T, m: SHORTS, wave: 0.028 },
        { at: [0.008, y * 1.06, 0.66], a: 0.096, b: 0.092, w: T, m: SHORTS },
      ], 18, 2, { square: 2.2, caps: [false, false] });
      // Boot along the foot, and its sole
      tube([
        { at: [-0.078, y, 0.050], a: 0.010, b: 0.010, w: F, m: BOOTS },
        { at: [-0.070, y, 0.050], a: 0.032, b: 0.027, w: F, m: BOOTS },
        { at: [-0.040, y, 0.054], a: 0.042, b: 0.034, w: F, m: BOOTS },
        { at: [0.000, y, 0.056], a: 0.046, b: 0.036, w: F, m: BOOTS },
        { at: [0.045, y, 0.047], a: 0.036, b: 0.040, w: F, m: BOOTS },
        { at: [0.095, y - s * 0.002, 0.038], a: 0.027, b: 0.046, w: FT, m: BOOTS },
        { at: [0.140, y - s * 0.006, 0.033], a: 0.022, b: 0.044, w: O, m: BOOTS },
        { at: [0.175, y - s * 0.012, 0.030], a: 0.017, b: 0.030, w: O, m: BOOTS },
        { at: [0.192, y - s * 0.014, 0.028], a: 0.005, b: 0.008, w: O, m: BOOTS },
      ], 12, 2, { axis: "x", square: 2.4 });
      tube([
        { at: [-0.074, y, 0.014], a: 0.008, b: 0.024, w: F, m: SOLE },
        { at: [-0.030, y, 0.014], a: 0.010, b: 0.033, w: F, m: SOLE },
        { at: [0.040, y, 0.014], a: 0.009, b: 0.034, w: F, m: SOLE },
        { at: [0.100, y - s * 0.002, 0.013], a: 0.010, b: 0.044, w: FT, m: SOLE },
        { at: [0.165, y - s * 0.010, 0.015], a: 0.009, b: 0.032, w: O, m: SOLE },
      ], 8, 1, { axis: "x", square: 4 });

      const U = { ["arm" + side]: 1 }, UC = { ["arm" + side]: 0.55, chest: 0.45 }, E = { ["arm" + side]: 0.5, ["fore" + side]: 0.5 };
      const W = { ["fore" + side]: 1 }, WH = { ["fore" + side]: 0.5, ["hand" + side]: 0.5 }, D = { ["hand" + side]: 1 }, x = s * SHOULDER;
      const elbow = 1.45 - UPPER, wrist = elbow - FORE;
      tube([
        { at: [0, x, 1.38], a: 0.054, b: 0.047, w: U, m: SLEEVE },
        { at: [0.007, x, 1.29], a: 0.054, b: 0.046, w: U, m: SLEEVE },
        { at: [0.004, x, 1.215], a: 0.047, b: 0.041, w: U, m: SLEEVE },
        { at: [0, x, elbow], a: 0.040, b: 0.039, w: E, m: SLEEVE },
        { at: [0.005, x, elbow - 0.055], a: 0.046, b: 0.041, w: W, m: SLEEVE },
        { at: [0.004, x, elbow - 0.12], a: 0.039, b: 0.034, w: W, m: SLEEVE },
        { at: [0.001, x, wrist + 0.035], a: 0.028, b: 0.022, w: W, m: SLEEVE },
        { at: [0, x, wrist], a: 0.027, b: 0.021, w: WH, m: SLEEVE },
      ], 12, 2, { caps: [false, false] });
      // Sleeve with the round of the shoulder
      tube([
        { at: [-0.010, x * 0.74, 1.474], a: 0.012, b: 0.012, w: C, m: SHIRT },
        { at: [-0.010, x * 0.82, 1.462], a: 0.050, b: 0.040, w: UC, m: SHIRT },
        { at: [-0.006, x * 0.93, 1.436], a: 0.066, b: 0.058, w: UC, m: SHIRT },
        { at: [0, x * 1.00, 1.39], a: 0.070, b: 0.062, w: U, m: SHIRT },
        { at: [0.002, x * 1.02, 1.31], a: 0.068, b: 0.060, w: U, m: SHIRT, wave: 0.012 },
        { at: [0.002, x * 1.03, 1.225], a: 0.070, b: 0.063, w: U, m: TRIM, wave: 0.03 },
        { at: [0.002, x * 1.03, 1.208], a: 0.069, b: 0.062, w: U, m: TRIM, wave: 0.03 },
        { at: [0.002, x * 1.02, 1.232], a: 0.057, b: 0.050, w: U, m: SHIRT },
      ], 16, 2, { caps: [true, false] });
      if (close) {
        // Palm, four fingers a little bent, each in three parts, and the thumb
        tube([
          { at: [0, x, wrist + 0.014], a: 0.025, b: 0.018, w: WH, m: GLOVES },
          { at: [0.002, x, wrist - 0.012], a: 0.031, b: 0.0165, w: D, m: GLOVES },
          { at: [0.004, x - s * 0.001, wrist - 0.045], a: 0.040, b: 0.0155, w: D, m: GLOVES },
          { at: [0.003, x - s * 0.003, wrist - 0.078], a: 0.040, b: 0.0130, w: D, m: GLOVES },
          { at: [0.002, x - s * 0.006, wrist - 0.090], a: 0.034, b: 0.0080, w: D, m: GLOVES },
        ], 12, 2, { square: 2.6 });
        [[0.0305, 0.062, 0.0085], [0.0110, 0.070, 0.0088], [-0.0085, 0.066, 0.0084], [-0.0270, 0.052, 0.0074]].forEach(([fx, long, thick], n) => {
          // How far each part goes down and in: they close more towards the little finger.
          const bend = 0.30 + 0.09 * n, at = [fx, x - s * 0.004, wrist - 0.080], rings_ = [{ at: [...at], a: thick, b: thick, w: D, m: GLOVES }];
          for (let part = 0, a = bend * 0.7; part < 3; part++, a += bend) {
            const go = long * [0.44, 0.31, 0.25][part];
            for (const half of [0.55, 1]) rings_.push({ at: [at[0] - 0.02 * fx * half, at[1] - s * Math.sin(a) * go * half, at[2] - Math.cos(a) * go * half], a: thick * [0.98, 0.90, half < 1 ? 0.84 : 0.55][part], b: thick * [0.98, 0.90, half < 1 ? 0.84 : 0.50][part], w: D, m: GLOVES });
            at[1] -= s * Math.sin(a) * go; at[2] -= Math.cos(a) * go;
          }
          tube(rings_, 8, 1);
        });
        tube([
          { at: [0.022, x, wrist - 0.014], a: 0.013, b: 0.012, w: D, m: GLOVES },
          { at: [0.041, x - s * 0.006, wrist - 0.036], a: 0.0125, b: 0.0115, w: D, m: GLOVES },
          { at: [0.050, x - s * 0.013, wrist - 0.060], a: 0.0100, b: 0.0095, w: D, m: GLOVES },
          { at: [0.050, x - s * 0.021, wrist - 0.080], a: 0.0090, b: 0.0080, w: D, m: GLOVES },
          { at: [0.048, x - s * 0.025, wrist - 0.089], a: 0.0045, b: 0.0040, w: D, m: GLOVES },
        ], 8, 2);
      } else {
      // Hand, the fingers a little bent, and the thumb
      tube([
        { at: [0, x, wrist + 0.012], a: 0.025, b: 0.018, w: WH, m: GLOVES },
        { at: [0.002, x, wrist - 0.03], a: 0.038, b: 0.016, w: D, m: GLOVES },
        { at: [0.004, x - s * 0.001, wrist - 0.075], a: 0.042, b: 0.016, w: D, m: GLOVES },
        { at: [0.003, x - s * 0.009, wrist - 0.104], a: 0.039, b: 0.017, w: D, m: GLOVES },
        { at: [0.001, x - s * 0.030, wrist - 0.124], a: 0.035, b: 0.018, w: D, m: GLOVES },
        { at: [-0.001, x - s * 0.046, wrist - 0.116], a: 0.029, b: 0.012, w: D, m: GLOVES },
        { at: [-0.001, x - s * 0.050, wrist - 0.104], a: 0.018, b: 0.006, w: D, m: GLOVES },
      ], 10, 2, { square: 2.5 });
      tube([
        { at: [0.026, x, wrist - 0.022], a: 0.012, b: 0.012, w: D, m: GLOVES },
        { at: [0.045, x - s * 0.010, wrist - 0.053], a: 0.011, b: 0.011, w: D, m: GLOVES },
        { at: [0.043, x - s * 0.026, wrist - 0.080], a: 0.009, b: 0.008, w: D, m: GLOVES },
      ], 6, 2);
      }
      // Ear
      tube([
        { at: [-0.006, s * 0.074, 1.650], a: 0.006, b: 0.004, w: H, m: SKIN },
        { at: [-0.008, s * 0.080, 1.668], a: 0.014, b: 0.007, w: H, m: SKIN },
        { at: [-0.010, s * 0.082, 1.692], a: 0.016, b: 0.008, w: H, m: SKIN },
        { at: [-0.008, s * 0.077, 1.706], a: 0.006, b: 0.004, w: H, m: SKIN },
      ], close ? 14 : 8, close ? 3 : 1, close ? { shape: ([ex, ey, ez]) => [ex, ey - s * 0.0045 * bump(ez, 1.6830, 0.0100) * bump(ex, -0.004, 0.0065) * (Math.abs(ey) > 0.081 ? 1 : 0), ez] } : {});
      if (close) {
        // The collar of the boot round the ankle, its tongue, and studs under the sole
        tube([
          { at: [-0.012, y, 0.074], a: 0.050, b: 0.038, w: F, m: BOOTS },
          { at: [-0.012, y, 0.092], a: 0.047, b: 0.0385, w: F, m: BOOTS },
          { at: [-0.012, y, 0.099], a: 0.044, b: 0.0375, w: F, m: BOOTS },
          { at: [-0.012, y, 0.094], a: 0.040, b: 0.0340, w: F, m: BOOTS },
        ], 12, 2, { caps: [false, false] });
        for (const [sx, sy] of [[-0.058, 0.017], [-0.058, -0.017], [0.075, 0.028], [0.075, -0.028], [0.125, 0.026], [0.125, -0.024], [0.160, 0.0]]) {
          tube([{ at: [sx, y + sy, 0.010], a: 0.0065, b: 0.0065, w: sx > 0.1 ? O : F, m: SOLE }, { at: [sx, y + sy, 0.000], a: 0.0045, b: 0.0045, w: sx > 0.1 ? O : F, m: SOLE }], 6, 1);
        }
      }
    }

    // Normals from the surface, pointing outwards.
    const normal = new Float32Array(pos.length);
    for (let i = 0; i < index.length; i += 3) {
      const [a, b, c] = [index[i] * 3, index[i + 1] * 3, index[i + 2] * 3];
      const u = [0, 1, 2].map((k) => pos[b + k] - pos[a + k]), v = [0, 1, 2].map((k) => pos[c + k] - pos[a + k]);
      const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
      for (const p of [a, b, c]) for (let k = 0; k < 3; k++) normal[p + k] += n[k];
    }
    return { pos: new Float32Array(pos), normal, bone: new Uint8Array(bone), weight: new Float32Array(weight), kind: new Uint8Array(kind),
             index: new Uint16Array(index) };
  }

  // What throws the shadows: the same man out of a few six-sided pieces, one for each bone. Shadows
  // are soft and there are four of each, so nobody sees the difference, and drawing takes less time.
  function castMesh() {
    const pos = [], normal = [], bone = [], index = [];
    const piece = (name, low, high, y, a1, b1, a2, b2, x = 0) => {
      const start = pos.length / 3;
      for (const [z, a, b] of [[low, a1, b1], [high, a2, b2]]) for (let k = 0; k < 6; k++) {
        const t = k * Math.PI / 3;
        pos.push(x + a * Math.cos(t), y + b * Math.sin(t), z); normal.push(0, 0, 1); bone.push(B[name], B[name]);
      }
      for (let k = 0; k < 6; k++) { const n = (k + 1) % 6; index.push(start + k, start + n, start + 6 + k, start + n, start + 6 + n, start + 6 + k); }
      for (let k = 1; k < 5; k++) index.push(start, start + k, start + k + 1, start + 6, start + 6 + k, start + 7 + k);
    };
    piece("pelvis", 0.78, 1.04, 0, 0.11, 0.17, 0.11, 0.17); piece("spine", 1.0, 1.22, 0, 0.11, 0.17, 0.12, 0.18);
    piece("chest", 1.18, 1.50, 0, 0.12, 0.18, 0.09, 0.16); piece("head", 1.50, 1.80, 0, 0.07, 0.06, 0.08, 0.07);
    for (const [side, s] of [["L", -1], ["R", 1]]) {
      const y = s * HIP, x = s * SHOULDER, elbow = 1.45 - UPPER, wrist = elbow - FORE;
      piece("thigh" + side, 0.50, 0.93, y, 0.06, 0.06, 0.10, 0.09); piece("shin" + side, 0.07, 0.54, y, 0.04, 0.04, 0.06, 0.06);
      piece("foot" + side, 0.0, 0.10, y, 0.11, 0.045, 0.06, 0.04, 0.03); piece("toe" + side, 0.0, 0.05, y, 0.08, 0.05, 0.06, 0.04, 0.12);
      piece("arm" + side, elbow - 0.02, 1.48, x, 0.045, 0.045, 0.06, 0.06); piece("fore" + side, wrist, elbow + 0.02, x, 0.028, 0.025, 0.042, 0.04);
      piece("hand" + side, wrist - 0.16, wrist, x, 0.03, 0.015, 0.03, 0.02);
    }
    return { pos: new Float32Array(pos), normal: new Float32Array(normal), bone: new Uint8Array(bone), index: new Uint16Array(index) };
  }

  const COLOURS = BONES.length * 3;       // after the bones, see BODY_V

  // ── Shaders ──────────────────────────────────────────────────────
  const COMMON = `#version 300 es
    precision highp float; precision highp int;`;
  const NOISE = `
    float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
    // Random numbers at whole places, smooth between them. The graphics card does the mixing: one look instead of four random numbers.
    uniform sampler2D uNoise;
    float noise(vec2 p) { vec2 i = floor(p), f = p - i; return textureLod(uNoise, (i + f * f * (3.0 - 2.0 * f) + 0.5) / 512.0, 0.0).r; }
    float fbm(vec2 p) { return 0.5 * noise(p) + 0.3 * noise(p * 2.1 + 7.0) + 0.2 * noise(p * 4.3 + 19.0); }`;
  // An evening match: white floodlights (uSun is the strongest of them), a dark sky, a little green from below.
  // Masts around the ground: where the light comes from, and its part of all light. The first is the strongest.
  const LAMPS = [[-0.55, 0.62, 0.80, 0.34], [0.78, 0.46, 0.86, 0.28], [-0.66, -0.62, 0.88, 0.20], [0.52, -0.76, 0.84, 0.18]]
    .map(([x, y, z, much]) => { const l = Math.hypot(x, y, z); return [x / l, y / l, z / l, much]; });
  const LIGHT = `
    uniform vec3 uSun; uniform vec3 uEye; uniform vec4 uLamp[4]; uniform mat4 uShade[4]; uniform int uMany;      // so many lamps throw shadows
    uniform highp sampler2DShadow uShadow; uniform float uSoft;
    const vec3 SUN = vec3(1.92, 1.94, 1.90), SKY = vec3(0.47, 0.50, 0.55), GRASS = vec3(0.13, 0.16, 0.09);
    // How much of lamp i arrives. The shadow map holds the view of each lamp in a quarter of its own.
    float lit(int i, vec3 p, float bias) {
      vec3 q = (uShade[i] * vec4(p, 1.0)).xyz;
      if (max(abs(q.x), abs(q.y)) > 0.97) return 1.0;
      vec3 at = vec3((q.xy * 0.5 + 0.5 + vec2(i & 1, i >> 1)) * 0.5, q.z * 0.5 + 0.5 - bias); float a = uSoft, b = 0.4 * uSoft;
      return 0.25 * (texture(uShadow, at + vec3(a, b, 0.0)) + texture(uShadow, at + vec3(-b, a, 0.0)) + texture(uShadow, at + vec3(-a, -b, 0.0)) + texture(uShadow, at + vec3(b, -a, 0.0)));
    }
    float lit(vec3 p, float bias) { return lit(0, p, bias); }
    // All lamps on a surface; day is what arrives of the strongest one.
    float lamps(vec3 n, float soft, float day) {
      float sum = 0.0;
      for (int i = 0; i < 4; i++) sum += uLamp[i].w * max(0.0, (dot(n, uLamp[i].xyz) + soft) / (1.0 + soft)) * (i == 0 ? day : 1.0);
      return 1.25 * sum;
    }
    // Colours that are worked out once and kept in a texture: dark ones need the finer steps.
    vec3 kept(vec3 c) { return c * c * 0.25; }
    vec3 paint(vec3 c) { return pow(c, vec3(2.2)); }
    vec3 show(vec3 c) { c *= 0.80; c = c * (2.51 * c + 0.03) / (c * (2.43 * c + 0.59) + 0.14); return pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2)); }
    vec3 haze(vec3 c, float far) { return mix(c, vec3(0.13, 0.16, 0.19), 0.40 * (1.0 - exp(-max(0.0, far - 60.0) / 260.0))); }`;

  // How high the hair begins: on the forehead, down to the ear, round it and down to the neck. `line` is that of the man.
  const HAIRLINE = `
    float hairline(vec3 p, float line) {
      float front = smoothstep(0.018, 0.062, p.x), back = smoothstep(-0.012, -0.038, p.x);
      float s = abs(p.y);
      return line + 0.044 * front - 0.030 * (1.0 - front) - 0.043 * back + front * (0.012 * smoothstep(0.018, 0.044, s) - 0.05 * max(0.0, s - 0.054));
    }`;

  const BODY_V = `${COMMON}
    layout(location = 0) in vec3 aPos; layout(location = 1) in vec3 aNormal; layout(location = 2) in uvec2 aBone;
    layout(location = 3) in vec2 aWeight; layout(location = 4) in uint aKind;
    uniform mat4 uView; uniform highp sampler2D uMen; uniform int uFirst; uniform float uTime;
    out vec3 vRest; out vec3 vRestN; out vec3 vPos; out vec3 vNormal; flat out uint vKind;
    flat out vec3 vColour; flat out vec3 vHair; flat out vec3 vSkin; flat out vec3 vInk; flat out vec4 vOwn;       // hairline, beard, place of his number in the picture
    ${HAIRLINE}
    // A row of the texture for each man: his bones, then a colour for each material and beside it something about him.
    vec4 his(int i) { return texelFetch(uMen, ivec2(i, uFirst + gl_InstanceID), 0); }
    void main() {
      vec4 hair = his(${COLOURS} + ${HAIR}), skin = his(${COLOURS} + ${SKIN}), ink = his(${COLOURS} + ${TRIM}), shirt = his(${COLOURS} + ${SHIRT});
      float uHair = hair.w, uHairline = skin.w, uSpeed = shirt.w; vec2 uBuild = vec2(his(${COLOURS} + ${BOOTS}).w, his(${COLOURS} + ${SLEEVE}).w);
      vColour = his(${COLOURS} + int(aKind)).rgb; vHair = hair.rgb; vSkin = skin.rgb; vInk = ink.rgb;
      vOwn = vec4(skin.w, his(${COLOURS} + ${SHORTS}).w, floor(mod(ink.w, 4.0)) / 4.0, floor(ink.w / 4.0) / 8.0);
      vec3 p = aPos, n = normalize(aNormal + 1e-9);
if (aKind == ${HAIR}u) {
        // Five cuts: cropped, brushed up in front, parted at the side, full and curly, short at the sides.
        float cut = his(${COLOURS} + ${GLOVES}).w, high = smoothstep(1.735, 1.785, p.z), over = p.z - hairline(p, uHairline), root = smoothstep(-0.004, 0.030, over);
        float much = uHair * (0.9 + 0.35 * sin(p.x * 160.0) * sin(p.y * 150.0 + p.z * 90.0));
        vec3 more = vec3(0.0);
        if (cut == 1.0) { much *= mix(0.55, 1.0, high); more.z = 0.020 * smoothstep(0.0, 0.075, p.x) * smoothstep(1.735, 1.765, p.z); more.x = 0.006 * smoothstep(0.04, 0.09, p.x) * high; }
        else if (cut == 2.0) { much *= mix(0.7, 1.15, high) * (1.0 - 0.75 * exp(-(p.y + 0.034) * (p.y + 0.034) * 27800.0) * high * smoothstep(-0.05, 0.02, p.x)); more.z = 0.011 * high * smoothstep(-0.034, 0.0, p.y); }
        else if (cut == 3.0) much *= 0.75 + 0.55 * smoothstep(1.69, 1.75, p.z) + 0.30 * sin(p.x * 210.0 + p.z * 60.0) * sin(p.y * 230.0) * sin(p.z * 190.0 + p.y * 40.0);
        else if (cut == 4.0) { much *= mix(0.25, 1.5, high); more.z = 0.006 * high * smoothstep(-0.06, 0.06, p.x); }
        p += (n * (0.0015 + much) + more) * root + n * 0.0008;
      }
      // Slender or strong: limbs and trunk are thinner or thicker, the shoulders further apart.
      if (aKind != ${HAIR}u && aKind != ${BOOTS}u && aKind != ${SOLE}u && aKind != ${GLOVES}u) p += n * uBuild.x * smoothstep(1.50, 1.40, aPos.z) * (abs(aPos.y) < 0.165 && aPos.z > 0.88 ? 1.7 : 1.0);
      if (aPos.z > 1.1 && aPos.z < 1.5 && (aBone.x == 2u || aBone.y == 2u)) p.y *= 1.0 + 5.4 * uBuild.y * smoothstep(1.1, 1.35, aPos.z);
      // Loose cloth moves with the speed.
      float hangs = aKind == ${SHORTS}u ? smoothstep(0.80, 0.63, aPos.z) : 0.0;
      if (aKind == ${SHIRT}u || aKind == ${SHORTS}u || aKind == ${TRIM}u) {
        float loose = aPos.z < 0.6 ? 0.0 : aKind == ${SHORTS}u ? smoothstep(0.85, 0.6, aPos.z) : abs(aPos.y) > 0.155 && aPos.z > 1.19 ? 0.9 * smoothstep(1.34, 1.21, aPos.z) : smoothstep(1.15, 0.92, aPos.z) * step(0.8, aPos.z);
        p += n * loose * (0.004 + 0.0022 * uSpeed) * max(-0.25, sin((uTime + his(${COLOURS} + ${SOCKS}).w) * (5.0 + uSpeed) + aPos.y * 22.0 + aPos.x * 17.0));   // never into the leg
        p.x -= loose * 0.0022 * uSpeed;
      }
      int a = int(aBone.x) * 3, b = int(aBone.y) * 3;
      vec4 r0 = his(a) * aWeight.x + his(b) * aWeight.y, r1 = his(a + 1) * aWeight.x + his(b + 1) * aWeight.y;
      vec4 r2 = his(a + 2) * aWeight.x + his(b + 2) * aWeight.y, h = vec4(p, 1.0);
      vPos = vec3(dot(r0, h), dot(r1, h), dot(r2, h));
      vNormal = vec3(dot(r0.xyz, n), dot(r1.xyz, n), dot(r2.xyz, n));
      // Under a lifted thigh the shorts hang away from it.
      vPos.z = max(vPos.z - 0.055 * hangs * max(0.0, -normalize(vNormal).z), 0.004);
      vRest = aPos; vRestN = n; vKind = aKind;
      gl_Position = uView * vec4(vPos, 1.0);
    }`;
  const BODY_F = `${COMMON}
    in vec3 vRest; in vec3 vRestN; in vec3 vPos; in vec3 vNormal; flat in uint vKind;
    flat in vec3 vColour; flat in vec3 vHair; flat in vec3 vSkin; flat in vec3 vInk; flat in vec4 vOwn; uniform sampler2D uPrint; uniform float uClose;
    out vec4 colour;
    ${NOISE}${LIGHT}${HAIRLINE}
    void main() {
      float uHairline = vOwn.x, uBeard = vOwn.y;
      vec3 base = vColour, n = normalize(vNormal), look = normalize(uEye - vPos);
      if (dot(n, look) < 0.0) n = -n;
      float gloss = 0.06, rough = 18.0, cloth = 0.0, soft = 0.0;
      if (vKind == ${SHIRT}u || vKind == ${SHORTS}u || vKind == ${TRIM}u) {
        cloth = 1.0;
        // Folds: across the waist and the seat, along the sleeves and legs.
        vec2 q = vec2(atan(vRest.y, vRest.x) * 2.2, vRest.z * 13.0 + 1.3 * sin(vRest.y * 14.0));
        float e = 0.05, f0 = fbm(q), fx = fbm(q + vec2(e, 0.0)) - f0, fz = fbm(q + vec2(0.0, e)) - f0;
        vec3 side = normalize(cross(n, vec3(0.0, 0.0, 1.0)) + 1e-4);
        float close = clamp(1.4 - length(uEye - vPos) / 90.0, 0.25, 1.0);
        n = normalize(n + close * (side * fx + cross(side, n) * fz) * 3.2);
        base *= 0.90 + 0.2 * f0;
        if (uClose > 0.5) {
          // Longer folds: from the armpits down to the hips, round the hem, and out from between the legs. Seams at the sides and the weave.
          float s = abs(vRest.y), body_ = step(0.88, vRest.z) * step(s, 0.21);
          float slant = vRest.z * 34.0 + s * 52.0 * sign(vRestN.x + 0.01) + 2.2 * noise(vRest.yz * 14.0), much = body_ * smoothstep(1.36, 1.22, vRest.z) * smoothstep(0.05, 0.13, s);
          float hem = body_ * smoothstep(1.05, 0.93, vRest.z), leg = vKind == ${SHORTS}u ? smoothstep(0.88, 0.76, vRest.z) : 0.0;
          float fold = 0.34 * much * sin(slant) + 0.26 * hem * sin(vRest.y * 74.0 + 2.0 * noise(vRest.yz * 20.0)) + 0.30 * leg * sin(vRest.z * 46.0 - s * 88.0 + 2.0 * noise(vRest.xz * 18.0));
          n = normalize(n + fold * normalize(side + vec3(0.0, 0.0, 0.55)));
          base *= 1.0 + 0.10 * fold;
          base *= 1.0 - 0.20 * body_ * smoothstep(0.0022, 0.0006, abs(vRest.x - 0.004)) * smoothstep(1.34, 1.30, vRest.z);
          base *= 0.975 + 0.05 * sin(vRest.z * 2600.0) * sin((vRest.y + vRest.x) * 2600.0);
          if (vRest.z < 0.950 && vKind == ${SHIRT}u) base *= 1.0 - 0.16 * smoothstep(0.0016, 0.0005, abs(vRest.z - 0.9140));
        }
      }
      if (vKind == ${SHIRT}u) {
        // Name and number on the back, the number small on the chest.
        bool back = vRestN.x < -0.15, trunk = abs(vRest.y) < 0.17 && vRest.z > 0.9;
        vec2 uv = back ? vec2(0.5 + vRest.y / 0.36, (1.47 - vRest.z) / 0.40) : vec2(0.5 - (vRest.y + 0.0) / 0.36, (1.47 - vRest.z) / 0.40);
        if (trunk && (back || vRestN.x > 0.3) && all(greaterThan(uv, vec2(0.01))) && all(lessThan(uv, vec2(0.99)))) {
          vec2 at = vOwn.zw + vec2((uv.x + (back ? 0.0 : 1.0)) * 0.5, uv.y) * vec2(0.25, 0.125);
          base = mix(base, vInk, texture(uPrint, at).r);
        }
      }
      if (vKind == ${SKIN}u) {
        soft = 0.35; gloss = 0.07; rough = 22.0;
        if (vRest.z > 1.555 && vRestN.x > -0.2) {
          vec3 hair = vHair;
          float s = abs(vRest.y), z = vRest.z;
          float brow = smoothstep(0.0045, 0.002, abs(z - 1.7055 + 6.0 * (s - 0.032) * (s - 0.032))) * step(0.014, s) * step(s, 0.050);
          base = mix(base, hair, 0.8 * brow);
          vec2 eye = vec2((s - 0.031) / 0.0125, (z - 1.6875 - 0.05 * (s - 0.031)) / 0.0050);
          float open = smoothstep(1.15, 0.85, length(eye));
          vec3 ball = mix(vec3(0.50, 0.48, 0.46), vec3(0.030, 0.020, 0.016), smoothstep(0.64, 0.46, length(vec2((s - 0.0305) / 0.0105, (z - 1.6880) / 0.0085))));
          // Eyes lie deep, under the brows and beside the nose.
          base *= 1.0 - 0.34 * smoothstep(1.0, 0.2, length(vec2((s - 0.029) / 0.024, (z - 1.6930) / 0.0145)));
          if (uClose > 0.5) {
            // White with a little shade under the lid, a brown ring, the pupil, a light in it, and the pink corner.
            float round_ = length(vec2(s - 0.0308, (z - 1.6880) * 1.08));
            ball = vec3(0.62, 0.59, 0.56) * (0.62 + 0.38 * smoothstep(1.6930, 1.6870, z));
            ball = mix(ball, vec3(0.42, 0.20, 0.16), smoothstep(0.0215, 0.0192, s));
            ball = mix(ball, mix(vec3(0.085, 0.045, 0.022), vec3(0.030, 0.018, 0.012), smoothstep(0.0040, 0.0054, round_)), smoothstep(0.0060, 0.0053, round_));
            ball = mix(ball, vec3(0.006), smoothstep(0.0027, 0.0021, round_));
            ball += 0.75 * smoothstep(0.0013, 0.0007, length(vec2(vRest.y - sign(vRest.y) * 0.0308 - 0.0016, z - 1.6900)));
          }
          base = mix(base, ball, open);
          base = mix(base, base * 0.22, smoothstep(0.0024, 0.0008, abs(z - 1.6920 + 22.0 * (s - 0.031) * (s - 0.031))) * step(abs(s - 0.031), 0.0135));
          base = mix(base, base * vec3(0.70, 0.44, 0.42), smoothstep(0.0062, 0.002, abs(z - 1.6190 - 2.0 * s * s)) * smoothstep(0.026, 0.018, s));
          base = mix(base, base * 0.45, smoothstep(0.0016, 0.0005, abs(z - 1.6195 - 1.5 * s * s)) * step(s, 0.022));
          base *= 1.0 - 0.16 * smoothstep(0.012, 0.0, abs(z - 1.6085)) * smoothstep(0.022, 0.008, s);
          if (uClose > 0.5) {
            // Nostrils, the crease beside the nose, a little red on cheeks, nose and ears, and skin that is not all one colour
            base *= 1.0 - 0.60 * smoothstep(0.0036, 0.0014, length(vec2(s - 0.0066, (z - 1.6405) * 1.3)));
            base *= 1.0 - 0.16 * smoothstep(0.0040, 0.0, abs(s - 0.0185 - 0.55 * (1.6440 - z))) * smoothstep(1.6460, 1.6400, z) * smoothstep(1.6220, 1.6300, z);
            base *= mix(vec3(1.0), vec3(1.05, 0.93, 0.91), 0.7 * smoothstep(0.022, 0.006, length(vec2(s - 0.044, z - 1.655))) + 0.6 * smoothstep(0.012, 0.004, length(vec2(s, z - 1.650))));
            base *= 0.955 + 0.09 * noise(vRest.yz * 330.0);
          }
        }
        if (uClose > 0.5 && abs(vRest.y) > 0.0755 && vRest.z > 1.648 && vRest.z < 1.708) base *= vec3(1.0, 0.90, 0.88) * (1.0 - 0.5 * smoothstep(0.0095, 0.004, length(vec2(vRest.x + 0.004, (vRest.z - 1.682) * 0.75))));
        // Beard: along the jaw, round the mouth and up to the ears.
        if (vRest.z < 1.665 && vRest.z > 1.555 && vRest.x > -0.015 && length(vRest.xy + vec2(0.008, 0.0)) > 0.0655) {
          float s = abs(vRest.y), jaw = smoothstep(0.012, -0.016, vRest.z - 1.612 - 0.85 * max(0.0, s - 0.022)), lip = smoothstep(0.0055, 0.003, abs(vRest.z - 1.6310)) * smoothstep(0.030, 0.022, s);
          base = mix(base, vHair, uBeard * max(jaw * smoothstep(0.0045, 0.0075, abs(vRest.z - 1.6195) + 0.35 * max(0.0, s - 0.018)), 0.8 * lip) * (0.75 + 0.5 * noise(vRest.yz * 700.0)));
        }
        // Short hair starts here, before the longer hair above it.
        float over = vRest.z - hairline(vRest, uHairline);
        if (vRest.z > 1.60) base = mix(base, vHair, 0.85 * smoothstep(-0.006, 0.010, over));
      }
      if (vKind == ${HAIR}u) {
        float over = vRest.z - hairline(vRest, uHairline);
        // It ends in strands, not in a line.
        if (over < 0.006 * noise(vRest.xy * 260.0) + uClose * 0.010 * noise(vec2(atan(vRest.y, vRest.x) * 46.0, 3.0)) * smoothstep(0.0, 0.05, vRest.x)) discard;
        // Shorn at the sides, so that the skin shows through
        base = mix(vSkin, base, clamp(0.55 + over / 0.035, 0.0, 1.0));
        if (uClose > 0.5) {
          // Strands run from the crown down, and forward on top of the head.
          float crown = smoothstep(1.745, 1.79, vRest.z), across = mix(atan(vRest.y, vRest.x + 0.03) * 0.09, vRest.y, crown), along = mix(vRest.z, vRest.x, crown);
          float fine = noise(vec2(across * 900.0, along * 45.0)) + 0.6 * noise(vec2(across * 2100.0, along * 80.0)) - 0.8, lock = noise(vec2(across * 210.0, along * 26.0)) - 0.5;
          n = normalize(n + 0.55 * fine * normalize(cross(n, vec3(0.05, 0.02, 1.0)) + 1e-3) + 0.5 * lock * normalize(cross(n, vec3(0.0, 0.1, 1.0)) + 1e-3));
          base *= 0.74 + 0.40 * (fine + 0.8) * 0.62 + 0.25 * lock; gloss = 0.030; rough = 9.0;
        } else n = normalize(n + 0.35 * (vec3(noise(vRest.yz * 420.0), noise(vRest.xz * 420.0), noise(vRest.xy * 420.0)) - 0.5));
        if (uClose < 0.5) { gloss = 0.05; rough = 10.0; }
      }
      if (vKind == ${SOCKS}u) base *= 0.93 + 0.07 * sin(vRest.z * 900.0) * clamp(1.0 - length(uEye - vPos) / 30.0, 0.0, 1.0);
      if (uClose > 0.5 && vKind == ${SOCKS}u) {
        // Knitted: ribs down the leg, wrinkles above the boot, and the edge of the pad under it.
        float round_ = atan(vRest.y - sign(vRest.y) * 0.095, vRest.x);
        base *= 0.93 + 0.10 * sin(round_ * 34.0);
        float low = smoothstep(0.17, 0.10, vRest.z);
        n = normalize(n + vec3(0.0, 0.0, 0.45 * low * sin(vRest.z * 330.0 + 1.6 * sin(round_ * 2.0))) + vec3(0.0, 0.0, -0.35 * smoothstep(0.007, 0.0, abs(vRest.z - 0.385)) * step(0.0, vRest.x)));
      }
      if (vKind == ${BOOTS}u) {
        gloss = 0.5; rough = 60.0;
        if (uClose > 0.5) {
          // Laces over the tongue, a seam round the toe, a darker heel, and leather instead of glass.
          float side = abs(vRest.y) - 0.095, top = smoothstep(0.050, 0.060, vRest.z);
          float row = abs(fract((vRest.x - 0.012 + 0.25 * abs(side)) * 78.0) - 0.5);
          float lace = smoothstep(0.30, 0.18, row) * smoothstep(0.0185, 0.0155, abs(side)) * step(0.008, vRest.x) * step(vRest.x, 0.084) * step(0.030, vRestN.z * 0.1 + vRest.z * 0.6);
          base = mix(base, mix(base * 0.35 + 0.02, vec3(0.62), step(dot(base, vec3(0.333)), 0.2)), lace);
          base *= 1.0 - 0.45 * smoothstep(0.0022, 0.0008, abs(vRest.x - 0.128 + 9.0 * side * side));
          base *= 1.0 - 0.35 * smoothstep(-0.046, -0.050, vRest.x) - 0.25 * top;
          gloss = 0.26; rough = 34.0;
        }
      }
      // Darker where body parts meet: under the arms, between the legs, under the chin.
      float shade = 1.0;
      if (vKind == ${SHIRT}u) shade *= 1.0 - 0.22 * smoothstep(0.05, 0.0, abs(abs(vRest.y) - 0.175)) * smoothstep(1.43, 1.36, vRest.z) * smoothstep(1.05, 1.2, vRest.z);
      if (vRest.z < 0.86 && vRest.z > 0.45) shade *= 0.80 + 0.20 * smoothstep(0.0, 0.06, abs(vRest.y));
      if (vKind == ${SHORTS}u) shade *= 1.0 - 0.30 * smoothstep(0.88, 0.92, vRest.z);        // under the shirt
      if (vKind == ${SKIN}u && vRest.z > 1.47) shade *= 1.0 - 0.28 * smoothstep(1.47, 1.55, vRest.z) * (1.0 - smoothstep(1.575, 1.615, vRest.z));
      if (vKind == ${SKIN}u && vRest.z > 0.55 && vRest.z < 0.82) shade *= 1.0 - 0.5 * smoothstep(0.605, 0.645, vRest.z);
      float day = lit(vPos + n * 0.02, 0.0012), direct = lamps(n, soft, day);
      vec3 around = mix(GRASS, SKY, 0.5 + 0.5 * n.z) * (0.75 + 0.25 * clamp(vPos.z, 0.0, 1.0));
      vec3 half_ = normalize(uSun + look);
      float edge = pow(1.0 - max(0.0, dot(n, look)), 3.0);
      vec3 c = base * (SUN * direct * vec3(1.0, mix(1.0, 0.93, soft), mix(1.0, 0.86, soft)) + around) * shade;
      c += SUN * day * gloss * pow(max(0.0, dot(n, half_)), rough) + SKY * edge * (0.10 + 0.12 * cloth) * shade;
      colour = vec4(show(haze(c, length(uEye - vPos))), 1.0);
    }`;
  // Shadows: everything is drawn once for each lamp, into the quarter of the map that belongs to it.
  const cast = (more, at) => `${COMMON} layout(location = 0) in vec3 aPos; uniform mat4 uShade[4]; uniform int uMany; out vec2 vIn; ${more}
    void main() { int lamp = gl_InstanceID % uMany; vec4 q = uShade[lamp] * vec4(${at}, 1.0); vIn = q.xy;
      gl_Position = vec4(q.xy * 0.5 + vec2(lamp & 1, lamp >> 1) - 0.5, q.z, 1.0); }`;
  const CAST_F = `${COMMON} in vec2 vIn; void main() { if (max(abs(vIn.x), abs(vIn.y)) > 0.995) discard; }`;
  const BODY_CAST_V = cast(`layout(location = 2) in uvec2 aBone; uniform highp sampler2D uMen;
    vec4 his(int i) { return texelFetch(uMen, ivec2(i, gl_InstanceID / uMany), 0); }
    vec3 moved() { int a = int(aBone.x) * 3; vec4 h = vec4(aPos, 1.0); return vec3(dot(his(a), h), dot(his(a + 1), h), dot(his(a + 2), h)); }`, "moved()");
  // The grass that a shadow can reach: only there it is worth looking one up.
  const MARK_V = `${COMMON} layout(location = 0) in vec2 aPos; uniform mat4 uView; void main() { gl_Position = uView * vec4(aPos, 0.0, 1.0); }`;
  const MARK_F = `${COMMON} out vec4 colour; void main() { colour = vec4(0.0); }`;
  const THING_CAST_V = cast("", "aPos"), BALL_CAST_V = cast("uniform vec3 uAt; uniform float uSize;", "uAt + aPos * uSize");

  // Where a boot or the ball is close to the grass no lamp reaches: [x, y, radius, how dark] for each spot.
  const SPOTS = 96;
  const SPOT_V = `${COMMON} uniform mat4 uView; uniform vec4 uSpot[${SPOTS}]; out vec2 vAt; flat out float vDark;
    void main() { vec4 s = uSpot[gl_InstanceID]; vAt = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.0 - 1.0; vDark = s.w;
      gl_Position = uView * vec4(s.xy + vAt * s.z, 0.012, 1.0); }`;
  const SPOT_F = `${COMMON} in vec2 vAt; flat in float vDark; out vec4 colour;
    void main() { float a = max(0.0, 1.0 - dot(vAt, vAt)); colour = vec4(0.0, 0.0, 0.0, vDark * a * a); }`;

  // Flat and simple things: corners with a position, a normal, a place on the surface and a material.
  const THING_V = `${COMMON}
    layout(location = 0) in vec3 aPos; layout(location = 1) in vec3 aNormal; layout(location = 2) in vec3 aAt;
    uniform mat4 uView; uniform float uTall; out vec3 vPos; out vec3 vNormal; out vec3 vAt;
    // A row of people (kind 8) needs more room when they stand up.
    void main() { vPos = aPos; vNormal = aNormal; vAt = aAt; if (aAt.z > 7.5) vPos.z += fract(aAt.y * 0.5) * 2.0 * uTall; gl_Position = uView * vec4(vPos, 1.0); }`;

  // The colour of the grass, for the pitch and AROUND metres on each side of it. It is the same in every picture, so it is
  // worked out once: strips, large dull and fresh areas, worn places, the strip of artificial grass and the floor.
  const AROUND = 7.5;
  const ONCE_V = `${COMMON} out vec2 vAt; void main() { vAt = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.0; gl_Position = vec4(vAt * 2.0 - 1.0, 0.0, 1.0); }`;
  const GROUND_F = `${COMMON} in vec2 vAt; out vec4 colour; uniform vec4 uField; ${NOISE}
    float box(vec2 p, vec2 at, vec2 half_) { vec2 q = abs(p - at) - half_; return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0); }
    void main() {
      vec2 size = uField.xy, p = vAt * (size + ${(2 * AROUND).toFixed(1)}) - ${AROUND.toFixed(1)}; float k = uField.w, edge = box(p, size * 0.5, size * 0.5);
      float saw = abs(fract(p.x / size.x * 9.0) - 0.5) * 2.0, way = smoothstep(0.48, 0.52, saw) * 2.0 - 1.0;
      vec3 grass = mix(vec3(0.044, 0.075, 0.024), vec3(0.050, 0.084, 0.027), 0.5 + 0.5 * way);
      float area = fbm(p * 0.16 + 3.0) - 0.5, patch_ = fbm(p * 0.9) - 0.5;
      grass *= 1.0 + 0.34 * area + 0.20 * patch_;
      grass = mix(grass, grass * vec3(1.30, 1.06, 0.95), clamp(0.5 + 2.2 * area + 1.5 * patch_, 0.0, 1.0) * 0.55);
      // Worn in front of the goals and in the middle
      float g = min(length((p - vec2(3.5, size.y * 0.5)) / vec2(3.0, 4.5)), length((p - vec2(size.x - 3.5, size.y * 0.5)) / vec2(3.0, 4.5)));
      float middle = length(p - size * 0.5) / 2.5, spot_ = length((vec2(min(p.x, size.x - p.x), p.y) - vec2(11.0 * k, size.y * 0.5)) / vec2(3.0, 6.0));
      if (min(min(g / 1.3, middle), spot_ / 1.1) < 1.0) {
        float worn = max(smoothstep(1.3, 0.3, g), 0.35 * smoothstep(1.0, 0.2, middle)) * (0.25 + 0.75 * smoothstep(0.30, 0.70, fbm(p * 1.7)));
        worn = max(worn, 0.30 * smoothstep(1.1, 0.2, spot_) * smoothstep(0.45, 0.75, fbm(p * 1.3 + 5.0)));
        grass = mix(grass, vec3(0.125, 0.115, 0.054), 0.50 * worn);
      }
      if (edge > 0.0) grass = mix(grass, vec3(0.040, 0.078, 0.022) * (0.9 + 0.2 * fbm(p)), 0.7);
      // Around it a strip of artificial grass, then the dark floor in front of the stands
      if (edge > 3.4 * max(0.5, k)) grass = mix(vec3(0.030, 0.056, 0.026), vec3(0.022, 0.025, 0.028), smoothstep(7.0, 7.2, edge)) * (0.9 + 0.2 * noise(p * 9.0));
      colour = vec4(sqrt(grass * 4.0), 1.0);
    }`;

  const PITCH_F = `${COMMON}
    in vec3 vPos; in vec3 vNormal; in vec3 vAt; out vec4 colour;
    uniform vec4 uField;         // length, width, goal width, size of the markings
    uniform sampler2D uBoards; uniform sampler2D uGround; uniform float uTime;
    // Light of the boards on the grass in front of them: far metres away, along as they are read.
    vec3 glow(float far, float along) {
      return far > 7.2 || far < 0.0 ? vec3(0.0) : pow(textureLod(uBoards, vec2(fract(along / 24.0 + uTime * 0.012), 0.5), 6.0).rgb, vec3(2.2)) * exp(-far / 1.5);
    }
    ${NOISE}${LIGHT}
    // A line far away is drawn a little wider than a point of the picture, and fainter: thinner ones break into dashes.
    float line(float d, float wide) { float f = max(fwidth(d), 1e-4), w = max(wide, 0.7 * f); return clamp((w - abs(d)) / f + 0.5, 0.0, 1.0) * min(1.0, wide / w * 0.6 + 0.4); }
    float box(vec2 p, vec2 at, vec2 half_) { vec2 q = abs(p - at) - half_; return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0); }
    void main() {
      vec2 p = vPos.xy, size = uField.xy; float k = uField.w, away = length(uEye - vPos);
      bool inside = p.x > -0.06 && p.y > -0.06 && p.x < size.x + 0.06 && p.y < size.y + 0.06;
      float edge = box(p, size * 0.5, size * 0.5);
      // Mown in strips: the blades lean away in one and towards the eye in the next.
      float wide = size.x / 18.0, strip = floor(p.x / wide), soft = clamp(fwidth(p.x) / wide, 0.02, 0.5);
      float saw = abs(fract(p.x / wide / 2.0) - 0.5) * 2.0, way = smoothstep(0.5 - soft, 0.5 + soft, saw) * 2.0 - 1.0;
      float across = floor(p.y / (size.y / 12.0));
      vec3 look = normalize(uEye - vPos);
      float sheen = way * (0.020 + 0.030 * abs(look.x)) + 0.010 * (mod(across, 2.0) * 2.0 - 1.0);
      // The colour of the grass comes from a texture, see GROUND_F; what is too fine for it is put in here:
      // tufts, and blades close up. What is finer than a point of the picture is left out.
      float dot_ = max(fwidth(p.x), fwidth(p.y)), tuft = clamp(1.2 - dot_ / 0.16, 0.0, 1.0), blade = clamp(1.2 - dot_ / 0.035, 0.0, 1.0);
      vec3 grass = kept(texture(uGround, (p + ${AROUND.toFixed(1)}) / (size + ${(2 * AROUND).toFixed(1)})).rgb);
      if (edge > ${(AROUND - 0.1).toFixed(1)}) grass = vec3(0.022, 0.025, 0.028);
      else if (edge < 3.4 * max(0.5, k)) {
        grass *= 1.0 + sheen;
        if (tuft > 0.0) grass *= 1.0 + tuft * (0.10 * (noise(p * vec2(5.3, 4.1)) - 0.5) + 0.17 * (noise(vec2(p.x + 0.4 * p.y, p.y - 0.4 * p.x) * 11.0) - 0.5));
        if (blade > 0.0) grass *= 1.0 + blade * (0.45 * (noise(p * vec2(38.0, 30.0)) - 0.5) + 0.45 * (noise(p * vec2(140.0, 90.0)) - 0.5));
      }
      if (inside) {
        vec2 q = vec2(min(p.x, size.x - p.x), p.y - size.y * 0.5); float half_ = uField.z * 0.5, w = 0.06, m = 0.0;
        m = max(m, line(edge + 0.06, w));
        m = max(m, line(p.x - size.x * 0.5, w));
        m = max(m, line(length(p - size * 0.5) - 9.15 * k, w));
        m = max(m, clamp((0.14 - length(p - size * 0.5)) / fwidth(p.y) + 0.5, 0.0, 1.0));
        for (int i = 0; i < 2; i++) { float d = i == 0 ? 5.5 : 16.5; m = max(m, line(box(q, vec2(0.0), vec2(d * k, half_ + d * k)), w)); }
        float spot = length(q - vec2(11.0 * k, 0.0));
        m = max(m, clamp((0.13 - spot) / fwidth(p.y) + 0.5, 0.0, 1.0));
        if (q.x > 16.5 * k) m = max(m, line(spot - 9.15 * k, w));
        m = max(m, line(length(vec2(q.x, min(p.y, size.y - p.y))) - 1.0 * k, w));
        grass = mix(grass, vec3(0.70, 0.73, 0.69), 0.90 * m);
      }
      float day = 1.0;
      if (uMany == 1) day = 0.45 + 0.55 * lit(0, vPos, 0.0003);
      else if (uMany > 1) { day = 0.0; for (int i = 0; i < 4; i++) day += uLamp[i].w * lit(i, vPos, 0.0003); }
      vec3 c = grass * (SUN * 0.92 * day + SKY * 0.35);
      c += grass * SUN * day * 0.18 * pow(max(0.0, dot(normalize(vec3(look.xy, look.z * 0.6)), normalize(vec3(-uSun.xy, uSun.z * 0.6)))), 6.0);
      float m_ = 5.2 * max(0.6, k);
      // The boards that the camera looks over are not drawn, so they do not shine either.
      vec4 seen = step(vec4(-uEye.y, uEye.y - size.y, -uEye.x, uEye.x - size.x), vec4(4.0));
      seen.x *= step(4.6 * max(0.6, k), abs(abs(p.x - size.x * 0.5) - 0.14 * size.x));        // the dugouts have none
      if (edge > -2.0) c += (grass + 0.012) * 2.6 * (seen.x * glow(p.y + m_, p.x + m_) + seen.y * glow(size.y + m_ - p.y, size.x + m_ - p.x)
        + seen.z * glow(p.x + m_, size.y + m_ - p.y) + seen.w * glow(size.x + m_ - p.x, p.y + m_));
      colour = vec4(show(haze(c, away)), 1.0);
    }`;

  // Who sits on which seat does not change either: one point of a texture for each. [four random numbers], [what he wears, a seat
  // that is taken], [how he looks from far away, a fan of the away team]. SEATS across, 64 rows for each side.
  const SEATS = 512;
  const SEATS_F = `${COMMON} layout(location = 0) out vec4 seats; layout(location = 1) out vec4 wears; layout(location = 2) out vec4 far;
    uniform vec3 uHome; uniform vec3 uAway; uniform float uLong; ${NOISE}
    vec3 paint(vec3 c) { return pow(c, vec3(2.2)); }
    void main() {
      vec2 cell = floor(gl_FragCoord.xy) - vec2(${SEATS / 4}.0, 0.0); float row = cell.y, side = floor(row / 64.0);
        float id = hash(cell), id2 = hash(cell + 31.7), id3 = hash(cell + 77.1), id4 = hash(cell + 9.0), pick = hash(cell + 53.3);
        // The fans of the away team have the corner at the far right.
        float block = (floor(cell.x * 0.52 / 14.0) + 0.5) * 14.0; bool guests = side < 0.5 ? block > uLong - 26.0 : side > 2.5 && block < 26.0;
        float group = noise(cell * vec2(0.10, 0.22)), share = guests ? 0.42 : 0.06 + 0.36 * group * group;
        vec3 fans = guests ? paint(uAway) : paint(uHome); float much = dot(fans, vec3(0.3, 0.6, 0.1)); fans = mix(vec3(much), fans, 0.70) * 0.32 / (1.0 + 1.3 * much);
        vec3 dark = mix(vec3(0.016, 0.018, 0.024), vec3(0.060, 0.058, 0.062), id2 * id2) * mix(vec3(1.15, 1.0, 0.85), vec3(0.85, 1.0, 1.35), id3);
        vec3 wear = pick < share ? fans * (0.6 + 0.6 * id2) : pick < 0.84 ? dark : pick < 0.93 ? vec3(0.13 + 0.10 * id2) : pick < 0.955 ? vec3(0.24, 0.24, 0.25) : 0.09 + 0.10 * vec3(id2, id3, id4);
        vec3 mean = (mix(vec3(0.050, 0.047, 0.050), fans, 0.8 * share) + 0.010) * (0.55 + 0.45 * id + 0.45 * noise(cell * 0.31));
        bool empty = id3 > 0.95 - 0.10 * hash(vec2(floor(cell.x / 9.0), floor(row / 7.0)));
        seats = vec4(id, id2, id3, id4); wears = vec4(sqrt(wear * 4.0), empty ? 0.0 : 1.0); far = vec4(sqrt(mean * 4.0), guests ? 1.0 : 0.0);
    }`;

  // Floor of the stands (kind 0), concrete (1), roof (2), boards (3), posts (4), net (5), flags (6), people and dugouts beside the pitch (7), rows of the crowd (8)
  const THING_F = `${COMMON}
    in vec3 vPos; in vec3 vNormal; in vec3 vAt; out vec4 colour;
    uniform float uTime; uniform vec3 uHome; uniform vec3 uAway; uniform sampler2D uBoards;
    uniform vec4 uJoy; uniform float uTall; uniform float uPlain;      // how much the fans of each team are on their feet, and where it happened; 1: a simpler crowd, see below
    uniform sampler2D uSeats; uniform sampler2D uWear; uniform sampler2D uFar; uniform vec3 uSeat;
    ${NOISE}${LIGHT}
    void main() {
      vec3 n = normalize(vNormal), c = vec3(0.3); float away = length(uEye - vPos), day = 1.0, alpha = 1.0; int kind = int(vAt.z + 0.5);
      if (kind == 0 || kind == 8) {
        // Every row is a strip that stands upright: people of half a metre, most seats taken. They do not sit in a grid: each is
        // a little aside, taller or smaller. On a cold evening most wear something dark, the colours of a club come in groups.
        // Rows are numbered from 0 to 50, and 64 more for each side of the ground.
        float row = kind == 8 ? floor(vAt.y * 0.5) : floor(vAt.y / 0.80), side = floor(row / 64.0), deep = mod(row, 64.0);
        float h = fract(vAt.y * 0.5) * 2.0 * (1.22 + uTall), stairs = step(0.972, fract(vAt.x / 14.0 + 0.014));
        if (kind == 8 && stairs > 0.5) discard;
        float q = vAt.x / 0.52 + 0.7 * hash(vec2(row, 5.0)); vec2 cell = vec2(floor(q), row);
        vec4 ids = texelFetch(uSeats, ivec2(cell) + ivec2(${SEATS / 4}, 0), 0), far = texelFetch(uFar, ivec2(cell) + ivec2(${SEATS / 4}, 0), 0);
        float id = ids.x, id2 = ids.y, id3 = ids.z, id4 = ids.w;
        float blur = clamp(fwidth(vAt.x) / 0.52 * 1.3 - 0.35, 0.0, 1.0);
        vec3 mean = kept(far.rgb);
        // On their feet: first those near the place where it happened, then nearly everybody.
        float joy = far.w > 0.5 ? uJoy.y : uJoy.x, hop = 0.0, up = 0.0;
        if (joy > 0.002) {
          up = smoothstep(0.0, 0.22, joy * (0.62 + 0.55 * exp(-distance(vPos.xy, uJoy.zw) / 40.0)) * 1.15 - id);
          hop = up * (0.50 + 0.17 * abs(sin(uTime * (6.0 + 2.0 * id3) + id * 6.0)));
        }
        if (kind == 0) c = mix(mean * 0.55, vec3(0.055, 0.056, 0.060), stairs);
        else {
          // From far away single people melt into a restless dark surface.
          c = mean; alpha = smoothstep(0.1, -0.1, h - 0.88 - 0.28 * id - 0.55 * hop);
          if (blur < 1.0 && uPlain > 0.5) {
            // For slow machines: the same people on the same seats in the same clothes, each a box with shoulders and a round
            // head, who sit still and have no arms. Nobody sees when the picture goes from one to the other.
            vec4 worn = texelFetch(uWear, ivec2(cell) + ivec2(${SEATS / 4}, 0), 0); vec3 wear = kept(worn.rgb);
            vec2 r = vec2((fract(q) - 0.5 - 0.22 * (id2 - 0.5)) * 0.52, h / (0.93 + 0.14 * id2) - hop), top = r - vec2(0.03 * (id - 0.5), 1.10);
            float soft = max(fwidth(h), 0.012), back = step(h, 0.76);
            float body = worn.w * clamp((0.20 - 0.25 * max(0.0, r.y - 0.70) - abs(r.x)) / soft + 0.5, 0.0, 1.0) * step(r.y, 0.97);
            float head = worn.w * clamp((0.0115 - dot(top, top)) / (0.22 * soft) + 0.5, 0.0, 1.0);
            vec3 one = mix(uSeat * (0.5 + 0.6 * h), wear * (0.55 + 0.55 * min(r.y, 1.0)), body);
            one = mix(one, mix(vec3(0.24, 0.145, 0.10), vec3(0.075, 0.042, 0.028), step(0.72, id4)) * (r.y > 1.14 ? 0.35 : 1.0), head);
            alpha = mix(max(max(back, body), head), alpha, blur); c = mix(one, mean, blur);
          } else if (blur < 1.0) {
            vec4 worn = texelFetch(uWear, ivec2(cell) + ivec2(${SEATS / 4}, 0), 0);
            vec3 wear = kept(worn.rgb), skin = mix(vec3(0.24, 0.145, 0.10), vec3(0.075, 0.042, 0.028), step(0.72, id4));
            float tall = 0.93 + 0.14 * id2; vec2 r = vec2((fract(q) - 0.5 - 0.22 * (id2 - 0.5)) * 0.52 - 0.02 * sin(uTime * (0.6 + id4) + id * 20.0), h / tall - hop);
            float soft = max(fwidth(h), 0.012), back = smoothstep(0.76 + soft, 0.76 - soft, h), body = 0.0, head = 0.0, arms = 0.0;
            if (worn.w > 0.5) {
              body = smoothstep(soft, -soft, length(max(abs(r - vec2(0.0, 0.62)) - vec2(0.135 - 0.10 * max(0.0, r.y - 0.80), 0.28), 0.0)) - 0.08);
              head = smoothstep(soft, -soft, length((r - vec2(0.03 * (id - 0.5), 1.10)) * vec2(1.12, 0.92)) - 0.105);
              // Both arms up, and they wave.
              if (up > 0.0 && id2 < 0.62 && r.y > 0.80 && r.y < 1.45) {
                float wave = 0.10 * sin(uTime * 5.0 + id * 9.0), rise = clamp(r.y - 0.86, 0.0, 0.62);
                arms = up * smoothstep(soft, -soft, abs(abs(r.x - wave * rise * 2.0) - 0.17 - 0.10 * rise) - 0.035);
              }
            }
            vec3 one = mix(uSeat * (0.5 + 0.6 * h), wear * (0.55 + 0.55 * min(r.y, 1.0)), max(body, up * step(abs(r.x), 0.17) * step(r.y, 0.6)));
            one = mix(one, mix(wear, skin, step(1.12, r.y + 0.3 * id4)), arms);
            one = mix(one, mix(skin, vec3(0.022, 0.016, 0.013) * (1.0 + 4.0 * step(0.8, id2)), step(1.12 + 0.05 * id, r.y)), head);
            alpha = mix(max(max(back, body), max(head, arms)), alpha, blur); c = mix(one, mean, blur);
          }
          if (alpha < 0.35) discard;
        }
        // The lamps are meant for the pitch: the first rows get some of it, the upper ones hardly any.
        c *= SUN * (0.09 + 0.34 * smoothstep(20.0, 1.0, deep)) + SKY * 0.38;
      } else if (kind == 1 || kind == 2) {
        c = (kind == 1 ? vec3(0.055, 0.060, 0.070) : vec3(0.10, 0.11, 0.12)) * (0.9 + 0.2 * noise(vAt.xy * 0.7));
        c *= SUN * 0.5 * max(0.0, dot(n, uSun)) + SKY * (0.45 + 0.35 * n.z);
      } else if (kind == 3) {
        vec3 text = texture(uBoards, vec2(fract(vAt.x / 24.0 + uTime * 0.012), vAt.y)).rgb;
        c = paint(text) * 1.5 + 0.02;
      } else if (kind == 4) {
        float s = 0.35 + 0.65 * max(0.0, dot(n, uSun)); c = vec3(0.86) * (SUN * 0.5 * s + SKY * 0.7);
      } else if (kind == 5) {
        vec2 q = vAt.xy / 0.13, f = fwidth(q), d = abs(fract(q) - 0.5);
        vec2 thread = clamp((d - 0.5 + 0.075) / f + 0.5, 0.0, 1.0) * min(vec2(1.0), 0.16 / f + 0.12);
        alpha = max(thread.x, thread.y) * mix(0.5, 0.85, smoothstep(9.0, 28.0, away)); c = vec3(1.25);      // looked through from close by
      } else if (kind == 7) {
        // One colour for each piece: red, green and blue in 64 steps each, or a team's when negative
        int whole = int(vAt.x + 0.5); vec3 own = vec3(whole >> 12, (whole >> 6) & 63, whole & 63) / 63.0;
        c = vAt.x < -1.5 ? paint(uAway) * 0.45 : vAt.x < -0.5 ? paint(uHome) * 0.45 : own * own;
        c *= SUN * 0.75 * lamps(n, 0.3, 1.0) + SKY * (0.35 + 0.25 * n.z);
      } else {
        c = mix(vec3(0.75, 0.55, 0.02), vec3(0.75, 0.05, 0.03), step(0.5, vAt.x)) * (SUN * 0.5 + SKY * 0.7);
      }
      c = show(haze(c, away));
      colour = vec4(kind == 8 ? c : c * alpha, alpha);
    }`;

  const SKY_V = `${COMMON} out vec2 vAt; void main() { vAt = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 4.0 - 1.0; gl_Position = vec4(vAt, 0.9999, 1.0); }`;
  const SKY_F = `${COMMON} in vec2 vAt; out vec4 colour; uniform vec3 uF, uRight, uUp; uniform vec3 uLens; ${NOISE}
    void main() {
      vec3 ray = normalize(uF + uRight * (vAt.x / uLens.x) + uUp * ((vAt.y - uLens.z) / uLens.y));
      vec3 c = mix(vec3(0.17, 0.21, 0.29), vec3(0.035, 0.055, 0.11), smoothstep(0.0, 0.55, ray.z));
      vec2 q = ray.xy / max(0.06, ray.z + 0.08); float cloud = smoothstep(0.52, 0.78, fbm(q * 0.9)) * smoothstep(0.0, 0.15, ray.z);
      colour = vec4(mix(c, vec3(0.16, 0.18, 0.23), 0.5 * cloud), 1.0);
    }`;

  const BALL_V = `${COMMON} layout(location = 0) in vec3 aPos; uniform mat4 uView; uniform vec3 uAt; uniform float uSize; uniform mat3 uTurn;
    out vec3 vPos; out vec3 vNormal; out vec3 vSkin;
    void main() { vNormal = aPos; vSkin = uTurn * aPos; vPos = uAt + aPos * uSize; gl_Position = uView * vec4(vPos, 1.0); }`;
  const BALL_F = `${COMMON} in vec3 vPos; in vec3 vNormal; in vec3 vSkin; out vec4 colour; ${LIGHT}
    void main() {
      vec3 n = normalize(vNormal), s = abs(normalize(vSkin)), look = normalize(uEye - vPos);
      // Twelve dark patches where the corners of an icosahedron are
      float g = max(max(dot(s, vec3(0.0, 0.5257, 0.8507)), dot(s, vec3(0.8507, 0.0, 0.5257))), dot(s, vec3(0.5257, 0.8507, 0.0)));
      float f = max(fwidth(g), 1e-4), dark = clamp((g - 0.948) / f + 0.5, 0.0, 1.0);
      vec3 base = mix(vec3(0.88), vec3(0.03, 0.035, 0.05), dark);
      vec3 c = base * (SUN * lamps(n, 0.0, 1.0) + mix(GRASS, SKY, 0.5 + 0.5 * n.z)) + SUN * 0.10 * pow(max(0.0, dot(n, normalize(uSun + look))), 40.0);
      colour = vec4(show(haze(c, length(uEye - vPos))), 1.0);
    }`;

  // ── Drawing ──────────────────────────────────────────────────────
  function create() {
    const canvas = document.createElement("canvas");
    let gl = null, ready = null;
    canvas.addEventListener("webglcontextlost", (e) => { e.preventDefault(); ready = building = null; });
    canvas.addEventListener("webglcontextrestored", () => { ready = building = null; });
    const roll = { at: null, turn: [1, 0, 0, 0, 1, 0, 0, 0, 1] };
    let printed = "", boarded = "", built = "", seated = "";
    const joy = [0, 0, 0, 0];      // home fans, away fans, and where it happened

    // Which texture is where
    const UNITS = { uShadow: 0, uPrint: 1, uBoards: 2, uMen: 3, uNoise: 4, uGround: 5, uSeats: 6, uWear: 7, uFar: 8 };

    const SOURCES = {
      body: [BODY_V, BODY_F], bodyDepth: [BODY_CAST_V, CAST_F], pitch: [THING_V, PITCH_F], thing: [THING_V, THING_F], thingDepth: [THING_CAST_V, CAST_F],
      sky: [SKY_V, SKY_F], ball: [BALL_V, BALL_F], ballDepth: [BALL_CAST_V, CAST_F], spot: [SPOT_V, SPOT_F], mark: [MARK_V, MARK_F],
      groundOnce: [ONCE_V, GROUND_F], seatsOnce: [ONCE_V, SEATS_F],
    };
    let building = null;

    // Hands all programs to the driver and does not ask for them yet: it builds them side by side while the page goes on.
    function warm() {
      if (building || ready) return;
      gl = gl || canvas.getContext("webgl2", { antialias: true, alpha: false, stencil: true, powerPreference: "high-performance" });
      if (!gl || gl.isContextLost()) return;
      building = Object.entries(SOURCES).map(([name, sources]) => {
        const made = gl.createProgram(), shaders = sources.map((source, i) => {
          const shader = gl.createShader(i ? gl.FRAGMENT_SHADER : gl.VERTEX_SHADER);
          gl.shaderSource(shader, source); gl.compileShader(shader); gl.attachShader(made, shader);
          return shader;
        });
        gl.linkProgram(made);
        return { name, made, shaders };
      });
    }

    function program({ made, shaders }) {
      if (!gl.getProgramParameter(made, gl.LINK_STATUS) && !gl.isContextLost()) {
        throw new Error(shaders.map((shader) => gl.getShaderInfoLog(shader)).join("") + gl.getProgramInfoLog(made));
      }
      const at = {};
      for (let i = 0; i < gl.getProgramParameter(made, gl.ACTIVE_UNIFORMS); i++) {
        const name = gl.getActiveUniform(made, i).name.replace("[0]", "");
        at[name] = gl.getUniformLocation(made, name);
      }
      // What never changes is said once.
      gl.useProgram(made);
      for (const [name, unit] of Object.entries(UNITS)) if (at[name]) gl.uniform1i(at[name], unit);
      if (at.uLamp) gl.uniform4fv(at.uLamp, LAMPS.flat());
      if (at.uSun) gl.uniform3fv(at.uSun, LAMPS[0].slice(0, 3));
      return { made, at };
    }

    function shape(parts, index) {
      const vao = gl.createVertexArray();
      gl.bindVertexArray(vao);
      const kept = parts.map(() => gl.createBuffer());
      parts.forEach(([data, size, whole], i) => {
        gl.bindBuffer(gl.ARRAY_BUFFER, kept[i]);
        gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
        gl.enableVertexAttribArray(i);
        if (whole) gl.vertexAttribIPointer(i, size, gl.UNSIGNED_BYTE, 0, 0);
        else gl.vertexAttribPointer(i, size, gl.FLOAT, false, 0, 0);
      });
      if (index) { gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, index, gl.STATIC_DRAW); }
      gl.bindVertexArray(null);
      return { vao, parts: kept, count: index ? index.length : parts[0][0].length / parts[0][1] };
    }

    function picture(unit, width, height) {
      const made = gl.createTexture();
      gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, made);
      const plan = document.createElement("canvas"); plan.width = width; plan.height = height;
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      const sharp = gl.getExtension("EXT_texture_filter_anisotropic");
      if (sharp) gl.texParameterf(gl.TEXTURE_2D, sharp.TEXTURE_MAX_ANISOTROPY_EXT, 8);
      return { made, plan, unit, ctx: plan.getContext("2d") };
    }
    function upload(p) {
      gl.activeTexture(gl.TEXTURE0 + p.unit); gl.bindTexture(gl.TEXTURE_2D, p.made);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, p.plan);
      gl.generateMipmap(gl.TEXTURE_2D);
    }

    // An empty texture to read point by point, or smoothly.
    function table(unit, format, width, height, smooth) {
      const made = gl.createTexture();
      gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, made);
      gl.texStorage2D(gl.TEXTURE_2D, smooth > 1 ? smooth : 1, format, width, height);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, smooth > 1 ? gl.LINEAR_MIPMAP_LINEAR : smooth ? gl.LINEAR : gl.NEAREST);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, smooth ? gl.LINEAR : gl.NEAREST);
      if (smooth !== 1) for (const side of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, side, gl.CLAMP_TO_EDGE);
      return { made, unit, width, height };
    }

    // Fill textures once with what a shader works out.
    function workOut(p, tables, say) {
      const frame = gl.createFramebuffer(), places = tables.map((_, i) => gl.COLOR_ATTACHMENT0 + i);
      gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
      tables.forEach((t, i) => gl.framebufferTexture2D(gl.FRAMEBUFFER, places[i], gl.TEXTURE_2D, t.made, 0));
      gl.drawBuffers(places); gl.viewport(0, 0, tables[0].width, tables[0].height);
      gl.disable(gl.DEPTH_TEST); gl.disable(gl.BLEND); gl.disable(gl.STENCIL_TEST);
      gl.useProgram(p.made); say(p.at);
      gl.bindVertexArray(ready.empty); gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.deleteFramebuffer(frame);
    }

    function start() {
      warm();
      if (!building || gl.isContextLost()) return null;
      const programs = Object.fromEntries(building.map((one) => [one.name, program(one)]));
      building = null;
      const mesh = bodyMesh(), small = bodyMesh(true), fine_ = bodyMesh(false, true), shape_ = castMesh();
      const ball = [], corner = (a, b) => [Math.cos(a) * Math.cos(b), Math.sin(a) * Math.cos(b), Math.sin(b)];
      for (let i = 0; i < 20; i++) for (let j = 0; j < 12; j++) {
        const [a, b, c, d] = [i / 10 * Math.PI, (i + 1) / 10 * Math.PI, (j / 12 - 0.5) * Math.PI, ((j + 1) / 12 - 0.5) * Math.PI];
        for (const v of [[a, c], [b, c], [b, d], [a, c], [b, d], [a, d]]) ball.push(...corner(...v));
      }
      const size = 2048, shadow = gl.createTexture(), frame = gl.createFramebuffer();
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, shadow);
      gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, size, size);
      for (const [key, value] of [[gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL], [gl.TEXTURE_MIN_FILTER, gl.LINEAR],
        [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, key, value);
      gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, shadow, 0);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      printed = boarded = built = seated = "";
      // Random numbers for noise(), always the same ones
      const noise = table(UNITS.uNoise, gl.R8, 512, 512, 1), dice = new Uint8Array(512 * 512);
      for (let i = 0, n = 1; i < dice.length; i++) { n = Math.imul(n, 1664525) + 1013904223 | 0; dice[i] = n >>> 24; }
      gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1); gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, 512, 512, gl.RED, gl.UNSIGNED_BYTE, dice); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 4);
      const wears = (m) => shape([[m.pos, 3], [m.normal, 3], [m.bone, 2, true], [m.weight, 2], [m.kind, 1, true]], m.index);
      return {
        noise, ...programs,
        his: table(UNITS.uMen, gl.RGBA32F, ROW, MEN, 0), seats: [UNITS.uSeats, UNITS.uWear, UNITS.uFar].map((unit) => table(unit, gl.RGBA8, SEATS, 256, 0)),
        man: wears(mesh), smallMan: wears(small), nearMan: wears(fine_),
        caster: shape([[shape_.pos, 3], [shape_.normal, 3], [shape_.bone, 2, true]], shape_.index),
        sphere: shape([[new Float32Array(ball), 3]]), empty: gl.createVertexArray(), shadow, frame, size,
        print: picture(1, 2048, 1024), boards: picture(2, 2048, 128), things: null, net: null, grass: null, ground: null, marks: null,
      };
    }

    // Names and numbers of all shirts in one picture: 4 × 8 cells, each with back and chest.
    function printShirts(players) {
      const key = players.map((p) => `${p.number}|${p.name}`).join(";");
      if (key === printed) return;
      printed = key;
      const { ctx, plan } = ready.print, wide = plan.width / 4, high = plan.height / 8;
      ctx.fillStyle = "#000"; ctx.fillRect(0, 0, plan.width, plan.height);
      ctx.fillStyle = "#fff"; ctx.textAlign = "center"; ctx.textBaseline = "alphabetic";
      players.slice(0, 32).forEach((p, i) => {
        const x = (i % 4) * wide, y = Math.floor(i / 4) * high, half = wide / 2;
        const name = String(p.name || "").split(" ").pop().toUpperCase();
        ctx.save(); ctx.beginPath(); ctx.rect(x, y, wide, high); ctx.clip();
        // The cell is broader than the back it goes on (0.36 × 0.40 m), so letters are drawn wide.
        const squeeze = (half / 0.36) / (high / 0.40);
        const write = (text, cx, base, px, room) => {
          ctx.font = `700 ${px}px 'Barlow Condensed', 'Arial Narrow', 'Space Grotesk', Arial, sans-serif`;
          const fit = Math.min(1, room / (ctx.measureText(text).width * squeeze || 1));
          ctx.save(); ctx.translate(cx, base); ctx.scale(squeeze * fit, 1); ctx.fillText(text, 0, 0); ctx.restore();
        };
        write(name, x + half / 2, y + high * 0.235, high * 0.15, half * 0.74);
        write(p.number, x + half / 2, y + high * 0.86, high * 0.72, half * 0.72);
        write(p.number, x + half + half * 0.72, y + high * 0.40, high * 0.20, half * 0.2);
        ctx.restore();
      });
      upload(ready.print);
    }

    function printBoards(home, away) {
      const key = home + away;
      if (key === boarded) return;
      boarded = key;
      const { ctx, plan } = ready.boards, part = plan.width / 4;
      ["#0b1a3a", home, "#101418", away].forEach((colour, i) => {
        ctx.fillStyle = colour; ctx.fillRect(i * part, 0, part, plan.height);
        const n = parseInt(colour.slice(1), 16), light = ((n >> 16) * 0.3 + (n >> 8 & 255) * 0.6 + (n & 255) * 0.1) > 140;
        ctx.fillStyle = light ? "#10151a" : "#ffffff"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.font = `800 ${plan.height * 0.62}px 'Space Grotesk', Arial, sans-serif`;
        ctx.fillText("AGENT PITCH", (i + 0.5) * part, plan.height * 0.54, part * 0.86);
      });
      upload(ready.boards);
    }

    // Pitch, stands, boards and goals for this size of field.
    function build(field) {
      const key = [field.width, field.height, field.goalWidth, field.crossbar].join();
      if (key === built) return;
      built = key;
      const { width: W, height: H } = field, k = Math.min(1, W / 90), solid = [], net = [];
      const quad = (list, points, normal, at, kind) => {
        for (const i of [0, 1, 2, 0, 2, 3]) list.push(...points[i], ...normal, at[i][0], at[i][1], kind);
      };
      const make = (list) => {
        const n = list.length / 9, pos = new Float32Array(n * 3), normal = new Float32Array(n * 3), at = new Float32Array(n * 3);
        for (let i = 0; i < n; i++) for (let c = 0; c < 3; c++) { pos[i * 3 + c] = list[i * 9 + c]; normal[i * 3 + c] = list[i * 9 + 3 + c]; at[i * 3 + c] = list[i * 9 + 6 + c]; }
        return shape([[pos, 3], [normal, 3], [at, 3]]);
      };
      const far = 320, ground = [];
      quad(ground, [[-far, -far, 0], [W + far, -far, 0], [W + far, H + far, 0], [-far, H + far, 0]], [0, 0, 1], [[0, 0], [1, 0], [1, 1], [0, 1]], 0);

      // People and dugouts beside the pitch: tapered pieces with six sides, [low, high] from the ground. They stand still.
      const dye = (r_, g, b) => (Math.round(r_ * 63) << 12) + (Math.round(g * 63) << 6) + Math.round(b * 63);
      const LEGS = dye(0.13, 0.13, 0.17), GREY = dye(0.42, 0.44, 0.47), VEST = dye(0.74, 0.48, 0.14), LENS = dye(0.10, 0.10, 0.11), HOME = -1, AWAY = -2;
      const SKINS = [dye(0.62, 0.46, 0.38), dye(0.55, 0.39, 0.31), dye(0.32, 0.23, 0.19)], HAIRS = [dye(0.12, 0.09, 0.08), dye(0.26, 0.18, 0.13), dye(0.40, 0.40, 0.40)];
      const lump = (list, put, a, o, low, high, [a1, o1], [a2, o2], colour, shift = 0) => {
        const ring = (z, ra, ro, by) => [0, 1, 2, 3, 4, 5].map((n) => { const t = n * Math.PI / 3; return put(a + ra * Math.cos(t), o + by + ro * Math.sin(t), z); });
        const l = ring(low, a1, o1, 0), h = ring(high, a2, o2, shift), mid = put(a, o + shift / 2, (low + high) / 2), at = [[colour, 0], [colour, 0], [colour, 0], [colour, 0]];
        for (let n = 0; n < 6; n++) {
          const p = [l[n], l[(n + 1) % 6], h[(n + 1) % 6], h[n]], way = [0, 1].map((c) => (p[0][c] + p[1][c] + p[2][c] + p[3][c]) / 4 - mid[c]), len = Math.hypot(...way) || 1;
          quad(list, p, [way[0] / len, way[1] / len, 0], at, 7);
        }
        quad(list, [h[0], h[1], h[2], h[3]], [0, 0, 1], at, 7); quad(list, [h[0], h[3], h[4], h[5]], [0, 0, 1], at, 7);
      };
      // Somebody `a` metres along the side and `o` metres outside the line, looking at the pitch (`way` -1) or at the crowd (1).
      const somebody = (list, put, a, o, { way = -1, sits = false, wear = GREY, legs = LEGS, lens = false, one = 0 }) => {
        const hip = sits ? 0.42 : 0.86, big = 0.94 + 0.09 * ((one * 7) % 10) / 10, neck = hip + 0.56 * big, lean = sits ? 0.10 * way : 0.02 * way;
        if (sits) { lump(list, put, a, o + 0.30 * way, 0, 0.50, [0.13, 0.09], [0.17, 0.09], legs); lump(list, put, a, o + 0.12 * way, 0.30, 0.54, [0.18, 0.24], [0.18, 0.22], legs); }
        else for (const s of [-0.09, 0.09]) lump(list, put, a + s, o, 0, hip, [0.07, 0.08], [0.10, 0.11], legs);
        lump(list, put, a, o, hip - 0.04, neck, [0.17, 0.12], [0.22, 0.11], wear, lean);
        for (const s of [-0.24, 0.24]) lump(list, put, a + s, o + lean + 0.03 * way, hip + 0.08, neck - 0.02, [0.04, 0.05], [0.06, 0.06], wear);
        lump(list, put, a, o + lean, neck, neck + 0.14, [0.07, 0.08], [0.08, 0.10], SKINS[one % 3]); lump(list, put, a, o + lean, neck + 0.13, neck + 0.25, [0.085, 0.10], [0.05, 0.06], HAIRS[(one >> 1) % 3]);
        if (lens) lump(list, put, a + 0.03, o + lean + 0.34 * way, neck - 0.05, neck + 0.09, [0.06, 0.18], [0.06, 0.18], LENS);
      };
      const chance = (n) => { const v = Math.sin(n * 127.1 + 11.7) * 43758.5453; return v - Math.floor(v); };

      // One stand per side: [along, outwards, up]. Each side is its own piece, because the one the camera stands in is left out.
      const sides = [
        { from: [0, 0], along: [1, 0], out: [0, -1], long: W }, { from: [0, H], along: [1, 0], out: [0, 1], long: W },
        { from: [0, 0], along: [0, 1], out: [-1, 0], long: H }, { from: [W, 0], along: [0, 1], out: [1, 0], long: H },
      ];
      const stands = sides.map((side) => {
        const list = [], put = (a, o, z) => [side.from[0] + side.along[0] * a + side.out[0] * o, side.from[1] + side.along[1] * a + side.out[1] * o, z];
        const strip = (o1, z1, o2, z2, kind, e1, e2, rows) => {
          const len = Math.hypot(o2 - o1, z2 - z1), normal = [-side.out[0] * (z2 - z1) / len, -side.out[1] * (z2 - z1) / len, (o2 - o1) / len];
          quad(list, [put(-e1, o1, z1), put(side.long + e1, o1, z1), put(side.long + e2, o2, z2), put(-e2, o2, z2)], normal,
               [[-e1, rows], [side.long + e1, rows], [side.long + e2, rows + len], [-e2, rows + len]], kind);
        };
        const m = 5.2 * Math.max(0.6, k);
        // Boards along the pitch, printed on the inner face. The far side has a gap for each of the two dugouts.
        const far_ = side.out[1] < 0, bench = 4.6 * Math.max(0.6, k), spot = [side.long / 2 - 0.14 * W, side.long / 2 + 0.14 * W];
        const gaps = far_ ? spot.flatMap((a) => [a - bench, a + bench]) : [], ends = [-m, ...gaps, side.long + m];
        const mirrored = side.along[0] * side.out[1] - side.along[1] * side.out[0] >= 0, read = (a) => (mirrored ? side.long + m - a : a + m);
        for (let n = 0; n < ends.length; n += 2) {
          const [a1, a2] = [ends[n], ends[n + 1]];
          quad(list, [put(a1, m, 0.03), put(a2, m, 0.03), put(a2, m + 0.12, 0.95), put(a1, m + 0.12, 0.95)], [-side.out[0], -side.out[1], 0],
               [[read(a1), 1], [read(a2), 1], [read(a2), 0], [read(a1), 0]], 3);
        }
        // Stewards behind the boards look at the crowd
        const which = sides.indexOf(side) * 100;
        for (let a = 3, n = which; a < side.long; a += 8 + 7 * chance(n), n++) {
          if (!far_ || spot.every((c) => Math.abs(a - c) > bench + 1)) somebody(list, put, a, m + 1.6 + 0.8 * chance(n + 0.5), { way: chance(n + 0.2) < 0.75 ? 1 : -1, wear: VEST, one: n });
        }
        // Ball boys along the touchlines, each with a ball on his knees; motion3d.js has them throw it in from there. They are to be seen on the side of the camera as well
        if (side.out[1]) for (let a = 7, n = which + 40; a <= Math.max(7, side.long - 1); a += 13, n++) {
          somebody(solid, put, a, m - 0.62, { sits: true, wear: VEST, one: n });
          lump(solid, put, a, m - 1.0, 0.54, 0.76, [0.11, 0.11], [0.11, 0.11], dye(0.85, 0.85, 0.85));
        }
        // Photographers sit in front of the boards beside each goal, in small groups
        if (side.out[0]) for (const s of [-1, 1]) for (let n = 0, a = 6.5; a < side.long / 2 - 5; n++, a += chance(n * s + which) < 0.72 ? 0.95 + 0.3 * chance(n + 3 * s) : 3.2) {
          somebody(list, put, side.long / 2 + s * a, m - 0.62, { sits: true, lens: chance(n * 3 + s + which) < 0.8, wear: chance(n + s * 5 + which) < 0.5 ? dye(0.20, 0.30, 0.40) : dye(0.17, 0.17, 0.19), one: n + 3 * s + 9 });
        }
        if (far_) spot.forEach((c, n) => {
          const team = n ? AWAY : HOME, shell = dye(0.20, 0.22, 0.25), flat = [[shell, 0], [shell, 0], [shell, 0], [shell, 0]], o1 = m + 0.35, o2 = m + 2.35;
          quad(list, [put(c - bench, o1, 2.12), put(c + bench, o1, 2.12), put(c + bench, o2, 1.95), put(c - bench, o2, 1.95)], [0, 0, 1], flat, 7);
          quad(list, [put(c - bench, o2, 0), put(c + bench, o2, 0), put(c + bench, o2, 1.95), put(c - bench, o2, 1.95)], [0, 1, 0], flat, 7);
          for (const a of [c - bench, c + bench]) quad(list, [put(a, o1 + 0.5, 0), put(a, o2, 0), put(a, o2, 1.95), put(a, o1, 2.12)], [Math.sign(a - c), 0, 0], flat, 7);
          for (let p = 0; p < Math.floor(2 * bench / 0.92) - 1; p++) somebody(list, put, c - bench + 0.92 * (p + 1) + 0.1 * chance(p + n), m + 1.55, { sits: true, wear: p < 7 ? team : GREY, one: p + n * 4 });
          // The coach in front of it
          somebody(list, put, c + (n ? -3.1 : 2.6) * k, 3.1 * k, { wear: LENS, one: 3 + n * 2 });
        });
        const b = m + 3.0;
        strip(b, 0, b, 1.3, 1, b, b, 0);
        // The slope, and on it a strip for every row. From behind the goal or along the side they stand one behind the other, as people do.
        const rows = (o1, z1, o2, z2, e1, e2, first) => {
          strip(o1, z1, o2, z2, 0, e1, e2, (which / 100 * 64 + first) * 0.8);
          const many = Math.floor(Math.hypot(o2 - o1, z2 - z1) / 0.8), near = [-side.out[0], -side.out[1], 0];
          for (let n = 0; n < many; n++) {
            const t = (n + 0.55) / many, o = o1 + (o2 - o1) * t, z = z1 + (z2 - z1) * t - 0.1, e = e1 + (e2 - e1) * t, id = 2 * (which / 100 * 64 + first + n);
            quad(list, [put(-e, o, z), put(side.long + e, o, z), put(side.long + e, o, z + 1.22), put(-e, o, z + 1.22)], near,
                 [[-e, id], [side.long + e, id], [side.long + e, id + 0.999], [-e, id + 0.999]], 8);
          }
        };
        rows(b, 1.3, b + 17, 10.0, b, b + 17, 0);
        strip(b + 17, 10.0, b + 17, 13.0, 1, b + 17, b + 17, 0);
        rows(b + 16, 13.0, b + 34, 26.0, b + 16, b + 34, 24);
        strip(b + 34, 26.0, b + 34, 34.0, 1, b + 34, b + 34, 0);
        strip(b + 14, 35.0, b + 35, 33.0, 2, b + 14, b + 35, 0);
        strip(b + 14, 35.0, b + 14, 36.2, 2, b + 14, b + 14, 0);
        return { drawn: make(list), side };
      });

      // A pole from a to b
      const pole = (list, a, b, r, kind) => {
        const d = [0, 1, 2].map((i) => b[i] - a[i]), len = Math.hypot(...d), t = d.map((v) => v / len);
        const u = Math.abs(t[2]) > 0.9 ? [1, 0, 0] : [-t[1], t[0], 0], ul = Math.hypot(...u), p = u.map((v) => v / ul);
        const q = [t[1] * p[2] - t[2] * p[1], t[2] * p[0] - t[0] * p[2], t[0] * p[1] - t[1] * p[0]];
        for (let i = 0; i < 10; i++) {
          const dir = (j) => { const a_ = j * Math.PI / 5; return [0, 1, 2].map((c) => Math.cos(a_) * p[c] + Math.sin(a_) * q[c]); };
          const [m, n] = [dir(i), dir(i + 1)], on = (base, way) => base.map((v, c) => v + way[c] * r);
          const corners = [[on(a, m), m], [on(a, n), n], [on(b, n), n], [on(b, m), m]];
          for (const c of [0, 1, 2, 0, 2, 3]) list.push(...corners[c][0], ...corners[c][1], 0, 0, kind);
        }
      };
      const y1 = (H - field.goalWidth) / 2 - 0.06, y2 = (H + field.goalWidth) / 2 + 0.06, bar = (field.crossbar || 2.44) + 0.06;
      for (const [x, out] of [[0, -1], [W, 1]]) {
        const back = x + out * GOAL_DEPTH, top = x + out * 0.9, low = bar * 0.98;
        for (const y of [y1, y2]) {
          pole(solid, [x, y, 0], [x, y, bar + 0.06], 0.06, 4);
          pole(solid, [x, y, bar], [top, y, low], 0.025, 4); pole(solid, [top, y, low], [back, y, 0.02], 0.025, 4); pole(solid, [x, y, 0.03], [back, y, 0.03], 0.025, 4);
        }
        pole(solid, [x, y1 - 0.06, bar], [x, y2 + 0.06, bar], 0.06, 4); pole(solid, [back, y1, 0.03], [back, y2, 0.03], 0.025, 4);
        const wide = y2 - y1, slope = Math.hypot(back - top, low);
        quad(net, [[x, y1, bar], [x, y2, bar], [top, y2, low], [top, y1, low]], [0, 0, 1], [[0, 0], [wide, 0], [wide, 0.9], [0, 0.9]], 5);
        quad(net, [[top, y1, low], [top, y2, low], [back, y2, 0], [back, y1, 0]], [out, 0, 0], [[0, 0], [wide, 0], [wide, slope], [0, slope]], 5);
        for (const y of [y1, y2]) {
          const s = [[x, y, bar], [top, y, low], [back, y, 0], [x, y, 0]];
          quad(net, s, [0, 1, 0], s.map((p) => [Math.abs(p[0] - x), p[2]]), 5);
        }
        for (const y of [0, H]) {
          pole(solid, [x, y, 0], [x, y, 1.5], 0.018, 4);
          quad(solid, [[x, y, 1.5], [x - out * 0.32, y, 1.42], [x - out * 0.32, y, 1.24], [x, y, 1.16]], [0, 1, 0], [[0, 0], [0, 0], [1, 1], [1, 1]], 6);
        }
      }
      // 6 cm to a point: what is finer comes from the shader.
      const wide = 2048, high = Math.min(2048, Math.round(wide * (H + 2 * AROUND) / (W + 2 * AROUND)));
      if (ready.ground) gl.deleteTexture(ready.ground.made);
      ready.ground = table(UNITS.uGround, gl.RGBA8, wide, high, 1 + Math.floor(Math.log2(Math.max(wide, high))));
      const sharp = gl.getExtension("EXT_texture_filter_anisotropic");
      if (sharp) gl.texParameterf(gl.TEXTURE_2D, sharp.TEXTURE_MAX_ANISOTROPY_EXT, 8);
      workOut(ready.groundOnce, [ready.ground], (at) => gl.uniform4f(at.uField, W, H, field.goalWidth, k));
      gl.activeTexture(gl.TEXTURE0 + UNITS.uGround); gl.generateMipmap(gl.TEXTURE_2D);
      // Where the goals and the corner flags throw shadows
      const marks = [];
      for (const [x, out] of [[0, -1], [W, 1]]) {
        const far = 2.9, [x1, x2] = [x + out * (GOAL_DEPTH + far), x - out * far];
        marks.push([x1, y1 - far], [x2, y1 - far], [x2, y2 + far], [x1, y1 - far], [x2, y2 + far], [x1, y2 + far]);
        for (const y of [0, H]) for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]]) marks.push([x + a * 2, y + b * 2]);
      }
      ready.still = marks.flat(); ready.marks = shape([[new Float32Array(2), 2]]);
      ready.grass = make(ground); ready.stands = stands; ready.things = make(solid); ready.net = make(net);
    }

    // Everybody's row in the texture: bones, colours, and what belongs to him.
    const MEN = 40, ROW = 64, rows_ = new Float32Array(MEN * ROW * 4), bones = Array.from({ length: MEN }, (_, i) => rows_.subarray(i * ROW * 4, i * ROW * 4 + COLOURS * 4));
    const shades = new Float32Array(64), view = new Float32Array(16), spots = new Float32Array(SPOTS * 4), painted = {};
    let marked = new Float32Array(4096);
    // A colour as the light needs it, worked out once
    const linear = (hex) => painted[hex] || (painted[hex] = rgb(hex).map((v) => v ** 2.2));
    const HAIR_LONG = [0.006, 0.009, 0.015, 0.022, 0.011, 0], HAIR_LOW = [1.703, 1.698, 1.692, 1.690, 1.706, 9], GLOVE = [0.93, 0.95, 0.96].map((v) => v ** 2.2), SOLES = [0.12, 0.13, 0.14].map((v) => v ** 2.2);
    function dress(one, i, row) {
      const man = one.pose.man || { skin: one.skin, hair: one.hair, long: i % 5, beard: 0, heavy: 0 }, skin = linear(man.skin || "#c08a68"), shirt = linear(one.shirt), at = (row * ROW + COLOURS) * 4;
      const colours = [skin, shirt, linear(one.shorts), linear(one.socks), linear(one.boots), linear(man.hair), one.gk ? GLOVE : skin, linear(one.ink), SOLES, one.gk ? shirt : skin];
      for (let k = 0; k < 10; k++) for (let c = 0; c < 3; c++) rows_[at + k * 4 + c] = colours[k][c];
      rows_[at + SKIN * 4 + 3] = HAIR_LOW[man.long]; rows_[at + SHIRT * 4 + 3] = one.pose.speed || 0; rows_[at + SHORTS * 4 + 3] = man.beard;
      rows_[at + HAIR * 4 + 3] = HAIR_LONG[man.long]; rows_[at + TRIM * 4 + 3] = i % 32; rows_[at + SOCKS * 4 + 3] = i * 1.7; rows_[at + GLOVES * 4 + 3] = man.long;
      rows_[at + BOOTS * 4 + 3] = 0.002 + 0.007 * man.heavy; rows_[at + SLEEVE * 4 + 3] = one.pose.broad || 0;
    }

    const rgb = (hex) => { const n = parseInt(String(hex).slice(1), 16) || 0; return [(n >> 16) / 255, (n >> 8 & 255) / 255, (n & 255) / 255]; };

    // The picture of the scene as the camera sees it, on a canvas of this many pixels; null without WebGL 2.
    const FEET = [["footL", "toeL"], ["footR", "toeR"]];
    // Where the joint of a bone is on the pitch
    const joint = (s, name) => {
      const o = B[name] * 12, [x, y, z] = REST[name];
      return [s[o] * x + s[o + 1] * y + s[o + 2] * z + s[o + 3], s[o + 4] * x + s[o + 5] * y + s[o + 6] * z + s[o + 7], s[o + 8] * x + s[o + 9] * y + s[o + 10] * z + s[o + 11]];
    };

    // The board of the fourth official: who goes in red, who comes in green, in digits of seven strokes, on both sides.
    const STROKES = ["abcdef", "bc", "abged", "abgcd", "fgbc", "afgcd", "afgedc", "abc", "abcdefg", "abcdfg"];
    const STROKE = { a: [0, 1, 1, 1], b: [1, 1, 1, 0.5], c: [1, 0.5, 1, 0], d: [0, 0, 1, 0], e: [0, 0.5, 0, 0], f: [0, 1, 0, 0.5], g: [0, 0.5, 1, 0.5] };
    function board(one, list) {
      const h = one.pose.heading, c = Math.cos(h), s = Math.sin(h), up = one.pose.board, mid = 1.62 + 0.62 * up, colour = (r, g, b) => (r << 12) + (g << 6) + b;
      const flat = (x1, z1, x2, z2, out, tone) => {
        const at = (x, z) => [one.x + c * (0.30 + out) - 1.25 * s * x, one.y + s * (0.30 + out) + 1.25 * c * x, mid + 1.25 * z], p = [at(x1, z1), at(x2, z1), at(x2, z2), at(x1, z2)], front = out >= 0 ? 1 : -1;
        for (const k of [0, 1, 2, 0, 2, 3]) list.push(...p[k], c * front, s * front, 0.4, tone, 0, 7);
      };
      flat(-0.40, -0.22, 0.40, 0.22, 0, colour(5, 6, 8)); flat(-0.42, -0.24, 0.42, 0.24, -0.02, colour(9, 10, 12));
      for (const front of [1, -1]) for (const [number, side, tone] of [[one.board.off, -1, colour(63, 14, 10)], [one.board.on, 1, colour(16, 63, 22)]]) {
        const digits = String(number ?? "").slice(-2);
        [...digits].forEach((d, n) => {
          // Read from the front, right is left of the man who holds it.
          const x0 = side * 0.20 + (n - (digits.length - 1) / 2) * 0.165 - 0.055;
          for (const key of STROKES[+d] || "") {
            const [x1, z1, x2, z2] = STROKE[key], w = 0.017, lies = z1 === z2, X = (x) => -front * (x0 + 0.11 * x), Z = (z) => -0.13 + 0.26 * z;
            const a = X(x1), b = X(x2);
            flat(Math.min(a, b) - w, Math.min(Z(z1), Z(z2)) - (lies ? w : 0), Math.max(a, b) + w, Math.max(Z(z1), Z(z2)) + (lies ? w : 0), front > 0 ? 0.012 : -0.032, tone);
          }
        });
      }
    }

    // The grass that a shadow of a man, the ball or a goal can reach, as triangles in `marked`; returns how many numbers there are.
    function mark(skeletons, ball, many) {
      let n = ready.still.length;
      if (marked.length < n + 12 * many * (skeletons.length + 1)) marked = new Float32Array(n + 12 * many * (skeletons.length + 8));
      marked.set(ready.still);
      const box = (x, y, r, low, high) => {
        for (let i = 0; i < many; i++) {
          const [lx, ly, lz] = LAMPS[i], flat = Math.hypot(lx, ly), ux = -lx / flat, uy = -ly / flat, a = low * flat / lz - r, b = high * flat / lz + r;
          for (let c = 0; c < 6; c++) {
            const long = c === 1 || c === 2 || c === 4 ? b : a, wide = c === 2 || c > 3 ? r : -r;
            marked[n++] = x + ux * long - uy * wide; marked[n++] = y + uy * long + ux * wide;
          }
        }
      };
      for (const s of skeletons) {
        let x1 = 1e9, x2 = -1e9, y1 = 1e9, y2 = -1e9, top = 0;
        for (const { o, at: [a, b, c] } of ENDS) {
          const x = s[o] * a + s[o + 1] * b + s[o + 2] * c + s[o + 3], y = s[o + 4] * a + s[o + 5] * b + s[o + 6] * c + s[o + 7];
          x1 = Math.min(x1, x); x2 = Math.max(x2, x); y1 = Math.min(y1, y); y2 = Math.max(y2, y);
          top = Math.max(top, s[o + 8] * a + s[o + 9] * b + s[o + 10] * c + s[o + 11]);
        }
        box((x1 + x2) / 2, (y1 + y2) / 2, Math.hypot(x2 - x1, y2 - y1) / 2 + 0.32, 0, top + 0.35);
      }
      box(ball.x, ball.y, 0.3, ball.z, ball.z + 0.25);
      return n;
    }
    const ENDS = BONES.filter((name) => !/pelvis|spine/.test(name)).map((name) => ({ o: B[name] * 12, at: REST[name] }));

    // Does the camera see anything of this stand? Asked for pieces of it, front and top.
    function inPicture(side, field, seen) {
      const from = -45, to = side.long + 45;
      for (let a = from; a <= to; a += 15) for (const [o, z] of [[6, 1], [18, 8], [32, 18], [42, 30]]) {
        if (seen(side.from[0] + side.along[0] * a + side.out[0] * o, side.from[1] + side.along[1] * a + side.out[1] * o, z, 13)) return true;
      }
      return false;
    }

    // Who sits where: anew for other teams or another pitch.
    function seat(field, home, away) {
      const key = [field.width, home, away].join();
      if (key === seated) return;
      seated = key;
      workOut(ready.seatsOnce, ready.seats, (at) => { gl.uniform3fv(at.uHome, rgb(home)); gl.uniform3fv(at.uAway, rgb(away)); gl.uniform1f(at.uLong, field.width); });
    }

    // Men who are fewer points high than this get the simpler figure.
    const SMALL = 170, LARGE = 340;

    function draw(cam, scene, width, height, plain = false) {
      ready = ready || start();
      if (!ready || gl.isContextLost()) return null;
      if (canvas.width !== width || canvas.height !== height) { canvas.width = width; canvas.height = height; }
      const { field, players, ball, spare } = scene;
      build(field); printShirts(players);
      const team = (side) => (players.find((p) => p.team === side && !p.gk) || players.find((p) => p.team === side) || { shirt: "#33506b" }).shirt;
      printBoards(team("team_a"), team("team_b"));
      seat(field, team("team_a"), team("team_b"));
      const time = scene.time || 0, many = plain ? 1 : LAMPS.length;
      ["team_a", "team_b"].forEach((side, i) => {
        const want = scene.joy && scene.joy.team === side ? scene.joy.much : 0;
        joy[i] += (want - joy[i]) * (1 - Math.exp(-(want > joy[i] ? 3.5 : 1.2) * Math.min(0.2, scene.dt || 0)));
      });
      if (scene.joy) [joy[2], joy[3]] = scene.joy.at;
      const tall = 0.9 * Math.min(1, 3 * Math.max(joy[0], joy[1]));

      // Camera and the sun's view of the part of the pitch in the picture
      const { eye, f, right, up, w, h, zoom } = cam, sx = 2 * zoom / w, sy = 2 * zoom / h, mid = 0.08;
      const A = (FAR + NEAR) / (FAR - NEAR), Z = -2 * FAR * NEAR / (FAR - NEAR);
      const against = (v) => -(v[0] * eye[0] + v[1] * eye[1] + v[2] * eye[2]);
      const dr = against(right), du = against(up), df = against(f);
      for (let i = 0; i < 3; i++) { view[i * 4] = sx * right[i]; view[i * 4 + 1] = sy * up[i] + mid * f[i]; view[i * 4 + 2] = A * f[i]; view[i * 4 + 3] = f[i]; }
      view[12] = sx * dr; view[13] = sy * du + mid * df; view[14] = A * df + Z; view[15] = df;
      const focus = cam.focus || [field.width / 2, field.height / 2], reach = clamp(cam.reach || 45, 14, 75);
      const point = 4 * reach / ready.size;
      LAMPS.forEach((lamp, n) => {
        const l1 = Math.hypot(lamp[0], lamp[1]), a1 = [lamp[1] / l1, -lamp[0] / l1, 0];
        const a2 = [lamp[1] * a1[2] - lamp[2] * a1[1], lamp[2] * a1[0] - lamp[0] * a1[2], lamp[0] * a1[1] - lamp[1] * a1[0]];
        // Snapped to the points of the shadow map, or edges would shimmer when the camera moves.
        const shade = shades.subarray(n * 16), dot = (v) => v[0] * focus[0] + v[1] * focus[1], snap = (v) => Math.round(v / point) * point;
        for (let i = 0; i < 3; i++) { shade[i * 4] = a1[i] / reach; shade[i * 4 + 1] = a2[i] / reach; shade[i * 4 + 2] = -lamp[i] / 90; }
        shade[12] = -snap(dot(a1)) / reach; shade[13] = -snap(dot(a2)) / reach; shade[14] = dot(lamp) / 90; shade[15] = 1;
      });

      // The ball rolls as far as it moves.
      const here = [ball.x, ball.y];
      if (roll.at) {
        const dx = here[0] - roll.at[0], dy = here[1] - roll.at[1], far = Math.hypot(dx, dy);
        if (far > 1e-4 && far < 5) {
          const a = -Math.min(1.2, far / 0.11 * (ball.z > 0.3 ? 0.25 : 1)), [ux, uy] = [-dy / far, dx / far], c = Math.cos(a), s = Math.sin(a), d = 1 - c;
          const turn = [c + ux * ux * d, uy * ux * d, -uy * s, ux * uy * d, c + uy * uy * d, ux * s, uy * s, -ux * s, c];
          roll.turn = mul(roll.turn, turn);
        }
      }
      roll.at = here;

      const use = (p, matrix) => { gl.useProgram(p.made); gl.uniformMatrix4fv(p.at.uView, false, matrix); };
      const light = (p) => {
        gl.uniform3fv(p.at.uEye, eye); gl.uniformMatrix4fv(p.at.uShade, false, shades); gl.uniform1i(p.at.uMany, many);
        // The edge of a shadow is some 7 cm wide, and never finer than the map.
        gl.uniform1f(p.at.uSoft, Math.max(1.1 / ready.size, 0.07 / (4 * reach)));
      };
      const things = (what) => { gl.bindVertexArray(what.vao); gl.drawArrays(gl.TRIANGLES, 0, what.count); };
      // Is a ball of this size around the point in the picture?
      const seen = (x, y, z, r) => {
        const dx = x - eye[0], dy = y - eye[1], dz = z - eye[2], d = dx * f[0] + dy * f[1] + dz * f[2];
        const a = sx * (dx * right[0] + dy * right[1] + dz * right[2]), b = sy * (dx * up[0] + dy * up[1] + dz * up[2]) + mid * d;
        return d > -r && Math.abs(a) - d < r * (1 + sx) && Math.abs(b) - d < r * (1.1 + sy);
      };
      // First the men who are near, then those who are small in the picture, then those outside it: only their shadows can be seen.
      const small = 0.5 * sy * height * 1.8 / SMALL, large = 0.5 * sy * height * 1.8 / LARGE, row = [], order = [[], [], [], []];
      players.slice(0, MEN).forEach((p, i) => {
        const d = (p.x - eye[0]) * f[0] + (p.y - eye[1]) * f[1] + (1 - eye[2]) * f[2];
        order[!seen(p.x, p.y, 1, 1.7) ? 3 : d < large ? 0 : d < small ? 1 : 2].push(i);
      });
      const [close, near, far_] = order.map((l) => l.length), skeletons = [];
      order.flat().forEach((i, n) => { row[i] = n; skeletons[i] = skeleton(players[i], bones[n]); dress(players[i], i, n); });
      gl.activeTexture(gl.TEXTURE0 + UNITS.uMen);
      gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, ROW, row.length, gl.RGBA, gl.FLOAT, rows_);
      // The flags the assistants hold: a stick and a cloth that move with the right hand.
      const cloth = [], grip = BONES.indexOf("handR") * 12;
      players.forEach((one, i) => {
        if (one.board) { board(one, cloth); return; }
        if (!one.flag && !one.pose.card) return;
        const b = skeletons[i], at = ([x, y, z]) => [0, 1, 2].map((r) => b[grip + r * 4] * x + b[grip + r * 4 + 1] * y + b[grip + r * 4 + 2] * z + b[grip + r * 4 + 3]);
        const [hx, hy, hz] = REST.handR, piece = (list, kind) => {
          for (const c of [0, 1, 2, 0, 2, 3]) cloth.push(...at(list[c][0]), 0, 0.3, 0.95, list[c][1], 0, kind);
        };
        if (!one.flag) {      // the referee's card, 8 x 11 cm, a little larger so that it can be seen from the stand
          piece([[hx, hy - 0.06, hz - 0.09], [hx, hy + 0.06, hz - 0.09], [hx, hy + 0.06, hz - 0.25], [hx, hy - 0.06, hz - 0.25]].map((p) => [p, one.pose.card - 1]), 6);
          return;
        }
        const low = hz - 0.04, end = hz - 0.62, w = 0.012;
        piece([[[hx - w, hy, low]], [[hx + w, hy, low]], [[hx + w, hy, end]], [[hx - w, hy, end]]].map(([p]) => [p, 0]), 4);
        piece([[[hx, hy - w, low]], [[hx, hy + w, low]], [[hx, hy + w, end]], [[hx, hy - w, end]]].map(([p]) => [p, 0]), 4);
        for (const [from, to, tone] of [[0, 0.19, 0], [0.19, 0.38, 1]]) {
          piece([[hx + from, hy, end], [hx + to, hy + 0.05 * to, end], [hx + to, hy + 0.05 * to, end + 0.32], [hx + from, hy, end + 0.32]].map((p) => [p, tone]), 6);
        }
      });
      if (cloth.length) {
        ready.flags = ready.flags || shape([[new Float32Array(9), 3], [new Float32Array(9), 3], [new Float32Array(9), 3]]);
        const cut = (from) => new Float32Array(cloth.length / 3).map((_, k) => cloth[Math.floor(k / 3) * 9 + from + k % 3]);
        [0, 3, 6].forEach((from, i) => { gl.bindBuffer(gl.ARRAY_BUFFER, ready.flags.parts[i]); gl.bufferData(gl.ARRAY_BUFFER, cut(from), gl.DYNAMIC_DRAW); });
        ready.flags.count = cloth.length / 9;
      }
      const men = (p) => {
        for (const [what, from, count] of [[ready.nearMan, 0, close], [ready.man, close, near], [ready.smallMan, close + near, far_]]) {
          if (!count) continue;
          gl.bindVertexArray(what.vao); gl.uniform1i(p.at.uFirst, from); gl.uniform1f(p.at.uClose, what === ready.nearMan ? 1 : 0);
          gl.drawElementsInstanced(gl.TRIANGLES, what.count, gl.UNSIGNED_SHORT, 0, count);
        }
      };
      const football = (p) => {
        gl.uniform3f(p.at.uAt, ball.x, ball.y, ball.z + 0.11); gl.uniform1f(p.at.uSize, 0.112);
        gl.uniformMatrix3fv(p.at.uTurn, false, roll.turn);
      };
      const shadows = (p, what) => {
        gl.bindVertexArray(what.vao);
        if (what === ready.caster) gl.drawElementsInstanced(gl.TRIANGLES, what.count, gl.UNSIGNED_SHORT, 0, many * row.length);
        else gl.drawArraysInstanced(gl.TRIANGLES, 0, what.count, many);
      };

      // Shadows
      gl.bindFramebuffer(gl.FRAMEBUFFER, ready.frame);
      gl.viewport(0, 0, ready.size, ready.size);
      gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.disable(gl.BLEND); gl.disable(gl.CULL_FACE);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, null);
      gl.clear(gl.DEPTH_BUFFER_BIT);
      for (const [p, what] of [[ready.bodyDepth, ready.caster], [ready.ballDepth, ready.sphere], [ready.thingDepth, ready.things]]) {
        gl.useProgram(p.made); gl.uniformMatrix4fv(p.at.uShade, false, shades); gl.uniform1i(p.at.uMany, many);
        if (what === ready.sphere) football(p);
        shadows(p, what);
      }

      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.viewport(0, 0, width, height);
      gl.clear(gl.DEPTH_BUFFER_BIT | gl.STENCIL_BUFFER_BIT | gl.COLOR_BUFFER_BIT);
      gl.bindTexture(gl.TEXTURE_2D, ready.shadow);
      use(ready.body, view); light(ready.body); gl.uniform1f(ready.body.at.uTime, time); men(ready.body);
      use(ready.ball, view); light(ready.ball); football(ready.ball); things(ready.sphere);
      // The ball that went out, while another one is thrown in.
      if (spare) { gl.uniform3f(ready.ball.at.uAt, spare[0], spare[1], spare[2] + 0.11); things(ready.sphere); }
      use(ready.thing, view); light(ready.thing);
      gl.uniform1f(ready.thing.at.uTime, time); gl.uniform4fv(ready.thing.at.uJoy, joy); gl.uniform1f(ready.thing.at.uPlain, plain ? 1 : 0);
      gl.uniform1f(ready.thing.at.uTall, 0);
      const home = rgb(team("team_a"));
      gl.uniform3fv(ready.thing.at.uSeat, linear(team("team_a")).map((v) => 0.05 * v + 0.01));
      gl.uniform3fv(ready.thing.at.uHome, home); gl.uniform3fv(ready.thing.at.uAway, rgb(team("team_b")));
      things(ready.things);
      if (cloth.length) things(ready.flags);
      gl.uniform1f(ready.thing.at.uTall, tall);
      gl.enable(gl.SAMPLE_ALPHA_TO_COVERAGE);          // soft edges of heads and arms, without sorting them
      for (const { drawn, side } of ready.stands) {
        // The camera looks over or through the stand it is in.
        const out = (eye[0] - side.from[0]) * side.out[0] + (eye[1] - side.from[1]) * side.out[1];
        if (out < 4 && inPicture(side, field, seen)) things(drawn);
      }
      gl.disable(gl.SAMPLE_ALPHA_TO_COVERAGE);
      use(ready.pitch, view); light(ready.pitch);
      gl.uniform1f(ready.pitch.at.uTime, time);
      gl.uniform4f(ready.pitch.at.uField, field.width, field.height, field.goalWidth, Math.min(1, field.width / 90));
      // Most of the grass lies in no shadow. Where one can be is marked first, and only there the four lamps are looked up.
      const marks = mark(skeletons, ball, many);
      gl.enable(gl.STENCIL_TEST); gl.colorMask(false, false, false, false); gl.depthMask(false);
      gl.stencilFunc(gl.ALWAYS, 1, 1); gl.stencilOp(gl.KEEP, gl.KEEP, gl.REPLACE);
      use(ready.mark, view); gl.bindVertexArray(ready.marks.vao);
      gl.bindBuffer(gl.ARRAY_BUFFER, ready.marks.parts[0]); gl.bufferData(gl.ARRAY_BUFFER, marked, gl.DYNAMIC_DRAW, 0, marks);
      gl.disable(gl.DEPTH_TEST); gl.drawArrays(gl.TRIANGLES, 0, marks / 2); gl.enable(gl.DEPTH_TEST);
      gl.colorMask(true, true, true, true); gl.depthMask(true); gl.stencilOp(gl.KEEP, gl.KEEP, gl.KEEP);
      gl.useProgram(ready.pitch.made);
      gl.stencilFunc(gl.EQUAL, 1, 1); things(ready.grass);
      gl.uniform1i(ready.pitch.at.uMany, 0);
      gl.stencilFunc(gl.EQUAL, 0, 1); things(ready.grass);
      gl.disable(gl.STENCIL_TEST);
      // The sky last, where nothing else is
      gl.depthMask(false);
      gl.useProgram(ready.sky.made);
      gl.uniform3fv(ready.sky.at.uF, f); gl.uniform3fv(ready.sky.at.uRight, right); gl.uniform3fv(ready.sky.at.uUp, up); gl.uniform3f(ready.sky.at.uLens, sx, sy, mid);
      gl.bindVertexArray(ready.empty); gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      let count = 0;
      const spot = (x, y, size, dark) => { if (count < SPOTS && dark > 0.004) { spots.set([x, y, size, dark], 4 * count); count++; } };
      spot(ball.x, ball.y, 0.17, 0.55 * Math.exp(-6 * Math.max(0, ball.z)));
      if (spare) spot(spare[0], spare[1], 0.17, 0.55 * Math.exp(-6 * Math.max(0, spare[2])));
      for (const i of order.slice(0, 3).flat()) {
        const s = skeletons[i], [hx, hy, hz] = joint(s, "pelvis");
        spot(hx, hy, 0.60, 0.36 * clamp(1.6 - hz * 0.7, 0, 1));
        for (const [foot, toe] of FEET) {
          const [ax, ay, az] = joint(s, foot), [bx, by, bz] = joint(s, toe);
          spot((ax + bx) / 2, (ay + by) / 2, 0.24, 0.62 * Math.exp(-7 * Math.max(0, Math.min(az - 0.08, bz - 0.03))));
        }
      }
      use(ready.spot, view); gl.bindVertexArray(ready.empty);
      gl.uniform4fv(ready.spot.at.uSpot, spots); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, count);
      use(ready.thing, view);
      things(ready.net);
      gl.depthMask(true); gl.disable(gl.BLEND); gl.bindVertexArray(null);
      return canvas;
    }

    return { draw, warm };
  }

  return { create, bodyMesh, skeleton, BONES, LAMPS };
})();
