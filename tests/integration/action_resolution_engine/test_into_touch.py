"""Issue #250 — balls won near a sideline often go out for a throw-in."""
import math

import pytest

from src.foundation.action_resolution_engine.physics3d import LINE_ZONE, POKED_OUT
from tests.integration.action_resolution_engine.test_physics_3d import build  # noqa: F401


def _share_out(physics, distance, top=True, n=600):
    y = distance if top else 60.0 - distance
    return [v for v in (physics.poked_out((50.0, y), f"team_b_{t % 11}", t) for t in range(n)) if v], n


@pytest.mark.parametrize("top", [True, False])
def test_the_closer_to_the_line_the_more_often_it_goes_out(build, top):
    _, are, _ = build()
    shares = []
    for distance in (1.0, 7.0, LINE_ZONE):
        out, n = _share_out(are.physics, distance, top)
        shares.append(len(out) / n)
        assert all((vy < 0) == top for _, vy in out), "always towards the nearer line"
    assert shares[0] == pytest.approx(POKED_OUT * (1 - 1.0 / LINE_ZONE), abs=0.06)
    assert shares[0] > shares[1] > shares[2] == 0.0


def test_it_never_happens_in_midfield(build):
    _, are, _ = build()
    assert not _share_out(are.physics, 30.0)[0]


def test_a_ball_poked_out_is_fast_enough_to_reach_the_line(build):
    _, are, _ = build()
    out, _ = _share_out(are.physics, 5.0)
    assert out and all(math.hypot(*v) >= 0.8 for v in out)
