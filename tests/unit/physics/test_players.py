"""Issue #129 — player inertia and body contact."""

import math

import pytest

from src.core.physics.players import (
    BRAKING, Body, acceleration_for, advance, braking_speed, hand_reach,
    head_reach, mass_for,
)

DT = 0.1


def _body(x=50.0, y=30.0, vx=0.0, vy=0.0, wanted=(0.0, 0.0), acceleration=6.0, mass=75.0):
    return Body(x, y, vx, vy, wanted, acceleration, mass)


def _advance(bodies, gap=0.0):
    advance(bodies, DT, gap, 100.0, 60.0)


def test_top_speed_takes_over_a_second():
    b = _body(wanted=(9.0, 0.0), acceleration=acceleration_for(18))
    ticks = 0
    while b.vx < 8.9:
        _advance({"a": b})
        ticks += 1
    assert 10 <= ticks <= 20


def test_a_sprinter_cannot_stop_on_the_spot():
    b = _body(vx=9.0)
    _advance({"a": b})
    assert b.vx == pytest.approx(9.0 - BRAKING * DT)
    while b.vx > 0:
        _advance({"a": b})
    assert b.x - 50.0 == pytest.approx(9.0 ** 2 / (2 * BRAKING), rel=0.15)


def test_braking_speed_leaves_room_to_stop():
    b = _body(vx=braking_speed(4.0, 10.0))
    while b.vx > 0:
        _advance({"a": b})
    assert b.x - 50.0 <= 4.0


def test_velocity_change_is_limited_in_any_direction():
    b = _body(vx=8.0, wanted=(0.0, 8.0), acceleration=6.0)
    _advance({"a": b})
    assert math.hypot(b.vx - 8.0, b.vy) == pytest.approx(6.0 * DT)


def test_collision_conserves_momentum_and_moves_the_lighter_player_more():
    # Zero acceleration: nobody's legs add momentum during the contact.
    heavy = _body(x=50.0, vx=4.0, wanted=(4.0, 0.0), mass=mass_for(20), acceleration=0.0)
    light = _body(x=51.2, vx=-4.0, wanted=(-4.0, 0.0), mass=mass_for(1), acceleration=0.0)
    before = heavy.mass * heavy.vx + light.mass * light.vx
    _advance({"a": heavy, "b": light}, gap=1.0)
    assert heavy.mass * heavy.vx + light.mass * light.vx == pytest.approx(before)
    assert heavy.vx > 0 and light.vx > 0          # the heavier one wins the shoulder charge
    assert 1.0 <= light.x - heavy.x < 1.2


def test_head_on_sprinters_do_not_pass_through_each_other():
    a = _body(x=50.0, vx=9.0, wanted=(9.0, 0.0))
    b = _body(x=51.1, vx=-9.0, wanted=(-9.0, 0.0))
    for _ in range(5):
        _advance({"a": a, "b": b}, gap=1.0)
        assert a.x < b.x


def test_a_line_is_no_wall_but_the_boards_are_near():
    b = _body(x=99.8, vx=9.0, wanted=(9.0, 0.0))
    _advance({"a": b})
    assert b.x > 100.5 and b.vx == 9.0
    for _ in range(5):
        _advance({"a": b})
    assert b.x == 103.0 and b.vx == 0.0


def test_reach_grows_with_height_and_jump():
    assert head_reach(180, 10) == pytest.approx(2.35)
    assert head_reach(195, 10) > head_reach(180, 10) > head_reach(170, 10)
    assert head_reach(180, 20) > head_reach(180, 1)
    assert hand_reach(188, 10) == pytest.approx(2.75, abs=0.01)


def test_taller_players_are_heavier():
    assert mass_for(12, 195) > mass_for(12, 180) > mass_for(12, 168)


def test_a_ball_that_lies_still_is_struck_harder():
    """A corner has to fly 35 m in a second and a half: with a run-up an ordinary man does that, out of his stride he does not."""
    from src.core.physics.players import kick_power
    assert kick_power(12, run_up=True) > kick_power(12) + 2.0
