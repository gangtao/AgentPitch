"""What a player wants to do with a ball that reaches him: `Move(..., touch=...)` (issue #288)."""
import math

import pytest

from src.foundation.action import Action, Clear, Hold, Move, Pass, Shoot
from tests.integration.action_resolution_engine.test_physics_3d import _loose_ball, _place, build  # noqa: F401

PLAYER = "team_a_4"      # attacks the goal at x = 100, y = 30


def _headed(build, touch, spot=(92.0, 30.0), seeds=40, rivals=()):
    """Headers of a ball that comes down on his head at `spot`: records and directions."""
    found = []
    for seed in range(seeds):
        gsm, are, sandbox = build(seed=seed)
        _place(gsm, **{PLAYER: spot, "team_a_3": (70.0, 50.0), **dict(rivals)})
        for pid in gsm.state.players:
            sandbox.actions[pid] = Hold()
        sandbox.actions[PLAYER] = Move(0.01, 0.0, 0.01, touch=touch)
        _loose_ball(gsm, are, (spot[0] - 0.6, spot[1]), (3.0, 0.0), height=1.95, vertical=0.0, by="team_a_3")
        record = are.resolve_tick(1, [])[PLAYER]
        if record.get("header"):
            vx, vy = gsm.state.ball["velocity"]
            found.append((record, math.degrees(math.atan2(vy, vx))))
    assert len(found) > seeds / 4
    return found


def _mean(found):
    return sum(angle for _, angle in found) / len(found)


def test_he_heads_at_the_side_he_chooses(build):  # noqa: F811
    left, right = _headed(build, Shoot(angle=-15.0, power=15)), _headed(build, Shoot(angle=15.0, power=15))
    assert {r["action"] for r, _ in left + right} == {"Shoot"}
    assert _mean(left) < -8.0 and _mean(right) > 8.0


def test_a_striker_can_lay_it_off_instead(build):  # noqa: F811
    found = _headed(build, Pass(target_pos=(90.0, 40.0), power=8))
    assert {r["action"] for r, _ in found} == {"Pass"}
    assert 80.0 < _mean(found) < 125.0
    assert all(r["landing_pos"] == (90.0, 40.0) for r, _ in found)
    assert {r["action"] for r, _ in _headed(build, None)} == {"Shoot"}, "by instinct he heads at goal"


@pytest.mark.parametrize("angle", [40.0, -40.0])
def test_a_defender_heads_it_where_he_wants(build, angle):  # noqa: F811
    found = _headed(build, Clear(angle=angle), spot=(10.0, 30.0))
    assert {r["action"] for r, _ in found} == {"Clear"}
    assert _mean(found) == pytest.approx(angle, abs=10.0)


def test_a_clearance_at_his_feet_goes_away_at_once(build):  # noqa: F811
    away = 0
    for seed in range(40):
        gsm, are, sandbox = build(seed=seed)
        _place(gsm, **{PLAYER: (12.0, 30.0)})
        for pid in gsm.state.players:
            sandbox.actions[pid] = Hold()
        sandbox.actions[PLAYER] = Move(0.01, 0.0, 0.01, touch=Clear(angle=30.0))
        _loose_ball(gsm, are, (13.2, 30.0), (-16.0, 0.0), by="team_b_4")
        for tick in range(1, 3):
            are.resolve_tick(tick, [])
        vx, vy = gsm.state.ball["velocity"]
        away += gsm.state.ball["carrier_id"] is None and vx > 0.5 and vy > 0.2
    assert away > 15


@pytest.mark.parametrize("touch", ["Shoot", 5, Hold(), Pass(target_pos=None, power=3), Shoot(angle=float("nan"), power=3)])
def test_nonsense_is_ignored(build, touch):  # noqa: F811
    gsm, are, sandbox = build()
    sandbox.actions[PLAYER] = Move(1.0, 0.0, 0.5, touch=touch)
    assert are.resolve_tick(1, [])[PLAYER]["action"] == "Move" and are._touches == {}


def test_other_languages_say_it_too():
    move = Action.from_tagged({"type": "Move", "dx": 1, "dy": 0, "speed": 1, "touch": {"type": "Shoot", "angle": 5, "power": 12, "height": 0.4}})
    assert move == Move(1.0, 0.0, 1.0, touch=Shoot(angle=5.0, power=12, height=0.4))
    assert Action.from_tagged({"type": "Move", "dx": 1, "dy": 0, "speed": 1, "touch": None}).touch is None
    assert Action.from_tagged({"type": "Move", "dx": 1, "dy": 0, "speed": 1, "touch": {"type": "Move"}}).touch is None
