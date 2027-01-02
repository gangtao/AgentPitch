"""Issue #129 — the 3D view is wired into the app and into bundled replays."""

import json
from pathlib import Path

import pytest

STATIC = Path("src/api/http_server/static")
VIEWER = Path("tools/match-viewer.html")


PARTS = ("clips3d", "motion3d", "body3d", "scene3d", "pitch3d")


@pytest.mark.parametrize("part", PARTS)
def test_bundled_viewer_carries_the_same_renderer(part):
    html = VIEWER.read_text(encoding="utf-8")
    start = html.index("<script>\n", html.index(f"<!-- BEGIN {part}.js")) + len("<script>\n")
    embedded = html[start:html.index(f"</script>\n<!-- END {part}.js", start)]
    assert embedded == (STATIC / f"{part}.js").read_text(encoding="utf-8")


def test_renderer_loads_before_the_app():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    places = [html.index(f"/static/{part}.js") for part in (*PARTS, "app")]
    assert places == sorted(places)


@pytest.mark.parametrize("page,script", [
    (STATIC / "index.html", STATIC / "app.js"), (VIEWER, VIEWER)])
def test_view_controls_exist_in_both_viewers(page, script):
    html, js = page.read_text(encoding="utf-8"), script.read_text(encoding="utf-8")
    for token in ('id="view-switch"', 'data-view="3d"', 'id="camera-switch"', 'data-camera="behind"'):
        assert token in html
    assert "window.Pitch3D.create()" in js and "ball_height" in js


def test_every_player_gets_the_same_kind_of_label():
    """Names near the camera and numbers far away in one picture looked like a bug (issue #149)."""
    js = (STATIC / "pitch3d.js").read_text(encoding="utf-8")
    assert "text: p.name || p.number" in js
    assert "p.name : p.number" not in js


@pytest.mark.parametrize("page,script", [
    (STATIC / "index.html", STATIC / "app.js"), (VIEWER, VIEWER)])
def test_the_radar_can_be_switched_in_both_viewers(page, script):
    """The camera shows a part of the pitch, the radar all of it (issue #312)."""
    html, js = page.read_text(encoding="utf-8"), script.read_text(encoding="utf-8")
    assert 'id="radar-switch"' in html
    assert "radar: { at: _radarPlace(), folded: !_radar }" in js and '"agentpitch.radar-at"' in js, "moved and folded, and it stays so"
    assert "radarSwitch.hidden = !is3D" in js and '"agentpitch.radar"' in js


@pytest.mark.parametrize("camera", ["tv", "close"])
@pytest.mark.parametrize("size", [(960, 600), (1500, 800), (600, 700)])
def test_ball_and_goal_are_in_the_picture_when_somebody_scores(camera, size):
    """The television camera stopped 26 m before the goal line and showed neither the goal nor the ball."""
    quickjs = pytest.importorskip("quickjs")
    context = quickjs.Context()
    context.eval("""var window = {}, tr = (k) => k;
        const any = new Proxy(function () {}, { get: (_, k) => k === Symbol.toPrimitive ? () => 1 : any, apply: () => any, set: () => true });
        window.Scene3D = { create: () => any };""" + (STATIC / "pitch3d.js").read_text(encoding="utf-8"))
    w, h = size
    for goal in (0.0, 105.0):
        seen = json.loads(context.eval(f"""(() => {{ const view = window.Pitch3D.create(); view.setPreset("{camera}");
            const field = {{ width: 105, height: 68, goalWidth: 7.32, crossbar: 2.44 }};
            for (let i = 0; i < 120; i++) view.render(any, {w}, {h}, {{ field, players: [], trail: [], dt: 1 / 60,
                ball: {{ x: 52.5 + ({goal} - 52.5) * Math.min(1, i / 60), y: 34, z: 0.1 }}, time: i / 60 }});      // 50 m in a second
            return JSON.stringify([view.project({goal}, 34, 0.1), view.project({goal}, 34, 2.44)]); }})()"""))
        assert all(p and 0.03 * w < p[0] < 0.97 * w and 0 < p[1] < h for p in seen), seen


def test_the_television_camera_comes_nearer_when_it_matters():
    """Tighter near a goal and for a corner than in midfield, and never at once."""
    quickjs = pytest.importorskip("quickjs")
    context = quickjs.Context()
    context.eval("""var window = {}, tr = (k) => k;
        const any = new Proxy(function () {}, { get: (_, k) => k === Symbol.toPrimitive ? () => 1 : any, apply: () => any, set: () => true });
        window.Scene3D = { create: () => any };""" + (STATIC / "pitch3d.js").read_text(encoding="utf-8"))
    sizes = json.loads(context.eval("""(() => { const out = {}, field = { width: 105, height: 68, goalWidth: 7.32, crossbar: 2.44 };
        const metre = (v, x, y) => v.project(x + 0.5, y, 0)[0] - v.project(x - 0.5, y, 0)[0];
        const at = (x, y, setPiece) => { const v = window.Pitch3D.create(); v.render(any, 1000, 660, { field, players: [], trail: [], ball: { x, y, z: 0 }, time: 0, setPiece }); return metre(v, x, 34); };
        out.middle = at(52, 34, false); out.box = at(92, 34, false); out.wide = at(75, 60, false); out.kick = at(75, 60, true);
        const v = window.Pitch3D.create(); let last = 0; out.step = 0;
        for (let i = 0; i <= 300; i++) {
          v.render(any, 1000, 660, { field, players: [], trail: [], dt: 1 / 60, ball: { x: Math.min(92, 52 + i / 4), y: 34, z: 0 }, time: i / 60 });
          const now = metre(v, 85, 34); if (last) out.step = Math.max(out.step, Math.abs(now / last - 1)); last = now;
        }
        return JSON.stringify(out); })()"""))
    assert sizes["box"] > 1.2 * sizes["middle"] and sizes["kick"] > 1.08 * sizes["wide"], sizes
    assert sizes["step"] < 0.01, "a hundredth from one picture to the next at most"
