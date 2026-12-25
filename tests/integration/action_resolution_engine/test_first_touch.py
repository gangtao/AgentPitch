"""Issue #197 — after a first touch the ball can be played on quickly; walks start gently."""
import math

import pytest

from src.foundation.action import Hold, Move, Pass
from tests.integration.action_resolution_engine.test_physics_3d import _loose_ball, _place, build  # noqa: F401


def _first_kick(build, **sim):  # noqa: F811
    gsm, are, sandbox = build(**sim)
    _place(gsm, team_a_3=(50.0, 30.0), team_a_4=(65.0, 30.0))
    _loose_ball(gsm, are, (49.0, 30.0), (3.0, 0.0), by="team_a_2")
    sandbox.actions["team_a_3"] = Hold()
    received = kicked = None
    for tick in range(1, 30):
        record = are.resolve_tick(tick, []).get("team_a_3", {})
        if received is None and gsm.state.ball["carrier_id"] == "team_a_3":
            received = tick
            sandbox.actions["team_a_3"] = Pass((65.0, 30.0), 12)
        elif received and record.get("action") == "Pass" and record.get("result") == "ok":
            kicked = tick
            break
    return kicked - received


def test_the_first_touch_takes_less_time_than_a_kick(build):  # noqa: F811
    assert _first_kick(build) == 4
    assert _first_kick(build, pickup_cooldown_ticks=7) == 7
    assert _first_kick(build, pickup_cooldown_ticks=30) == 10, "never longer than the action cooldown"


def test_players_see_the_shorter_wait(build):  # noqa: F811
    gsm, are, _ = build()
    gsm.state.tick = 100
    gsm.record_action_cooldown("team_a_3", 100, 4)
    assert gsm.build_player_state("team_a_3")["cooldown_remaining"] == 4
    gsm.record_action_cooldown("team_a_3", 100)
    assert gsm.build_player_state("team_a_3")["cooldown_remaining"] == 10


@pytest.mark.parametrize("effort, slowest, fastest", [(0.2, 0.3, 1.2), (1.0, 1.5, 5.0)])
def test_a_walk_starts_more_gently_than_a_sprint(build, effort, slowest, fastest):  # noqa: F811
    gsm, are, sandbox = build()
    _place(gsm, team_a_4=(50.0, 30.0))
    sandbox.actions["team_a_4"] = Move(1.0, 0.0, effort)
    for tick in range(1, 4):
        are.resolve_tick(tick, [])
    assert slowest < math.hypot(*gsm.state.players["team_a_4"]["velocity"]) / 0.1 < fastest
