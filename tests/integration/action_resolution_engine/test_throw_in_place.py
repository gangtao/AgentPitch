"""Law 15: who takes a throw-in stands on the touchline or outside the pitch, not on it."""
import pytest

from src.foundation.action import Pass
from tests.integration.action_resolution_engine.test_physics_3d import _place, build  # noqa: F401


@pytest.mark.parametrize("line, out", [(0.0, -1.0), (60.0, 1.0)])
def test_the_thrower_stands_outside_and_steps_in_afterwards(build, line, out):  # noqa: F811
    gsm, are, sandbox = build(seed=3)
    _place(gsm, team_a_2=(48.0, line - out * 6.0), team_b_2=(30.0, 30.0), team_a_3=(60.0, line - out * 14.0))
    are._last_touching_team = "team_b"
    records = {}
    are._apply_oob_restart((50.0, line), gsm.build_tick_snapshot(), records, 10)
    assert records["system"]["restart_type"] == "throw_in"
    thrower = are._restart_walk["kicker"]
    sandbox.actions[thrower] = Pass(target_pos=(60.0, line - out * 14.0), power=9)
    for tick in range(11, 160):
        record = are.resolve_tick(tick, [])
        x, y = gsm.state.players[thrower]["position"]
        if record.get(thrower, {}).get("action") == "Pass" and record[thrower]["result"] == "ok":
            assert 0.25 <= (y - line) * out <= 0.7, (x, y)
            break
    else:
        raise AssertionError("never thrown")
    heights = [gsm.state.ball["position"][1]]
    for tick in range(tick + 1, tick + 6):
        record = are.resolve_tick(tick, [])
        assert record.get("system", {}).get("restart_type") is None
        heights.append(gsm.state.ball["position"][1])
    assert (heights[-1] - line) * out < -2.0, "it comes onto the pitch"
