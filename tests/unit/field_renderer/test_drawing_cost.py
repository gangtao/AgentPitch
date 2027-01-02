"""What one picture of the 3D view costs, counted with a graphics card that only takes notes (static/scene3d.js, recording.js)."""
import json
from pathlib import Path

import pytest

STATIC, VIEWER = Path("src/api/http_server/static"), Path("tools/match-viewer.html")

CARD = """
var window = globalThis, notes = { draws: [], says: 0, buffers: [], textures: [] }, noting = false;
const card = new Proxy({}, { get(own, key) {
  if (key in own) return own[key];
  if (key === "getProgramParameter") return (p, what) => (what === "ACTIVE_UNIFORMS" ? 0 : true);
  if (key === "getShaderParameter") return () => true;
  if (key === "isContextLost") return () => false;
  if (key === "getExtension") return () => null;
  if (/^create/.test(key)) return () => ({});
  if (key === key.toUpperCase()) return key;
  return (...given) => {
    if (!noting) return;
    if (/^draw(Arrays|Elements)/.test(key)) notes.draws.push([key, ...given]);
    if (/^uniform/.test(key)) notes.says++;
    if (key === "bufferData") notes.buffers.push(Array.from(given[1]).slice(0, given[4] || undefined));
    if (key === "texSubImage2D") notes.textures.push({ rows: given[5], data: Array.from(given[8]) });
  };
}, set(own, key, value) { own[key] = value; return true; } });
const pen = new Proxy({}, { get: (_, key) => (key === "measureText" ? () => ({ width: 10 }) : () => pen), set: () => true });
var document = { createElement: () => ({ width: 0, height: 0, addEventListener() {}, getContext: (kind) => (kind === "webgl2" ? card : pen) }) };
"""
MATCH = """
const field = { width: 105, height: 68, goalWidth: 7.32, crossbar: 2.44 };
const pose = () => ({ heading: 0.7, hip: 0.9, lift: 0, lean: 0.1, legs: [{ thigh: 0.4, knee: 0.5, foot: 0 }, { thigh: -0.3, knee: 0.9, foot: 0.4 }],
  arms: [{ up: 0.5, elbow: 1, out: 0.2 }, { up: -0.4, elbow: 1, out: 0.2 }], speed: 5 });
const players = Array.from({ length: 25 }, (_, i) => ({ x: 4 + 4 * i, y: 5 + (i * 17) % 60, pose: pose(), team: i < 11 ? "team_a" : i < 22 ? "team_b" : "official",
  flag: i > 22, gk: i % 11 === 0, shirt: i < 11 ? "#c8102e" : "#fdfdfd", ink: "#ffffff", shorts: "#1b2126", socks: "#c8102e", boots: "#16181b", hair: "#2b1d14", number: String(i), name: "A" + i }));
const scene = { field, players, ball: { x: 50, y: 30, z: 0.2 }, time: 3, dt: 1 / 60, joy: null };
const eye = [52.5, 130, 27], to = [52.5, 34, 1], f = to.map((v, i) => v - eye[i]), long = Math.hypot(...f); f.forEach((v, i) => { f[i] = v / long; });
const flat = Math.hypot(f[0], f[1]), cam = { eye, f, right: [-f[1] / flat, f[0] / flat, 0], up: [-f[0] * f[2] / flat, -f[1] * f[2] / flat, flat], w: 1000, h: 660, zoom: 2300, focus: [52.5, 34], reach: 45 };
const stage = Scene3D.create();
stage.draw(cam, scene, 2000, 1320);
noting = true;
"""


def _run(expression, *more):
    quickjs = pytest.importorskip("quickjs")
    context = quickjs.Context()
    context.set_max_stack_size(2**23)
    context.eval(CARD + "".join((STATIC / name).read_text(encoding="utf-8") for name in ("recording.js", "clips3d.js", "motion3d.js", "body3d.js", "scene3d.js")) + "".join(more))
    return json.loads(context.eval(f"JSON.stringify({expression})"))


def test_a_picture_needs_few_calls():
    """Everybody in one call: the browser and the driver have work with each of them, however little it draws."""
    notes = _run("(stage.draw(cam, scene, 2000, 1320), notes)", MATCH)
    assert len(notes["draws"]) <= 20 and notes["says"] < 120, (len(notes["draws"]), notes["says"])
    assert notes["textures"][0]["rows"] == 25


def test_men_who_are_small_in_the_picture_have_fewer_corners():
    full, coarse = _run("[Scene3D.bodyMesh(), Scene3D.bodyMesh(true)].map((m) => ({ faces: m.index.length / 3, kinds: [...new Set(m.kind)].sort(), bones: [...new Set(m.bone)].sort(), top: Math.max(...m.pos) }))")
    assert coarse["faces"] < 0.35 * full["faces"]
    assert coarse["kinds"] == full["kinds"] and coarse["bones"] == full["bones"] and abs(coarse["top"] - full["top"]) < 0.01


def test_every_shadow_lies_on_grass_that_was_marked():
    """Shadows are looked up only there, so one outside would be missing."""
    notes = _run("(stage.draw(cam, scene, 2000, 1320), { marks: notes.buffers[notes.buffers.length - 1], rows: players.map((p) => Array.from(Scene3D.skeleton(p, new Float32Array(216)))),"
                 " names: Scene3D.BONES, rest: Motion3D.REST, lamps: Scene3D.LAMPS })", MATCH)
    corners = notes["marks"]
    faces = [corners[i:i + 6] for i in range(0, len(corners), 6)]

    def inside(x, y):
        for ax, ay, bx, by, cx, cy in faces:
            sides = [(bx - ax) * (y - ay) - (by - ay) * (x - ax), (cx - bx) * (y - by) - (cy - by) * (x - bx), (ax - cx) * (y - cy) - (ay - cy) * (x - cx)]
            if min(sides) >= -1e-3 or max(sides) <= 1e-3:
                return True
        return False

    for man in notes["rows"]:
        for i, name in enumerate(notes["names"]):
            rest, m = notes["rest"][name], man[12 * i:12 * i + 12]
            x, y, z = (sum(m[4 * r + c] * rest[c] for c in range(3)) + m[4 * r + 3] for r in range(3))
            for lx, ly, lz, _ in notes["lamps"]:
                for dx, dy in ((0, 0), (0.12, 0), (-0.12, 0), (0, 0.12), (0, -0.12)):
                    assert inside(x - lx / lz * z + dx, y - ly / lz * z + dy), name
    # And that is a small part of the pitch.
    area = sum(abs((f[2] - f[0]) * (f[5] - f[1]) - (f[3] - f[1]) * (f[4] - f[0])) / 2 for f in faces)
    assert area < 0.15 * 105 * 68, area


# ── Places are unpacked once ─────────────────────────────────────────

RECORDING = "\\n".join([json.dumps({"players": ["team_a_0", "team_b_0"]}), *(
    json.dumps({"tick": n, "ball": [0, 0, 0], "score": [0, 0], "pos": [n, 2, 3, 4]}) for n in range(400))])


def test_places_are_unpacked_once_and_not_kept_for_ever():
    seen = _run("""(() => { const r = new MatchRecording(); r.add(`%s`); const t = r.ticks, first = t[0].player_positions, out = {};
        out.same = t[0].player_positions === first; for (const one of t) one.player_positions;
        out.again = t[0].player_positions === first; out.places = t[7].player_positions; return out; })()""" % RECORDING)
    assert seen == {"same": True, "again": False, "places": {"team_a_0": [0.007, 0.002], "team_b_0": [0.003, 0.004]}}


@pytest.mark.parametrize("tick", ["new MatchRecording().constructor && (() => { const r = new MatchRecording(); r.add(`%s`); return r.ticks[5]; })()" % RECORDING,
                                  '{ tick: 5, ball_height: 1, player_positions: { team_a_0: [0.005, 0.002], team_b_0: [0.003, 0.004] } }'])
def test_the_officials_are_added_to_ticks_of_both_formats(tick):
    seen = _run(f"(() => {{ const t = {tick}, more = new MatchRecording.FullerTick(t, {{ official_0: [1, 1] }}); return [more.tick, more.player_positions, Object.keys(t.player_positions).length]; }})()")
    assert seen == [5, {"team_a_0": [0.005, 0.002], "team_b_0": [0.003, 0.004], "official_0": [1, 1]}, 2], "and the recording stays as it is"


def test_a_long_recording_is_read_in_parts():
    """The page can draw and answer in between, and gets the same ticks."""
    quickjs = pytest.importorskip("quickjs")
    context = quickjs.Context()
    context.eval("var window = globalThis, pauses = 0, setTimeout = (go) => { pauses++; go(); };" + (STATIC / "recording.js").read_text(encoding="utf-8"))
    text = RECORDING.replace("\\n", "\n") + "\n" + "\n".join(json.dumps({"tick": n, "ball": [0, 0, 0], "score": [0, 0], "pos": [n, 2, 3, 4], "own": "team_a"}) for n in range(400, 12000))
    context.set("text", text)
    context.eval("var whole = new MatchRecording(), parts = new MatchRecording(), count = 0; whole.add(text); parts.take(text).then((n) => { count = n; });")
    while context.execute_pending_job():
        pass
    seen = json.loads(context.eval("JSON.stringify({ pauses, count, same: JSON.stringify(whole.ticks) === JSON.stringify(parts.ticks), lines: [whole.lines, parts.lines, whole.ticks.length] })"))
    assert seen["same"] and seen["lines"] == [12001, 12001, 12000] and seen["count"] == 12001
    assert seen["pauses"] >= len(text) // 400000


def test_who_fills_the_picture_has_a_face_and_fingers():
    """The fine figure is for men near the camera only, so it may cost more, but its numbers have to fit into 16 bits."""
    full, fine = _run("[Scene3D.bodyMesh(), Scene3D.bodyMesh(false, true)].map((m) => { const at = [...m.pos], head = [], hand = [];"
                      "for (let i = 0; i < at.length; i += 3) { if (at[i + 2] > 1.54 && at[i + 2] < 1.72 && Math.abs(at[i + 1]) < 0.05 && at[i] > 0.05) head.push(i); if (at[i + 2] < 0.82 && at[i + 2] > 0.68 && Math.abs(at[i + 1]) > 0.12) hand.push(i); }"
                      "const nose = Math.max(...head.map((i) => at[i])), eye = Math.max(...head.filter((i) => Math.abs(at[i + 2] - 1.689) < 0.004 && Math.abs(Math.abs(at[i + 1]) - 0.021) < 0.004).map((i) => at[i]));"
                      "return { corners: at.length / 3, hand: hand.length, nose, eye, ok: at.every(Number.isFinite) && [...m.normal].every(Number.isFinite), most: m.index.reduce((a, b) => Math.max(a, b)) }; })")
    assert fine["ok"] and fine["corners"] > 2 * full["corners"] and fine["most"] < 65535
    assert fine["hand"] > 2 * full["hand"]
    assert fine["nose"] - fine["eye"] > 0.015, "eyes lie deeper than the nose"
