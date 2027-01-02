"""The figure of the players (static/body3d.js, written by tools/body/build.py) on the skeleton of motion3d.js."""
import json
from pathlib import Path

import pytest

quickjs = pytest.importorskip("quickjs")
STATIC = Path("src/api/http_server/static")

# A man at the origin who looks along x. `skinned` moves every corner as the shader does.
MAN = """
const pose = (more) => ({ heading: 0, hip: 0.96, lift: 0, lean: 0, legs: [{ thigh: 0, knee: 0, foot: 0 }, { thigh: 0, knee: 0, foot: 0 }],
  arms: [{ up: 0, elbow: 0, out: 0 }, { up: 0, elbow: 0, out: 0 }], speed: 0, ...more });
function skinned(level, p) {
  const m = Scene3D.bodyMesh(...level), b = Scene3D.fitted(Scene3D.skeleton({ x: 0, y: 0, tall: 1.8, pose: p }, new Float32Array(216)), new Float32Array(27 * 12)), out = [];
  for (let i = 0; i < m.kind.length; i++) {
    const v = [m.pos[3 * i], m.pos[3 * i + 1], m.pos[3 * i + 2]], at = [0, 0, 0];
    for (let k = 0; k < 4; k++) for (let r = 0; r < 3; r++) { const o = m.bone[4 * i + k] * 12 + r * 4; at[r] += m.weight[4 * i + k] * (b[o] * v[0] + b[o + 1] * v[1] + b[o + 2] * v[2] + b[o + 3]); }
    out.push({ at, kind: m.kind[i], z: v[2], left: v[1] < 0, w: m.weight[4 * i] + m.weight[4 * i + 1] + m.weight[4 * i + 2] + m.weight[4 * i + 3] });
  }
  return out;
}
const LEVELS = [[false, true], [], [true]], SKIN = 0, SOLE = 8, GLOVES = 6;
const span = (list, k) => { const v = list.map((c) => c.at[k]); return [Math.min(...v), Math.max(...v)]; };
"""


def _run(expression):
    context = quickjs.Context()
    context.set_max_stack_size(2**23)
    context.eval("var window = globalThis;" + "".join((STATIC / f"{name}.js").read_text(encoding="utf-8") for name in ("clips3d", "motion3d", "body3d", "scene3d")) + MAN)
    return json.loads(context.eval(f"JSON.stringify({expression})"))


def test_he_stands_on_his_feet_with_his_arms_down():
    """In the file his arms are half raised and his legs apart; on the skeleton he stands as it does."""
    for soles, hands, all_ in _run("""LEVELS.map((level) => { const man = skinned(level, pose());
        return [man.filter((c) => c.kind === SOLE), man.filter((c) => c.kind === GLOVES), man].map((part) => [0, 1, 2].map((k) => span(part, k))); })"""):
        assert -0.02 < soles[2][0] < 0.01 and soles[1][1] < 0.20, "under his hips and on the grass"
        assert 0.66 < hands[2][0] and hands[2][1] < 0.96 and hands[1][1] < 0.32, "beside his thighs"
        assert 1.77 < all_[2][1] < 1.83


def test_every_corner_is_held():
    assert all(abs(w - 1) < 0.01 for w in _run("LEVELS.flatMap((level) => skinned(level, pose()).map((c) => c.w))"))


@pytest.mark.parametrize("knee", [2.0, 2.4])
def test_a_bent_knee_stays_as_thick_as_a_knee(knee):
    """Two bones alone would let it cave in; the joint between them turns half as much."""
    thick = _run("""((bent) => { const ring = (p) => skinned([false, true], pose(p)).filter((c) => c.kind === SKIN && c.left && Math.abs(c.z - 0.53) < 0.02);
        const deep = (list) => Math.max(...list.flatMap((a) => list.map((b) => Math.hypot(a.at[0] - b.at[0], a.at[2] - b.at[2]))));
        const legs = [{ thigh: %f, knee: %f, foot: 0 }, { thigh: 0, knee: 0, foot: 0 }]; return [deep(ring({})), deep(ring({ legs }))]; })()""" % (knee / 2, knee))
    assert thick[1] > 0.85 * thick[0], "from the kneecap to the hollow behind it"
