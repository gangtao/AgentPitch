"""The referee and his assistants: the 3D viewer adds them to a recording, the engine knows no such men."""
import json
import math
from pathlib import Path

import pytest

quickjs = pytest.importorskip("quickjs")
APP = Path("src/api/http_server/static/app.js").read_text(encoding="utf-8")
RECORDING = Path("src/api/http_server/static/recording.js").read_text(encoding="utf-8")
VIEWER = Path("tools/match-viewer.html").read_text(encoding="utf-8")
START, END = "// ── The officials ──", "// ── End of the officials ──"
CREW = APP[APP.index(START):APP.index(END)]


def _tick(n, ball, actions=(), shift=0.0):
    players = {"team_a_0": [4, 34], "team_a_1": [30, 20], "team_a_2": [30, 48], "team_a_3": [60, 34],
               "team_b_0": [101, 34], "team_b_1": [75, 20], "team_b_2": [73, 48], "team_b_3": [55, 40]}
    return {"tick": n, "ball_position": ball, "ball_possession": "team_a", "actions": list(actions),
            "player_positions": {pid: [x + shift, y] for pid, (x, y) in players.items()}}


def _officials(ticks, width=105):
    context = quickjs.Context()
    context.eval("var window = globalThis;" + RECORDING)
    context.eval(f"const FIELD_W = {width}, FIELD_H = 68; let _scene = {json.dumps(ticks)};"
                 "const _slotRoles = { team_a_0: 'GK', team_b_0: 'GK' };"
                 "const _kits = { team_a: { shirt: '#d01020', gk: '#f0e14a' }, team_b: { shirt: '#101418', gk: '#40a060' } };" + CREW)
    context.eval("_addCrew(0)")
    return json.loads(context.eval("JSON.stringify(_scene.map((t) => CREW.map((id) => t.player_positions[id] || null)))")), context


def test_both_viewers_have_the_same_officials():
    assert VIEWER[VIEWER.index(START):VIEWER.index(END)] == CREW


def test_the_referee_follows_play_and_stays_out_of_it():
    ticks = [_tick(n, [40 + 0.1 * n, 34]) for n in range(300)]
    seen, _ = _officials(ticks)
    for tick, (referee, *_) in list(zip(ticks, seen))[60:]:
        assert 5 < math.dist(referee, tick["ball_position"]) < 25
    steps = [math.dist(a[0], b[0]) for a, b in zip(seen, seen[1:])]
    assert max(steps) < 1.0         # no faster than a man


def test_each_assistant_keeps_level_with_the_last_defender_but_one():
    seen, _ = _officials([_tick(n, [50, 34]) for n in range(120)])
    _, right, left = seen[-1]
    assert abs(right[0] - 75) < 1.5 and right[1] < 0
    assert abs(left[0] - 30) < 1.5 and left[1] > 68


def test_he_goes_to_the_place_of_a_foul_with_a_card():
    foul = {"player_id": "system", "details": {"foul": True, "card": "yellow", "restart_type": "free_kick_foul", "position": [62, 30]}}
    ticks = [_tick(n, [50, 34]) for n in range(60)] + [_tick(60, [62, 30], [foul])] + [_tick(n, [62, 30]) for n in range(61, 100)]
    seen, _ = _officials(ticks)
    assert math.dist(seen[99][0], [62, 30]) < 8 < 15 < math.dist(seen[59][0], [62, 30])


def test_small_pitches_have_none():
    seen, _ = _officials([_tick(n, [50, 34]) for n in range(5)], width=60)
    assert seen[-1] == [None, None, None]


def test_their_shirt_is_nobody_elses():
    _, context = _officials([_tick(0, [50, 34])])
    assert context.eval("_crewShirt()") not in ("#f0e14a", "#16191d")


def _in_box(x, y, long, half):
    return min(x, 105 - x) < long and abs(y - 34) < half


def test_the_referee_stays_out_of_the_penalty_area_in_a_long_attack():
    """The ball goes from wing to wing in front of the goal and into the goal area."""
    ticks = [_tick(n, [92 + 9 * math.sin(n / 40), 34 + 22 * math.cos(n / 55)]) for n in range(900)]
    seen = [referee for referee, *_ in _officials(ticks)[0]][80:]
    assert not any(_in_box(x, y, 5.5, 9.16) for x, y in seen)
    assert sum(_in_box(x, y, 16.5, 20.16) for x, y in seen) < 0.05 * len(seen)
    far = sorted(math.dist(p, t["ball_position"]) for p, t in zip(seen, ticks[80:]))
    assert far[len(far) // 10] > 7 and 10 < far[len(far) // 2] < 21


def test_he_does_not_stand_in_the_way_of_a_pass():
    ticks = [_tick(n, [50, 34]) for n in range(200)]
    x, y = _officials(ticks)[0][-1][0]
    for mate in ([30, 20], [30, 48], [60, 34]):
        long = math.dist(mate, [50, 34])
        along = ((x - 50) * (mate[0] - 50) + (y - 34) * (mate[1] - 34)) / long
        off = abs((x - 50) * (mate[1] - 34) - (y - 34) * (mate[0] - 50)) / long
        assert off > 1.5 or not 0 < along < long
