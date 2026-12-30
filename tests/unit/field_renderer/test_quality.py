"""The 3D view draws fewer points and plainer things on a slow machine (static/pitch3d.js), tried out with invented times."""
import json
import random
from pathlib import Path

import pytest

STATIC = Path("src/api/http_server/static")
SOURCE = "var window = globalThis;" + (STATIC / "pitch3d.js").read_text(encoding="utf-8")


def _levels(times, count=5):
    """The quality after each picture; a time may depend on the quality: a list has one for each."""
    quickjs = pytest.importorskip("quickjs")
    context = quickjs.Context()
    context.eval(SOURCE)
    return json.loads(context.eval(f"""(() => {{ const pace = Pitch3D.pacer({count}), out = []; let level = 0;
        for (const ms of {json.dumps(times)}) out.push(level = pace(Array.isArray(ms) ? ms[level] : ms)); return JSON.stringify(out); }})()"""))


def _after(times, levels, seconds):
    spent = 0
    for ms, level in zip(times, levels):
        spent += ms[level] if isinstance(ms, list) else ms
        if spent >= 1000 * seconds:
            return level
    return levels[-1]


def _shown(costs):
    """Milliseconds until the next picture on a screen that shows 60 a second: always whole sixtieths."""
    return [16.7 * -(-cost // 16.7) for cost in costs]


def _changes(levels):
    return sum(1 for a, b in zip(levels, levels[1:]) if a != b)


def test_a_fast_machine_keeps_the_best_picture():
    dice = random.Random(1)
    assert set(_levels([16.7 + dice.uniform(-2, 2) for _ in range(4000)])) == {0}
    assert set(_levels([8.3] * 4000)) == {0}


@pytest.mark.parametrize("costs", [[34, 20, 15, 12, 10], [60, 34, 20, 15, 12], [200, 110, 60, 30, 16], [700, 400, 220, 120, 60]])
def test_a_slow_machine_is_noticed_within_two_seconds(costs):
    times = [_shown(costs)] * 3000
    levels = _levels(times)
    spent = 0
    for level in levels:
        spent += times[0][level]
        if level:
            break
    assert spent <= 2000
    assert times[0][_after(times, levels, 6)] <= max(24, min(times[0])), "and it ends where the pictures come quickly, or at the cheapest"


def test_it_does_not_swing_to_and_fro():
    """At the best quality 40 ms, one step below exactly fast enough: it tries to go up, but less and less often."""
    levels = _levels([_shown([40, 15, 9, 7, 6])] * 36000)       # ten minutes
    assert _changes(levels) <= 16
    assert sum(1 for level in levels if level == 0) < 0.03 * len(levels)


def test_it_comes_back_up_when_the_machine_is_free_again():
    slow, free = [_shown([70, 40, 30, 20, 15])] * 400, [_shown([10, 8, 7, 6, 5])] * 6000
    levels = _levels(slow + free)
    assert levels[399] >= 2 and levels[-1] == 0


@pytest.mark.parametrize("hitch", [[180], [900], [5000], [0], [0, 0, 0], [60, 80, 60], [0, 300, 0, 280, 0, 310]])
def test_single_slow_pictures_do_not_matter(hitch):
    """A garbage collection, a page that was hidden, a jump along the timeline."""
    calm = [16.7] * 45
    assert set(_levels((calm + hitch) * 30)) == {0}


def test_a_drag_along_the_timeline_does_not_count():
    assert set(_levels([16.7] * 60 + [0] * 200 + [16.7] * 60)) == {0}, "app.js says 0 while playback is interrupted"


def test_pictures_that_all_take_long_are_not_taken_for_a_hidden_page():
    assert _levels([[1500, 1100, 700, 400, 200]] * 12)[-1] > 0


def test_a_browser_that_shows_30_a_second_keeps_the_best_picture():
    """It saves power: plainer pictures come no faster."""
    levels = _levels([33.4] * 2000)
    assert set(levels[300:]) == {0}
    levels = _levels([33.4] * 600 + [[70, 50, 33.4, 33.4, 33.4]] * 600)
    assert levels[-1] == 2, "and it still notices when the machine gets slower than that"


def test_when_something_else_takes_the_time_it_goes_up_as_far_as_that_allows():
    """At least 33 ms go elsewhere; drawing adds to it only at the two best qualities."""
    levels = _levels([[70, 50, 33.4, 33.4, 33.4]] * 6000)
    assert levels[-1] == 2


@pytest.mark.parametrize("dots", [1, 1.25, 2, 3])
def test_other_costs_go_before_the_picture_gets_blurry(dots):
    quickjs = pytest.importorskip("quickjs")
    context = quickjs.Context()
    context.eval(SOURCE)
    steps = json.loads(context.eval(f"JSON.stringify(Pitch3D.qualities({dots}))"))
    assert steps[0] == {"sharp": min(1, 2 / dots), "plain": False}
    assert all(step["plain"] for step in steps if step["sharp"] * dots < min(dots, 1.5))
    points = [step["sharp"] for step in steps]
    assert points == sorted(points, reverse=True) and len({json.dumps(step) for step in steps}) == len(steps)
    assert points[-1] * dots == pytest.approx(0.5)


def test_the_simple_crowd_sits_where_the_other_one_sits():
    """It used to be one grey surface: on a slow machine the stands looked broken, and flashed when the quality changed."""
    code = (STATIC / "scene3d.js").read_text(encoding="utf-8")
    start = code.index("if (blur < 1.0 && uPlain > 0.5) {")
    plain = code[start:code.index("} else if (blur < 1.0) {", start)]
    for same in ("texelFetch(uWear, ivec2(cell)", "(fract(q) - 0.5 - 0.22 * (id2 - 0.5)) * 0.52", "0.93 + 0.14 * id2", "one, mean, blur"):
        assert same in plain
    assert "sin(" not in plain, "it is there to be cheap"
