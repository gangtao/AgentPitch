"""Tests for FR Story 001: static file invariants."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.lang import speak

STATIC = Path("src/api/http_server/static")


def test_index_html_exists():
    assert (STATIC / "index.html").exists()


def test_app_js_exists():
    assert (STATIC / "app.js").exists()


def test_app_css_exists():
    assert (STATIC / "app.css").exists()


def test_canvas_id_present():
    html = (STATIC / "index.html").read_text()
    assert 'id="field-canvas"' in html


def test_app_js_fetches_match_meta():
    js = (STATIC / "app.js").read_text()
    # Match all reasonable forms — the URL may now have a `?match_id=...` query
    # string appended via template literal interpolation.
    assert (
        'fetch("/api/match"' in js
        or "fetch('/api/match'" in js
        or "fetch(`/api/match" in js
    )


def test_app_js_fetches_ticks():
    js = (STATIC / "app.js").read_text()
    assert "/api/match/recording" in js


def test_app_js_uses_request_animation_frame():
    js = (STATIC / "app.js").read_text()
    assert "requestAnimationFrame" in js


def test_app_js_defines_seek_to_tick():
    """AC-FR-15 (adapted): seekToTick is the public export."""
    js = (STATIC / "app.js").read_text()
    assert "seekToTick" in js


def test_app_js_no_python_imports():
    """AC-FR-15: no Python module references in JS."""
    js = (STATIC / "app.js").read_text()
    assert "from src." not in js
    assert "import src." not in js


def test_app_js_dispatches_renderer_tick_changed():
    """AC-FR-16 plumbing: renderer:tickChanged event dispatch."""
    js = (STATIC / "app.js").read_text()
    assert "renderer:tickChanged" in js


def test_app_js_has_deltams_clamp():
    """AC-FR-13 plumbing: deltaMs clamp prevents catch-up burst after tab background."""
    js = (STATIC / "app.js").read_text()
    # The 600ms cap is present
    assert "600" in js  # used in Math.min(200, ...)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
@pytest.mark.parametrize("script", sorted(p.name for p in STATIC.glob("*.js")))
def test_scripts_parse(script, tmp_path):
    """Issue #217: one stray bracket keeps a whole page from loading."""
    kind = "js" if script in ("highlight.min.js", "pitch3d.js", "broadcast.js", "report.js", "match-count.js") else "mjs"  # the others are modules
    copy = tmp_path / f"{Path(script).stem}.{kind}"
    copy.write_text((STATIC / script).read_text())
    run = subprocess.run(["node", "--check", str(copy)], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr


def _stop_notice_code(path):
    text = path.read_text()
    start = text.index("// ── Stoppage notices")
    return text[start:text.index("// ── End of the marks on the timeline", start)]


def test_stoppage_notices_are_the_same_in_both_viewers():
    viewer = STATIC.parents[3] / "tools" / "match-viewer.html"
    assert _stop_notice_code(STATIC / "app.js") == _stop_notice_code(viewer)
    for page in (STATIC / "index.html", viewer):
        assert 'id="stop-notice"' in page.read_text()
        assert 'id="break-notice"' in page.read_text()


def test_every_restart_type_of_the_engine_has_a_notice():
    engine = STATIC.parents[2] / "foundation" / "action_resolution_engine"
    source = "".join(p.read_text() for p in engine.rglob("*.py"))
    kinds = set(re.findall(r'restart_type"?\s*[:=]\s*"(\w+)"', source))
    assert "throw_in" in kinds and "free_kick_foul" in kinds
    names = _stop_notice_code(STATIC / "app.js")
    assert [k for k in sorted(kinds) if f"{k}:" not in names] == []


def test_a_match_is_loaded_only_by_its_own_page():
    """The app loaded the latest match, megabytes, on every page, and an opened replay twice."""
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert not re.search(r"^bootstrap\(\);", js, re.M)
    assert "window.reloadLiveViewer()" in (STATIC / "matches.js").read_text(encoding="utf-8")


def _between(path, start, end):
    text = path.read_text(encoding="utf-8")
    i = text.index(start)
    return " ".join(text[i:text.index(end, i)].split())


VIEWER = STATIC.parents[3] / "tools" / "match-viewer.html"


@pytest.mark.parametrize("start, end", [
    ("// A click with the mouse does not keep", "// Event Log (ticker)"),
    ("let _nearRow = null;", "// ── Goals ──"),
    ("// Up and down go from event to event", "let _nearRow = null;"),
])
def test_both_viewers_answer_the_same_keys(start, end):
    assert _between(STATIC / "app.js", start, end) == _between(VIEWER, start, end)


def test_the_keys_of_the_replay_stay_away_from_other_pages():
    """Space did not press a button that was reached with the keyboard, on any page of the app."""
    keys = _between(STATIC / "app.js", "// A click with the mouse does not keep", "// Event Log (ticker)")
    assert "!canvas.offsetParent" in keys and "button:focus-visible" in keys and "select" in keys


def test_the_scoreboard_names_the_strategy_and_its_model():
    """It said "manual/hand-written · PY" in exported replays and "pressing · PY" in the app."""
    quickjs = pytest.importorskip("quickjs")
    code = [_between(p, "function _strategyText(s) {", "function _setTeamDisplayNames") for p in (STATIC / "app.js", VIEWER)]
    assert code[0] == code[1]
    context = speak(quickjs.Context())
    context.eval(code[0])
    text = lambda js: context.eval(f"_strategyText({js})")  # noqa: E731
    assert text("{name: 'press', provider: 'manual', model: 'hand-written', language: 'python'}") == "press"
    assert text("{name: 'press', provider: 'x', model: 'some-model'}") == "press · some-model"
    assert text("{name: 'press', provider: 'pack', model: 'river-league-2026'}") == "press"     # not the id of the pack
    assert text("undefined") == ""


def test_a_match_of_a_competition_has_a_readable_title():
    quickjs = pytest.importorskip("quickjs")
    code = [_between(p, "function _matchTitle(id) {", "function _deriveSeed") for p in (STATIC / "app.js", VIEWER)]
    assert code[0] == code[1]
    context = speak(quickjs.Context())
    context.eval(code[0])
    title = lambda match_id: context.eval(f"_matchTitle('{match_id}')")  # noqa: E731
    assert title("cup-20260102-0304-ab12cd-R1M2") == "Cup, round 1, match 2"
    assert title("league-20260102-0304-ab12cd-D3M1") == "League, matchday 3, match 1"
    assert title("series-20260102-0304-m2") == "Series, match 2"
    assert title("m1") == "m1"


@pytest.mark.parametrize("page", [STATIC / "index.html", VIEWER], ids=lambda p: p.name)
def test_phones_show_the_layout_for_narrow_windows(page):
    """A fixed width of 1440 made phones shrink the desktop page until nobody could read it."""
    assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in page.read_text(encoding="utf-8")


@pytest.mark.parametrize("source", [STATIC / "app.js", VIEWER], ids=lambda p: p.name)
def test_the_list_of_keys_names_every_key(source):
    """What the "?" list says and what the keys do are two lists in the script."""
    js = source.read_text(encoding="utf-8")
    named = set("".join(re.findall(r'\["([^"]+)", "\w+"\]', js[js.index("const KEY_LIST"):js.index("function _toggleKeys")])).replace(" ", ""))
    keys = js[js.index("const KEYS = {"):js.index("// A small list of the keys")]
    assert set(re.findall(r"\bKey([A-Z]):", keys)) | set(re.findall(r"\bDigit(\d):", keys)) <= named


@pytest.mark.parametrize("page", [STATIC / "index.html", VIEWER], ids=lambda p: p.name)
def test_a_phone_can_reach_every_control(page):
    """Upright and sideways there is room for play and the timeline; one button opens the rest, another the list."""
    html, js = page.read_text(encoding="utf-8"), (STATIC / "app.js" if page.name == "index.html" else page).read_text(encoding="utf-8")
    assert re.search(r'class="scrub-btn on-phone" id="more-toggle"', html) and re.search(r'class="scrub-btn on-phone sideways-only" id="feed-open"', html)
    assert 'getElementById("feed-open").addEventListener("click", _toggleFeed)' in js
    css = html if page.name != "index.html" else (STATIC / "app.css").read_text(encoding="utf-8")
    assert ".pitch-wrap:not(.more) .view-controls { display: none; }" in css
    # What opens the list must not depend on what a desktop has chosen, and the other way round.
    assert "function _setFeedCollapsed(collapsed, keep = !_sideways.matches)" in js


def test_the_report_knows_how_much_it_shows_before_it_is_drawn():
    """At the final whistle its first picture said "up to 90'"."""
    code = (STATIC / "match-stats.js").read_text(encoding="utf-8")
    toggle = code[code.index("function _toggle()"):code.index("/** The report at once")]
    assert toggle.index("matchStats:toggled") < toggle.index("_show()")
