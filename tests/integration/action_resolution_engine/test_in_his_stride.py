"""Who means to shoot or pass while the ball rolls in front of him runs onto it and strikes it as he arrives."""
import math

from src.core.physics import dribble
from src.foundation.action import Hold, Move, Pass, Shoot
from tests.integration.action_resolution_engine.test_physics_3d import _place, build  # noqa: F401

ME = "team_a_4"


def _runs(build, action, *, gap=1.8, ball=4.0, run=6.0, then=None, **spots):
    """He runs at `run` m/s, the ball `gap` metres in front of him. He wants `action` once, and `then` something else. When is it kicked?"""
    gsm, are, sandbox = build(heavy_touch_rate=0.0, fouls_enabled=False)
    _place(gsm, **{ME: (70.0, 30.0), **spots})
    gsm.state.players[ME]["velocity"] = (0.1 * run, 0.0)
    gsm.transfer_possession(None, ME)
    gsm.update_ball_position((70.0 + gap, 30.0))
    are.physics._feet = dribble.Feet(ME, ball, 0.0, since=0.5, stride=1.2, pace=run, has=2.0)
    for tick in range(50, 62):
        sandbox.actions[ME] = action if tick == 50 or then is None else then
        record = are.resolve_tick(tick, [])[ME]
        if record.get("action") in ("Shoot", "Pass") and record.get("result") == "ok":
            return tick - 50, record, gsm
        if gsm.state.ball["carrier_id"] != ME:
            break
    return None, record, gsm


def test_he_strikes_it_as_he_arrives_and_does_not_ask_again(build):
    when, _, _ = _runs(build, Shoot(angle=0.0, power=18), then=Move(dx=0.0, dy=1.0, speed=1.0))
    assert when is not None and 1 <= when <= 5


def test_he_thinks_again_if_he_cannot_be_there_in_time(build):
    when, _, _ = _runs(build, Shoot(angle=0.0, power=18), gap=3.4, ball=6.0, run=5.0, then=Hold())
    assert when is None


def test_he_does_not_count_on_a_ball_that_another_gets_to_first(build):
    when, _, _ = _runs(build, Shoot(angle=0.0, power=18), team_b_2=(73.6, 30.0), then=Hold())
    assert when is None


def test_a_pass_goes_with_the_man_it_is_meant_for(build):
    gsm_spots = {"team_a_3": (80.0, 40.0)}
    gsm, are, sandbox = build(heavy_touch_rate=0.0)
    _place(gsm, **{ME: (70.0, 30.0), **gsm_spots})
    gsm.state.players[ME].update(velocity=(0.6, 0.0), passing=20, skill=20)
    gsm.state.players["team_a_3"]["velocity"] = (0.6, 0.0)
    gsm.transfer_possession(None, ME)
    gsm.update_ball_position((71.8, 30.0))
    are.physics._feet = dribble.Feet(ME, 4.0, 0.0, since=0.5, stride=1.2, pace=6.0, has=2.0)
    sandbox.actions["team_a_3"] = Move(dx=1.0, dy=0.0, speed=0.7)
    for tick in range(50, 58):
        sandbox.actions[ME] = Pass((83.0, 40.0), 14) if tick == 50 else Hold()
        record = are.resolve_tick(tick, [])[ME]
        if record.get("action") == "Pass" and record.get("result") == "ok":
            break
    ran = gsm.state.players["team_a_3"]["position"][0] - 80.0
    assert ran > 1.0 and math.dist(record["landing_pos"], (83.0 + ran, 40.0)) < 1.5


def test_he_comes_round_with_the_ball_at_once(build):
    """A man who turns with it loses no more time than his own legs need."""
    def gains(run, gap, seconds):
        gsm, are, sandbox = build(heavy_touch_rate=0.0)
        _place(gsm, **{ME: (50.0, 30.0)})
        gsm.state.players[ME].update(velocity=(0.1 * run[0], 0.1 * run[1]), speed=14, dribbling=13, skill=13)
        gsm.transfer_possession(None, ME)
        gsm.update_ball_position((50.0 + gap[0], 30.0 + gap[1]))
        are.physics._feet = dribble.Feet(ME, *run, since=0.5, has=2.0)
        sandbox.actions[ME] = Move(dx=1.0, dy=0.0, speed=0.6)
        for tick in range(50, 50 + round(10 * seconds)):
            are.resolve_tick(tick, [])
            assert gsm.state.ball["carrier_id"] == ME
        return gsm.state.players[ME]["position"][0] - 50.0
    assert gains((0.0, 4.5), (0.0, 0.6), 1.2) > 2.3
    assert gains((-4.0, 0.0), (-0.6, 0.0), 2.0) > 1.2
