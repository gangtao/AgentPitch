"""Whoever takes the ball at his feet over a line puts it out of play; it is out when all of it is over the line (Law 9)."""
import math

import pytest

from src.core.physics.ball import BALL_RADIUS, BallState
from src.core.physics.players import ball_ahead
from src.foundation.action import Move
from tests.integration.action_resolution_engine.test_physics_3d import build  # noqa: F401


def _run(build, spot, way, speed=7.0, ticks=6):
    """A man of team A runs with the ball from `spot`. Returns the records of all ticks and the world."""
    gsm, are, sandbox = build(heavy_touch_rate=0.0)
    m = math.hypot(*way)
    gsm.state.players["team_a_4"].update(position=spot, velocity=(0.1 * speed * way[0] / m, 0.1 * speed * way[1] / m))
    gsm.transfer_possession(None, "team_a_4")
    gsm.update_ball_position(spot)
    sandbox.actions["team_a_4"] = Move(*way, speed=1.0)
    seen = []
    for tick in range(1, ticks + 1):
        records = are.resolve_tick(tick, [])
        seen += [r for r in str(records).split("restart_type")[1:]]
        if seen:
            break
    return gsm, seen


@pytest.mark.parametrize("spot, way, restart", [
    ((97.0, 12.0), (1.0, 0.0), "goal_kick"),
    ((97.0, 12.0), (1.0, 0.8), "goal_kick"),
    ((3.0, 12.0), (-1.0, 0.0), "corner_kick"),
    ((50.0, 3.0), (0.2, -1.0), "throw_in"),
])
def test_running_over_a_line_with_the_ball_puts_it_out(build, spot, way, restart):
    _, seen = _run(build, spot, way)
    assert seen and restart in seen[0][:20]


def test_running_along_the_line_does_not(build):
    gsm, seen = _run(build, (80.0, 0.0), (1.0, 0.0), ticks=12)
    assert not seen and gsm.state.ball["carrier_id"] == "team_a_4"


def test_standing_on_the_line_does_not(build):
    gsm, seen = _run(build, (100.0, 12.0), (0.0, 1.0), speed=0.5, ticks=2)
    assert not seen and gsm.state.ball["carrier_id"] == "team_a_4"


def test_the_ball_is_ahead_of_him_the_faster_the_further():
    assert ball_ahead(0.0) == 0.0
    assert 0.0 < ball_ahead(1.0) < ball_ahead(4.0) < ball_ahead(8.0) < 1.0


@pytest.mark.parametrize("over, out", [(0.05, False), (BALL_RADIUS - 0.01, False), (BALL_RADIUS + 0.02, True)])
def test_all_of_the_ball_has_to_be_over(build, over, out):
    _, are, _ = build()
    pitch = are.physics._pitch()
    before, now = BallState(99.9, 12.0, 0.0), BallState(100.0 + over, 12.0, 0.0)
    assert are.physics._outside(now, pitch) is out
    assert (are.physics._left_pitch(before, now, pitch) == "out") is out
