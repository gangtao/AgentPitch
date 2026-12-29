"""Issue #129 — the 3D view is wired into the app and into bundled replays."""

from pathlib import Path

import pytest

STATIC = Path("src/api/http_server/static")
VIEWER = Path("tools/match-viewer.html")


PARTS = ("motion3d", "scene3d", "pitch3d")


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
    assert "radar: { at: _radarAt, folded: !_radar }" in js and '"agentpitch.radar-at"' in js, "moved and folded, and it stays so"
    assert "radarSwitch.hidden = !is3D" in js and '"agentpitch.radar"' in js
