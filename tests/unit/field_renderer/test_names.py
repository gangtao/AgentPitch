"""Whose name stands over his head in the 3D view (static/pitch3d.js)."""
import json
from pathlib import Path

import pytest

STATIC, VIEWER = Path("src/api/http_server/static"), Path("tools/match-viewer.html")


def _names(frames, mode="few"):
    """What is seen of every name (0 to 1) after each frame: (time, ball x, carrier, {id: x})."""
    quickjs = pytest.importorskip("quickjs")
    context = quickjs.Context()
    context.eval("var window = globalThis;" + (STATIC / "pitch3d.js").read_text(encoding="utf-8"))
    context.eval("const names = Pitch3D.namesOver();")
    seen = []
    for time, ball, carrier, men in frames:
        players = [{"id": pid, "x": x, "y": 0, "carrier": pid == carrier, "team": pid[:-1] or pid} for pid, x in men.items()]
        args = ", ".join(json.dumps(a) for a in (players, {"x": ball, "y": 0}, time, mode))
        seen.append(json.loads(context.eval(f"JSON.stringify([...names({args})])")))
    return [dict(one) for one in seen]


MEN = {f"a{n}": 4.0 * n for n in range(10)}


def test_the_man_on_the_ball_and_three_near_him():
    (seen,) = _names([(0, 12, "a3", MEN)])
    assert {pid for pid, much in seen.items() if much} == {"a3", "a2", "a4", "a1"} or {pid for pid, much in seen.items() if much} == {"a3", "a2", "a4", "a5"}
    (alone,) = _names([(0, 100, "a9", {**MEN, "a9": 100})])
    assert {pid for pid, much in alone.items() if much} == {"a9"}, "nobody else is near"


def test_all_and_none():
    assert set(_names([(0, 12, "a3", MEN)], "all")[0].values()) == {1}
    assert set(_names([(0, 12, "a3", MEN)], "none")[0].values()) == {0}


def test_names_come_and_go_softly():
    frames = [(n / 60, 0 if n < 30 else 36, None, MEN) for n in range(150)]        # the ball is with others at once
    seen = _names(frames)
    for before, after in zip(seen, seen[1:]):
        assert all(abs(after[pid] - before[pid]) < 0.06 for pid in MEN)
    assert seen[35]["a0"] == 1 and seen[-1]["a0"] == 0, "he keeps his name for a moment"
    assert seen[-1]["a9"] == 1


def test_two_men_at_the_same_distance_do_not_take_turns():
    men = {"a0": 0, "a1": 5, "a2": -5, "a3": 8, "a4": -8}
    seen = _names([(n / 10, 0.3 * (-1) ** n, "a0", men) for n in range(60)])
    assert all(one["a3"] == seen[0]["a3"] and one["a4"] == seen[0]["a4"] for one in seen)


def test_a_jump_along_the_timeline_shows_the_right_names_at_once():
    seen = _names([(0, 0, "a0", MEN), (300, 36, "a9", MEN)])
    assert (seen[1]["a0"], seen[1]["a9"]) == (0, 1)


def test_officials_have_no_names():
    assert "official" not in str(_names([(0, 0, None, {"a0": 0, "official0": 1})])[0])


@pytest.mark.parametrize("source", [STATIC / "app.js", VIEWER])
def test_the_choice_is_remembered_in_both_viewers(source):
    js = source.read_text(encoding="utf-8")
    assert '"agentpitch.names"' in js and "names: _names" in js and "namesSwitch.hidden = !is3D" in js
