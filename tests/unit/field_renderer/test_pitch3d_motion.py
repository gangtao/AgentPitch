"""The 3D view turns a recording into poses (issue: players that move like players)."""
import json
from pathlib import Path

import pytest

quickjs = pytest.importorskip("quickjs")
SOURCE = Path("src/api/http_server/static/pitch3d.js").read_text(encoding="utf-8")


def _tick(n, x, actions=(), ball=(50.0, 30.0)):
    return {"tick": n, "ball_position": list(ball), "ball_possession": None, "actions": list(actions),
            "player_positions": {"team_a_9": [x, 30.0], "team_b_4": [x + 1.0, 30.0], "team_b_0": [98.0, 30.0]}}


def _act(pid, action, **details):
    return {"player_id": pid, "team": pid[:6], "action": action, "result": "ok", "details": details}


def _frames(ticks, at, ball=(50.0, 30.0, 0.0), carrier=None):
    """The picture at each moment in `at`, played in order."""
    context = quickjs.Context()
    context.eval("var window = {};" + SOURCE + ";var motion = window.Pitch3D.createMotion({tallOf: () => 1.8});")
    return json.loads(context.eval(
        f"""(() => {{ const ticks = {json.dumps(ticks)};
            return JSON.stringify({json.dumps(at)}.map((t) =>
              motion.frame(ticks, Math.floor(t), t % 1, {json.dumps(ball)}, {json.dumps(carrier)}))); }})()"""))


def _spread(frame):
    legs = frame["players"]["team_a_9"]["pose"]["legs"]
    return abs(legs[0]["thigh"] - legs[1]["thigh"])


def test_legs_move_with_the_distance_covered():
    standing = [_tick(n, 40.0) for n in range(40)]
    running = [_tick(n, 40.0 + 0.6 * n) for n in range(40)]
    moments = [t / 2 for t in range(20, 60)]
    assert max(map(_spread, _frames(standing, moments))) < 0.1
    assert max(map(_spread, _frames(running, moments))) > 1.0


def test_a_header_leaves_the_ground_and_the_opponent_goes_up_too():
    ticks = [_tick(n, 40.0) for n in range(30)]
    ticks[15]["actions"] = [_act("team_a_9", "Clear", header=True, contact_height=2.4)]
    before, contact = _frames(ticks, [8, 15])
    assert before["players"]["team_a_9"]["pose"]["lift"] == 0
    assert contact["players"]["team_a_9"]["pose"]["lift"] > 0.5
    assert 0 < contact["players"]["team_b_4"]["pose"]["lift"] < contact["players"]["team_a_9"]["pose"]["lift"]


def test_the_ball_is_in_the_hands_for_a_throw_in_and_not_for_a_pass():
    ticks = [_tick(n, 40.0) for n in range(40)]
    ticks[10]["actions"] = [_act("system", "Hold", restart_type="throw_in", kicker_id="team_a_9")]
    for n in (20, 35):
        ticks[n]["actions"] = [_act("team_a_9", "Pass", landing_pos=[60.0, 20.0])]
    throw, ordinary = _frames(ticks, [18, 33])
    assert throw["ball"][2] > 1.9
    assert ordinary["ball"][2] == 0


def test_a_goal_raises_arms_on_one_side_only():
    ticks = [_tick(n, 40.0) for n in range(40)]
    ticks[10]["actions"] = [_act("team_b_0", "Move", goalkeeper_save="failed", goal_scored="team_a", scored_by="team_a_9")]
    players = _frames(ticks, [24])[0]["players"]
    assert players["team_a_9"]["pose"]["arms"][0]["out"] > 1.5
    assert players["team_b_4"]["pose"]["arms"][0]["out"] < 1.0


def test_nobody_turns_round_in_an_instant():
    ticks = [_tick(n, 40.0 + 0.5 * min(n, 20) - 0.5 * max(0, n - 20)) for n in range(40)]
    headings = [f["players"]["team_a_9"]["pose"]["heading"] for f in _frames(ticks, [t / 4 for t in range(40, 140)])]
    assert max(abs(b - a) for a, b in zip(headings, headings[1:])) < 0.3


def test_a_man_who_stands_on_the_ball_does_not_spin():
    ticks = [_tick(n, 40.0) for n in range(40)]
    balls = [(40.0 + 0.3 * (-1) ** n, 30.0 + 0.3 * (-1) ** (n // 2), 0.0) for n in range(20, 36)]
    context = quickjs.Context()
    context.eval("var window = {};" + SOURCE + ";var motion = window.Pitch3D.createMotion({tallOf: () => 1.8});")
    turned = json.loads(context.eval(
        f"""(() => {{ const ticks = {json.dumps(ticks)}, balls = {json.dumps(balls)};
            return JSON.stringify(balls.map((b, i) => motion.frame(ticks, 20 + i, 0, b, "team_a_9").players.team_a_9.pose.heading)); }})()"""))
    assert max(turned) - min(turned) < 0.1


def test_raised_arms_bend_inwards():
    ticks = [_tick(n, 40.0) for n in range(40)]
    ticks[10]["actions"] = [_act("team_b_0", "Move", goalkeeper_save="failed", goal_scored="team_a", scored_by="team_a_9")]
    for arm in _frames(ticks, [24])[0]["players"]["team_a_9"]["pose"]["arms"]:
        assert arm["fore"] > arm["out"] + 0.14


def _pair(gap, details=None, run=0.0, n=30):
    """team_a_9 has the ball, team_b_4 is `gap` behind him; both go to the right."""
    ticks = [{**_tick(i, 40.0), "player_positions": {"team_a_9": [40.0 + run * i, 30.0], "team_b_4": [40.0 + run * i - gap, 30.0]}}
             for i in range(n)]
    if details:
        ticks[15]["actions"] = [_act("team_a_9", "Move", **details)]
    context = quickjs.Context()
    context.eval("var window = {};" + SOURCE + ";var motion = window.Pitch3D.createMotion({tallOf: () => 1.8});")
    return json.loads(context.eval(
        f"""(() => {{ const ticks = {json.dumps(ticks)}, out = [];
            for (let t = 4; t < {n - 2}; t += 0.5) {{ const i = Math.floor(t), p = ticks[i].player_positions.team_a_9;
              out.push(motion.frame(ticks, i, t % 1, [p[0] + {run} * (t % 1), p[1], 0], "team_a_9").players); }}
            return JSON.stringify(out); }})()"""))


def test_who_shields_the_ball_leans_back_and_holds_the_other_off():
    """Issue #329: worked out from the positions, nothing about it is recorded."""
    alone, close = _pair(3.0, run=0.2)[-1], _pair(0.6, run=0.2)[-1]
    assert close["team_a_9"]["pose"]["lean"] < alone["team_a_9"]["pose"]["lean"] - 0.1, "back into the man behind him"
    assert close["team_b_4"]["pose"]["lean"] > alone["team_b_4"]["pose"]["lean"] + 0.1, "against his back"
    arms = [max(a["out"] for a in f["team_a_9"]["pose"]["arms"]) for f in (alone, close)]
    assert arms[1] > arms[0] + 0.1


def test_a_hit_is_seen():
    def tip(details):
        return [abs(f["team_a_9"]["pose"].get("tipAhead", 0.0)) for f in _pair(0.6, details, run=0.3)]
    assert max(tip(None)) == 0.0
    stumble, fall = tip({"knocked": "stumble", "knocked_by": "team_b_4"}), tip({"knocked": "down", "knocked_by": "team_b_4"})
    assert 0.2 < max(stumble) < 0.6 and max(fall) > 1.2
    assert stumble[-1] < 0.05, "he catches himself"
