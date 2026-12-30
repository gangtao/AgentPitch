"""The page of a match: shots, pressure and what everybody did (static/report.js)."""
import json
from pathlib import Path

import pytest

quickjs = pytest.importorskip("quickjs")
STATIC = Path("src/api/http_server/static")
PHASES = [{"tick": 0, "new_phase": "kick_off"}, {"tick": 100, "new_phase": "half_time"}, {"tick": 101, "new_phase": "kick_off"}]


def _js(name, *args):
    context = quickjs.Context()
    context.eval("var window = globalThis;" + "".join((STATIC / f"{part}.js").read_text(encoding="utf-8") for part in ("broadcast", "report")))
    return json.loads(context.eval(f"JSON.stringify(MatchReport.{name}({', '.join(json.dumps(a) for a in args)}))"))


def _act(pid, action="Move", result="ok", **details):
    return {"player_id": pid, "team": pid[:6], "action": action, "result": result, "details": details}


def _tick(n, ball, *actions, owner=None, turned=False):
    left, right = ("team_b", "team_a") if turned else ("team_a", "team_b")
    return {"tick": n, "ball_position": ball, "ball_possession": owner, "actions": list(actions),
            "player_positions": {f"{left}_0": [5, 34], f"{left}_9": [45, 34], f"{right}_0": [100, 34], f"{right}_9": [60, 34]}}


def test_every_shot_has_its_place_and_its_end():
    shots = _js("shotsOf", [
        _tick(1, [95, 40], _act("team_a_9", "Shoot", xg=0.3)), _tick(3, [104, 35], _act("team_b_0", goalkeeper_save="failed", goal_scored="team_a", scored_by="team_a_9")),
        _tick(50, [10, 30], _act("team_b_9", "Shoot", xg=0.1)), _tick(52, [2, 33], _act("team_a_0", goalkeeper_save="blocked", saved_from="team_b_9")),
        # second half, the sides have changed
        _tick(120, [10, 30], _act("team_a_9", "Shoot")), _tick(122, [8, 30], _act("team_b_4", shot_deflection=True, deflected_from="team_a_9", deflected_kick="Shoot")),
        _tick(150, [12, 30], _act("team_a_8", "Shoot")), _tick(160, [0, 30], _act("system", "Hold", goal_frame="post", shot_by="team_a_8")),
        _tick(180, [20, 30], _act("team_a_7", "Shoot")), _tick(190, [20, 30], _act("team_a_7", "Shoot", "cooldown_blocked")),
    ], 105, 68)
    assert [(s["team"], s["end"]) for s in shots] == [("team_a", "goal"), ("team_b", "saved"), ("team_a", "blocked"), ("team_a", "frame"), ("team_a", "off")]
    assert all((s["x"] > 52) == (s["team"] == "team_a") for s in shots)
    assert (shots[2]["x"], shots[2]["y"]) == (95, 38)


def test_a_penalty_of_an_old_recording_is_a_shot():
    foul = _act("system", "Hold", foul=True, offender_id="team_b_4", restart_team="team_a", penalty_outcome="goal", kicker_id="team_a_9", restart_spot=[94, 34])
    assert [(s["by"], s["end"]) for s in _js("shotsOf", [_tick(1, [94, 34], foul)], 105, 68)] == [("team_a_9", "goal")]


def test_pressure_follows_the_sides_and_leaves_out_the_defenders():
    ticks = [_tick(n, [90, 30], owner="team_a") for n in range(50)] + [_tick(n, [90, 30], owner="team_b") for n in range(50, 100)]
    ticks += [_tick(n, [90, 30], owner="team_b", turned=True) for n in range(101, 200)]
    first, second = _js("pressureOf", ticks, PHASES, 105, 200, 2)
    assert (first["team_a"], first["team_b"]) == (0.5, 0)
    assert (second["team_a"], second["team_b"]) == (0, 0.99)


def test_a_pass_arrives_when_a_team_mate_has_the_ball_next():
    pickup = dict(ball_pickup="success")
    men = _js("menOf", [
        _tick(1, [50, 30], _act("team_a_5", "Pass")), _tick(5, [50, 30], _act("team_a_6", **pickup)),
        _tick(6, [50, 30], _act("team_a_6", "Pass")), _tick(9, [50, 30], _act("team_a_5", "Pass")),       # at once, without a pickup
        _tick(12, [50, 30], _act("team_b_5", **pickup)), _tick(13, [50, 30], _act("team_b_5", "Pass")),
        _tick(20, [50, 0], _act("system", "Hold", out_of_bounds=True, restart_type="throw_in", restart_team="team_a")), _tick(30, [50, 0], _act("team_b_6", **pickup)),
    ], 1000)
    assert {pid: (m["passes"], m["completed"], m["interceptions"]) for pid, m in men.items()} == {
        "team_a_5": (2, 1, 0), "team_a_6": (1, 1, 0), "team_b_5": (1, 0, 1), "team_b_6": (0, 0, 0)}


def test_the_best_man_scored_or_saved():
    score = {"team_a": 1, "team_b": 0}
    goal = _act("team_b_0", goalkeeper_save="failed", goal_scored="team_a", scored_by="team_a_9")
    ticks = [_tick(1, [95, 40], _act("team_a_9", "Shoot", xg=0.3)), _tick(3, [104, 35], goal)]
    assert _js("bestOf", _js("menOf", ticks, 99), score) == "team_a_9"
    for n in range(8):
        ticks += [_tick(20 * n + 10, [95, 40], _act("team_a_8", "Shoot", xg=0.3)), _tick(20 * n + 12, [104, 35], _act("team_b_0", goalkeeper_save="success", saved_from="team_a_8"))]
    men = _js("menOf", ticks, 999)
    assert _js("bestOf", men, score) == "team_b_0"
    assert _js("deedsOf", men["team_b_0"]) == [["report.deed.saves", {"n": 8}]]


def test_a_card_after_an_advantage_counts():
    ticks = [_tick(1, [70, 30], _act("team_b_4", "Tackle", "foul", fouled_player="team_a_9", advantage="played", card_due="yellow")),
             _tick(90, [60, 0], _act("system", "Hold", cards=[{"player": "team_b_4", "card": "yellow", "sent_off": True}]))]
    man = _js("menOf", ticks, 100)["team_b_4"]
    assert (man["yellow"], man["red"], man["off"]) == (1, 1, 90)


@pytest.mark.parametrize("page, where", [("src/api/http_server/static/app.js", "function _indexTicks("), ("tools/match-viewer.html", "function startFromData(")])
def test_a_match_decided_on_penalties_says_so(page, where):
    """The end of a cup match read 0-0, and nobody learned who had won."""
    js = Path(page).read_text(encoding="utf-8")
    body = js[js.index(where):]
    assert "_ending = meta;" in body[:body.index("\n}\n")]
    assert js.count("_ending = meta;") == 1 and "MatchReport.shootout(kicks)" in js and "shootout: _whole ? _shootout() : null" in js
