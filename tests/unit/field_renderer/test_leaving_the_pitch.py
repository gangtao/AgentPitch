"""Whoever comes off is seen walking off, instead of vanishing between two pictures."""
import json
from pathlib import Path

import pytest

quickjs = pytest.importorskip("quickjs")
START, END = "// What is drawn: the recorded ticks", "function _label(pid)"
SOURCES = {name: Path(path).read_text(encoding="utf-8") for name, path in (
    ("app", "src/api/http_server/static/app.js"), ("viewer", "tools/match-viewer.html"))}


def _block(text):
    occupant = text[text.index("function _occupant("):]
    return occupant[:occupant.index("\n}\n") + 3] + text[text.index(START):text.index(END)]


def _drawn(ticks, subs):
    context = quickjs.Context()
    context.eval("const FIELD_W = 105, FIELD_H = 68;"
                 f"let allTicks = {json.dumps(ticks)}, _substitutions = {json.dumps(subs)};"
                 "const realTickToIdx = new Map(allTicks.map((t, i) => [t.tick, i]));" + _block(SOURCES["app"]))
    return json.loads(context.eval("_setStage(); _setStage(); JSON.stringify(_scene.map((t) => t.player_positions))"))


def _ticks(before, after, n=120):
    return [{"tick": i, "player_positions": before if i < 10 else after} for i in range(n)]


def test_both_viewers_do_the_same():
    assert _block(SOURCES["app"]) == _block(SOURCES["viewer"])


def test_a_substituted_man_walks_to_the_halfway_line_and_is_gone():
    drawn = _drawn(_ticks({"team_a_3": [80.0, 20.0]}, {"team_a_3": [52.5, 0.0]}),
                   [{"tick": 10, "slot": "team_a_3", "on": "team_a_14", "off": "team_a_3"}])
    way = [p["team_a_3~team_a_3"] for p in drawn if "team_a_3~team_a_3" in p]
    assert way[0] == [80.0, 20.0] and abs(way[-1][0] - 52.5) < 1 and way[-1][1] < -2
    steps = [((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for a, b in zip(way, way[1:])]
    assert max(steps) < 0.55, "a jog, not a jump"
    assert 40 < len(way) < 100 and all(set(p) == {"team_a_3"} for p in drawn[:10] + drawn[-5:])


def test_a_man_sent_off_walks_as_well():
    drawn = _drawn(_ticks({"team_b_4": [30.0, 60.0], "team_b_5": [1.0, 1.0]}, {"team_b_5": [1.0, 1.0]}), [])
    assert drawn[10]["team_b_4~team_b_4"] == [30.0, 60.0] and drawn[60]["team_b_4~team_b_4"][1] > 60.0
