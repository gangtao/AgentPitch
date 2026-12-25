"""Issue #153 — running with the ball costs speed, control and accuracy."""
import math

import pytest

from src.core.physics import players as body
from src.foundation.action import Move, Pass, Shoot, Tackle
from tests.integration.action_resolution_engine.test_physics_3d import _place, build  # noqa: F401

RUN = Move(dx=1.0, dy=0.0, speed=1.0)


def _give_ball(gsm, pid, spot, velocity=0.0, **attributes):
    gsm.state.players[pid].update(position=spot, velocity=(velocity * 0.1, 0.0), **attributes)
    gsm.transfer_possession(None, pid)
    gsm.update_ball_position(spot)


def _top_speed(build, with_ball, **attributes):
    gsm, are, sandbox = build(heavy_touch_rate=0.0)
    _place(gsm, team_a_4=(10.0, 30.0))
    gsm.state.players["team_a_4"].update(speed=16, **attributes)
    if with_ball:
        _give_ball(gsm, "team_a_4", (10.0, 30.0))
    sandbox.actions["team_a_4"] = RUN
    for tick in range(1, 50):
        are.resolve_tick(tick, [])
    return are.physics.speed_of("team_a_4")


def test_the_ball_slows_a_player_down_and_technique_helps(build):
    free = _top_speed(build, False, dribbling=10, skill=10)
    average = _top_speed(build, True, dribbling=10, skill=10)
    star = _top_speed(build, True, dribbling=20, skill=20)
    assert free == pytest.approx(8.0, abs=0.05)
    assert average == pytest.approx(0.845 * free, rel=0.02)
    assert star == pytest.approx(0.97 * free, rel=0.02)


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
            for tick in range(1, 31):
                record = are.resolve_tick(tick, [])
                if record["team_a_4"].get("heavy_touch"):
                    assert gsm.state.ball["carrier_id"] is None
                    assert gsm.state.ball["velocity"][0] > gsm.state.players["team_a_4"]["velocity"][0]
                    n += 1
                    break
        return n
    clumsy = heavy(6, 1.0)
    assert clumsy > 15
    assert heavy(20, 1.0) < 0.6 * clumsy
    assert heavy(6, 0.4) == 0


def _pass_after_run(build, distance, speed=7.0, rival=None, ticks=12, seed=7):
    """(ticks until the ball is played, speed at that moment)."""
    gsm, are, sandbox = build(seed=seed)
    _place(gsm, team_a_3=(40.0 + distance, 30.0))
    if rival:
        _place(gsm, team_b_2=rival)
    _give_ball(gsm, "team_a_4", (40.0, 30.0), speed, speed=16)
    sandbox.actions["team_a_4"] = Pass((40.0 + distance, 30.0), 15)
    for tick in range(1, ticks):
        record = are.resolve_tick(tick, [])["team_a_4"]
        if record["action"] == "Pass" and record["result"] == "ok":
            return tick, are.physics.speed_of("team_a_4")
    raise AssertionError("never played")


def test_a_player_stops_before_a_long_pass(build):
    tick, speed = _pass_after_run(build, 25.0)
    assert 3 <= tick <= 6
    assert speed < 2.0


@pytest.mark.parametrize("distance, rival", [(8.0, None), (25.0, (40.5, 31.3))])
def test_short_or_rushed_passes_are_played_on_the_run(build, distance, rival):
    tick, _ = _pass_after_run(build, distance, speed=2.8 if rival is None else 7.0, rival=rival)
    assert tick == 1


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
            gsm, are, sandbox = build(seed=seed, kick_setup_ticks=0)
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


def test_restart_takers_do_not_wait(build):
    """A free kick is taken from a standing ball; the setup rule must not hold it up."""
    gsm, are, sandbox = build()
    _give_ball(gsm, "team_a_4", (40.0, 30.0), 7.0, speed=16)
    are._pending_kick = ("team_a_4", 0)
    sandbox.actions["team_a_4"] = Shoot(angle=0.0, power=15)
    assert are.resolve_tick(1, [])["team_a_4"]["action"] == "Shoot"
