// agent_pitch browser frontend — broadcast viewer.
// Adapted from prototypes/ui/viewer.jsx to vanilla DOM (per ADR-0010,
// no framework). Keeps all production data sources: /api/match,
// /api/match/recording, /api/strategy/{team_id}.
//
// Field is rendered to <canvas> with the broadcast palette; score, captions,
// line-ups (broadcast.js, broadcast.css), scrubber, event ticker and status bar
// are HTML around and over it.

// Field dimensions — start at the most-common 100×60 default, but get
// overwritten from meta.field_width / meta.field_height on first
// /api/match fetch (the engine writes these per-match as of 2026-04-25).
// Letting these be mutable means a 5v5 60×40 pitch renders with the right
// aspect ratio and player coordinates instead of a stretched 100×60.
let FIELD_W = 100;
let FIELD_H = 60;

// ── Mutable state ────────────────────────────────────────────────────
let allTicks = [];
let currentTick = 0;
let realTickToIdx = new Map();   // realTick → idx in allTicks (sparse)
let firstRealTick = 0;
let lastRealTick = 0;
let playing = false;
let lastTimestamp = 0;
let playSpeed = 1;               // multiplier on the 10 ticks/sec base rate
let teamFilter = "all";          // all | team_a | team_b
let _tickRate = 10;
let _totalTicks = 0;
let _phaseTransitions = [];
let _playerLabels = {};          // player_id → "A #4"
let _playerNumbers = {};         // player_id → jersey number
let _playerNames = {};           // player_id → display name (empty if absent)
let _eventRows = [];             // cached extracted event rows
let _activeFx = [];              // [{kind, startTick, lifetime, ...}]
let _lastFxScannedTick = -1;     // newest tick we've already extracted fx for
let _matchId = "";
let _seed = "—";
let _logDir = "—";
let _teamADisplay = tr("match.home");
let _teamBDisplay = tr("match.away");

// ── DOM handles ─────────────────────────────────────────────────────
const canvas = document.getElementById("field-canvas");
const ctx = canvas.getContext("2d");
// Hide the canvas until meta.json lands so we never paint a frame at the
// default 100×60 aspect for a non-default pitch (e.g. 5v5 60×40). loadMeta
// flips this back to "visible" once FIELD_W/FIELD_H are synced.
canvas.style.visibility = "hidden";
// Logical (CSS-pixel) canvas size. Set by _resizeCanvas() on init and
// on window resize. Drawing code uses these instead of canvas.width /
// canvas.height (which now hold the DPR-scaled BACKING STORE size).
// They describe the pitch itself; `pitchPad` is the strip of grass around it
// in the 2D view, where a ball out of play rolls on.
let cssW = 800;
let cssH = 480;
let pitchPad = 0;
const PAD_SHARE = 0.045;  // of the pitch width: the boards are 4 m from the line
let _devicePixelRatio = 1;

function _resizeCanvas() {
  // Compute the canvas's display size from pitch-stage's available space,
  // then write it back as inline width/height. This is more reliable than
  // CSS aspect-ratio + max-* constraints, which can produce overflow when
  // grid/flex sizing hasn't settled — particularly on the first paint
  // after navigation. The canvas is guaranteed to fit within pitch-stage
  // (minus padding) and never spills into the scrub bar below.
  const stage = canvas.parentElement;  // .pitch-stage
  const stageRect = stage ? stage.getBoundingClientRect() : null;
  if (stageRect && stageRect.width > 0 && stageRect.height > 0) {
    const cs = getComputedStyle(stage);
    const padX = parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight);
    const padY = parseFloat(cs.paddingTop) + parseFloat(cs.paddingBottom);
    const availW = Math.max(100, stageRect.width  - padX);
    const availH = Math.max(60,  stageRect.height - padY);
    // Aspect from FIELD_W/FIELD_H (per-match values written by engine in meta).
    const aspect = FIELD_W / FIELD_H;
    // Fit-within: pick whichever dimension is the binding constraint.
    const w = Math.min(availW / (1 + 2 * PAD_SHARE), availH / (1 / aspect + 2 * PAD_SHARE));
    cssW = Math.round(w);
    cssH = Math.round(w / aspect);
    pitchPad = Math.round(w * PAD_SHARE);
    // The 3D camera can fill any shape; only the flat pitch has a fixed one.
    if (canvas.classList.contains("view-3d")) {
      cssW = Math.round(availW); cssH = Math.round(availH); pitchPad = 0;
    }
    canvas.style.width  = cssW + 2 * pitchPad + "px";
    canvas.style.height = cssH + 2 * pitchPad + "px";
  } else {
    // Layout not ready — fall back to HTML attrs so we don't produce a
    // 0-byte backing store on first call.
    cssW = Math.max(100, canvas.width || 800);
    cssH = Math.max(60,  canvas.height || 480);
    pitchPad = 0;
  }
  const dpr = window.devicePixelRatio || 1;
  _devicePixelRatio = dpr;
  // Backing store sized for crisp pixels on Retina / 4K.
  canvas.width  = (cssW + 2 * pitchPad) * dpr;
  canvas.height = (cssH + 2 * pitchPad) * dpr;
  // All drawing happens in CSS-pixel coordinates; the transform
  // upscales those onto the high-DPI backing store.
  ctx.setTransform(dpr, 0, 0, dpr, pitchPad * dpr, pitchPad * dpr);
}

// Debounced resize / repaint helper. Used by both the window resize
// listener and the ResizeObserver below.
let _resizeTimer = null;
function _scheduleRepaint() {
  if (_resizeTimer) clearTimeout(_resizeTimer);
  _resizeTimer = setTimeout(() => {
    _resizeCanvas();
    if (allTicks.length > 0) {
      const idx = realTickToIdx.get(currentTick);
      if (idx !== undefined) paintTick(idx);
    }
  }, 50);
}
window.addEventListener("resize", _scheduleRepaint);
// Names and numbers on the pitch are drawn once more when their typeface has arrived.
document.fonts?.ready.then(_scheduleRepaint);

// Observe the PITCH-STAGE (not the canvas itself) so we react to layout
// changes from font swaps / nav pin toggles / window resize, without the
// observer becoming a recursive feedback loop on our own canvas resizes.
if (typeof ResizeObserver !== "undefined") {
  const stage = canvas.parentElement;
  if (stage) new ResizeObserver(_scheduleRepaint).observe(stage);
}
const matchTitle = document.getElementById("match-title");
const teamAName = document.getElementById("team-a-name");
const teamBName = document.getElementById("team-b-name");
const scoreTeamA = document.getElementById("score-team-a");
const scoreTeamB = document.getElementById("score-team-b");
const clockCur = document.getElementById("clock-cur");
const bugPeriod = document.getElementById("bug-period");
const bugAdded = document.getElementById("bug-added");
const onTheBall = document.getElementById("sb-ball");
const captions = document.getElementById("captions");
const stopNotice = document.getElementById("stop-notice");
const scrub = document.getElementById("scrub-bar");
const scrubFill = document.getElementById("scrub-fill");
const scrubMarkers = document.getElementById("scrub-markers");
const tickDisplay = document.getElementById("tick-display");
const playPauseBtn = document.getElementById("play-pause");
const speedPill = document.getElementById("speed-pill");
const eventList = document.getElementById("event-log-list");
const filterPills = document.getElementById("filter-pills");
const sbMatch = document.getElementById("sb-match");

// The conditions of the match, in the status bar.
function _showConditions() {
  sbMatch.textContent = tr("match.conditions", { seed: _seed, length: FIELD_W, width: FIELD_H, rate: _tickRate });
}

// ============================================================================
// Field Renderer (Canvas) — broadcast palette
// ============================================================================

// Goal mouth y-extent is derived per-frame from FIELD_H + _goalHeight (both
// updated from meta.json on /api/match fetch). Real FIFA goal width is 7.32m.
let _goalHeight = 7.32;   // distance between the posts, despite the name
let _crossbar = 2.44;     // metres above the grass (issue #131)
const NET_DEPTH_PX = 10;

// Circle, boxes and spots are given in metres. A small pitch gets smaller ones,
// or they would not fit; on every full pitch they have their real size.
function _markingScale() {
  return Math.min(1, FIELD_W / 90);
}

// Returns the half (1 or 2) the given REAL tick falls in.
function getHalfForTick(realTick) {
  let half = 1;
  for (const t of _phaseTransitions) {
    if (t.tick > realTick) break;
    if (t.old_phase === "half_time" && t.new_phase === "kick_off") half = 2;
  }
  return half;
}

// A moment between two ticks, so that players glide instead of jumping ten times a second.
function _between(tickIdx, fraction) {
  const t = _scene[tickIdx], next = _scene[tickIdx + 1];
  if (!fraction || !next || next.tick !== t.tick + 1) return t;
  const mix = (a, b, limit) => (a && b && Math.hypot(b[0] - a[0], b[1] - a[1]) < limit
    ? [a[0] + (b[0] - a[0]) * fraction, a[1] + (b[1] - a[1]) * fraction] : a);
  const positions = {};
  for (const [pid, p] of Object.entries(t.player_positions || {})) {
    positions[pid] = mix(p, (next.player_positions || {})[pid], 2.5);
  }
  return { ...t, player_positions: positions, ball_position: mix(t.ball_position, next.ball_position, 6),
           ball_height: _ballHeight(t) + (_ballHeight(next) - _ballHeight(t)) * fraction };
}

function paintTick(tickIdx, fraction = 0) {
  if (!allTicks[tickIdx]) return;
  const t = _between(tickIdx, fraction);

  // First-paint init: sync the backing store to display size × DPR.
  // Cheap on subsequent calls (only re-syncs when the rect changes).
  const rect = canvas.getBoundingClientRect();
  if (Math.round(rect.width) !== cssW + 2 * pitchPad || Math.round(rect.height) !== cssH + 2 * pitchPad ||
      window.devicePixelRatio !== _devicePixelRatio) {
    _resizeCanvas();
  }

  // Background — dark broadcast green with mown stripes.
  ctx.fillStyle = "#17291f";
  ctx.fillRect(-pitchPad, -pitchPad, cssW + 2 * pitchPad, cssH + 2 * pitchPad);
  ctx.fillStyle = "#1f3a2a";
  ctx.fillRect(0, 0, cssW, cssH);
  const stripeW = cssW / 10;
  ctx.fillStyle = "#23422f";
  for (let i = 0; i < 10; i += 2) {
    ctx.fillRect(i * stripeW, 0, stripeW, cssH);
  }

  // Field markings (white, semi-transparent)
  const sx = cssW / FIELD_W;
  const sy = cssH / FIELD_H;
  ctx.strokeStyle = "rgba(232, 237, 241, 0.85)";
  ctx.lineWidth = 1.5;

  // The markings have the same size on every full pitch; only small pitches shrink them.
  const scale = _markingScale();
  const centerCircleR = 9.15 * scale;
  const goalAreaDepth = 5.5 * scale;
  const penaltyDepth = 16.5 * scale;
  const penaltySpotDist = 11.0 * scale;
  const penaltyArcRadius = 9.15 * scale;
  // Goal mouth y-extent — centered on the field, span = engine's goal_height.
  // (Engine writes goal_height into meta.json as of 2026-04-25; viewer falls
  // back to FIFA real-world 7.32m if the field doesn't have it.)
  const goalCenterY = FIELD_H / 2;
  const goalTopY    = goalCenterY + _goalHeight / 2;  // larger y = lower-on-screen
  const goalBottomY = goalCenterY - _goalHeight / 2;

  // Outer boundary
  ctx.strokeRect(0, 0, cssW, cssH);
  // Center line
  ctx.beginPath();
  ctx.moveTo(cssW / 2, 0);
  ctx.lineTo(cssW / 2, cssH);
  ctx.stroke();
  // Center circle
  ctx.beginPath();
  ctx.arc(cssW / 2, cssH / 2, centerCircleR * sx, 0, Math.PI * 2);
  ctx.stroke();
  ctx.fillStyle = "rgba(232, 237, 241, 0.85)";
  ctx.beginPath();
  ctx.arc(cssW / 2, cssH / 2, 2, 0, Math.PI * 2);
  ctx.fill();

  // Per-end markings
  const goalAreaY1 = (goalBottomY - goalAreaDepth) * sy;
  const goalAreaY2 = (goalTopY    + goalAreaDepth) * sy;
  const penaltyY1  = (goalBottomY - penaltyDepth) * sy;
  const penaltyY2  = (goalTopY    + penaltyDepth) * sy;
  const fieldCenterYpx = goalCenterY * sy;

  ctx.strokeRect(0, goalAreaY1, goalAreaDepth * sx, goalAreaY2 - goalAreaY1);
  ctx.strokeRect(cssW - goalAreaDepth * sx, goalAreaY1, goalAreaDepth * sx, goalAreaY2 - goalAreaY1);
  ctx.strokeRect(0, penaltyY1, penaltyDepth * sx, penaltyY2 - penaltyY1);
  ctx.strokeRect(cssW - penaltyDepth * sx, penaltyY1, penaltyDepth * sx, penaltyY2 - penaltyY1);

  ctx.beginPath(); ctx.arc(penaltySpotDist * sx, fieldCenterYpx, 2, 0, Math.PI * 2); ctx.fill();
  ctx.beginPath(); ctx.arc(cssW - penaltySpotDist * sx, fieldCenterYpx, 2, 0, Math.PI * 2); ctx.fill();

  const arcHalf = Math.acos((penaltyDepth - penaltySpotDist) / penaltyArcRadius);
  const arcRpx = penaltyArcRadius * sx;
  ctx.beginPath();
  ctx.arc(penaltySpotDist * sx, fieldCenterYpx, arcRpx, -arcHalf, arcHalf);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(cssW - penaltySpotDist * sx, fieldCenterYpx, arcRpx,
          Math.PI - arcHalf, Math.PI + arcHalf);
  ctx.stroke();

  // Goal mouths — defending team's tint at low alpha; bright posts on the inner edge.
  const goalTopPx    = goalTopY    * sy;
  const goalBottomPx = goalBottomY * sy;
  const half = getHalfForTick(currentTick);
  const leftDefender = half === 1 ? "team_a" : "team_b";
  const rightDefender = half === 1 ? "team_b" : "team_a";
  const goalTint = (team) => _readable(_kits[team].shirt) + "4d";  // 30% alpha
  ctx.fillStyle = goalTint(leftDefender);
  const netPx = pitchPad ? 2 * scale * sx : NET_DEPTH_PX;  // behind the line when there is room
  ctx.fillRect(pitchPad ? -netPx : 0, goalBottomPx, netPx, goalTopPx - goalBottomPx);
  ctx.fillStyle = goalTint(rightDefender);
  ctx.fillRect(pitchPad ? cssW : cssW - netPx, goalBottomPx, netPx, goalTopPx - goalBottomPx);
  ctx.strokeStyle = "white"; ctx.lineWidth = 3;
  const leftPost = pitchPad ? 0 : netPx, rightPost = cssW - leftPost;
  ctx.beginPath(); ctx.moveTo(leftPost, goalBottomPx); ctx.lineTo(leftPost, goalTopPx); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(rightPost, goalBottomPx); ctx.lineTo(rightPost, goalTopPx); ctx.stroke();

  // FX overlay (passes/shots/tackles/saves) — drawn UNDER players so dots
  // sit on top of trajectory lines and pulse rings.
  _renderFx(currentTick);

  // Players
  const positions = t.player_positions || {};
  // About two metres across: larger than a man, so that the number can be read, but no more than needed.
  const PLAYER_RADIUS = Math.max(8, Math.min(16, 1.05 * cssW / FIELD_W));
  // `ball_possession` is the TEAM id ("team_a"/"team_b"), not a player id.
  const possessingTeam = t.ball_possession;
  const carrier = _carrierOf(t), beside = _motion.real(_scene);
  const poses = t.ball_position
    ? _motion.frame(_scene, tickIdx, fraction, [...t.ball_position, _ballHeight(t)], carrier).players : {};
  for (const playerId of Object.keys(positions)) {
    const pos = positions[playerId];
    if (!pos || playerId.startsWith("official")) continue;
    const team = playerId.startsWith("team_a") ? "team_a" : "team_b";
    const cx = (pos[0] / FIELD_W) * cssW;
    const cy = (pos[1] / FIELD_H) * cssH;
    // Carrier highlight ring (drawn first so the dot sits on top)
    if (carrier && playerId === carrier) {
      ctx.beginPath();
      ctx.arc(cx, cy, PLAYER_RADIUS + 4, 0, Math.PI * 2);
      ctx.strokeStyle = "rgba(255, 255, 255, 0.85)";
      ctx.lineWidth = 2;
      ctx.stroke();
    }
    const shirt = _slotRoles[playerId.split("~")[0]] === "GK" ? _kits[team].gk : _kits[team].shirt;
    // A point on the side he faces
    if (poses[playerId]) {
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(poses[playerId].pose.heading);
      ctx.beginPath();
      ctx.moveTo(PLAYER_RADIUS + 5, 0); ctx.lineTo(PLAYER_RADIUS - 2, -5); ctx.lineTo(PLAYER_RADIUS - 2, 5);
      ctx.closePath();
      ctx.fillStyle = "rgba(255, 255, 255, 0.85)";
      ctx.fill();
      ctx.restore();
    }
    // Player dot
    ctx.beginPath();
    ctx.arc(cx, cy, PLAYER_RADIUS, 0, Math.PI * 2);
    ctx.fillStyle = shirt;
    ctx.fill();
    // Outline: dark on light shirts, light on dark ones so they stand out
    // from the pitch.
    ctx.strokeStyle = _luminance(shirt) > 0.12 ? "rgba(0, 0, 0, 0.55)" : "rgba(255, 255, 255, 0.75)";
    ctx.lineWidth = 2;
    ctx.stroke();
    // Shirt number
    const who = _occupant(playerId, t.tick);
    const num = _playerNumbers[who] !== undefined
      ? _playerNumbers[who]
      : (parseInt(playerId.split("_").pop(), 10) + 1);
    ctx.fillStyle = _inkOn(shirt);
    ctx.font = `bold ${Math.round(PLAYER_RADIUS * 1.15)}px 'Space Grotesk', -apple-system, sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(String(num), cx, cy);

    // Player name above the dot (only when name is known from roster).
    // On a small pitch they would cover each other: only the man on the ball.
    const nm = _playerNames[who];
    if (nm && (cssW >= 520 || playerId === carrier)) {
      const nameY = cy - PLAYER_RADIUS - 4;
      ctx.font = "500 10px 'Space Grotesk', -apple-system, sans-serif";
      ctx.textBaseline = "bottom";
      // Dark stroke for legibility on light field stripes.
      ctx.lineJoin = "round";
      ctx.lineWidth = 3;
      ctx.strokeStyle = "rgba(0, 0, 0, 0.65)";
      ctx.strokeText(nm, cx, nameY);
      ctx.fillStyle = "rgba(255, 255, 255, 0.95)";
      ctx.fillText(nm, cx, nameY);
    }
  }

  // Ball — when carried, at the edge of the carrier's dot, so that his number stays visible: where it is, or in recordings
  // that have it in the middle of him on the side he faces.
  if (t.ball_position) {
    let [bx, by] = t.ball_position;
    if (carrier && positions[carrier]) {
      const carrierPos = positions[carrier];
      const heading = beside ? Math.atan2(by - carrierPos[1], bx - carrierPos[0]) : poses[carrier] ? poses[carrier].pose.heading : 0;
      const dx = Math.cos(heading), dy = Math.sin(heading);
      // Offset by ~PLAYER_RADIUS in field units. PLAYER_RADIUS is in
      // pixels, so convert back: radius_units = PLAYER_RADIUS * FIELD_W / cssW.
      const offsetUnits = (PLAYER_RADIUS + 4) * FIELD_W / cssW;
      const away = Math.max(offsetUnits, beside ? Math.hypot(bx - carrierPos[0], by - carrierPos[1]) : 0);
      bx = carrierPos[0] + dx * away;
      by = carrierPos[1] + dy * away;
    }
    let bcx = (bx / FIELD_W) * cssW;
    const bcy = (by / FIELD_H) * cssH;
    if (_goalTicks.has(t.tick) && _onPitch(t.ball_position)) {
      // Older recordings stop at the line: show the ball inside the net.
      const inNet = (pitchPad ? -1.2 : 0.7) * NET_DEPTH_PX;
      bcx = t.ball_position[0] < FIELD_W / 2 ? inNet : cssW - inNet;
    }
    // Issue #129: a ball in the air rises off its shadow and looks bigger.
    const lift = carrier && !beside ? 0 : Math.min(15, _ballHeight(t));
    if (lift > 0.3) {
      ctx.fillStyle = "rgba(0, 0, 0, 0.45)";
      ctx.beginPath(); ctx.ellipse(bcx, bcy, 5, 3.5, 0, 0, Math.PI * 2); ctx.fill();
    }
    ctx.font = `${Math.round(13 + lift)}px sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillStyle = "#ffffff";
    ctx.fillText("⚽", bcx, bcy - lift * 0.5 * sy);
  }

  // Score overlay
  if (t.score) {
    const sa = t.score.team_a !== undefined ? t.score.team_a : t.score[0];
    const sb = t.score.team_b !== undefined ? t.score.team_b : t.score[1];
    scoreTeamA.textContent = sa;
    scoreTeamB.textContent = sb;
  }

  // Who has the ball, in the status bar: the man, or the team while it is on its way
  onTheBall.textContent = carrier && _playerLabels[_occupant(carrier, currentTick)]
    || (possessingTeam ? _teamName(possessingTeam) : tr("match.loose_ball"));
  onTheBall.className = possessingTeam || "";
  if (_view3D) _paint3D(tickIdx, 0);
}

// ── 3D view (issue #129) ────────────────────────────────────────────
// Drawn by window.Pitch3D over the flat picture. During playback it runs at
// display rate and blends between ticks; the flat view stays tick by tick.
const _pitch3D = window.Pitch3D.create();
const viewSwitch = document.getElementById("view-switch");
const cameraSwitch = document.getElementById("camera-switch");
const radarSwitch = document.getElementById("radar-switch");
const TRAIL_TICKS = 10;
const BOOTS = ["#f4f6f8", "#16181b", "#e4572e", "#d7f205", "#16181b"];
let _view3D = false;
const _motion = window.Motion3D.create({
  tallOf: (pid, tick) => _bodyHeights[_occupant(pid, tick)] || 0,
  lookOf: (pid, tick) => _looks[_occupant(pid, tick)],
  whoOf: (pid, tick) => { const who = _occupant(pid, tick); return _playerNames[who] || who; },
  roleOf: (pid) => _slotRoles[pid.split("~")[0]] || "",
  fieldOf: () => [FIELD_W, FIELD_H],
  keeper: (pid) => _slotRoles[pid.split("~")[0]] === "GK",
});
let _last3D = { time: 0, tick: 0 };
let _flow = null, _pictureAt = 0;        // in loop(): milliseconds since its last picture, for Pitch3D.pacer()
const replaySwitch = document.getElementById("replay-switch");
const namesSwitch = document.getElementById("names-switch");
const NAMES = ["few", "all", "none"];
let _names = "few";                      // who is named in the 3D view, see Pitch3D.namesOver()
let _replaysOn = true;
let _replay = null;                      // the one that is running, see _startReplay()
try {
  const saved = localStorage.getItem("agentpitch.names");
  if (NAMES.includes(saved)) _names = saved;
} catch { /* private mode */ }
try { _replaysOn = localStorage.getItem("agentpitch.replays") !== "off"; } catch { /* private mode */ }
let _radar = true, _radarAt = null;      // open or folded, and where: null is at the bottom, or where a phone held sideways has room
const _sideways = window.matchMedia("(orientation: landscape) and (max-height: 500px)");
const _radarPlace = () => _radarAt || (_sideways.matches ? [1, 0] : null);
try {
  // On a phone the map hides too much of the pitch, so it starts folded there.
  const saved = localStorage.getItem("agentpitch.radar");
  _radar = saved ? saved !== "off" : Math.min(window.innerWidth, window.innerHeight) > 500 && window.innerWidth > 760;
  const at = JSON.parse(localStorage.getItem("agentpitch.radar-at"));
  if (Array.isArray(at) && at.length === 2 && at.every(Number.isFinite)) _radarAt = at;
} catch { /* private mode */ }

// The whole pitch from above in a small window of the 3D view.
function _setRadar(on) {
  _radar = on;
  const btn = radarSwitch.querySelector("button");
  btn.classList.toggle("active", on);
  btn.setAttribute("aria-pressed", String(on));
  try { localStorage.setItem("agentpitch.radar", on ? "on" : "off"); } catch { /* private mode */ }
  _repaint3D();
}

// Goals and big chances once more in slow motion, or not.
function _setReplays(on) {
  _replaysOn = on;
  const btn = replaySwitch.querySelector("button");
  btn.classList.toggle("active", on);
  btn.setAttribute("aria-pressed", String(on));
  try { localStorage.setItem("agentpitch.replays", on ? "on" : "off"); } catch { /* private mode */ }
}
replaySwitch.addEventListener("click", () => _setReplays(!_replaysOn));

// Names over the players: the few that matter, all, none.
function _setNames(who) {
  _names = who;
  const btn = namesSwitch.querySelector("button");
  btn.dataset.t = `names.${who}`;
  btn.textContent = tr(btn.dataset.t);
  btn.classList.toggle("active", who !== "none");
  try { localStorage.setItem("agentpitch.names", who); } catch { /* private mode */ }
  _repaint3D();
}
const _nextNames = () => _setNames(NAMES[(NAMES.indexOf(_names) + 1) % NAMES.length]);
namesSwitch.addEventListener("click", _nextNames);

function _setView(is3D) {
  _endReplay();
  _view3D = is3D;
  viewSwitch.querySelectorAll("button").forEach((b) =>
    b.classList.toggle("active", (b.dataset.view === "3d") === is3D));
  cameraSwitch.hidden = !is3D;
  radarSwitch.hidden = !is3D;
  replaySwitch.hidden = !is3D;
  namesSwitch.hidden = !is3D;
  canvas.classList.toggle("view-3d", is3D);
  _resizeCanvas();
  try { localStorage.setItem("agentpitch.view", is3D ? "3d" : "2d"); } catch { /* private mode */ }
  const idx = realTickToIdx.get(currentTick);
  if (idx !== undefined) paintTick(idx);
}

function _repaint3D() {
  const idx = realTickToIdx.get(currentTick);
  if (_view3D && idx !== undefined) _paint3D(idx, 0);
}

viewSwitch.addEventListener("click", (e) => {
  const btn = e.target.closest("button[data-view]");
  if (btn) _setView(btn.dataset.view === "3d");
});
cameraSwitch.addEventListener("click", (e) => {
  const btn = e.target.closest("button[data-camera]");
  if (!btn) return;
  _pitch3D.setPreset(btn.dataset.camera);
  cameraSwitch.querySelectorAll("button").forEach((b) => b.classList.toggle("active", b === btn));
  // Which of the two television cameras he likes, the others are for a moment.
  if (/^(tv|wide)$/.test(btn.dataset.camera)) try { localStorage.setItem("agentpitch.camera", btn.dataset.camera); } catch { /* private mode */ }
  _repaint3D();
});
radarSwitch.addEventListener("click", () => _setRadar(!_radar));
// Dragging turns the camera, or moves the small map when it starts there.
let _drag = null, _grip = null, _dragged = 0;
function _radarUnder(e) {
  const box = canvas.getBoundingClientRect();
  return _pitch3D.radarHit((e.clientX - box.left) * cssW / box.width, (e.clientY - box.top) * cssH / box.height);
}
canvas.addEventListener("pointerdown", (e) => {
  if (!_view3D) return;
  _grip = _radarUnder(e);
  _dragged = 0;
  _drag = [e.clientX, e.clientY];
  canvas.setPointerCapture(e.pointerId);
});
canvas.addEventListener("pointermove", (e) => {
  if (!_drag) {
    canvas.style.cursor = _view3D ? { fold: "pointer", move: "move" }[_radarUnder(e)] || "" : "";
    return;
  }
  const dx = e.clientX - _drag[0], dy = e.clientY - _drag[1];
  _dragged += Math.abs(dx) + Math.abs(dy);
  if (_grip) _radarAt = _pitch3D.radarMove(_radarPlace(), dx, dy);
  else _pitch3D.orbit(dx, dy);
  _drag = [e.clientX, e.clientY];
  _repaint3D();
});
for (const end of ["pointerup", "pointercancel"]) {
  canvas.addEventListener(end, () => {
    if (_grip === "fold" && _dragged < 5 && end === "pointerup") _setRadar(!_radar);
    else if (_grip) {
      try { localStorage.setItem("agentpitch.radar-at", JSON.stringify(_radarAt)); } catch { /* private mode */ }
    }
    _drag = _grip = null;
  });
}
canvas.addEventListener("wheel", (e) => {
  if (!_view3D) return;
  e.preventDefault();
  _pitch3D.zoom(Math.exp(e.deltaY * 0.001));
  _repaint3D();
}, { passive: false });

function _ballHeight(t) { return Number(t && t.ball_height) || 0; }

// Recordings since issue #158 follow the ball after it has left the pitch.
function _onPitch(p) {
  return p[0] >= 0 && p[0] <= FIELD_W && p[1] >= 0 && p[1] <= FIELD_H;
}

// A corner, free kick or penalty: from the moment the ball lies on its spot until a second after it was taken.
function _isSetPiece(tick) {
  return _setPieces.some(([from, to]) => tick >= from && tick <= to);
}

// Whose fans are on their feet, how many, and what for: see Broadcast.excitementOf().
function _joyAt(tick) {
  return _excitement.findLast((e) => tick >= e.from && tick <= e.to) || null;
}

// Where the ball will be along the pitch in 0.8, 1.6, 2.4 and 3.2 s, as far as that has been played: the television camera looks ahead.
function _ballSoon(tickIdx) {
  const soon = [];
  for (let n = 8, last = _scene[tickIdx].ball_position[0]; n <= 32; n += 8) {
    const t = _scene[tickIdx + n];
    if (!t || !t.ball_position || t.tick !== _scene[tickIdx].tick + n || Math.abs(t.ball_position[0] - last) > 30) break;
    soon.push(last = t.ball_position[0]);
  }
  return soon;
}

// Who has the ball: the nearest man of the side that does. A ball at his feet is up to two metres away from the middle of him;
// older recordings have it right there, and one that is on its way is nobody's.
function _carrierOf(t) {
  if (!t.ball_possession || !t.ball_position) return null;
  let carrier = null, best = _motion.real(_scene) ? 2 : 0.5;
  for (const [pid, p] of Object.entries(t.player_positions || {})) {
    const d = Math.hypot(p[0] - t.ball_position[0], p[1] - t.ball_position[1]);
    if (pid.startsWith(t.ball_possession) && !pid.includes("~") && d < best) { best = d; carrier = pid; }
  }
  return carrier;
}

function _paint3D(tickIdx, fraction, again = false) {
  const t = _scene[tickIdx];
  if (!t || !t.ball_position || _replay?.on && !again) return;
  const next = _scene[tickIdx + 1];
  const live = next && next.tick === t.tick + 1 && next.ball_position ? next : null;
  const now = t.tick + fraction;
  const mix = (a, b) => a + (b - a) * fraction;
  // Players placed on a spot (kick-off, penalty) jump instead of sliding.
  const between = (a, b, limit) => (b && Math.hypot(b[0] - a[0], b[1] - a[1]) < limit
    ? [mix(a[0], b[0]), mix(a[1], b[1])] : a);

  const ball3 = [...between(t.ball_position, live && live.ball_position, 6),
                 live ? mix(_ballHeight(t), _ballHeight(live)) : _ballHeight(t)];
  const positions = t.player_positions || {};
  const carrier = _carrierOf(t);
  const moved = _motion.frame(_scene, tickIdx, fraction, ball3, carrier);
  const players = [];
  const crewShirt = _crewShirt();
  for (const [pid, { x, y, pose }] of Object.entries(moved.players)) {
    if (pid.startsWith("official")) {
      const dark = crewShirt === "#16191d";
      const change = pid === FOURTH && _changes.find((c) => now >= c.first && now < c.ends), board = change && change.boards.filter((b) => b.tick <= now).pop();
      players.push({ x, y, pose, team: "official", gk: false, flag: pid !== CREW[0] && pid !== FOURTH, board: board && pose.board > 0.3 ? board : null, shirt: crewShirt, tall: pose.man.tall, ink: dark ? "#ffffff" : "#16191d", carrier: false,
        shorts: "#16191d", socks: "#16191d", boots: "#16181b", outline: "rgba(0,0,0,0.55)", number: "", name: "" });
      continue;
    }
    const team = pid.startsWith("team_a") ? "team_a" : "team_b";
    const gk = _slotRoles[pid.split("~")[0]] === "GK";
    const shirt = gk ? _kits[team].gk : _kits[team].shirt;
    const who = _occupant(pid, t.tick);
    const number = _playerNumbers[who] !== undefined
      ? _playerNumbers[who] : parseInt(pid.split("_").pop(), 10) + 1;
    const dark = _luminance(shirt) > 0.12;
    const shorts = dark ? "#1b2126" : "#e8edf1";
    players.push({
      id: pid, x, y, pose, team, gk, shirt, tall: pose.man.tall, ink: _inkOn(shirt), carrier: pid === carrier,
      shorts, socks: shirt, boots: BOOTS[number % BOOTS.length],
      outline: dark ? "rgba(0,0,0,0.55)" : "rgba(255,255,255,0.7)",
      number: String(number), name: _playerNames[who] || "",
    });
  }
  [ball3[0], ball3[1], ball3[2]] = moved.ball;
  if (_goalTicks.has(t.tick) && _onPitch(t.ball_position)) {
    ball3[0] = t.ball_position[0] < FIELD_W / 2 ? -1.2 : FIELD_W + 1.2;
    ball3[1] = t.ball_position[1];
  }
  const trail = [];
  if (!carrier) {
    for (let i = Math.max(0, tickIdx - TRAIL_TICKS); i <= tickIdx; i++) {
      const old = allTicks[i];
      if (!old.ball_position || old.ball_possession) { trail.length = 0; continue; }
      trail.push([old.ball_position[0], old.ball_position[1], _ballHeight(old) + 0.11]);
    }
    if (moved.held) trail.length = 0;           // it is in somebody's hands, or another ball
    if (trail.length) trail.push([ball3[0], ball3[1], ball3[2] + 0.11]);
  }
  const clock = performance.now();
  _pitch3D.render(ctx, cssW, cssH, {
    field: { width: FIELD_W, height: FIELD_H, goalWidth: _goalHeight, crossbar: _crossbar },
    radar: { at: _radarPlace(), folded: !_radar }, players, trail, names: _names, setPiece: _isSetPiece(t.tick), ball: { x: ball3[0], y: ball3[1], z: ball3[2] }, spare: moved.spare, watch: moved.watch, held: moved.held, soon: _ballSoon(tickIdx),
    stage: _changes.find((c) => now >= c.from && now < c.until),
    dt: (clock - _last3D.time) / 1000, time: now / 10, joy: _joyAt(t.tick),
    cut: Math.abs(t.tick - _last3D.tick) > 5, flow: _flow || 0,
  });
  // A picture between two of the playback (a jump, a drag, a new size) says nothing about the speed.
  if (_flow === null) _pictureAt = 0;
  _flow = null;
  _last3D = { time: clock, tick: t.tick };
}

_setRadar(_radar);
_setReplays(_replaysOn);
_setNames(_names);
try { if (localStorage.getItem("agentpitch.view") !== "2d") _setView(true); if (localStorage.getItem("agentpitch.camera") === "wide") cameraSwitch.querySelector("[data-camera=wide]").click(); } catch { /* private mode */ }

// ── Event feed: fold it away to give the pitch the full width ──
function _setFeedCollapsed(collapsed, keep = !_sideways.matches) {
  const sidebar = document.getElementById("event-log-sidebar");
  const btn = document.getElementById("event-feed-toggle");
  if (!sidebar || !btn) return;
  sidebar.classList.toggle("collapsed", collapsed);
  sidebar.parentElement.classList.toggle("event-feed-collapsed", collapsed);
  btn.setAttribute("aria-expanded", String(!collapsed));
  btn.title = tr(collapsed ? "match.feed_show" : "match.feed_hide");
  btn.setAttribute("aria-label", btn.title);
  if (!collapsed) eventList.querySelector(".evt.proximity")?.scrollIntoView({ block: "center" });
  if (!keep) return;
  try { localStorage.setItem("ap:event-feed-collapsed", collapsed ? "1" : "0"); } catch { /* private mode */ }
}
function _toggleFeed() {
  _setFeedCollapsed(!document.getElementById("event-log-sidebar")?.classList.contains("collapsed"));
}
document.getElementById("event-feed-toggle")?.addEventListener("click", _toggleFeed);
document.getElementById("feed-open").addEventListener("click", _toggleFeed);
// On a phone held sideways the picture has the whole screen, and the list opens over it when somebody asks.
function _placeFeed() {
  let folded = _sideways.matches;
  try { folded ||= localStorage.getItem("ap:event-feed-collapsed") === "1"; } catch { /* private mode */ }
  _setFeedCollapsed(folded, false);
}
_sideways.addEventListener("change", _placeFeed);
_placeFeed();

// Seek to a REAL tick number.
function seekToTick(realTick) {
  _endReplay();
  if (allTicks.length === 0) return;
  const clamped = Math.max(firstRealTick, Math.min(lastRealTick, realTick));
  let idx = realTickToIdx.get(clamped);
  let resolvedTick = clamped;
  if (idx === undefined) {
    for (let off = 1; off <= lastRealTick - firstRealTick; off++) {
      if (realTickToIdx.has(clamped + off)) {
        idx = realTickToIdx.get(clamped + off); resolvedTick = clamped + off; break;
      }
      if (realTickToIdx.has(clamped - off)) {
        idx = realTickToIdx.get(clamped - off); resolvedTick = clamped - off; break;
      }
    }
    if (idx === undefined) return;
  }
  currentTick = resolvedTick;
  _reveal(currentTick);
  _syncFxQueue(currentTick);
  paintTick(idx);
  _showTime();
}

/** Where we are: the timeline, the clock and the period. */
function _showTime() {
  _showTick();
  scrub.value = currentTick;
  const span = lastRealTick - firstRealTick || 1;
  const pct = ((currentTick - firstRealTick) / span) * 100;
  scrubFill.style.width = `${pct}%`;
  // Match clock: always 90 minutes, whatever the simulated length; extra time runs on from there.
  clockCur.textContent = _matchClock(currentTick);
  const { name, added } = Broadcast.periodAt(_phaseTransitions, currentTick, _totalTicks, lastRealTick);
  bugPeriod.textContent = tr(`bug.${name}`);
  bugAdded.textContent = added ? `+${added}` : "";
  bugAdded.hidden = !added;
  tickDisplay.title = tr("match.simulated", { time: _formatMMSS(Math.max(_totalTicks, lastRealTick + 1)) });
  window.dispatchEvent(new CustomEvent("renderer:tickChanged", { detail: { tick: currentTick } }));
}

// How many pictures this computer draws in a second, beside the tick: a low number explains a picture that jerks.
let _pictures = { from: 0, n: 0, rate: 0 };
function _countPicture(ts) {
  _pictures.n++;
  if (ts - _pictures.from < 1000) return;
  _pictures = { from: ts, n: 0, rate: Math.round(_pictures.n * 1000 / (ts - _pictures.from)) };
}
function _showTick() {
  const at = `T${String(currentTick).padStart(4, "0")} / ${String(lastRealTick).padStart(4, "0")}`;
  tickDisplay.textContent = playing && _pictures.rate ? `${at} · ${tr("match.pictures", { n: _pictures.rate })}` : at;
}

function _matchClock(tick) {
  return _formatMMSS(_totalTicks ? tick / _totalTicks * 5400 * _tickRate : tick);
}

// "23'" for events, as in a match report.
function _matchMinute(tick) {
  return _totalTicks ? `${Math.floor(tick / _totalTicks * 90) + 1}'` : `T${tick}`;
}

function _formatMMSS(tick) {
  const totalSec = Math.max(0, Math.floor(tick / _tickRate));
  const m = Math.floor(totalSec / 60);
  const s = totalSec % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

// ── Visual FX overlay ───────────────────────────────────────────────
// Two effect families:
//   - Trajectory: pass = thin team-coloured dashed line passer→landing
//                 shot = thick line shooter→approx target with arrowhead
//   - Pulse ring: tackle / save / block at the actor's position, colour
//                 by outcome (green=success, amber=blocked, red=failed)
// Effects live ~10 ticks (1s @ 10 t/s) and fade linearly.

const FX_LIFETIME = 10;

// Map an action's outcome to a ring colour.
function _outcomeColour(action, result, details) {
  if (action === "Tackle") {
    if (result === "controlled") return "#4bdc8b";  // green
    if (result === "blocked")    return "#f2c14b";  // amber
    if (result === "failed")     return "#ff6b6b";  // red
    return "#9aa4ad";                               // grey
  }
  if (details && details.goalkeeper_save === "success") return "#4bdc8b";
  if (details && details.goalkeeper_save === "blocked") return "#f2c14b";
  if (details && details.shot_deflection)               return "#f2c14b";
  return "#9aa4ad";
}

// Walk all actions on `tick`, push fx into `_activeFx`. Idempotent for
// a given tick (caller must avoid re-scanning the same tick).
function _scanTickFx(tick) {
  const idx = realTickToIdx.get(tick);
  if (idx === undefined) return;
  const t = allTicks[idx];
  const positions = t.player_positions || {};
  for (const a of (t.actions || [])) {
    const pid = a.player_id;
    const team = a.team;
    const result = a.result;
    const details = a.details || {};
    const pos = positions[pid];

    // Pass — trajectory from passer to landing.
    if ((a.action === "Pass" || a.action === "Clear") && result === "ok" && pos) {
      const land = Array.isArray(details.landing_pos) ? details.landing_pos
                 : Array.isArray(details.target_pos)  ? details.target_pos : null;
      if (land) {
        _activeFx.push({
          kind: "pass", team,
          x1: pos[0], y1: pos[1], x2: land[0], y2: land[1],
          startTick: tick, lifetime: FX_LIFETIME,
        });
      }
    }
    // Shot — trajectory from shooter toward goal direction. Use the next
    // available tick's ball position as the direction proxy (ball was
    // just kicked, so its motion vector points along the shot path).
    if (a.action === "Shoot" && result === "ok" && pos) {
      let target = null;
      // Look up to 5 ticks ahead for a ball position to define direction.
      for (let off = 1; off <= 5; off++) {
        const next = allTicks[idx + off];
        if (next && next.ball_position) {
          target = next.ball_position; break;
        }
      }
      if (target) {
        _activeFx.push({
          kind: "shot", team,
          x1: pos[0], y1: pos[1], x2: target[0], y2: target[1],
          startTick: tick, lifetime: FX_LIFETIME,
        });
      }
    }
    // Tackle — pulse at tackler position.
    if (a.action === "Tackle" && pos &&
        (result === "controlled" || result === "blocked" || result === "failed")) {
      _activeFx.push({
        kind: "ring", team, color: _outcomeColour("Tackle", result, details),
        x: pos[0], y: pos[1],
        startTick: tick, lifetime: FX_LIFETIME,
      });
    }
    // Save (success / parry) — pulse at GK position.
    if ((details.goalkeeper_save === "success" || details.goalkeeper_save === "blocked") && pos) {
      _activeFx.push({
        kind: "ring", team, color: _outcomeColour(null, null, details),
        x: pos[0], y: pos[1],
        startTick: tick, lifetime: FX_LIFETIME,
      });
    }
    // Defender block (shot deflection) — pulse at blocker position.
    if (details.shot_deflection && pos) {
      _activeFx.push({
        kind: "ring", team, color: _outcomeColour(null, null, details),
        x: pos[0], y: pos[1],
        startTick: tick, lifetime: FX_LIFETIME,
      });
    }
  }
}

// Sync the fx queue with the current tick:
//   - forward jump: scan any unseen ticks in (_lastFxScannedTick, tick]
//   - backward jump: nuke the queue and rebase
function _syncFxQueue(tick) {
  if (tick < _lastFxScannedTick) {
    _activeFx = [];
    _lastFxScannedTick = tick - 1;
  }
  // Skip large catch-ups (e.g. a long scrub forward) — only scan the
  // window of ticks whose effects could still be alive at `tick`.
  const start = Math.max(_lastFxScannedTick + 1, tick - FX_LIFETIME);
  for (let s = start; s <= tick; s++) _scanTickFx(s);
  _lastFxScannedTick = Math.max(_lastFxScannedTick, tick);
  // Prune expired
  _activeFx = _activeFx.filter((fx) => tick - fx.startTick <= fx.lifetime);
}

// Render the active fx queue onto the canvas. Called from paintTick.
function _renderFx(tick) {
  if (_activeFx.length === 0) return;
  for (const fx of _activeFx) {
    const age = tick - fx.startTick;
    if (age < 0 || age > fx.lifetime) continue;
    const t01 = age / fx.lifetime;          // 0..1
    const alpha = Math.max(0, 1 - t01);     // linear fade
    const teamColor = _readable((_kits[fx.team] || _kits.team_a).shirt);
    if (fx.kind === "pass") {
      const x1 = (fx.x1 / FIELD_W) * cssW;
      const y1 = (fx.y1 / FIELD_H) * cssH;
      const x2 = (fx.x2 / FIELD_W) * cssW;
      const y2 = (fx.y2 / FIELD_H) * cssH;
      ctx.save();
      ctx.globalAlpha = alpha * 0.85;
      ctx.strokeStyle = teamColor;
      ctx.lineWidth = 1.5;
      ctx.setLineDash([4, 4]);
      ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
      // Small dot at landing
      ctx.setLineDash([]);
      ctx.fillStyle = teamColor;
      ctx.beginPath(); ctx.arc(x2, y2, 3, 0, Math.PI * 2); ctx.fill();
      ctx.restore();
    } else if (fx.kind === "shot") {
      const x1 = (fx.x1 / FIELD_W) * cssW;
      const y1 = (fx.y1 / FIELD_H) * cssH;
      const x2 = (fx.x2 / FIELD_W) * cssW;
      const y2 = (fx.y2 / FIELD_H) * cssH;
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.strokeStyle = teamColor;
      ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
      // Arrowhead at the destination end
      const ang = Math.atan2(y2 - y1, x2 - x1);
      const ah = 9;  // arrowhead length
      ctx.fillStyle = teamColor;
      ctx.beginPath();
      ctx.moveTo(x2, y2);
      ctx.lineTo(x2 - ah * Math.cos(ang - Math.PI / 6), y2 - ah * Math.sin(ang - Math.PI / 6));
      ctx.lineTo(x2 - ah * Math.cos(ang + Math.PI / 6), y2 - ah * Math.sin(ang + Math.PI / 6));
      ctx.closePath(); ctx.fill();
      ctx.restore();
    } else if (fx.kind === "ring") {
      const cx = (fx.x / FIELD_W) * cssW;
      const cy = (fx.y / FIELD_H) * cssH;
      // Ring expands from PLAYER_RADIUS+2 to PLAYER_RADIUS+22 over lifetime.
      const r = 15 + 22 * t01;
      ctx.save();
      ctx.globalAlpha = alpha * 0.9;
      ctx.strokeStyle = fx.color;
      ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke();
      ctx.restore();
    }
  }
}

// ── Level of detail (issue #279) ────────────────────────────────────
// What of a match is played: everything, the key moments, or the goals.
// Seconds before and after an event that belong to it.
const MOMENTS = {
  "ev-goal": [12, 2.8], "ev-shot": [6, 3], "ev-save": [5, 2], "ev-save-blocked": [5, 2],
  "ev-foul": [3, 5], "ev-offside": [4, 3], "corner": [0.5, 5], "sub": [1, 5],
};
const CLIP_GAP = 20;   // ticks: moments closer together than this are played as one

function _momentOf(ev) {
  return MOMENTS[ev.cls] || MOMENTS[ev.kind] || null;
}

// Does this row of the event feed belong to the level?
function _inLevel(ev, level) {
  if (level === "all") return true;
  if (ev.cls && ev.cls.startsWith("ev-phase")) return level === "key" || ev.cls === "ev-phase-major";
  return level === "goals" ? ev.cls === "ev-goal" : !!_momentOf(ev);
}

// The parts of the match a level plays: [first tick, last tick], in order, without overlaps.
function _clipsFor(rows, level, first, last) {
  if (level === "all") return [];
  const clips = [];
  const parts = rows.filter((ev) => (level === "goals" ? ev.cls === "ev-goal" : _momentOf(ev)))
    .map((ev) => { const m = _momentOf(ev); return [Math.max(first, ev.tick - 10 * m[0]), Math.min(last, ev.tick + 10 * m[1])]; })
    .sort((a, b) => a[0] - b[0]);
  for (const [from, to] of parts) {
    const before = clips[clips.length - 1];
    if (before && from <= before[1] + CLIP_GAP) before[1] = Math.max(before[1], to);
    else clips.push([from, to]);
  }
  return clips;
}

// The tick to play after `tick`: the next one, or the start of the next part; null when there is none.
// `roaming`: the viewer went to a place outside the parts, so play on from there until the next one.
function _nextTick(clips, tick, roaming) {
  if (clips.length === 0 || roaming || clips.some(([from, to]) => tick + 1 >= from && tick + 1 <= to)) return tick + 1;
  const next = clips.find(([from]) => from > tick);
  return next ? next[0] : null;
}
// ── End of level of detail ──────────────────────────────────────────

let _level = "all";
// Nobody is told what has not happened yet: list, timeline and report know the match up to the farthest moment somebody
// has watched. Whoever wants to know more switches it on.
let _known = 0;
let _ahead = false;
try { _ahead = localStorage.getItem("agentpitch.ahead") === "on"; } catch { /* private mode */ }
const _seenAll = () => lastRealTick > 0 && _known >= lastRealTick && !_following;
const _tellAll = () => _ahead || _seenAll();
let _clips = [];
let _roaming = false;
const levelPill = document.getElementById("level-pill");

function _inClip(tick) { return _clips.some(([from, to]) => tick >= from && tick <= to); }

// Work out the parts to play, the feed and the marks on the timeline, from _eventRows.
function _applyLevel(level) {
  _level = level;
  _clips = _clipsFor(_eventRows, level, firstRealTick, lastRealTick);
  _levelButtons();
  renderEventRows();
  renderScrubMarkers();
}

// How long a level takes, or that it has nothing, would say how many goals there will be.
function _levelButtons() {
  for (const b of levelPill.querySelectorAll("button")) {
    const on = b.dataset.level === _level, parts = _clipsFor(_eventRows, b.dataset.level, firstRealTick, lastRealTick);
    b.classList.toggle("active", on);
    b.setAttribute("aria-pressed", String(on));
    b.disabled = _tellAll() && b.dataset.level !== "all" && allTicks.length > 0 && parts.length === 0;
    const ticks = b.dataset.level === "all" ? lastRealTick - firstRealTick : parts.reduce((n, [from, to]) => n + to - from, 0);
    const help = tr(`match.level_help.${b.dataset.level}`);
    b.title = b.disabled ? tr("match.level_none") : _tellAll() && ticks > 0 ? tr("match.level_length", { help, time: _formatMMSS(ticks) }) : help;
  }
}

function _setLevel(level) {
  if (level !== "all" && allTicks.length && !_clipsFor(_eventRows, level, firstRealTick, lastRealTick).length) {
    _showCaption({ what: tr("match.level_none") }, STOP_SHOW_MS);
    return;
  }
  _applyLevel(level);
  _roaming = false;
  if (_clips.length > 0 && !_inClip(currentTick)) seekToTick((_clips.find(([from]) => from > currentTick) || _clips[0])[0]);
}

levelPill.addEventListener("click", (e) => {
  const btn = e.target.closest("button[data-level]");
  if (btn) _setLevel(btn.dataset.level);
});

// Going somewhere by hand: outside the chosen parts the match plays on from there.
function _goTo(tick) {
  seekToTick(tick);
  _roaming = _clips.length > 0 && !_inClip(currentTick);
}

// A computer that draws fewer pictures than there are ticks still shows one second of play in one second: ticks at which
// nothing has to happen are passed over, four at most, so that nobody seems to jump. Returns how many of `most`.
function _passOver(from, most) {
  let n = 0;
  while (n < Math.min(4, most)) {
    const at = from + n, to = at + 1;
    if (to >= lastRealTick || !realTickToIdx.has(to) || _nextTick(_clips, at, _roaming) !== to) break;
    if (_goalTicks.has(at) || _goalTicks.has(to) || _halfBetween(at, to) !== null || _stops.some((s) => s.whistle && s.tick === to)) break;
    if (!_following && _replayDue(at, to + 1)) break;
    n++;
  }
  return n;
}

// ── Playback loop ───────────────────────────────────────────────────
function loop(ts) {
  _flow = _pictureAt ? ts - _pictureAt : 0;
  _pictureAt = playing || _replay ? ts : 0;
  _countPicture(ts);
  if (_replay) {
    _runReplay(ts);
    lastTimestamp = ts;
  } else if (playing && ts < _holdUntil) {
    // Holding on a goal or a kick-off: repaint for the confetti only.
    paintTick(realTickToIdx.get(currentTick));
    _drawConfetti(ts);
    lastTimestamp = ts;
  } else if (playing && allTicks.length > 0) {
    const deltaMs = Math.min(600, ts - lastTimestamp);
    // 10 ticks/sec base × playSpeed → tick interval = 100 / playSpeed ms
    const interval = 100 / playSpeed;
    if (deltaMs >= interval) {
      if (_roaming && _inClip(currentTick + 1)) _roaming = false;
      const waits = _following && _starved && lastRealTick - currentTick < STOCK * playSpeed;
      const skipped = waits ? 0 : _passOver(currentTick, Math.floor(deltaMs / interval) - 1);
      currentTick += skipped;
      let next = _nextTick(_clips, currentTick, _roaming);
      const over = next === null;       // the last part is over: on to the final whistle
      if (over) next = lastRealTick;
      while (next <= lastRealTick && !realTickToIdx.has(next)) next++;
      const again = _following ? null : _replayDue(currentTick, over ? Infinity : next);
      if (again) {
        _startReplay(again, ts);
      } else if (_following && (over || next > lastRealTick || waits)) {
        _starved = true;      // wait for a few seconds of play rather than go on by fits and starts
      } else if (over || next > lastRealTick) {
        if (over) seekToTick(lastRealTick);
        _showBreak("full_time", lastRealTick);
        playing = false;
        playPauseBtn.textContent = "▶";
        _wakeControls();
      } else {
        _starved = false;
        const from = currentTick;
        seekToTick(next);
        if (next - from > CLIP_GAP) _showCut();
        _holdAfterAdvance(from, next, ts);
      }
      // Keep the rest of the time, so that the match runs at an even pace.
      lastTimestamp = ts - Math.min(interval, deltaMs - (skipped + 1) * interval);
    } else {
      const idx = realTickToIdx.get(currentTick);
      if (idx !== undefined) (_view3D ? _paint3D : paintTick)(idx, deltaMs / interval);
    }
  }
  requestAnimationFrame(loop);
}
requestAnimationFrame(loop);

// ── Replays ─────────────────────────────────────────────────────────
// After a goal, and after a big chance when play stops, playback rests and shows it again from another place.
// The match itself does not move meanwhile: clock, score, feed and timeline stay at the tick where it rests.
const WIPE_MS = 640, REPLAY_REST_MS = 600;
const replayMark = document.getElementById("replay-mark"), replayWipe = document.getElementById("replay-wipe");
let _replays = [];           // Broadcast.replaysOf()
let _excitement = [];        // Broadcast.excitementOf()
let _replayed = null;        // shown already; going back before it shows it once more

/** The replay to show before playback goes from tick `at` to `next`. */
function _replayDue(at, next) {
  if (_replayed && at <= _replayed.tick) _replayed = null;
  // At four times the speed one wants to get on. (A match that is still being played has none either, see loop().)
  if (!_replaysOn || !_view3D || !_pitch3D.works || playSpeed >= 4) return null;
  const due = _replays.find((r) => r.tick <= at && r.show >= at && r.show < next && (_level !== "goals" || r.kind === "goal"));
  return due && due.tick !== _replayed?.tick ? due : null;
}

function _wipe() {
  if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return 0;
  replayWipe.hidden = false;
  for (const an of replayWipe.getAnimations({ subtree: true })) { an.cancel(); an.play(); }
  return WIPE_MS / 2;
}

function _startReplay(what, ts) {
  _replayed = what;
  // The picture changes when the wipe covers it: at `begin`, and back at `end`.
  _replay = { what, at: what.from, last: ts, on: false, begin: ts + _wipe(), rest: 0, end: 0 };
}

function _runReplay(ts) {
  const r = _replay, passed = Math.min(100, ts - r.last);
  r.last = ts;
  if (ts < r.begin) return;
  if (!r.on) {
    r.on = true;
    const shot = _scene[realTickToIdx.get(r.what.shot)], men = Object.values((shot && shot.player_positions) || {});
    _pitch3D.film(window.Pitch3D.angleOf(r.what, { width: FIELD_W, height: FIELD_H }, men));
    replayMark.hidden = false;
  }
  if (r.end && ts >= r.end) { _endReplay(false); return; }
  if (r.at < r.what.to) r.at = Math.min(r.what.to, r.at + passed / 100 * Broadcast.replayPace(r.what, r.at) * (playSpeed > 1 ? 1.5 : 1));
  else if (!r.rest) r.rest = ts + REPLAY_REST_MS;
  else if (!r.end && ts >= r.rest) r.end = ts + _wipe();
  const idx = realTickToIdx.get(Math.floor(r.at));
  if (idx !== undefined) _paint3D(idx, r.at % 1, true);
}

/** Back to the match, at once if somebody does not want to see it. */
function _endReplay(skipped = true) {
  if (!_replay) return;
  _replay = null;
  _pitch3D.film(null);
  replayMark.hidden = true;
  if (skipped) replayWipe.hidden = true;
  lastTimestamp = performance.now();
  const idx = realTickToIdx.get(currentTick);
  if (idx !== undefined) paintTick(idx);
}
replayWipe.addEventListener("animationend", () => { replayWipe.hidden = true; });

// Any key and any click on the picture or its controls end it; what they do otherwise, they do as well.
window.addEventListener("keydown", (e) => {
  if (_replay && !/^(Shift|Control|Alt|Meta)$/.test(e.key)) _endReplay();
}, true);
document.querySelector(".pitch-wrap").addEventListener("pointerdown", (e) => {
  if (!_replay) return;
  _endReplay();
  if (e.target === canvas) e.stopPropagation();      // only that: it does not turn the camera
}, true);
document.querySelector(".pitch-wrap").addEventListener("wheel", () => _endReplay(), { capture: true, passive: true });
// ── End of the replays ──────────────────────────────────────────────

function _showCut() {
  const stage = canvas.parentElement;
  stage.classList.remove("stage-cut");
  void stage.offsetWidth;
  stage.classList.add("stage-cut");
}

playPauseBtn.addEventListener("click", () => {
  playing = !playing;
  // At the end, play starts again from the beginning.
  if (playing && currentTick >= lastRealTick && allTicks.length > 0) { _roaming = false; seekToTick(_clips.length ? _clips[0][0] : firstRealTick); }
  playPauseBtn.textContent = playing ? "❚❚" : "▶";
  if (playing) lastTimestamp = performance.now();
  if (playing) _hideLineup();
  _wakeControls();
});

scrub.addEventListener("input", () => _goTo(parseInt(scrub.value)));

// Speed pill — pick playback rate
speedPill.addEventListener("click", (e) => {
  const btn = e.target.closest("button[data-speed]");
  if (!btn) return;
  playSpeed = parseFloat(btn.dataset.speed);
  speedPill.querySelectorAll("button").forEach((b) =>
    b.classList.toggle("active", b === btn));
});

// A click with the mouse does not keep the keys on that button: Space goes on playing.
document.querySelector(".body")?.addEventListener("click", (e) => { if (e.detail) e.target.closest("button")?.blur(); });

window.addEventListener("keydown", (e) => {
  // Only while the pitch is on the screen, and not where the key is needed for something else:
  // in fields, and on a control that was reached with the keyboard. The timeline is a field too,
  // but the keys mean the same there.
  const t = e.target;
  if (!canvas.offsetParent || e.defaultPrevented) return;
  if (t && t !== scrub && t.matches?.("input, textarea, select, [contenteditable]")) return;
  if (e.code === "Space") {
    if (t && t !== playPauseBtn && t.matches?.("button:focus-visible, a:focus-visible")) return;
    e.preventDefault();
    playPauseBtn.click();
  } else if (e.code === "ArrowLeft" || e.code === "ArrowRight") {
    e.preventDefault();
    _goTo(currentTick + (e.shiftKey ? 500 : 50) * (e.code === "ArrowLeft" ? -1 : 1));
  } else if (e.key === "?") {
    _toggleKeys();
  } else if (e.code === "Escape") {
    if (keysHelp.hidden) _hideLineup();
    else _toggleKeys();
  } else if (!e.ctrlKey && !e.metaKey && !e.altKey) {
    KEYS[e.code]?.(e);
  }
});

// Every key with one meaning; those of the 3D view do nothing in the flat one.
const _in3D = (action) => (e) => { if (_view3D) action(e); };
const _nextEvent = (step) => {
  const rows = _eventRows.filter((ev) => !ev.settled && ev.cls !== "ev-phase" && _inLevel(ev, "key"));
  const lead = (ev) => Math.max(firstRealTick, ev.tick - 30);
  const ev = step > 0 ? rows.find((r) => lead(r) > currentTick) : rows.findLast((r) => lead(r) < currentTick - 15);
  if (ev) _goTo(lead(ev));
};
const _nextSpeed = (step) => {
  const speeds = [...speedPill.querySelectorAll("button")], at = speeds.findIndex((b) => b.classList.contains("active"));
  speeds[Math.max(0, Math.min(speeds.length - 1, at + step))].click();
};
const _camera = (n) => _in3D(() => cameraSwitch.querySelectorAll("button")[n].click());
const KEYS = {
  Comma: () => _goTo(currentTick - 1), Period: () => _goTo(currentTick + 1),
  BracketLeft: () => _nextEvent(-1), BracketRight: () => _nextEvent(1),
  Minus: () => _nextSpeed(-1), Equal: () => _nextSpeed(1),
  Digit1: _camera(0), Digit2: _camera(1), Digit3: _camera(2), Digit4: _camera(3), Digit5: _camera(4),
  KeyV: () => _setView(!_view3D), KeyM: _in3D(() => _setRadar(!_radar)), KeyN: _in3D(_nextNames), KeyR: _in3D(() => _setReplays(!_replaysOn)),
  KeyA: () => { if (!aheadButton.hidden) _setAhead(!_ahead); }, KeyE: _toggleFeed, KeyL: () => lineupButton.click(), KeyS: () => document.getElementById("stats-toggle").click(),
  KeyF: _fullScreen,
};

function _fullScreen() {
  if (document.fullscreenElement) document.exitFullscreen();
  else canvas.closest(".pitch-wrap").requestFullscreen?.().catch(() => { /* not allowed here */ });
}

// A small list of the keys, over the picture.
const keysHelp = document.getElementById("keys-help"), keysButton = document.getElementById("keys-toggle");
const KEY_LIST = [["Space", "play"], ["← →", "five"], [", .", "tick"], ["[ ]", "event"], ["− +", "speed"], ["1 2 3 4 5", "camera"], ["V", "view"], ["F", "full"],
  ["S", "stats"], ["L", "lineup"], ["E", "feed"], ["A", "ahead"], ["M", "map"], ["N", "names"], ["R", "replays"], ["?", "help"]];
function _toggleKeys() {
  if (keysHelp.hidden) {
    const title = document.createElement("h2"), list = document.createElement("dl");
    title.textContent = tr("keys.title");
    for (const [keys, what] of KEY_LIST) {
      const dt = document.createElement("dt"), dd = document.createElement("dd");
      for (const key of keys.split(" ")) { const k = document.createElement("kbd"); k.textContent = key; dt.append(k); }
      dd.textContent = tr(`keys.${what}`);
      list.append(dt, dd);
    }
    keysHelp.replaceChildren(title, list);
  }
  keysHelp.hidden = !keysHelp.hidden;
  keysButton.setAttribute("aria-pressed", String(!keysHelp.hidden));
}
keysButton.addEventListener("click", _toggleKeys);
keysHelp.addEventListener("click", _toggleKeys);

// ============================================================================
// Event Log (ticker)
// ============================================================================

// ── Kits (issue #41) ────────────────────────────────────────────────
// meta.teams.<side>.color / gk_color, resolved by the engine so the two sides
// never clash. Matches recorded without colours keep the default palette.
const _DEFAULT_KITS = {
  team_a: { shirt: "#f2a44b", gk: "#f2a44b" },
  team_b: { shirt: "#b08cff", gk: "#b08cff" },
};
let _kits = _DEFAULT_KITS;
let _slotRoles = {};  // slot id → role of the starting line-up
let _bodyHeights = {};  // roster id → metres (issue #131)
let _looks = {};        // roster id → what the team file says about how he looks

function _rgb(hex) { return [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)); }
function _luminance(hex) {
  const [r, g, b] = _rgb(hex).map((v) => {
    const c = v / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
// The same colour on the side away from the light.
function _inkOn(hex) { return _luminance(hex) > 0.22 ? "#0d1014" : "#ffffff"; }
// Lighten a shirt colour until it reads as text on the dark interface.
function _readable(hex) {
  let rgb = _rgb(hex);
  const toHex = () => "#" + rgb.map((v) => Math.round(v).toString(16).padStart(2, "0")).join("");
  for (let i = 0; i < 20 && _luminance(toHex()) < 0.22; i++) {
    rgb = rgb.map((v) => v + (255 - v) * 0.12);
  }
  return toHex();
}

function _applyKits(teams) {
  const kits = {};
  _slotRoles = {};
  _bodyHeights = {};
  _looks = {};
  for (const side of ["team_a", "team_b"]) {
    const t = teams && teams[side];
    kits[side] = t && t.color
      ? { shirt: t.color, gk: t.gk_color || t.color } : _DEFAULT_KITS[side];
    for (const p of (Array.isArray(t) ? t : (t && t.roster) || [])) _slotRoles[p.player_id] = p.role;
    for (const p of [...((t && t.roster) || []), ...((t && t.bench) || [])]) {
      if (p.height_cm) _bodyHeights[p.player_id] = p.height_cm / 100;
      if (p.look) _looks[p.player_id] = p.look;
    }
  }
  for (const kit of Object.values(kits)) kit.ink = _inkOn(kit.shirt);
  _kits = kits;
  // Only the match widgets take the team colours; --a is also the app accent.
  // --a and --b are light enough for text on the dark page, --a-shirt and --b-shirt the colours as they are.
  for (const sel of ["#score-bug", "#event-log-list", "#sb-ball", "#scrub-markers", "#scrub-teams", "#break-notice", "#replay-wipe", "#match-stats-panel"]) {
    const el = document.querySelector(sel);
    if (!el) continue;
    for (const [v, kit] of [["--a", kits.team_a], ["--b", kits.team_b]]) {
      el.style.setProperty(v, _readable(kit.shirt));
      el.style.setProperty(`${v}-shirt`, kit.shirt);
      el.style.setProperty(`${v}-ink`, kit.ink);
    }
  }
}

// ── Goal celebration (issue #41) ────────────────────────────────────
// Playback holds with the ball in the net, then again at the kick-off line-up,
// because the engine records no ticks during the pause between the two.
const GOAL_HOLD_MS = 900;
const KICKOFF_HOLD_MS = 400;
let _goalTicks = new Map();  // tick → scoring team
let _holdUntil = 0;
let _confetti = [];

function _indexGoals(ticks) {
  _goalTicks = new Map();
  let prev = null;
  for (const t of ticks) {
    const s = t.score;
    if (s && prev) {
      if (s.team_a > prev.team_a) _goalTicks.set(t.tick, "team_a");
      else if (s.team_b > prev.team_b) _goalTicks.set(t.tick, "team_b");
    }
    if (s) prev = s;
  }
  const who = (slot, tick) => slot && _occupant(slot, tick);
  _replays = Broadcast.replaysOf(ticks, FIELD_W);
  _excitement = Broadcast.excitementOf(ticks);
  _goals = Broadcast.goalsOf(ticks).map((g) => ({ ...g, slot: g.scorer, scorer: who(g.scorer, g.tick), assist: who(g.assist, g.tick) }));
}

function _holdAfterAdvance(from, to, now) {
  if (_goalTicks.has(to)) {
    _holdUntil = now + GOAL_HOLD_MS;
    const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!reduced) _spawnConfetti(_goalTicks.get(to), now);
  } else if (_halfBetween(from, to) !== null) {
    _showBreak("half_time", _halfBetween(from, to));
    _holdUntil = now + BREAK_HOLD_MS / Math.max(1, playSpeed);
  } else if (_goalTicks.has(from)) {
    _holdUntil = now + KICKOFF_HOLD_MS;
  } else if (_stops.some((s) => s.whistle && s.tick === to)) {
    _holdUntil = now + WHISTLE_HOLD_MS / Math.max(1, playSpeed);
  }
}

function _spawnConfetti(team, now) {
  const colors = [_kits[team].shirt, _readable(_kits[team].shirt), "#ffffff", "#ffd60a"];
  _confetti = Array.from({ length: 90 }, (_, i) => ({
    x: Math.random() * cssW, y: -Math.random() * cssH * 0.4,
    vx: (Math.random() - 0.5) * 60, vy: cssH * (0.5 + Math.random() * 0.6),
    spin: Math.random() * 6, size: 4 + Math.random() * 5,
    color: colors[i % colors.length], born: now,
  }));
}

function _drawConfetti(now) {
  for (const c of _confetti) {
    const s = (now - c.born) / 1000;
    ctx.save();
    ctx.globalAlpha = Math.max(0, Math.min(1, 1.6 - s));
    ctx.translate(c.x + c.vx * s, c.y + c.vy * s);
    ctx.rotate(c.spin * s * 3);
    ctx.fillStyle = c.color;
    ctx.fillRect(-c.size / 2, -c.size / 4, c.size, c.size / 2);
    ctx.restore();
  }
}

// Issue #101: a substitute keeps the slot id of the player they replaced, so
// "who is team_a_10?" depends on the tick. _substitutions is sorted by tick.
let _substitutions = [];
let _labelTick = Infinity;  // tick that _label() resolves slots for

function _ingestSubstitutions(allTicksData) {
  _substitutions = [];
  for (const t of allTicksData) {
    for (const a of (t.actions || [])) {
      const d = a.details || {};
      if (d.substitution) _substitutions.push({ tick: t.tick, slot: d.slot, on: d.player_on, off: d.player_off, team: d.team, reason: d.reason,
        ...(d.from && d.to && d.off_tick > t.tick ? { from: d.from, to: d.to, offTick: d.off_tick, onTick: d.on_tick || d.off_tick } : {}) });
    }
  }
}

function _occupant(pid, tick) {
  if (pid.includes("~")) return pid.split("~")[1];      // a man on his way off, see _setStage()
  let who = pid;
  for (const s of _substitutions) {
    if (s.tick > tick) break;
    if (s.slot === pid) who = s.on;
  }
  return who;
}

// What is drawn: the recorded ticks, and in them the men who leave the pitch. A recording has only
// those who play, so a substituted or dismissed player would vanish from one picture to the next.
let _scene = [];
let _sceneOf = null;

// ── The officials ───────────────────────────────────────────────────
// A referee and two assistants, drawn in the 3D view only: the engine knows no such men. The referee runs
// after play on his diagonal and keeps out of the way and of the penalty area; each assistant keeps level with the last defender
// but one, or with the ball, in his half.
let _crew = [];                 // where the three are after the last tick of the scene
const CREW = ["official_0", "official_1", "official_2"];

// How deep he is in a penalty area: metres from its edge, or 0. `long` and `half` are 16.5 and 20.16, or those of the goal area.
function _inBox(x, y, long, half) {
  return Math.max(0, Math.min(long - Math.min(x, FIELD_W - x), half - Math.abs(y - FIELD_H / 2)));
}

// The best place for the referee: 10 to 20 m from the ball, behind it, with the ball between him and the assistant of
// that half, out of the way of a pass and of everybody, and outside the penalty area.
function _refereePlace(ball, men, owner, attacks, from) {
  const other = ball[0] > FIELD_W / 2 ? 1 : -1;            // on which side of the ball the other touchline is
  const at = Object.keys(men).map((pid) => [men[pid][0], men[pid][1], pid.startsWith(owner || "-")]).filter((p) => Math.abs(p[0] - ball[0]) < 32);
  let best = null, least = Infinity;
  const look = (x, y) => {
    if (x < 2 || x > FIELD_W - 2 || y < 3 || y > FIELD_H - 3) return;
    const dx = x - ball[0], dy = y - ball[1], far = Math.hypot(dx, dy);
    let cost = 0.9 * Math.max(0, 11 - far) + 0.5 * Math.max(0, far - 17) + 0.25 * Math.max(0, attacks * dx + 4) + 0.3 * Math.max(0, 5 - other * dy);
    const deep = _inBox(x, y, 17.5, 21.2);
    if (deep) cost += 8 + 2 * deep;
    if (from) cost += 0.10 * Math.hypot(x - from[0], y - from[1]);
    if (cost >= least) return;
    for (const [px, py, mate] of at) {
      const ex = x - px, ey = y - py, gap = ex * ex + ey * ey;
      if (gap < 12) cost += 1.4 * (3.5 - Math.sqrt(gap));
      if (!mate) continue;
      // Between the man on the ball and somebody he can play to.
      const lx = px - ball[0], ly = py - ball[1], long = Math.hypot(lx, ly), along = (dx * lx + dy * ly) / Math.max(1, long);
      if (long > 4 && long < 30 && along > 1 && along < long) cost += 1.6 * Math.max(0, 1 - Math.abs(dx * ly - dy * lx) / long / 2.5);
    }
    if (cost < least) { least = cost; best = [x, y]; }
  };
  for (const far of [11, 14.5, 19]) for (let k = 0; k < 12; k++) look(ball[0] + far * Math.cos(k * Math.PI / 6), ball[1] + far * Math.sin(k * Math.PI / 6));
  if (from) look(from[0], from[1]);
  return best || [FIELD_W / 2, FIELD_H / 2];
}

function _crewTargets(t, men, before, soon) {
  const ball = t.ball_position;
  // One look at everybody: where the keeper of the first team is, and of each team the two farthest to either side.
  let keeper = null;
  const ends = { team_a: [-1e9, -1e9, 1e9, 1e9], team_b: [-1e9, -1e9, 1e9, 1e9] };
  for (const pid in men) {
    const at = men[pid][0], far = pid.startsWith("team_b") ? ends.team_b : ends.team_a;
    if (keeper === null && far === ends.team_a && _slotRoles[pid] === "GK") keeper = at;
    if (at > far[0]) { far[1] = far[0]; far[0] = at; } else if (at > far[1]) far[1] = at;
    if (at < far[2]) { far[3] = far[2]; far[2] = at; } else if (at < far[3]) far[3] = at;
  }
  const right = (keeper ?? 0) > FIELD_W / 2 ? "team_a" : "team_b";      // who defends the goal on the right
  const attacks = t.ball_possession === right ? -1 : t.ball_possession ? 1 : before.way;
  const near_ = before.length ? before[0].at : null;
  // Where he wants to be is a choice he makes twice a second, not with every step of the ball.
  if (!before.place || t.tick - before.place.tick >= 6 || t.tick < before.place.tick) before.place = { tick: t.tick, at: _refereePlace(soon || ball, men, t.ball_possession, attacks, near_) };
  let [x, y] = before.place.at;
  // At a foul he goes there, and nearer still when he has a card to show.
  const call = before.call;
  if (call && t.tick - call.tick < (call.card ? 45 : 25)) {
    const from = _crew.length ? _crew[0].at : [x, y], off = Math.hypot(from[0] - call.spot[0], from[1] - call.spot[1]) || 1, stop = call.card ? 3.5 : 9;
    x = call.spot[0] + (from[0] - call.spot[0]) / off * Math.min(off, stop); y = call.spot[1] + (from[1] - call.spot[1]) / off * Math.min(off, stop);
  }
  const line = (side) => {
    const team = side > 0 ? right : right === "team_a" ? "team_b" : "team_a", deep = (v) => (side > 0 ? v : FIELD_W - v);
    const at = Math.min(FIELD_W, Math.max(FIELD_W / 2, deep(ends[team][side > 0 ? 1 : 3]), deep(ball[0])));
    return side > 0 ? at : FIELD_W - at;
  };
  return { way: attacks, at: [[Math.max(3, Math.min(FIELD_W - 3, x)), Math.max(3, Math.min(FIELD_H - 3, y))], [line(1), -0.9], [line(-1), FIELD_H + 0.9]] };
}

// Adds the three to the ticks from `from` on. They start late, speed up gently and stop: nobody is always exactly in place.
function _addCrew(from) {
  if (FIELD_W < 80) return;                 // small-sided games have none
  if (!from) _crew = [];
  for (let i = from; i < _scene.length; i++) {
    const t = _scene[i], men = t.player_positions;       // unpacked once, not at every use
    if (!t.ball_position || !men) continue;
    for (const { details: d } of t.actions || []) {
      if (d && d.cards) _crew.call = { tick: t.tick, card: true, offside: false, spot: men[d.cards[0].player] || t.ball_position };
      // Who will show a card goes to the man at once, and has it out two seconds later.
      const due = d && d.foul && _scene.slice(i, i + 45).flatMap((n) => n.actions || []).find((o) => o.details && o.details.cards);
      if (d && d.restart_type && (d.foul || d.offside)) _crew.call = due ? { tick: t.tick, card: true, offside: false, spot: men[due.details.cards[0].player] || t.ball_position } : { tick: t.tick, card: !!d.card, offside: !!d.offside, spot: d.position || d.restart_spot || t.ball_position };
    }
    const passed = i ? t.tick - _scene[i - 1].tick : 1, ahead = _scene[i + 12], goal = _crewTargets(t, men, _crew.length ? _crew : { way: 1 }, ahead && ahead.tick < t.tick + 20 && ahead.ball_position);      // he reads play a second ahead
    if (!_crew.length || passed > 20) _crew = Object.assign(goal.at.map((at) => ({ at: [...at], v: [0, 0], goes: false })), { call: _crew.call, place: _crew.place });
    _crew.way = goal.way;
    // Even on his way somewhere else he goes round the goal area.
    const inside = _inBox(_crew[0].at[0], _crew[0].at[1], 6.5, 10.2);
    if (inside) _crew[0].at[0] += (_crew[0].at[0] < FIELD_W / 2 ? 1 : -1) * Math.min(0.5, inside);
    const places = {};
    _crew.forEach((man, k) => {
      const to = goal.at[k], dx = to[0] - man.at[0], dy = to[1] - man.at[1], far = Math.hypot(dx, dy);
      if (k && _crew.call && _crew.call.offside && t.tick - _crew.call.tick < 26) man.goes = false;      // he stands with his flag up
      else if (far > (k ? 1.2 : 3.5)) man.goes = true; else if (far < (k ? 0.3 : 1.5)) man.goes = false;
      const pace = man.goes ? Math.min(k ? 7 : 6.8, 1.2 + far * (k ? 0.9 : 0.42)) / 10 : 0;
      for (const j of [0, 1]) {
        const want = far > 0.01 ? [dx, dy][j] / far * pace : 0;
        man.v[j] += Math.max(-0.045, Math.min(0.045, want - man.v[j]));
        man.at[j] += man.v[j] * Math.min(passed, 3);
      }
      // He steps out of the way of whoever comes near.
      const avoid = (p) => {
        if (Math.abs(man.at[0] - p[0]) > 2.2 || Math.abs(man.at[1] - p[1]) > 2.2) return;
        const d = Math.hypot(man.at[0] - p[0], man.at[1] - p[1]);
        if (d < 2.2) for (const j of [0, 1]) man.at[j] += (man.at[j] - p[j] || 0.1) / Math.max(d, 0.4) * 0.22 * (2.2 - d);
      };
      if (!k) { avoid(t.ball_position); for (const pid in men) avoid(men[pid]); }
      if (k) man.at[1] = to[1];
      places[CREW[k]] = [...man.at];
    });
    // Still unpacked only when somebody asks, see recording.js.
    _scene[i] = new MatchRecording.FullerTick(t, places);
  }
}

// A colour neither team nor goalkeeper wears.
function _crewShirt() {
  const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  const worn = ["team_a", "team_b"].flatMap((side) => [_kits[side].shirt, _kits[side].gk]).map(rgb);
  const gap = (hex) => Math.min(...worn.map((w) => Math.hypot(...rgb(hex).map((v, i) => v - w[i]))));
  return ["#f0e14a", "#16191d", "#4fb7e8", "#f07f9a"].reduce((best, hex) => (gap(hex) > gap(best) + 15 ? hex : best));
}
// ── End of the officials ────────────────────────────────────────────

// ── A substitution on the pitch ─────────────────────────────────────
// Play waits while it is made: one walks off, the other stands at the line beside the fourth official with his board, and runs on.
// Only recordings that say where and when have it (`from`, `to`, `off_tick`, `on_tick`).
let _changes = [];             // [{ first, from, until, at, boards: [{ tick, off, on }] }]
const FOURTH = "official_3";

function _stageChanges() {
  _changes = [];
  const when = [...new Set(_substitutions.filter((s) => s.to).map((s) => s.tick))];
  for (const first of when) {
    const men = _substitutions.filter((s) => s.to && s.tick === first), idx = realTickToIdx.get(first), last = Math.max(...men.map((s) => s.onTick));
    // On the side on which most of them come, and that is where the benches are when it is even.
    const near = men.filter((s) => s.to[1] > FIELD_H / 2).length > men.length / 2, line = near ? FIELD_H : 0, out = near ? 1 : -1;
    const put = (k, id, at) => { _scene[k] = { ..._scene[k], player_positions: { ..._scene[k].player_positions, [id]: at } }; };
    const acts = [], add = (pid, kind, tick, to, more = {}) => acts.push({ pid, kind, tick, to, ...more });
    const waits = men.map((s) => ((allTicks[Math.min(idx + 2, allTicks.length - 1)] || {}).player_positions || {})[s.slot] || s.to);
    const stand = [Math.min(...waits.map((p) => p[0]), ...men.map((s) => s.to[0])) - 1.3, line + out * 1.2];
    men.forEach((s, n) => {
      const id = `${s.slot}~${s.off}`, sets = first + 5, far = Math.hypot(s.to[0] - s.from[0], s.to[1] - s.from[1]), walks = far / Math.max(1, s.offTick - sets) < 0.6;
      const bench = [FIELD_W / 2 + (s.team === "team_a" ? -1 : 1) * 14, s.to[1] < FIELD_H / 2 ? -4.2 : FIELD_H + 4.2], way = Math.hypot(bench[0] - s.to[0], bench[1] - s.to[1]);
      for (let k = Math.max(idx, 0); k < _scene.length && allTicks[k].tick <= s.offTick + 40; k++) {
        const now = allTicks[k].tick, u = Math.max(0, Math.min(1, (now - sets) / Math.max(1, s.offTick - sets))), part = 0.7 * u + 0.3 * u * u * (3 - 2 * u), on = Math.min(1, 0.17 * Math.max(0, now - s.offTick) / way);
        put(k, id, now <= s.offTick ? [s.from[0] + (s.to[0] - s.from[0]) * part, s.from[1] + (s.to[1] - s.from[1]) * part] : [s.to[0] + (bench[0] - s.to[0]) * on, s.to[1] + (bench[1] - s.to[1]) * on]);
      }
      // He thanks the crowd on his way, unless he is hurt or runs.
      if (walks && s.reason !== "injury" && s.reason !== "injured") for (let t = first + 14 + 3 * n; t < s.offTick - 14; t += 30) add(id, "clap", t, 14);
      add(s.slot, "warm", first + 10 + 4 * n, Math.max(12, Math.min(26, s.offTick - first - 22)));
      if (Math.hypot(waits[n][0] - s.to[0], waits[n][1] - s.to[1]) < 1.9) { add(id, "slap", s.offTick - 1, 4, { face: s.slot }); add(s.slot, "slap", s.offTick - 1, 4, { face: id }); }
    });
    for (let k = Math.max(0, idx - 25); k < _scene.length && allTicks[k].tick < last + 45; k++) put(k, FOURTH, stand);
    const each = Math.max(12, (last - first - 4) / men.length);
    add(FOURTH, "board", first + 6, last - first + 4, { way: near ? -Math.PI / 2 : Math.PI / 2 });
    _scene[idx] = { ..._scene[idx], actions: [...(_scene[idx].actions || []), { player_id: "system", action: "", result: "ok", details: { stage: acts } }] };
    // The camera goes there when neither a goal nor a card is to be seen, and is back before the ball is played.
    let from = first + 4, until = last + 8;
    for (let k = Math.max(0, idx - 90); k < allTicks.length && allTicks[k].tick < last; k++) {
      const t = allTicks[k];
      if (_goalTicks.has(t.tick)) from = Math.max(from, t.tick + 85);
      if ((t.actions || []).some((a) => a.details && (a.details.cards || a.details.card))) from = Math.max(from, t.tick + 45);
    }
    for (let k = idx; k < allTicks.length && allTicks[k].tick < last + 60; k++) if ((allTicks[k].actions || []).some((a) => ["Pass", "Shoot", "Clear"].includes(a.action))) { until = Math.min(until, allTicks[k].tick - 14); break; }
    _changes.push({ first, from: until - from > 18 ? from : Infinity, until, at: [stand[0] + 2.2, line - out * 0.6],
      boards: men.map((s, n) => ({ tick: first + 4 + n * each, off: _playerNumbers[s.off], on: _playerNumbers[s.on] })), ends: last + 45 });
  }
}

function _setStage() {
  if (_sceneOf !== allTicks || _scene.length > allTicks.length) { _scene = []; _sceneOf = allTicks; }
  const known = _scene.length;
  for (let i = known; i < allTicks.length; i++) _scene.push(allTicks[i]);
  _addCrew(known);
  const leaves = _substitutions.filter((s) => !s.to).map((s) => ({ slot: s.slot, who: s.off, idx: realTickToIdx.get(s.tick) }));
  for (let i = 1; i < allTicks.length; i++) {
    if (allTicks[i]._players && allTicks[i]._players === allTicks[i - 1]._players) continue;      // the same men, see recording.js
    const now = allTicks[i].player_positions, before = allTicks[i - 1].player_positions;
    if (!now || !before || Object.keys(now).length >= Object.keys(before).length) continue;
    for (const pid of Object.keys(before)) if (!now[pid]) leaves.push({ slot: pid, who: _occupant(pid, allTicks[i].tick), idx: i });
  }
  for (const { slot, who, idx } of leaves) {
    const from = ((allTicks[idx - 1] || {}).player_positions || {})[slot];
    if (!from || !who) continue;
    // To the halfway line on the nearer side, at a jog when it is far.
    const to = [FIELD_W / 2, from[1] < FIELD_H / 2 ? -2.5 : FIELD_H + 2.5];
    const far = Math.hypot(to[0] - from[0], to[1] - from[1]), pace = Math.max(1.8, Math.min(5, far / 9)) / 10;
    for (let k = Math.max(idx, 0); k < _scene.length; k++) {
      const part = pace * (allTicks[k].tick - allTicks[idx].tick) / far;
      if (part > 1) break;
      const at = [from[0] + (to[0] - from[0]) * part, from[1] + (to[1] - from[1]) * part];
      _scene[k] = { ..._scene[k], player_positions: { ..._scene[k].player_positions, [`${slot}~${who}`]: at } };
    }
  }
  _stageChanges();
}

/** A man for a caption: name, number and shirt. `who` is his id in the squad. */
function _man(who, team, slot = who) {
  const role = _slotRoles[who] || _slotRoles[slot];
  const kit = role === "GK" ? { shirt: _kits[team].gk, ink: _inkOn(_kits[team].gk) } : _kits[team];
  return { name: _playerNames[who] || _teamName(team), no: _playerNumbers[who], kit };
}

function _label(pid) {
  const who = _occupant(pid, _labelTick);
  return _playerLabels[who] || who;
}

/** The name to show for a side; "Home" and "Away" only where a recording has no names. */
function _teamName(slot) {
  return slot === "team_a" ? _teamADisplay : slot === "team_b" ? _teamBDisplay : "?";
}

function ingestRosters(teams) {
  _applyKits(teams);
  if (!teams) return;
  for (const teamId of Object.keys(teams)) {
    const teamData = teams[teamId];
    const teamName = teamData?.name ? Lang.team(teamData.name) : _teamName(teamId);
    const players = Array.isArray(teamData)
      ? teamData : [...(teamData?.roster || []), ...(teamData?.bench || [])];
    for (const p of players) {
      const num = p.number;
      const numTag = num ? `#${num}` : "";
      const name = p.name ? Lang.player(p.name, teamData?.name) : "";
      _playerLabels[p.player_id] = `${name || teamName} ${numTag}`.trim();
      _playerNumbers[p.player_id] = p.number;
      _playerNames[p.player_id] = name;
    }
  }
}

/** What a team plays: the name of its strategy, and the model that wrote it. For one from a pack `model` is the id of the pack. */
function _strategyText(s) {
  if (!s || !s.name || s.name === "unknown") return "";
  const byHand = !s.model || s.provider === "pack" || ["unknown", "hand-written", "baseline"].includes(s.model) || s.name.includes(s.model);
  const name = Lang.strategy(s.name).name || s.title || Lang.text(s.name);
  return byHand ? name : `${name} · ${s.model}`;
}

function _setTeamDisplayNames(teams) {
  function nameFor(slot, fallback) {
    const td = teams && teams[slot];
    if (td && !Array.isArray(td) && td.name) return Lang.team(td.name);
    return fallback;
  }
  _teamADisplay = nameFor("team_a", tr("match.home"));
  _teamBDisplay = nameFor("team_b", tr("match.away"));
  // Long names are cut on the scoreboard; pointing at them shows the whole.
  teamAName.textContent = teamAName.title = _teamADisplay;
  teamBName.textContent = teamBName.title = _teamBDisplay;
  for (const slot of ["team_a", "team_b"]) {
    const pill = document.querySelector(`#filter-pills [data-filter="${slot}"]`);
    if (pill) { pill.textContent = _teamName(slot); pill.title = tr("match.only_team", { team: _teamName(slot) }); }
  }
}

function _refreshPlayerLabels(allTicksData) {
  // Everybody is there at the kick-off, and a substitute keeps the slot of the man he replaces.
  for (const pid of Object.keys(allTicksData[0]?.player_positions || {})) {
    if (_playerLabels[pid]) continue;
    const idx = parseInt(pid.split("_").pop(), 10);
    const number = isNaN(idx) ? "?" : (idx + 1);
    _playerLabels[pid] = `${_teamName(pid.slice(0, 6))} #${number}`;
    _playerNumbers[pid] = number;
  }
}

/** A team-mate can take over a restart after it was given: the feed names the man who took it. */
function _nameTakers(ticks) {
  let restart = null;
  for (const t of ticks) {
    for (const a of t.actions || []) {
      if (a.details?.restart_type) restart = a.details;
      else if (a.details?.restart_taker && restart) restart.kicker_id = a.player_id;
    }
  }
}

// Parts of one event that could stand alone: "FOUL by Leo #4 — free kick by Rex #9".
function _joined(...parts) {
  return parts.filter(Boolean).reduce((before, after) => tr("event.and", { before, after }));
}

function extractEventRows(allTicksData) {
  _nameTakers(allTicksData);
  _refreshPlayerLabels(allTicksData);
  _ingestSubstitutions(allTicksData);
  _indexGoals(allTicksData);
  _indexStops(allTicksData);
  const rows = [];
  let flying = null;          // the last pass, while nothing has happened to it
  for (const t of allTicksData) {
    _labelTick = t.tick;
    for (const a of (t.actions || [])) {
      const action = a.action;
      const result = a.result;
      const pid = a.player_id;
      const team = a.team;
      const details = a.details || {};

      if (details.substitution) {
        // These are roster ids (people), not slots — don't resolve occupants.
        const men = { on: _playerLabels[details.player_on] || details.player_on, off: _playerLabels[details.player_off] || details.player_off };
        rows.push({ tick: t.tick, team: details.team, icon: "🔄", kind: "sub",
          label: details.reason && details.reason !== "tactical" ? tr("event.sub_why", { ...men, reason: Lang.or(`event.sub_reason.${details.reason}`, details.reason) }) : tr("event.sub", men),
          cls: "ev-pickup" });
        continue;
      }

      // Cards for fouls after which play had gone on, shown now that it has stopped.
      for (const c of details.cards || []) {
        rows.push({ tick: t.tick, team: c.player.slice(0, 6), card: c.card, cardTeam: c.player.slice(0, 6), icon: c.card === "red" ? "🟥" : "🟨",
          label: _joined(c.on ? _joined(tr("event.foul_on", { who: _label(c.player), on: _label(c.on) }), tr(`event.${c.card}_card`)) : tr("event.late_card", { who: _label(c.player) }), c.sent_off && tr("event.sent_off")), cls: "ev-foul" });
      }
      if (details.foul) {
        // Issue #38 (IFAB Law 12): foul → free kick or penalty; cards.
        // Must precede the goal_scored branch so a converted penalty
        // renders with its penalty context instead of as a plain goal.
        const offender = details.offender_id;
        const card = details.card;
        const victim = (t.actions.find((o) => o.player_id === offender && o.details?.fouled_player) || {}).details?.fouled_player || details.victim;
        const what = victim ? tr("event.foul_on", { who: _label(offender), on: _label(victim) }) : tr("event.foul", { who: _label(offender) });
        const foul = _joined(details.advantage === "called_back" && tr("event.called_back"), card ? _joined(what, tr(`event.${card}_card`)) : what,
          details.sent_off && tr("event.sent_off"));
        if (details.restart_type === "penalty_kick") {
          const who = _label(details.kicker_id);
          const then = details.penalty_outcome === "goal" ? tr("event.penalty_goal", { who })
            : details.penalty_outcome ? tr("event.penalty_saved", { who }) : tr("event.penalty_to_take", { who });
          rows.push({ tick: t.tick, team: details.restart_team, card, cardTeam: String(offender).slice(0, 6), icon: "⚠️",
            label: `${foul} → ${then}`,
            cls: details.penalty_outcome === "goal" ? "ev-goal" : "ev-foul" });
        } else {
          const kicker = details.kicker_id;
          rows.push({ tick: t.tick, team: details.restart_team, card, cardTeam: String(offender).slice(0, 6), icon: "⚠️",
            label: _joined(foul, kicker && tr("event.free_kick_by", { who: _label(kicker) })),
            cls: "ev-foul" });
        }
        continue;
      }
      if (details.withdrawal) {
        rows.push({ tick: t.tick, team: details.team, icon: "🩹",
          label: tr("event.off_injured", { who: _playerLabels[details.player_off] || details.player_off }),
          cls: "ev-foul" });
        continue;
      }
      if (details.injury_stoppage) {
        rows.push({ tick: t.tick, team: details.restart_team, icon: "⏸",
          label: tr("event.dropped_ball", { who: _label(details.injured_player) }), cls: "ev-oob" });
        continue;
      }
      if (details.injury) {
        // Not a `continue`: the player's own action this tick still matters.
        const hurt = { who: _label(pid), how: Lang.or(`event.injury_kind.${details.injury}`, details.injury), by: details.injured_by && _label(details.injured_by) };
        rows.push({ tick: t.tick, team, icon: "🩹",
          label: tr(hurt.by ? "event.injury_by" : "event.injury", hurt), cls: "ev-foul" });
      }

      if (details.goal_scored) {
        const scoredBy = details.scored_by || "?";
        const scoringTeam = details.goal_scored;
        rows.push({ tick: t.tick, team: scoringTeam, icon: "⚽",
          label: tr(details.penalty ? "event.goal_penalty" : "event.goal", { who: _label(scoredBy), team: _teamName(scoringTeam) }), cls: "ev-goal" });
        continue;
      }
      if (details.goal_frame) {
        rows.push({ tick: t.tick, team: null, icon: "🥅",
          label: _joined(tr(details.goal_frame === "post" ? "event.post" : "event.crossbar"), details.shot_by && tr("event.shot_was_by", { who: _label(details.shot_by) })),
          cls: "ev-shot" });
      }
      if (details.offside) {
        // Issue #31 (IFAB Law 11): offside offence → free kick to the
        // opposing team at the offence spot.
        const offender = details.offender_id;
        const restartTeam = details.restart_team;
        const kicker = details.kicker_id;
        rows.push({ tick: t.tick, team: restartTeam, cardTeam: String(offender).slice(0, 6), icon: "🚫",
          label: _joined(tr("event.offside", { who: _label(offender) }),
            kicker ? tr("event.free_kick_by", { who: _label(kicker) }) : tr("event.free_kick_to", { team: _teamName(restartTeam) })), cls: "ev-offside" });
        continue;
      }
      if (details.held_too_long) {
        rows.push({ tick: t.tick, team: details.restart_team, icon: "🚩", kind: "corner", cls: "ev-oob",
          label: _joined(tr("event.held_too_long", { who: _label(details.held_too_long) }), tr("event.corner_to", { team: _teamName(details.restart_team) })) });
        continue;
      }
      if (details.out_of_bounds) {
        const restart = details.restart_type;
        const restartTeam = details.restart_team;
        const kicker = details.kicker_id;
        if (restart) {
          // {who} takes it: the man, or "(the team)" where he is not known.
          const taken = (key, more) => tr(kicker ? `${key}_by` : `${key}_to`, { who: kicker && _label(kicker), team: _teamName(restartTeam), ...more });
          const spot = details.restart_spot || details.position;
          let icon = "🚩", label = "", kind;
          if (restart === "throw_in") {
            const side = !Array.isArray(spot) ? "" : spot[1] <= 1 ? "top" : spot[1] >= FIELD_H - 1 ? "bottom" : "";
            icon = "🤾"; label = taken("event.throw_in");
            if (side) label = tr("event.from", { what: label, place: tr(`event.side.${side}`) });
          } else if (restart === "goal_kick") {
            icon = "🥅"; label = taken("event.goal_kick");
            if (details.over_bar) label = tr("event.over_bar", { what: label });
          } else if (restart === "corner_kick") {
            kind = "corner"; label = taken("event.corner");
            if (Array.isArray(spot)) label = tr("event.from", { what: label, place: tr(`event.side.${spot[1] <= 1 ? "top" : "bottom"}_${spot[0] <= 1 ? "left" : "right"}`) });
          } else {
            label = taken("event.restart", { what: restart });
          }
          rows.push({ tick: t.tick, team: restartTeam, icon, label, kind, cls: "ev-oob" });
          continue;
        }
        const pos = details.position; const last = details.last_touched_by;
        let out = "event.out";
        if (Array.isArray(pos)) {
          if (pos[0] <= 0.5 || pos[0] >= FIELD_W - 0.5) out = "event.out_end";
          else if (pos[1] >= FIELD_H - 0.5 || pos[1] <= 0.5) out = "event.out_side";
        }
        rows.push({ tick: t.tick, team: null, icon: "🚩",
          label: _joined(tr(out), last && tr("event.last_touch", { who: _label(last) })), cls: "ev-oob" });
        continue;
      }
      if (details.dribble_result) {
        const target = details.dribble_target;
        if (details.first_touch) {
          const won = details.dribble_result === "success";
          rows.push({ tick: t.tick, team, icon: "⚔",
            label: tr(won ? "event.challenge_kept" : "event.challenge_won", { by: _label(target), who: _label(pid) }),
            cls: won ? "ev-dribble-good" : "ev-dribble-bad" });
        } else if (details.dribble_result === "success") {
          rows.push({ tick: t.tick, team, icon: "💨",
            label: tr("event.dribble_past", { who: _label(pid), by: _label(target) }), cls: "ev-dribble-good" });
        } else {
          rows.push({ tick: t.tick, team, icon: "💨",
            label: tr("event.dribble_lost", { who: _label(pid), by: _label(target) }), cls: "ev-dribble-bad" });
        }
        continue;
      }
      if (details.shot_deflection) {
        const from = details.deflected_from;
        const block = !from ? "event.block" : details.deflected_kick === "Pass" ? "event.block_pass" : "event.block_shot";
        rows.push({ tick: t.tick, team, icon: "🛑",
          label: tr(block, { who: _label(pid), from: from && _label(from) }), cls: "ev-deflection" });
        continue;
      }
      if (details.goalkeeper_save === "success") {
        const from = details.saved_from || "?";
        rows.push({ tick: t.tick, team, icon: "🛡",
          label: tr("event.save", { who: _label(pid), from: _label(from) }), cls: "ev-save" });
        continue;
      }
      if (details.goalkeeper_save === "blocked") {
        const from = details.saved_from || "?";
        rows.push({ tick: t.tick, team, icon: "🥅",
          label: tr("event.parry", { who: _label(pid), from: _label(from) }), cls: "ev-save-blocked" });
        continue;
      }
      // Cooldown-blocked: action="Hold" (effective), intended_action=original intent.
      // Render as "[intended] by [pid] (not ready yet)" so it's clear the system
      // suppressed the action — not a defender block.
      if (result === "cooldown_blocked") {
        const intended = details.intended_action || action;
        const [icon, what] = { Shoot: ["🎯", "event.shot"], Pass: ["→", "event.pass"], Tackle: ["⚔", "event.tackle"] }[intended] || ["⏳", "event.action"];
        rows.push({ tick: t.tick, team, icon, label: tr("event.not_ready", { what: tr(what, { who: _label(pid), action: intended }) }), cls: "ev-blocked" });
        continue;
      }
      if (action === "Shoot") {
        // xG + distance since issue #30; older logs fall back to power.
        const info = details.xg != null
          ? tr("event.xg", { xg: Number(details.xg).toFixed(2), metres: Math.round(details.shot_distance) })
          : tr("event.power", { power: details.effective_power || details.power || "?" });
        const what = details.penalty_kick ? "event.penalty" : details.header ? "event.header" : "event.shot";
        rows.push({ tick: t.tick, team, icon: "🎯",
          label: tr("event.with", { what: tr(what, { who: _label(pid) }), info }),
          cls: "ev-shot" });
        continue;
      }
      if (action === "Clear") {
        rows.push({ tick: t.tick, team, icon: "↗",
          label: tr(details.header ? "event.headed_clearance" : "event.clearance", { who: _label(pid) }), cls: "ev-pass" });
        continue;
      }
      if (action === "Pass") {
        // For whom it is meant, or how far it goes when it is for nobody in particular.
        const from = (t.player_positions || {})[pid];
        const pos = Array.isArray(details.landing_pos) ? details.landing_pos
                  : Array.isArray(details.target_pos)  ? details.target_pos : null;
        const pass = details.header ? "event.headed_pass" : details.first_time ? "event.first_time_pass" : details.loft ? "event.lofted_pass" : "event.pass";
        const who = _label(pid);
        rows.push({ tick: t.tick, team, icon: "→",
          label: details.receiver ? tr(`${pass}_to`, { who, to: _label(details.receiver) })
            : pos && from ? tr("event.how_far", { what: tr(pass, { who }), metres: Math.round(Math.hypot(pos[0] - from[0], pos[1] - from[1])) }) : tr(pass, { who }),
          cls: "ev-pass" });
        flying = { row: rows[rows.length - 1], pass, who, team, to: details.receiver };
        continue;
      }
      if (details.ball_pickup === "success") {
        // The end of a pass is no event of its own, unless somebody else gets it.
        const passed = flying && flying.row === rows[rows.length - 1] ? flying : null;
        if (passed && passed.team === team && passed.who !== _label(pid)) {
          if (passed.to === pid) continue;
          if (!passed.to) {
            passed.row.label = tr(`${passed.pass}_to`, { who: passed.who, to: _label(pid) });
            continue;
          }
        }
        if (passed && passed.team !== team) {
          rows.push({ tick: t.tick, team, icon: "✋",
            label: tr("event.intercepted", { who: _label(pid), from: passed.who }), cls: "ev-tackle-good" });
          continue;
        }
        rows.push({ tick: t.tick, team, icon: "●",
          label: tr("event.pickup", { who: _label(pid) }), cls: "ev-pickup" });
        continue;
      }
      if (details.ball_pickup === "failed") {
        const reason = details.reason || "?";
        rows.push({ tick: t.tick, team, icon: "○",
          label: tr("event.pickup_failed", { who: _label(pid), reason }), cls: "ev-pickup-bad" });
        continue;
      }
      // The referee has seen it and lets play go on.
      if (details.advantage === "played") {
        const on = details.fouled_player || details.victim;
        rows.push({ tick: t.tick, team: on.slice(0, 6), icon: "👐",
          label: tr("event.advantage", { who: _label(details.offender_id || pid), on: _label(on) }), cls: "ev-foul" });
        continue;
      }
      // A foul has its own row, from the whistle or the advantage that follows it.
      if (action === "Tackle" && result === "foul" && (details.whistle || t.actions.some((o) => o.details?.foul))) continue;
      if (action === "Tackle") {
        const how = result === "foul" ? (details.fouled_player ? "event.tackle_foul_on" : "event.tackle_foul")
          : { controlled: "event.tackle_won", blocked: "event.tackle_loose", no_op_carrier_changed: "event.tackle_late", out_of_range: "event.tackle_short" }[result] || "event.tackle";
        rows.push({ tick: t.tick, team, icon: "⚔",
          label: tr(how, { who: _label(pid), on: details.fouled_player && _label(details.fouled_player) }),
          cls: { controlled: "ev-tackle-good", blocked: "ev-tackle-blocked" }[result] || "ev-tackle" });
        continue;
      }
    }
  }
  _labelTick = Infinity;
  return rows;
}

function extractPhaseTransitionRows(transitions) {
  if (!transitions) return [];
  const rows = [];
  const PHASE_DISPLAY = {
    "kick_off":     { icon: "⏱", label: tr("event.kick_off"),   cls: "ev-phase" },
    "in_play":      { icon: null, label: null,        cls: null },
    "goal_scored":  { icon: null, label: null,        cls: null },
    "half_time":    { icon: "☕", label: tr("event.half_time"), cls: "ev-phase-major" },
    "full_time":    { icon: "🏁", label: tr("event.full_time"), cls: "ev-phase-major" },
    "pre_match":    { icon: null, label: null,        cls: null },
  };
  for (const pt of transitions) {
    const disp = PHASE_DISPLAY[pt.new_phase];
    if (!disp || !disp.label) continue;
    rows.push({ tick: pt.tick, team: null, icon: disp.icon, label: disp.label, cls: disp.cls });
  }
  return rows;
}

// What the list shows: the events that decide a match, or every touch of the ball.
let _feed = "key";
try { if (localStorage.getItem("agentpitch.feed") === "all") _feed = "all"; } catch { /* private mode */ }

function _filterRow(ev) {
  if (!_inLevel(ev, _level)) return false;
  // A shot that somebody saved or that went in has its row there.
  if (_feed === "key" && (!_inLevel(ev, "key") || ev.settled || ev.cls === "ev-phase")) return false;
  if (teamFilter === "all") return true;
  // Always show team-agnostic phase / OOB rows so users keep their bearings.
  if (!ev.team) return ev.cls && (ev.cls.startsWith("ev-phase") || ev.cls === "ev-oob");
  return (ev.cardTeam || ev.team) === teamFilter;
}

/** Marks the shots whose end is an event of its own. */
function _settleShots(rows) {
  let shot = null;
  for (const ev of rows) {
    if (ev.cls === "ev-shot") shot = ev;
    else if (["ev-goal", "ev-save", "ev-save-blocked"].includes(ev.cls)) {
      if (shot && ev.tick - shot.tick < 60) shot.settled = true;
      shot = null;
    }
  }
  return rows;
}

// Rows of the list and marks of the timeline, { tick, el } in order; those after _known wait hidden.
const _feedRows = [], _marks = [];
let _shownRows = 0, _shownMarks = 0;
const aheadButton = document.getElementById("ahead-toggle");

/** The match is known up to `tick`: shows what has happened by then. */
function _reveal(tick) {
  const before = _seenAll();
  _known = Math.max(_known, tick);
  const until = _tellAll() ? Infinity : _known;
  while (_shownRows < _feedRows.length && _feedRows[_shownRows].tick <= until) _feedRows[_shownRows++].el.hidden = false;
  while (_shownMarks < _marks.length && _marks[_shownMarks].tick <= until) _marks[_shownMarks++].el.removeAttribute("hidden");      // drawings know no .hidden
  const none = eventList.querySelector(".placeholder");
  if (none) {
    none.hidden = _shownRows > 0;
    none.textContent = tr(_tellAll() ? "match.nothing" : "match.none_yet");
  }
  if (before === _seenAll()) return;
  _levelButtons();
  aheadButton.hidden = _seenAll();
}

function _setAhead(on) {
  _ahead = on;
  aheadButton.setAttribute("aria-pressed", String(on));
  aheadButton.querySelector("span").textContent = tr(on ? "match.ahead_on" : "match.ahead_off");
  aheadButton.querySelector("b").textContent = tr(on ? "match.ahead_hide" : "match.ahead_show");
  aheadButton.hidden = _seenAll();
  try { localStorage.setItem("agentpitch.ahead", on ? "on" : "off"); } catch { /* private mode */ }
  if (allTicks.length) { _applyLevel(_level); seekToTick(currentTick); }
}
aheadButton.addEventListener("click", () => _setAhead(!_ahead));

function renderEventRows() {
  eventList.replaceChildren();
  _feedRows.length = _shownRows = 0;
  _nearRow = null;
  const visible = _eventRows.filter(_filterRow);
  const placeholder = document.createElement("div");
  placeholder.className = "evt placeholder";
  eventList.appendChild(placeholder);
  const score = { team_a: 0, team_b: 0 }, after = new Map();
  for (const g of _goals) { score[g.team]++; after.set(g.tick, { ...g, score: `${score.team_a}–${score.team_b}` }); }
  for (const ev of visible) {
    const row = document.createElement("div");
    row.className = `evt ${ev.cls || ""} ${ev.kind || ""}`;
    row.dataset.tick = ev.tick;
    row.dataset.team = ev.cardTeam || ev.team || "";       // a foul belongs to him who made it

    const tEl = document.createElement("span"); tEl.className = "t";
    // The whistle at half-time is no event of the 46th minute.
    tEl.textContent = ev.cls === "ev-phase-major" ? "" : _matchMinute(ev.tick);
    tEl.title = tr("match.tick", { n: ev.tick });
    const iEl = document.createElement("span"); iEl.className = "ico";
    iEl.innerHTML = ev.card ? `<i class="card-mark ${ev.card}"></i>` : ev.cls === "ev-goal" ? BALL_ICON : EVENT_ICONS[ev.kind || ev.cls] || "";
    const txtEl = document.createElement("span"); txtEl.className = "txt";
    const goal = ev.cls === "ev-goal" && after.get(ev.tick);
    if (goal) {
      const name = document.createElement("b"), more = document.createElement("span"), now = document.createElement("span");
      name.textContent = _playerNames[goal.scorer] || _playerLabels[goal.scorer] || _teamName(goal.team);
      more.className = "more"; now.className = "score";
      more.textContent = goal.own ? tr("report.own") : goal.penalty ? tr("report.penalty")
        : goal.assist ? tr("goal.assist", { who: _playerNames[goal.assist] || _playerLabels[goal.assist] }) : _teamName(goal.team);
      now.textContent = goal.score;
      txtEl.append(name, now, more);
    } else txtEl.textContent = ev.label;

    row.append(tEl, iEl, txtEl);
    row.addEventListener("click", () => {
      _goTo(ev.tick);
      eventList.querySelectorAll(".evt.selected").forEach((el) => el.classList.remove("selected"));
      row.classList.add("selected");
      window.dispatchEvent(new CustomEvent("eventLog:tickSelected", {
        detail: { tick: ev.tick, team: ev.team }
      }));
    });
    row.hidden = true;
    eventList.appendChild(row);
    _feedRows.push({ tick: ev.tick, el: row });
  }
  _reveal(_known);
}

// Up and down go from event to event, as a click on them does.
eventList.addEventListener("keydown", (e) => {
  const step = { ArrowUp: -1, ArrowDown: 1 }[e.code];
  const rows = step ? [...eventList.querySelectorAll(".evt[data-tick]:not([hidden])")] : [];
  if (rows.length === 0) return;
  e.preventDefault();
  const at = rows.indexOf(eventList.querySelector(".evt.selected") || eventList.querySelector(".evt.proximity"));
  rows[Math.max(0, Math.min(rows.length - 1, at + step))].click();
});

filterPills.addEventListener("click", (e) => {
  const btn = e.target.closest("button[data-filter]");
  if (!btn) return;
  teamFilter = btn.dataset.filter;
  filterPills.querySelectorAll("button").forEach((b) =>
    b.classList.toggle("active", b === btn));
  renderEventRows();
});

const feedPills = document.getElementById("feed-pills");
function _setFeed(which) {
  _feed = which;
  feedPills.querySelectorAll("button").forEach((b) => {
    b.classList.toggle("active", b.dataset.feed === which);
    b.setAttribute("aria-pressed", String(b.dataset.feed === which));
  });
  try { localStorage.setItem("agentpitch.feed", which); } catch { /* private mode */ }
}
feedPills.addEventListener("click", (e) => {
  const btn = e.target.closest("button[data-feed]");
  if (!btn) return;
  _setFeed(btn.dataset.feed);
  renderEventRows();
  seekToTick(currentTick);
});
_setFeed(_feed);
_setAhead(_ahead);

let _nearRow = null;
window.addEventListener("renderer:tickChanged", (e) => {
  const t = e.detail.tick;
  if (_shownRows === 0) return;
  // The list is in order: halve it until the nearest is left.
  let from = 0, to = _shownRows - 1;
  while (from < to) { const mid = (from + to) >> 1; if (_feedRows[mid].tick < t) from = mid + 1; else to = mid; }
  if (from > 0 && t - _feedRows[from - 1].tick < _feedRows[from].tick - t) from--;
  const closest = _feedRows[from].el;
  if (closest === _nearRow) return;
  _nearRow?.classList.remove("proximity");
  _nearRow = closest;
  closest.classList.add("proximity");
  // Somebody is reading: do not pull the list away.
  if (playing && eventList.matches(":hover")) return;
  // A jump along the timeline takes the feed with it at once.
  closest.scrollIntoView({ block: "nearest", behavior: playing ? "smooth" : "instant" });
});

// ── Goals ───────────────────────────────────────────────────────────
// The team in the score takes the colour of its shirt for some seconds, and a caption names the scorer.
const GOAL_SHOW_MS = 5500;
let _goals = [];             // Broadcast.goalsOf(), with the men by their id in the squad
let _lastGoalTick = -1;
window.addEventListener("renderer:tickChanged", () => {
  const intTick = Math.floor(currentTick);
  // Goals that a jump along the timeline skips are not celebrated afterwards.
  const since = Math.max(_lastGoalTick, intTick - 20);
  const goal = _goals.find((g) => g.tick <= intTick && g.tick > since);
  if (goal) _showGoal(goal);
  else if (intTick < _lastGoalTick || intTick > _lastGoalTick + 20) _endGoal();
  _lastGoalTick = intTick;
});

const _bugRow = (team) => document.querySelector(`#score-bug .bug-row.${team === "team_a" ? "a" : "b"}`);
function _endGoal() { for (const team of ["team_a", "team_b"]) _bugRow(team).classList.remove("scored"); }

function _showGoal(goal) {
  _endGoal();
  void _bugRow(goal.team).offsetWidth;      // start the change again
  _bugRow(goal.team).classList.add("scored");
  setTimeout(_endGoal, 5000);
  const his = goal.own ? { team_a: "team_b", team_b: "team_a" }[goal.team] : goal.team;
  _showCaption({
    kind: "goal", man: _man(goal.scorer, his, goal.slot),
    what: tr(goal.own ? "goal.own" : goal.penalty ? "goal.penalty" : "goal.scored", { minute: _matchMinute(goal.tick) }),
    more: goal.assist && tr("goal.assist", { who: _playerNames[goal.assist] || _playerLabels[goal.assist] }),
    facts: goal.own ? "" : _hisMatch(goal.scorer, goal.tick, (man) => man.goals > 1 || man.shots > 1 || man.passes > 3),
  }, GOAL_SHOW_MS);
}

/** What a man has done until a tick, in words; nothing when `worth` says that there is nothing to tell. */
function _hisMatch(who, tick, worth = () => true, most = 3) {
  const man = MatchReport.menOf(allTicks, tick, _occupant)[who];
  if (!man || !worth(man)) return "";
  return MatchReport.deedsOf(man, most).map(([key, values]) => tr(key, values)).join(tr("list.comma"));
}

// ── Stoppage notices (issue #246) ───────────────────────────────────
// What stopped play, then what follows and for whom. Goals use the same place: one caption at a time.
const STOP_SHOW_MS = 2600;
const WHISTLE_HOLD_MS = 900;   // the taker is quick: hold so the notice is read
const RESTART_NAMES = {
  free_kick_foul: "stop.free_kick", free_kick_offside: "stop.free_kick", penalty_kick: "stop.penalty",
  throw_in: "stop.throw_in", corner_kick: "stop.corner", goal_kick: "stop.goal_kick",
  dropped_ball: "stop.dropped_ball",
};
let _stops = [];
let _setPieces = [];           // [from, to] for each corner, free kick and penalty, for the camera
let _stopTimer = 0;
let _captionUntil = 0;         // substitutions wait for the end of the caption before them
let _lastStopTick = -1;

function _indexStops(ticks) {
  _stops = [];
  _setPieces = Broadcast.setPiecesOf(ticks);
  for (const t of ticks) {
    const actions = t.actions || [];
    for (const a of actions) {
      const d = a.details || {};
      if (d.advantage === "played") {
        const on = d.fouled_player || d.victim, by = d.offender_id || a.player_id;
        _stops.push({ tick: t.tick, team: on.slice(0, 6), next: "stop.play_on", what: tr("stop.advantage"), more: tr("stop.foul_on", { on: _playerNames[_occupant(on, t.tick)] || _label(on) }),
          slot: by, who: _occupant(by, t.tick), cards: [], whistle: false, spot: t.ball_position });
      }
      for (const c of d.cards || []) {
        _stops.push({ tick: t.tick, team: c.player.slice(0, 6), next: null, what: c.on ? tr("stop.foul_on", { on: _playerNames[_occupant(c.on, t.tick)] || _label(c.on) }) : tr("stop.earlier_foul"), more: c.sent_off ? tr("stop.sent_off") : "",
          slot: c.player, who: _occupant(c.player, t.tick), cards: [c.card === "yellow" && "yellow", c.sent_off && "red"].filter(Boolean), sentOff: c.sent_off, whistle: true, spot: t.ball_position });
      }
      const next = RESTART_NAMES[d.restart_type];
      if (!next || !d.restart_team) continue;
      const stop = { tick: t.tick, team: d.restart_team, next, what: "", more: "", who: null, cards: [], whistle: true,
        spot: d.restart_spot || d.position };
      const about = (slot) => { stop.slot = slot; stop.who = slot && _occupant(slot, t.tick); };
      _labelTick = t.tick;
      if (d.foul) {
        about(d.offender_id);
        const offence = actions.find((o) => o.player_id === d.offender_id && (o.details || {}).fouled_player);
        const on = offence ? offence.details.fouled_player : d.victim;
        stop.what = on ? tr("stop.foul_on", { on: _playerNames[_occupant(on, t.tick)] || _label(on) }) : tr("stop.foul");
        if (d.advantage === "called_back") stop.more = tr("stop.no_advantage");
        stop.sentOff = !!d.sent_off || d.card === "red";
        // Sent off with a yellow card: it was his second.
        if (d.card === "yellow") stop.cards.push("yellow");
        if (stop.sentOff) stop.cards.push("red");
        if (stop.sentOff) stop.more = tr("stop.sent_off");
      } else if (d.offside) {
        stop.what = tr("stop.offside");
        about(d.offender_id);
      } else if (d.out_of_bounds) {
        stop.what = tr(d.over_bar ? "stop.over_bar" : "stop.out");
        stop.whistle = false;
      } else if (d.held_too_long) {
        stop.what = tr("stop.held_too_long");
        about(d.held_too_long);
      } else if (d.injury_stoppage) {
        stop.what = tr("stop.injury");
        about(d.injured_player);
      } else continue;
      _stops.push(stop);
    }
  }
}

window.addEventListener("renderer:tickChanged", () => {
  const now = Math.floor(currentTick);
  // As with goals, stoppages that a jump along the timeline skips stay silent.
  const since = Math.max(_lastStopTick, now - 20);
  const stop = _stops.findLast((s) => s.tick <= now && s.tick > since && !_goalTicks.has(s.tick));
  if (stop) _showStop(stop);
  else if (now < _lastStopTick || now > _lastStopTick + 20) stopNotice.hidden = true;
  if (now !== _lastStopTick) _showReds(now);
  _lastStopTick = now;
});

/** A small red card beside a team for every man it has lost. */
function _showReds(now) {
  for (const team of ["team_a", "team_b"]) {
    const off = _stops.filter((s) => s.sentOff && s.tick <= now && String(s.slot).startsWith(team)).length;
    Broadcast.dismissals(_bugRow(team).querySelector(".reds"), off, tr("bug.sent_off", { n: off }));
  }
}

function _showStop(stop) {
  const team = String(stop.slot).slice(0, 6);
  _showCaption({
    man: stop.who && _kits[team] ? _man(stop.who, team, stop.slot) : null,
    what: stop.what, more: stop.more,
    cards: stop.cards.map((color) => ({ color, text: tr(`stop.card.${color}`) })),
    facts: stop.cards.length ? tr("stop.fouls_so_far", { n: Math.max(1, MatchReport.menOf(allTicks, stop.tick, _occupant)[stop.who]?.fouls || 0) }) : "",
    next: stop.next && { text: tr(stop.next), team: _teamName(stop.team), kit: _kits[stop.team] },
  }, STOP_SHOW_MS, stop.spot);
}

function _showCaption(content, ms, spot) {
  // Flat view: stay off the corner of the pitch where play stopped.
  captions.classList.toggle("right", !_view3D && !!spot && spot[1] > FIELD_H / 2 && spot[0] < FIELD_W / 2);
  captions.classList.toggle("beside-map", _radar);
  Broadcast.caption(stopNotice, content);
  _captionUntil = performance.now() + ms;
  stopNotice.getAnimations().forEach((an) => { an.cancel(); an.play(); });
  clearTimeout(_stopTimer);
  _stopTimer = setTimeout(() => { stopNotice.hidden = true; }, ms);
}

// ── Substitutions: who goes and who comes ───────────────────────────
const SUB_SHOW_MS = 5000;
const subNotice = document.getElementById("sub-notice");
let _subTimer = 0;
let _lastSubTick = -1;

window.addEventListener("renderer:tickChanged", () => {
  const now = Math.floor(currentTick), since = Math.max(_lastSubTick, now - 20);
  const made = _substitutions.filter((s) => s.tick <= now && s.tick > since);
  if (made.length) _showSubs(made);
  else if (now < _lastSubTick || now > _lastSubTick + 20) { clearTimeout(_subTimer); subNotice.hidden = true; }
  _lastSubTick = now;
});

function _showSubs(made) {
  clearTimeout(_subTimer);
  const wait = stopNotice.hidden ? 0 : _captionUntil - performance.now();
  if (wait > 0) { _subTimer = setTimeout(() => _showSubs(made), wait + 50); return; }
  captions.classList.toggle("beside-map", _radar);
  Broadcast.changes(subNotice, ["team_a", "team_b"].map((team) => ({
    title: tr("stop.substitution"), team: _teamName(team), kit: _kits[team],
    men: made.filter((s) => s.team === team).map((s) => ({ on: _man(s.on, team),
      off: { ..._man(s.off, team), did: _hisMatch(s.off, s.tick, (man) => man.goals || man.assists || man.saves > 2, 1) } })),
  })).filter(({ men }) => men.length));
  _subTimer = setTimeout(() => { subNotice.hidden = true; }, SUB_SHOW_MS);
}

// ── Half-time and full-time ─────────────────────────────────────────
// The recording jumps from the last moment of one half to the first of the next. Playback rests
// there, with the score and the figures so far. The panel stays until the match goes on.
const BREAK_HOLD_MS = 6000;
const breakNotice = document.getElementById("break-notice");
let _breakAt = -1;

// The last tick of the first half when it lies in what was just played, else null.
function _halfBetween(from, to) {
  const half = _phaseTransitions.find((t) => t.new_phase === "half_time");
  return half && from < half.tick && to >= half.tick ? half.tick : null;
}

/** The figures of both teams until a tick, as rows for MatchReport.figures(): [what, is it worth a row at half-time]. */
function _figureRows(tick, short) {
  const { team_a: a, team_b: b } = MatchReport.teamsOf(allTicks, tick);
  const share = (n) => `${n}%`, cards = (team) => team.yellow + team.red;
  const passes = { a: a.passes, b: b.passes, said: [a, b].map((team) => (team.passes ? tr("report.passes", { n: team.passes, share: share(Math.round(100 * team.completed / team.passes)) }) : "0")) };
  return [
    ["possession", { a: a.possession, b: b.possession, text: share }, true], ["shots", { a: a.shots, b: b.shots }, true],
    ["on_target", { a: a.on_target, b: b.on_target }, true], ["xg", { a: a.xg, b: b.xg, text: (n) => (Math.round(n * 1000) / 1000).toFixed(2) }, true], ["passes_arrived", passes],
    ["corners", { a: a.corners, b: b.corners }, true], ["fouls", { a: a.fouls, b: b.fouls }, true], ["offsides", { a: a.offsides, b: b.offsides }],
    ["saves", { a: a.saves, b: b.saves }], ["cards", { a: cards(a), b: cards(b) }],
  ].filter(([, , always]) => always || !short).map(([key, row]) => ({ label: tr(`stats.${key}`), ...row }));
}

const _ticksUntil = (tick) => (tick >= lastRealTick ? allTicks : allTicks.slice(0, allTicks.findLastIndex((t) => t.tick <= tick) + 1));

/** Every shot until a tick, with what to say about it. */
function _shotsUntil(tick) {
  return MatchReport.shotsOf(_ticksUntil(tick), FIELD_W, FIELD_H).map((s) => {
    const who = _playerNames[_occupant(s.by, s.tick)] || _teamName(s.team), xg = s.xg === null ? "" : tr("report.chance", { n: Math.round(100 * s.xg) });
    return { ...s, text: [`${_matchMinute(s.tick)} ${who}`, tr(`report.shot.${s.end}`), xg].filter(Boolean).join(tr("list.comma")), go: () => _watchFrom(s.tick - 50) };
  });
}

/** "Rex 23', 61'; Leo 80'", with a mark behind an own goal */
function _scorers(team, tick) {
  const men = new Map();
  for (const g of _goals) {
    if (g.team !== team || g.tick > tick) continue;
    const minute = _matchMinute(g.tick);
    men.set(g.scorer, [...(men.get(g.scorer) || []), g.own ? tr("goal.own_short", { minute }) : minute]);
  }
  // A man and his minutes stay on one line.
  return [...men].map(([who, minutes]) => `${_playerNames[who] || _playerLabels[who] || ""} ${minutes.join(", ")}`.replace(/ /g, "\u00a0")).join("; ");
}

function _showBreak(kind, tick) {
  const at = realTickToIdx.get(tick) ?? allTicks.findLastIndex((t) => t.tick <= tick);
  const score = allTicks[at]?.score || { team_a: 0, team_b: 0 };
  breakNotice.querySelector(".headline").textContent = tr(`bug.${kind}`);
  for (const [side, team, name] of [["a", "team_a", teamAName], ["b", "team_b", teamBName]]) {
    breakNotice.querySelector(`.team.${side}`).textContent = name.textContent;
    breakNotice.querySelector(`.goals.${side}`).textContent = score[team];
    breakNotice.querySelector(`.scorers.${side}`).textContent = _scorers(team, tick);
  }
  const kicks = kind === "full_time" && _shootout();
  breakNotice.querySelector(".after").replaceChildren(...(kicks ? [MatchReport.shootout(kicks)] : []));
  breakNotice.querySelector(".sums").replaceChildren(MatchReport.figures(_figureRows(tick, true)));
  breakNotice.querySelector(".map").replaceChildren(MatchReport.shotMap(_shotsUntil(tick), [FIELD_W, FIELD_H]));
  breakNotice.querySelector(".report-actions").replaceChildren(...(kind !== "full_time" ? [] : [
    ["report.open", () => document.getElementById("stats-toggle").click(), true], ["report.goals_again", _watchGoals], ["report.from_start", () => _watchFrom(firstRealTick)],
  ]).filter(([, go]) => go !== _watchGoals || _goals.length).map(([key, go, first]) => {
    const button = document.createElement("button");
    button.type = "button"; button.textContent = tr(key); button.className = first ? "first" : "";
    button.addEventListener("click", go);
    return button;
  }));
  breakNotice.hidden = false;
  _breakAt = Math.floor(currentTick);
}

window.addEventListener("renderer:tickChanged", () => {
  if (Math.floor(currentTick) !== _breakAt) { breakNotice.hidden = true; _breakAt = -1; }
});

// ── The page of the match ───────────────────────────────────────────
// What the Statistics button opens, and the first thing to look at after the final whistle.
function _watchFrom(tick) {
  const stats = document.getElementById("stats-toggle");
  _resume = false;
  if (stats.classList.contains("active")) stats.click();
  _goTo(Math.max(firstRealTick, tick));
  if (!playing) playPauseBtn.click();
}

function _watchGoals() {
  _setLevel("goals");
  _watchFrom(_clips.length ? _clips[0][0] : firstRealTick);
}

// The report stands at the moment on the screen. Of a match that is over it can also show the whole.
let _whole = false;
const _reportTick = () => (_whole ? lastRealTick : currentTick);
function _reportWhole(on) {
  _whole = on;
  window.matchStats.refresh();
  document.getElementById("match-stats-panel").scrollTop = 0;
}

/** The figures of every player for the tables below the report, see match-count.js. */
window.matchFigures = () => (allTicks.length ? computeMatchStats(_ticksUntil(_reportTick()), { teams: _teams || {}, match_id: _matchId }) : null);

// The match rests while somebody reads, and goes on where it was.
let _resume = false;
window.addEventListener("matchStats:toggled", ({ detail: { open } }) => {
  if (open) {
    _resume = playing;
    _whole = _seenAll() && !_cutOff;
  }
  if (open ? playing : _resume && !playing) playPauseBtn.click();
});

// How it ended when 90 minutes were not enough: { decided_by, shootout } as in meta.json.
let _ending = null;

/** The penalties as MatchReport.shootout() wants them, or null. */
function _shootout() {
  const s = _ending?.shootout;
  if (!s) return null;
  return {
    said: tr("report.shootout", { team: _teamName(s.winner), score: s.winner === "team_a" ? `${s.team_a}–${s.team_b}` : `${s.team_b}–${s.team_a}` }),
    teams: ["team_a", "team_b"].map((team) => ({ name: _teamName(team), side: team === "team_a" ? "a" : "b", goals: s[team],
      kicks: (s.kicks || []).filter((k) => k.team === team).map((k) => ({ scored: k.scored,
        text: tr(k.scored ? "report.kick_in" : "report.kick_out", { who: _playerNames[_occupant(k.taker_id, lastRealTick)] || _teamName(team) }) })) })),
  };
}

/** Fills the page: result, goals, pressure, shots, figures and the best man. match-stats.js puts the players below. */
window.matchReport = function matchReport(host) {
  if (!allTicks.length) return;
  const total = Math.max(_totalTicks || 0, lastRealTick + 1), now = _reportTick(), ticks = _ticksUntil(now), score = ticks.at(-1)?.score || { team_a: 0, team_b: 0 };
  const men = MatchReport.menOf(ticks, now, _occupant), best = MatchReport.bestOf(men, score);
  const half = _phaseTransitions.find((t) => t.new_phase === "half_time"), minutes = _totalTicks ? Math.round(total / _totalTicks * 90) : 90;
  const count = { team_a: 0, team_b: 0 };
  const goals = _goals.filter((g) => g.tick <= now).map((g) => {
    count[g.team]++;
    const minute = _matchMinute(g.tick), name = _playerNames[g.scorer] || _playerLabels[g.scorer] || _teamName(g.team);
    const more = g.own ? tr("report.own") : g.penalty ? tr("report.penalty") : g.assist ? tr("goal.assist", { who: _playerNames[g.assist] || _playerLabels[g.assist] }) : "";
    return { ...g, minute, name, more, score: `${count.team_a}–${count.team_b}`, go: () => _watchFrom(g.tick - LEAD_IN.goal) };
  });
  const reds = _stops.filter((s) => s.sentOff && s.tick <= now).map((s) => ({ kind: "red", tick: s.tick, team: String(s.slot).slice(0, 6), name: _man(s.who, String(s.slot).slice(0, 6)).name }));
  const share = (n) => `${Math.round(100 * n)}%`;
  MatchReport.page(host, {
    shootout: _whole ? _shootout() : null,
    title: [_whole ? tr(_ending?.decided_by && _ending.decided_by !== "regulation" ? "report.after_extra_time" : "bug.full_time") : tr("report.until", { minute: _matchMinute(now) }), _matchTitle(_matchId) === _matchId ? "" : _matchTitle(_matchId)].filter(Boolean).join(tr("list.comma")),
    teams: ["team_a", "team_b"].map((team) => ({ name: _teamName(team), goals: score[team] })), goals,
    pressure: MatchReport.pressure(MatchReport.pressureOf(ticks, _phaseTransitions, FIELD_W, total, 45), {
      until: _whole ? Infinity : now,
      half: half ? half.tick / total : null, go: _watchFrom,
      axis: Array.from({ length: Math.floor(minutes / 15) + 1 }, (_, i) => ({ at: i * 15 / minutes, text: `${i * 15}'` })),
      text: (p) => tr("report.pressure_at", { from: _matchMinute(p.from), to: _matchMinute(p.to - 1), a: _teamName("team_a"), b: _teamName("team_b"), n: share(p.team_a), m: share(p.team_b) }),
      marks: [...goals.map((g) => ({ ...g, kind: "goal" })), ...reds].map((m) => ({ at: m.tick / total, team: m.team, kind: m.kind,
        text: `${_matchMinute(m.tick)} ${m.name}${m.score ? ` ${m.score}` : ""}`, go: () => _watchFrom(m.tick - LEAD_IN[m.kind]) })),
    }),
    shots: _shotsUntil(now), field: [FIELD_W, FIELD_H], rows: _figureRows(now),
    best: best && MatchReport.deedsOf(men[best]).length > 0 && { man: _man(best, men[best].team), team: _teamName(men[best].team), deeds: MatchReport.deedsOf(men[best]).map(([key, values]) => tr(key, values)) },
    words: Object.fromEntries(["watch", "pressure", "pressure_note", "shots", "goal", "saved", "off", "blocked", "size", "figures", "best"].map((key) => [key, tr(`report.${key}`)]).concat(_whole ? [] : [["best", tr("report.best_so_far")]])),
    actions: [...(_whole && goals.length ? [{ text: tr("report.goals_again"), go: _watchGoals, first: true }] : []),
      ...(_following || _cutOff || currentTick >= lastRealTick ? [] : [{ text: _whole ? tr("report.only_until", { minute: _matchMinute(currentTick) }) : tr("report.whole"), go: () => _reportWhole(!_whole) }]), { text: tr("report.from_start"), go: () => _watchFrom(firstRealTick) }],
  });
};

// ── Line-ups before the kick-off ────────────────────────────────────
// Shown when a match opens. They go away with a click, as soon as the match is played or somebody
// goes to another moment, and by themselves; the button brings them back at any time.
const LINEUP_SHOW_MS = 15000;
const lineup = document.getElementById("lineup");
const lineupButton = document.getElementById("lineup-toggle");
let _teams = null, _strategies = null;       // as in meta.json
let _lineupTimer = 0;
let _lineupAt = null;        // the tick it opened at by itself; null: somebody asked for it

/** What the coach chose, where the recording says it: style of play and up to three settings. */
function _howTheyPlay(strategy) {
  const tactic = strategy?.tactic || {}, plain = (word) => String(word).replace(/_/g, " ");
  return [
    ...(tactic.style ? [Lang.or(`tactic.style.${tactic.style}`, plain(tactic.style))] : []),
    ...Object.entries(tactic.settings || {}).map(([name, value]) => tr("lineup.setting", {
      name: Lang.or(`tactic.team.${name}.label`, plain(name)), value: Lang.or(`tactic.team.${name}.option.${value}`, plain(value)) })),
    _strategyText(strategy),
  ].filter(Boolean);
}

function _showLineup(byItself) {
  const rosters = ["team_a", "team_b"].map((side) => { const t = _teams?.[side]; return Array.isArray(t) ? t : t?.roster || []; });
  lineupButton.hidden = !rosters.every((roster) => roster.length);
  if (lineupButton.hidden || byItself && playing) return;
  const title = _matchTitle(_matchId);
  lineup.replaceChildren();
  Broadcast.lineup(lineup, {
    title: tr("lineup.title"), subtitle: title === _matchId ? "" : title, play: tr("lineup.play"), close: tr("lineup.close"),
    teams: ["team_a", "team_b"].map((side, i) => {
      const players = rosters[i].map((p) => ({ name: _playerNames[p.player_id] || "", no: p.number, role: p.role }));
      const { name: formation, places } = Broadcast.formationOf(players, _strategies?.[side]?.tactic);
      const bench = (_teams?.[side]?.bench || []).map((p) => _playerNames[p.player_id]).filter(Boolean);
      return { name: _teamName(side), formation, note: _howTheyPlay(_strategies?.[side]), places, players,
        bench: bench.length ? tr("lineup.bench", { men: bench.join(tr("list.comma")) }) : "",
        kit: _kits[side], keeper: { shirt: _kits[side].gk, ink: _inkOn(_kits[side].gk) } };
    }),
  });
  lineup.hidden = false;
  lineupButton.setAttribute("aria-pressed", "true");
  _lineupAt = byItself ? currentTick : null;
  clearTimeout(_lineupTimer);
  if (byItself) _lineupTimer = setTimeout(_lineupOver, LINEUP_SHOW_MS);
}

// Somebody is still reading it: stay.
function _lineupOver() {
  if (lineup.matches(":hover, :focus-within")) _lineupTimer = setTimeout(_lineupOver, 3000);
  else _hideLineup();
}

function _hideLineup() {
  if (lineup.hidden) return;
  clearTimeout(_lineupTimer);
  const back = !!lineup.querySelector(":focus-visible");     // for the keyboard only
  lineup.hidden = true;
  lineupButton.setAttribute("aria-pressed", "false");
  if (back) playPauseBtn.focus();
}

lineup.addEventListener("click", (e) => {
  _hideLineup();
  if (e.target.closest(".lineup-play") && !playing) playPauseBtn.click();
});
lineupButton.addEventListener("click", () => (lineup.hidden ? _showLineup(false) : _hideLineup()));
window.addEventListener("renderer:tickChanged", () => { if (_lineupAt !== null && currentTick !== _lineupAt) _hideLineup(); });

// ── The controls on the picture ─────────────────────────────────────
// While the match plays and the pointer rests they fade, so that nothing covers the picture.
const pitchWrap = document.querySelector(".pitch-wrap");
let _controlsTimer = 0;
function _wakeControls() {
  pitchWrap.classList.remove("quiet");
  clearTimeout(_controlsTimer);
  _controlsTimer = setTimeout(() => { if (playing) pitchWrap.classList.add("quiet"); }, 3500);
}
for (const kind of ["pointermove", "pointerdown", "focusin"]) pitchWrap.addEventListener(kind, _wakeControls);

// A phone has room for the play button and the timeline; the rest waits behind one button.
const moreButton = document.getElementById("more-toggle");
function _showMore(on) {
  pitchWrap.classList.toggle("more", on);
  moreButton.setAttribute("aria-expanded", String(on));
}
moreButton.addEventListener("click", () => _showMore(!pitchWrap.classList.contains("more")));
canvas.addEventListener("pointerdown", () => { if (_sideways.matches) _showMore(false); });
for (const button of [lineupButton, document.getElementById("stats-toggle")]) button.addEventListener("click", () => _showMore(false));

const fullButton = document.getElementById("full-toggle");
document.getElementById("full-pill").hidden = !document.fullscreenEnabled;
fullButton.addEventListener("click", _fullScreen);

// ── Marks on the timeline ───────────────────────────────────────────
// Goals and cards of the home team above the bar, of the away team below it, and half-time.
const BALL_ICON = '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="7.2" fill="#fff" stroke="#000" stroke-width="1.2"/>'
  + '<path d="M8 4.9 10.9 7 9.8 10.4H6.2L5.1 7ZM8 .9 6 2.2 8 3.6 10 2.2ZM15 7 13.2 5.6 12.4 8 14 9.9ZM1 7 2.8 5.6 3.6 8 2 9.9ZM4.2 14 4 11.9 6.5 11.9 7 14.6ZM11.8 14 12 11.9 9.5 11.9 9 14.6Z" fill="#000"/></svg>';
// Small drawings for the list of events, by the class or kind of a row; cards and goals have the marks of the broadcast.
const _icon = (path) => `<svg viewBox="0 0 16 16" aria-hidden="true">${path}</svg>`;
const EVENT_ICONS = {
  "ev-shot": _icon('<circle cx="8" cy="8" r="5.5"/><circle cx="8" cy="8" r="1.6" class="full"/>'),
  "ev-save": _icon('<path d="M3.5 9V5.2M6.2 8V3M9 8V3M11.8 8.5V4.5M3.5 9q.5 5 4.5 5t4.6-4L14 7.5"/>'),
  "ev-foul": _icon('<circle cx="6" cy="9.5" r="3.8"/><path d="M6 5.7H14V8.5H9.7"/>'),
  "ev-offside": _icon('<path d="M4 14V2M4 2.5H13V8.5H4M8.5 2.5V8.5"/>'),
  corner: _icon('<path d="M4 14V2L12 5.2 4 8.5M1.500 14H9"/>'),
  sub: _icon('<path d="M5 13V3M2 6 5 3 8 6" class="on"/><path d="M11 3V13M8 10 11 13 14 10" class="off"/>'),
  "ev-pass": _icon('<path d="M2 8H13M9.5 4.5 13 8 9.5 11.5"/>'),
};
EVENT_ICONS["ev-save-blocked"] = EVENT_ICONS["ev-save"];
const LEAD_IN = { goal: 50, yellow: 30, red: 30 };      // ticks: a click on a mark starts a little before it

/** Behind the timeline: who was near the other goal, minute by minute, the home team above it. */
let _pressure = { ticks: 0, parts: [] };
function _pressureStrip(known) {
  const NS = "http://www.w3.org/2000/svg", total = Math.max(_totalTicks || 0, lastRealTick + 1);
  if (_pressure.ticks !== allTicks.length) _pressure = { ticks: allTicks.length, parts: MatchReport.pressureOf(allTicks, _phaseTransitions, FIELD_W, total, 90) };
  const pic = document.createElementNS(NS, "svg");
  pic.setAttribute("class", "scrub-pressure");
  pic.setAttribute("viewBox", "0 0 90 40");
  pic.setAttribute("preserveAspectRatio", "none");
  pic.setAttribute("aria-hidden", "true");
  _pressure.parts.forEach((part, i) => {
    for (const [team, cls] of [["team_a", "a"], ["team_b", "b"]]) {
      if (part[team] < 0.05) continue;
      const bar = document.createElementNS(NS, "rect"), h = 14 * Math.min(1, part[team] * 1.2);
      for (const [key, value] of Object.entries({ class: cls, x: i + 0.1, width: 0.8, y: team === "team_a" ? 18 - h : 22, height: h })) bar.setAttribute(key, value);
      pic.append(known(bar, part.to));
    }
  });
  return pic;
}

// The minute under the pointer
const scrubTime = document.createElement("div");
scrubTime.className = "scrub-time";
scrubTime.hidden = true;
scrub.after(scrubTime);
scrub.addEventListener("pointermove", (e) => {
  const box = scrub.getBoundingClientRect(), at = Math.max(0, Math.min(1, (e.clientX - box.left) / box.width));
  scrubTime.hidden = !allTicks.length || e.pointerType === "touch";
  scrubTime.style.left = `${at * 100}%`;
  scrubTime.textContent = _matchMinute(Math.round(firstRealTick + at * (lastRealTick - firstRealTick)));
});
scrub.addEventListener("pointerleave", () => { scrubTime.hidden = true; });

function renderScrubMarkers() {
  scrubMarkers.innerHTML = "";
  _marks.length = _shownMarks = 0;
  const known = (el, tick) => { el.setAttribute("hidden", ""); _marks.push({ tick, el }); return el; };
  for (const [side, name] of [["a", teamAName], ["b", teamBName]]) document.querySelector(`#scrub-teams .${side}`).textContent = name.textContent;
  const span = lastRealTick - firstRealTick || 1;
  const put = (el, cls, tick) => {
    el.className = `scrub-marker ${cls}`;
    el.style.left = `${((tick - firstRealTick) / span) * 100}%`;
    scrubMarkers.appendChild(el);
    return el;
  };
  scrubMarkers.append(_pressureStrip(known));
  for (const [from, to] of _clips) {
    known(put(document.createElement("div"), "part", from), from).style.width = `max(2px, ${((to - from) / span) * 100}%)`;
  }
  const half = _phaseTransitions.find((t) => t.new_phase === "half_time");
  if (half) put(document.createElement("div"), "half", half.tick);
  const tip = document.createElement("div");
  tip.hidden = true;
  for (const ev of _eventRows) {
    const kind = ev.cls === "ev-goal" ? "goal" : ev.card;
    if (!kind) continue;
    const team = kind === "goal" ? ev.team : ev.cardTeam;
    const m = known(put(document.createElement("button"), `${kind} ${team === "team_a" ? "a" : "b"}`, ev.tick), ev.tick);
    m.type = "button";
    m.tabIndex = -1;                    // the event feed has the same moments for the keyboard
    if (kind === "goal") m.innerHTML = BALL_ICON;
    const text = `${_matchMinute(ev.tick)} ${ev.label}`, at = (ev.tick - firstRealTick) / span;
    m.setAttribute("aria-label", text);
    m.addEventListener("mouseenter", () => {
      // Near an edge the text would leave the page.
      tip.className = `scrub-tip ${at < 0.25 ? "start" : at > 0.75 ? "end" : ""}`;
      tip.style.left = m.style.left; tip.textContent = text; tip.hidden = false;
    });
    m.addEventListener("mouseleave", () => { tip.hidden = true; });
    m.addEventListener("click", () => _goTo(Math.max(firstRealTick, ev.tick - LEAD_IN[kind])));
  }
  scrubMarkers.appendChild(tip);
  _marks.sort((a, b) => a.tick - b.tick);
  _reveal(_known);
}
// ── End of the marks on the timeline ───────────────────────────────

// ============================================================================
// Bootstrap — fetch all data on load
// ============================================================================

// Matches of a competition have long ids: cup-<id>-R1M2, league-<id>-D3M1, series-<id>-m2.
function _matchTitle(id) {
  const [, kind, stage, match] = /^(cup|league|series)-.*?-(?:[RD](\d+))?M(\d+)$/i.exec(id) || [];
  if (!kind) return id || "—";
  return tr(`match.of_${kind.toLowerCase()}`, { stage, match });
}

function _deriveSeed(matchId) {
  // Match IDs commonly look like "iter11v4_r6_seed600" — pull the trailing seed.
  const m = /seed(\d+)/i.exec(matchId || "");
  return m ? m[1] : "—";
}

// Read the active match_id from the URL hash (e.g. #/matches/<id>) so the
// API serves data for THAT specific match instead of the generic "latest".
function _activeMatchIdFromHash() {
  const hash = window.location.hash.slice(1);
  const parts = hash.split("/").filter(p => p);
  // Expected: ['matches', '<id>'] or ['matches', 'new'] or ['matches']
  if (parts.length >= 2 && parts[0] === "matches" && parts[1] !== "new") {
    return parts[1];
  }
  return "";
}
function _matchQuery() {
  const id = _activeMatchIdFromHash();
  return id ? `?match_id=${encodeURIComponent(id)}` : "";
}

// The page shown for a match that is still being played, or that does not exist.
const waitingOverlay = document.getElementById("match-waiting-overlay");
function _showWaiting(title, subtitle, hint = "", busy = false) {
  waitingOverlay.hidden = false;
  waitingOverlay.querySelector(".waiting-spinner").hidden = !busy;
  waitingOverlay.querySelector(".waiting-title").textContent = title;
  waitingOverlay.querySelector(".waiting-subtitle").textContent = subtitle;
  waitingOverlay.querySelector(".waiting-hint").textContent = hint;
  document.getElementById("stats-toggle").disabled = true;
}
function _hideWaiting() {
  waitingOverlay.hidden = true;
  document.getElementById("stats-toggle").disabled = false;
}

function _elapsed(seconds) {
  const m = Math.floor((seconds || 0) / 60), s = (seconds || 0) % 60;
  return m > 0 ? tr("match.min_s", { m, s }) : tr("match.s", { s });
}

// Ask /api/matches/<id>/status until there is something to see, then load it.
// Every call of reloadLiveViewer() raises window._pollGen: whoever holds an older
// number belongs to a match that the reader has left, and stops.
window._pollGen = window._pollGen || 0;

async function _pollMatchStatus(matchId) {
  const POLL_MS = 1500;
  const myGen = window._pollGen;
  let unknown = 0;
  while (window._pollGen === myGen) {
    let status = null;
    try {
      const resp = await fetch(`/api/matches/${encodeURIComponent(matchId)}/status`);
      if (resp.ok) status = await resp.json();
    } catch { /* the server is away; the banner at the bottom says so */ }
    if (window._pollGen !== myGen) return;

    if (status?.state === "completed" || (status?.state === "running" && status.progress?.current_tick > 0)) {
      window.reloadLiveViewer();
      return;
    }
    if (status?.state === "exited") {
      _showWaiting(tr("match.failed"), status.exit_code != null ? tr("match.engine_stopped_code", { code: status.exit_code }) : tr("match.engine_stopped"),
        tr("match.failed_hint"));
      return;
    }
    if (status?.state === "running") {
      if (status.team_names) {
        _setTeamDisplayNames({ team_a: { name: status.team_names.team_a }, team_b: { name: status.team_names.team_b } });
      }
      const teams = status.team_names ? tr("matches.versus", { a: _teamADisplay, b: _teamBDisplay }) : "";
      _showWaiting(tr("match.playing"), [teams, tr("match.so_far", { time: _elapsed(status.elapsed_sec) })].filter(Boolean).join(tr("list.comma")),
        tr("match.playing_hint"), true);
    } else if (status && ++unknown > 1) {
      // A match in progress ends with the server, so nothing more will come.
      _showWaiting(tr("match.missing"), matchId, tr("match.missing_hint"));
      return;
    }
    await new Promise(r => setTimeout(r, POLL_MS));
  }
}

// A mark under the score as long as the match has no end.
function _showState(key) { document.getElementById("match-state").textContent = key ? tr(key) : ""; }

// The rest of a match that is being played. The viewer may be anywhere in it: playback,
// place and feed stay as they are, only the end of the timeline moves.
let _following = false, _cutOff = false;        // … or it broke off
let _starved = false;                            // the picture has caught up with the engine
const STOCK = 30;                                // ticks to have in hand before it goes on
// Taking in new ticks goes through the whole match: with enough in hand it can wait, for the picture must not stop for it.
const PLENTY = 150, TAKE_IN_MS = 10000;

/** What has come since is made known: the end of the timeline, events, marks. The picture is left alone while it moves. */
function _takeIn(recording, meta) {
  const top = eventList.scrollTop;
  _indexTicks(recording, meta);
  _applyLevel(_level);
  eventList.scrollTop = top;
  if (playing || _replay) _showTime();
  else seekToTick(currentTick);
}

async function _follow(matchId, recording, more) {
  const myGen = window._pollGen;
  const id = encodeURIComponent(matchId);
  _following = true;
  let over = false, waiting = false, since = performance.now();
  for (let silent = 0; silent < 3;) {
    await new Promise((r) => setTimeout(r, 1000));
    if (window._pollGen !== myGen) return;
    let state = null, grown = false, meta = null;
    try {
      state = (await (await fetch(`/api/matches/${id}/status`)).json()).state;   // before the ticks: then none is missed at the end
      while (await more()) grown = true;
      if (state === "completed") meta = await (await fetch(`/api/match?match_id=${id}`)).json();
    } catch { continue; /* the server is away; the banner at the bottom says so */ }
    if (window._pollGen !== myGen) return;
    waiting ||= grown;
    const now = performance.now(), later = playing && !meta && lastRealTick - currentTick > PLENTY * playSpeed && now - since < TAKE_IN_MS;
    if ((waiting && !later) || meta) {
      _takeIn(recording, meta);
      waiting = false;
      since = now;
    }
    if (meta) {
      over = true;
      break;
    }
    silent = grown || state === "running" ? 0 : silent + 1;
  }
  if (waiting) _takeIn(recording, null);
  _following = false;
  _cutOff = !over;
  _showState(over ? null : "match.cut_off");
  _reveal(_known);
  _levelButtons();
}

// Timeline and events of the ticks read so far; `meta` is there when the match is over.
function _indexTicks(recording, meta) {
  allTicks = recording.ticks;
  if (allTicks.length === 0) return;
  for (let i = realTickToIdx.size; i < allTicks.length; i++) realTickToIdx.set(allTicks[i].tick, i);
  firstRealTick = allTicks[0].tick;
  lastRealTick = Math.max(allTicks[allTicks.length - 1].tick, meta?.final_tick ?? 0);
  _ending = meta;
  scrub.min = firstRealTick;
  scrub.max = lastRealTick;
  _phaseTransitions = meta?.phase_transitions || recording.phases;
  _eventRows = [
    ...extractPhaseTransitionRows(_phaseTransitions),
    ...extractEventRows(allTicks),
  ].sort((a, b) => a.tick - b.tick);
  _settleShots(_eventRows);
  _setStage();
  if (_eventRows.length === 0) {
    // A very old recording without actions: at least say when something happened.
    _eventRows = allTicks.filter((t) => t.is_key_event).map((t) => (
      { tick: t.tick, team: null, icon: "•", label: t.event_type || "•", cls: "ev-phase" }));
  }
}

async function bootstrap() {
  const myGen = window._pollGen;   // see _pollMatchStatus
  if (_view3D) _pitch3D.warm();
  let meta = null;
  try {
    const r = await fetch(`/api/match${_matchQuery()}`);
    // 202: there is no result yet.
    const data = await r.json();
    if (window._pollGen !== myGen) return;
    if (r.status === 202) {
      matchTitle.textContent = _matchTitle(data.match_id);
      matchTitle.title = data.match_id;
      _showWaiting(tr("match.looking"), data.match_id);
      _pollMatchStatus(data.match_id);
      return;
    }
    _hideWaiting();
    if (r.ok) {
      meta = data;
      _matchId = meta.match_id || "";
      // Prefer explicit meta.seed (engine writes it as of 2026-04-24);
      // fall back to deriving from match_id for legacy logs.
      _seed = (meta.seed !== undefined && meta.seed !== null)
        ? String(meta.seed)
        : _deriveSeed(_matchId);
      matchTitle.textContent = _matchTitle(_matchId);
      matchTitle.title = _matchId;
      _showState(meta.final_score ? null : "match.live");
      _setTeamDisplayNames(meta.teams);
      ingestRosters(meta.teams);
      if (typeof meta.tick_rate === "number") _tickRate = meta.tick_rate;
      if (typeof meta.total_ticks === "number") _totalTicks = meta.total_ticks;

      // Per-match field dimensions + goal mouth (engine writes these as of
      // 2026-04-25). Update the module-level FIELD_W/FIELD_H/_goalHeight so
      // all coordinate math + field markings use the right pitch, AND resync
      // the canvas aspect-ratio + status-bar pitch text so the canvas itself
      // is shaped correctly for non-100×60 configs (5v5 with 60×40 surfaced
      // the bug; FIFA-meter markings overflowing the small pitch surfaced
      // the goal-height/marking-scale bug).
      if (typeof meta.field_width === "number" && typeof meta.field_height === "number") {
        FIELD_W = meta.field_width;
        FIELD_H = meta.field_height;
        if (typeof meta.goal_height === "number") _goalHeight = meta.goal_height;
        if (typeof meta.crossbar_height === "number") _crossbar = meta.crossbar_height;
        // Canvas dimensions are now JS-controlled in _resizeCanvas — no CSS
        // aspect-ratio dance. Just clear any stale inline aspect-ratio from
        // earlier builds and let the resize compute the new size.
        if (canvas) canvas.style.aspectRatio = "";
        // _resizeCanvas() reads the live aspect-ratio from CSS via the
        // computed bounding rect, so a fresh resize trigger picks up the
        // new dims without us recomputing widths/heights manually here.
        if (typeof _resizeCanvas === "function") _resizeCanvas();
      }
      // Meta is loaded — reveal the canvas. Even legacy meta without
      // field_width/field_height is fine here: the defaults (100×60) will
      // match those matches' actual pitch.
      canvas.style.visibility = "visible";
      _showConditions();
      [_teams, _strategies] = [meta.teams, meta.strategies];
      window.shell?.updateSubtitle(tr("matches.versus", { a: _teamADisplay, b: _teamBDisplay }));
    } else {
      _showWaiting(tr("match.load_failed"), _activeMatchIdFromHash());
    }
  } catch (err) {
    if (window._pollGen !== myGen) return;
    console.error("[app.js] loading the match failed:", err);
    _showWaiting(tr("match.load_failed"), tr("match.is_server_running"), tr("match.reload"));
  }

  if (!meta) return;
  const matchId = _activeMatchIdFromHash() || meta.match_id;
  const recording = new MatchRecording();
  // Read on where we are; false when there is nothing new.
  const more = async () => {
    const r = await fetch(`/api/match/recording?match_id=${encodeURIComponent(matchId)}&start=${recording.lines}`);
    const text = r.ok ? await r.text() : "";
    return window._pollGen === myGen && await recording.take(text) > 0;
  };
  tickDisplay.textContent = tr("common.loading");
  try {
    while (await more()) { /* old recordings come in pages */ }
  } catch (err) {
    console.error("[app.js] loading the recording failed:", err);
  }
  if (window._pollGen !== myGen) return;

  if (meta.in_progress && recording.ticks.length === 0) {
    _showWaiting(tr("match.looking"), matchId);
    _pollMatchStatus(matchId);
    return;
  }
  _indexTicks(recording, meta);
  // Build event rows BEFORE first paint so goal markers appear.
  _setLevel("all");
  seekToTick(firstRealTick);
  _showLineup(true);
  if (meta.in_progress) _follow(matchId, recording, more);
}

// Public export for testability
window.seekToTick = seekToTick;

// matches.js calls this for every #/matches/<id>, also when the page opens
// with one. Nothing is loaded before: a match has megabytes.
window.reloadLiveViewer = function reloadLiveViewer() {
  // Cancel any in-flight _pollMatchStatus loops bound to the previous match.
  // Polls capture window._pollGen at start and bail when it changes.
  window._pollGen = (window._pollGen || 0) + 1;

  // ── Reset ALL per-match state so the new match doesn't show ghost
  //    data from the previous one. Without this the user sees:
  //    - previous match's events in the right-side feed
  //    - previous match's scrubber position + total ticks
  //    - previous match's player dots painted on the canvas
  //    - previous match's score / clock / possession / carrier text
  //    until /api/match returns and the first real paint runs.

  // Tick cache + index
  allTicks = [];
  realTickToIdx = new Map();
  _eventRows = [];
  _phaseTransitions = [];
  firstRealTick = 0;
  lastRealTick = 0;
  _totalTicks = 0;
  _matchId = "";
  _seed = "—";
  // Playback state — without this, a new match might start mid-playback
  // (carrier-over from `playing=true` or a stale playhead).
  currentTick = 0;
  playing = false;
  _following = _cutOff = _whole = _resume = false;
  _known = 0;
  if (playPauseBtn) playPauseBtn.textContent = "▶";
  // Cancel a stale resize debounce from the previous match. Without this,
  // a queued _resizeCanvas + paintTick can fire after we've cleared
  // allTicks but before the new match's first real paint, causing a brief
  // flash of the wrong frame.
  if (_resizeTimer) { clearTimeout(_resizeTimer); _resizeTimer = null; }
  // Playback rate + event-log filter — both are user preferences but
  // resetting per-match avoids "why is my new match playing at 4×?" surprise.
  // Also re-syncs the .speed-pill / .filter-pills .active class so the UI
  // visually matches the reset state.
  playSpeed = 1;
  teamFilter = "all";
  _level = "all";
  _clips = [];
  _roaming = false;
  document.querySelectorAll("#speed-pill button").forEach(b =>
    b.classList.toggle("active", b.dataset.speed === "1"));
  document.querySelectorAll("#filter-pills button").forEach(b =>
    b.classList.toggle("active", b.dataset.filter === "all"));
  // FX queue + roster cache
  _activeFx = [];
  _lastFxScannedTick = -1;
  _playerLabels = {};
  _playerNumbers = {};
  _playerNames = {};
  _endReplay();
  _replays = [];
  _excitement = [];
  _replayed = null;
  _substitutions = [];
  _scene = [];
  _lastSubTick = _lastStopTick = _lastGoalTick = -1;
  _goals = [];
  _stops = [];
  _teams = _strategies = _ending = null;
  subNotice.hidden = stopNotice.hidden = true;
  _endGoal();
  _showReds(-1);
  _hideLineup();
  lineupButton.hidden = true;

  // Reset the texts of the score to the initial loading state.
  matchTitle.textContent = tr("match.loading");
  scoreTeamA.textContent = "—";
  scoreTeamB.textContent = "—";
  _setTeamDisplayNames(null);
  teamAName.textContent = teamBName.textContent = "—";
  sbMatch.textContent = "";
  _showState(null);
  if (clockCur)    clockCur.textContent    = "00:00";
  bugPeriod.textContent = bugAdded.textContent = onTheBall.textContent = "";
  bugAdded.hidden = true;

  // Reset scrubber visual state.
  if (scrubFill)    scrubFill.style.width   = "0%";
  if (scrubMarkers) scrubMarkers.innerHTML  = "";
  if (scrub) { scrub.value = 0; scrub.max = 0; }
  if (tickDisplay)  tickDisplay.textContent = "T0000 / 0000";

  // Reset event log to placeholder so the previous match's events disappear.
  const eventLogList = document.getElementById("event-log-list");
  if (eventLogList) {
    eventLogList.innerHTML = `<div class="evt placeholder">${tr("match.no_events")}</div>`;
  }

  // Wipe the canvas — without this the new match's first delayed paint
  // sits on top of the previous match's last frame.
  if (ctx && canvas) ctx.clearRect(-pitchPad, -pitchPad, canvas.width, canvas.height);

  bootstrap();
};
