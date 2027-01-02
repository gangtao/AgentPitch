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


FOLLOW = _part("let _starved", "/** What has come since") + _part("function _takeIn(", "async function _follow(") + _part("async function _follow(", "\n}\n") + "\n}"


def _followed(engine, seconds=60, speed=1, playing=True):
    """A match that is being played at `engine` ticks a second: [tick, what was done] for every second of watching."""
    context = quickjs.Context()
    context.eval(f"""
      let now = 0, queue = [], log = [], playing = {json.dumps(playing)}, currentTick = 0, lastTimestamp = 0, playSpeed = {speed}, _holdUntil = 0, _flow = null, _pictureAt = 0, _roaming = false,
        _replay = null, _known = 0, _following = false, _cutOff = false, lastRealTick = 9, _level = 'all', there = 9;
      const performance = {{ now: () => now }}, setTimeout = (f, ms) => queue.push([now + ms, f]), window = {{ _pollGen: 1 }}, eventList = {{}}, _clips = [], _goalTicks = new Map(), _stops = [], _view3D = true,
        allTicks = [0], realTickToIdx = {{ has: (t) => t <= lastRealTick, get: (t) => t }}, recording = {{}}, done = (what) => log.push([now, what, currentTick]),
        fetch = async () => ({{ json: async () => ({{ state: 'running' }}) }}), more = async () => {{ const had = there; there = Math.max(there, Math.floor(now / 1000 * {engine})); return there > had; }};
      const _indexTicks = () => {{ done('index'); lastRealTick = Math.max(lastRealTick, there); }}, _applyLevel = () => {{}}, _showState = () => {{}}, _reveal = () => {{}}, _levelButtons = () => {{}}, _showTime = () => {{}},
        _inClip = () => false, _nextTick = (c, t) => t + 1, _halfBetween = () => null, _replayDue = () => null, CLIP_GAP = 30, _showCut = () => {{}}, _countPicture = () => {{}},
        _holdAfterAdvance = () => {{}}, seekToTick = (t) => {{ done(t === currentTick ? 'again' : 'next'); currentTick = t; }}, _paint3D = () => {{}}, paintTick = () => {{}};""")
    context.eval(CODE + FOLLOW)
    context.eval("_follow('m', recording, more)")
    for k in range(1, seconds * 30 + 1):
        context.eval(f"now = {k * 1000 / 30}; {{ const due = queue.filter(([t]) => t <= now); queue = queue.filter(([t]) => t > now); due.forEach(([, f]) => f()); }}")
        while context.execute_pending_job():
            pass
        context.eval("loop(now)")
    return json.loads(context.eval("JSON.stringify({ tick: currentTick, log })"))


def test_new_ticks_do_not_touch_a_moving_picture():
    """What has come since was taken in every second, and each time the picture jumped back to the start of its tick."""
    got = _followed(engine=40)
    assert not [what for _, what, _ in got["log"] if what == "again"]
    assert sum(what == "index" for _, what, _ in got["log"]) < 15            # going through the whole match costs a picture or two
    assert got["tick"] > 580


def test_a_picture_that_stands_still_shows_what_is_new():
    assert [what for _, what, _ in _followed(engine=40, seconds=10, playing=False)["log"] if what == "again"]


def test_a_slow_engine_is_waited_for_in_one_go():
    """Slower than life: a pause now and then, not a stop after every tick."""
    got = _followed(engine=6)
    at = [when for when, what, _ in got["log"] if what == "next"]
    stops = sum(b - a > 400 for a, b in zip(at, at[1:]))
    assert got["tick"] > 300 and stops < 20
