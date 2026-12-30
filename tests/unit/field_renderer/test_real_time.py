"""One second of watching shows one second of play, also on a computer that draws few pictures."""
import json
import re
from pathlib import Path

import pytest

quickjs = pytest.importorskip("quickjs")
APP = Path("src/api/http_server/static/app.js").read_text(encoding="utf-8")
VIEWER = Path("tools/match-viewer.html").read_text(encoding="utf-8")


def _part(start, end, source=APP):
    begin = source.index(start)
    return source[begin:source.index(end, begin)]


CODE = _part("function _passOver(", "// ── Playback loop") + _part("function loop(ts) {", "requestAnimationFrame(loop);\n}") + "}"


def _played(pictures_per_second, seconds=20, speed=1, goals=(), last=5000):
    """How many ticks a match has gone on after so many seconds."""
    context = quickjs.Context()
    context.eval(f"""
      const allTicks = Array.from({{length: {last + 1}}}, (_, i) => i), realTickToIdx = new Map(allTicks.map((t) => [t, t]));
      const lastRealTick = {last}, _clips = [], _goalTicks = new Map({json.dumps([[g, "team_a"] for g in goals])}), _stops = [], _view3D = true;
      let playing = true, currentTick = 0, lastTimestamp = 0, playSpeed = {speed}, _holdUntil = 0, _flow = null, _pictureAt = 0, _roaming = false, _following = false, _replay = null, shown = [];
      const _inClip = () => false, _nextTick = (c, t) => t + 1, _halfBetween = () => null, _replayDue = () => null, CLIP_GAP = 30, _showCut = () => {{}},
        _holdAfterAdvance = () => {{}}, seekToTick = (t) => {{ currentTick = t; shown.push(t); }}, _paint3D = () => {{}}, paintTick = () => {{}};""")
    context.eval("const _countPicture = () => {};" + CODE)
    context.eval(f"for (let k = 1; k <= {pictures_per_second * seconds}; k++) loop(k * 1000 / {pictures_per_second})")
    return json.loads(context.eval("JSON.stringify([currentTick, shown])"))


@pytest.mark.parametrize("pictures", [4, 7, 12, 25, 60])
@pytest.mark.parametrize("speed", [1, 2])
def test_the_match_runs_in_real_time(pictures, speed):
    if pictures * 5 < 10 * speed:
        return
    ticks, _ = _played(pictures, speed=speed)
    assert ticks == pytest.approx(200 * speed, abs=6)


def test_a_fast_computer_shows_every_tick():
    _, shown = _played(60, seconds=5)
    assert shown == list(range(1, len(shown) + 1))


def test_a_goal_is_never_passed_over():
    _, shown = _played(4, goals=(37, 38, 90))
    assert {37, 38, 90} <= set(shown)


def test_the_viewer_has_the_same_loop():
    squeeze = lambda text: "\n".join(line.strip() for line in text.splitlines())
    assert squeeze(_part("function _passOver(", "// ── Playback loop")) in squeeze(VIEWER)


def test_a_replay_file_knows_everything_the_loop_asks_for():
    """A slow computer left the loop with an error in exported replays: the match stood still."""
    assert re.search(r"^(let|const) _following = false\b", VIEWER, re.M)
