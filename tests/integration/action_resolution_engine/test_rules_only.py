"""The engine applies the Laws, physics and ratings. What a player does within them is up to his strategy (#287)."""

from __future__ import annotations

import random

import pytest

from src.foundation.action import Hold, Move, Pass
from tests.integration.action_resolution_engine.test_physics_3d import _loose_ball, _place, build  # noqa: F401

AT_A_DEAD_BALL = {"restart_walk", "restart_retreat", "free_kick_wall", "penalty"}


def test_nobody_is_moved_against_his_will_in_open_play(build):  # noqa: F811
    """Even the most foolish positions: defenders up front, a keeper at the halfway line, nobody after the ball."""
    gsm, are, sandbox = build()
    dice = random.Random(3)
    _loose_ball(gsm, are, (50.0, 30.0), (4.0, 1.0))
    for tick in range(1, 200):
        for pid in gsm.state.players:
            sandbox.actions[pid] = Move(dice.uniform(-1, 1), dice.uniform(-1, 1), dice.random())
        records = are.resolve_tick(tick, [])
        moved = {r["engine_move"] for r in records.values() if "engine_move" in r}
        assert moved <= AT_A_DEAD_BALL
        assert not {r["result"] for r in records.values()} & {"setting_up"}


def test_a_player_who_stands_still_stays_where_he_is(build):  # noqa: F811
    gsm, are, sandbox = build()
    _place(gsm, team_a_0=(60.0, 5.0), team_a_1=(80.0, 10.0), team_b_4=(20.0, 30.0))
    gsm.transfer_possession(None, "team_b_4")
    for pid in gsm.state.players:
        sandbox.actions[pid] = Hold()
    for tick in range(1, 100):
        are.resolve_tick(tick, [])
    assert gsm.state.players["team_a_0"]["position"] == (60.0, 5.0)
    assert gsm.state.players["team_a_1"]["position"] == (80.0, 10.0)
    # Standing on the ball is allowed: an opponent has to come and take it.
    assert gsm.state.ball["carrier_id"] == "team_b_4"


def test_a_pass_on_the_run_is_played_at_once(build):  # noqa: F811
    gsm, are, sandbox = build()
    _place(gsm, team_a_4=(40.0, 30.0), team_a_3=(65.0, 30.0))
    gsm.transfer_possession(None, "team_a_4")
    gsm.state.players["team_a_4"]["velocity"] = (0.7, 0.0)
    sandbox.actions["team_a_4"] = Pass((65.0, 30.0), 15)
    record = are.resolve_tick(1, [])["team_a_4"]
    assert (record["action"], record["result"]) == ("Pass", "ok")


@pytest.mark.parametrize("height,vertical", [(0.0, 0.0), (1.0, 6.0)])
def test_players_see_where_a_loose_ball_is_going(build, height, vertical):  # noqa: F811
    gsm, are, sandbox = build()
    seen = []
    execute = sandbox.execute
    sandbox.execute = lambda pid, state, me, history: (seen.append(state["ball"]["path"]), execute(pid, state, me, history))[1]
    _loose_ball(gsm, are, (30.0, 10.0), (9.0, 0.0), height, vertical)
    are.resolve_tick(1, [])
    path = seen[0]
    for tick in range(2, 12):
        are.resolve_tick(tick, [])
    x, y = gsm.state.ball["position"]          # after 11 ticks: between the points for 1.0 and 1.2 seconds
    assert path[5][0] <= x <= path[6][0] and abs(y - path[5][1]) < 0.1
    assert path[0] == (30.0, 10.0, height)


def test_no_path_while_somebody_has_the_ball(build):  # noqa: F811
    gsm, are, sandbox = build()
    gsm.transfer_possession(None, "team_a_4")
    seen = []
    execute = sandbox.execute
    sandbox.execute = lambda pid, state, me, history: (seen.append(state["ball"]["path"]), execute(pid, state, me, history))[1]
    are.resolve_tick(1, [])
    assert seen[0] == []
