"""Issue #153 — running with the ball costs speed, control and accuracy."""
import math

import pytest

from src.core.physics import players as body
from src.foundation.action import Move, Pass, Tackle
from tests.integration.action_resolution_engine.test_physics_3d import _place, build  # noqa: F401

RUN = Move(dx=1.0, dy=0.0, speed=1.0)


def _give_ball(gsm, pid, spot, velocity=0.0, **attributes):
    gsm.state.players[pid].update(position=spot, velocity=(velocity * 0.1, 0.0), **attributes)
    gsm.transfer_possession(None, pid)
    gsm.update_ball_position(spot)


def _top_speed(build, with_ball, ahead=None, **attributes):
    """His mean speed in full run. `ahead`: so far in front of him an opponent runs before him, and he has to keep the ball close."""
    gsm, are, sandbox = build(heavy_touch_rate=0.0)
    _place(gsm, team_a_4=(10.0, 30.0))
    gsm.state.players["team_a_4"].update(speed=16, **attributes)
    if with_ball:
        _give_ball(gsm, "team_a_4", (10.0, 30.0))
    sandbox.actions["team_a_4"] = RUN
    speeds = []
    for tick in range(1, 46):
        if ahead:
            gsm.state.players["team_b_2"].update(position=(gsm.state.players["team_a_4"]["position"][0] + ahead, 30.0), velocity=(0.8, 0.0))
        are.resolve_tick(tick, [])
        speeds.append(are.physics.speed_of("team_a_4"))
    return sum(speeds[20:]) / len(speeds[20:])


def test_the_ball_slows_a_player_down_and_technique_helps(build):
    free = _top_speed(build, False, dribbling=10, skill=10)
    average = _top_speed(build, True, 4.5, dribbling=10, skill=10)
    star = _top_speed(build, True, 4.5, dribbling=20, skill=20)
    assert free == pytest.approx(9.1, abs=0.05)
    assert average == pytest.approx(0.845 * free, rel=0.02)
    assert star == pytest.approx(0.97 * free, rel=0.02)
    # With open grass in front of him he knocks it ahead and is faster, but not as fast as without it.
    assert 1.02 * average < _top_speed(build, True, dribbling=10, skill=10) < 0.97 * free


def _lost(build, speed, technique, seeds=200):
    """How often one tackle separates a carrier running at `speed` from the ball."""
    lost = 0
    for seed in range(seeds):
        gsm, are, sandbox = build(seed=seed, fouls_enabled=False, heavy_touch_rate=0.0, carry_slowdown=0.0)
        _place(gsm, team_b_2=(51.0, 31.2))
        gsm.state.players["team_b_2"]["strength"] = 12
        _give_ball(gsm, "team_a_4", (50.0, 30.0), speed, dribbling=technique, skill=technique, strength=12, speed=18)
        sandbox.actions["team_a_4"] = Move(dx=1.0, dy=0.0, speed=max(0.05, speed / 9.0))
        sandbox.actions["team_b_2"] = Tackle("team_a_4")
        are.resolve_tick(50, [])
        lost += gsm.state.ball["carrier_id"] != "team_a_4"
    return lost


def test_the_faster_the_run_the_easier_the_ball_is_lost(build):
    slow, fast = _lost(build, 2.0, 10), _lost(build, 8.5, 10)
    assert fast > 1.1 * slow
    assert _lost(build, 8.5, 20) < fast


def test_a_fast_run_sometimes_ends_with_a_heavy_touch(build):
    def heavy(technique, effort):
        n = 0
        for seed in range(60):
            gsm, are, sandbox = build(seed=seed)
            _give_ball(gsm, "team_a_4", (20.0, 30.0), speed=17, dribbling=technique, skill=technique)
            sandbox.actions["team_a_4"] = Move(dx=1.0, dy=0.0, speed=effort)
            for tick in range(1, 56):
                record = are.resolve_tick(tick, [])
                if record["team_a_4"].get("heavy_touch"):
                    assert gsm.state.ball["carrier_id"] is None
                    assert gsm.state.ball["velocity"][0] > 0.0 and gsm.state.ball["position"][0] > gsm.state.players["team_a_4"]["position"][0] + 1.5
                    n += 1
                    break
        return n
    clumsy = heavy(6, 1.0)
    assert clumsy > 15
    assert heavy(20, 1.0) < 0.6 * clumsy
    assert heavy(6, 0.4) == 0


def test_he_does_not_run_on_while_kicking(build):
    gsm, are, sandbox = build()
    _place(gsm, team_a_3=(48.0, 30.0))
    _give_ball(gsm, "team_a_4", (40.0, 30.0), 2.9, speed=16)
    sandbox.actions["team_a_4"] = Pass((48.0, 30.0), 12)
    are.resolve_tick(1, [])
    assert are.physics.speed_of("team_a_4") < 2.5


def test_passes_on_the_run_are_less_accurate(build):
    def miss(speed, technique=10):
        total = 0.0
        for seed in range(80):
            gsm, are, sandbox = build(seed=seed)
            _give_ball(gsm, "team_a_4", (40.0, 30.0), speed, speed=16, passing=technique, skill=technique)
            sandbox.actions["team_a_4"] = Pass((60.0, 30.0), 15)
            x, y = are.resolve_tick(1, [])["team_a_4"]["landing_pos"]
            total += math.hypot(x - 60.0, y - 30.0)
        return total
    standing, running = miss(0.0), miss(7.0)
    assert running > 1.4 * standing
    assert miss(7.0, 18) / miss(0.0, 18) < running / standing


def test_playing_it_back_across_the_body_is_harder():
    ahead, behind = body.kick_rush(6.0, 0.0, 12), body.kick_rush(6.0, math.pi, 12)
    assert 0 < ahead < behind
    assert body.kick_rush(1.0, 0.0, 12) == 0.0
