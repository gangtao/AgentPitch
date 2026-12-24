"""Issue #129 — ball physics against closed-form results and published norms."""

import math

import pytest

import src.core.physics.ball as ball_module
from src.core.physics.ball import (
    BALL_MASS, BALL_RADIUS, FINE_STEP, GOAL_HEIGHT, GRAVITY, POST_RADIUS, RESTITUTION, STEP,
    BallState, Pitch, Surface, collide_with_frame, step,
)

PITCH = Pitch(100.0, 60.0, 26.34, 33.66)


def _fly_until_down(ball, dt=STEP):
    t = 0.0
    while True:
        falling = ball.vz < 0
        before = (ball.x, ball.y)
        step(ball, dt)
        t += dt
        if falling and ball.vz >= 0:
            return before, t


def test_without_air_the_ball_follows_a_parabola(monkeypatch):
    monkeypatch.setattr(ball_module, "_AERO", 0.0)
    ball = BallState(0, 0, vx=20 * math.cos(math.pi / 4), vz=20 * math.sin(math.pi / 4))
    (x, _), t = _fly_until_down(ball)
    assert x == pytest.approx(20 ** 2 / GRAVITY, rel=0.01)
    assert t == pytest.approx(2 * 20 * math.sin(math.pi / 4) / GRAVITY, abs=2 * STEP)


def test_air_drag_shortens_a_long_kick():
    ball = BallState(0, 0, vx=30 * math.cos(0.6), vz=30 * math.sin(0.6))
    (x, _), _ = _fly_until_down(ball)
    vacuum = 30 ** 2 * math.sin(1.2) / GRAVITY
    assert 0.5 * vacuum < x < 0.8 * vacuum


def test_bounce_height_follows_restitution():
    ball = BallState(0, 0, z=2.0)
    _fly_until_down(ball, 0.001)
    top = 0.0
    while ball.vz > 0:
        step(ball, 0.001)
        top = max(top, ball.z)
    assert top == pytest.approx(2.0 * RESTITUTION ** 2, rel=0.05)
    assert 0.6 <= top <= 1.0          # FIFA Quality Programme rebound from 2 m


def test_rolling_distance_is_within_the_fifa_ball_roll_range():
    # The test ramp releases the ball from 1 m up a 45° slope.
    speed = 3.72
    ball = BallState(0, 0, vx=speed, wy=speed / BALL_RADIUS)
    while ball.speed > 0:
        step(ball, STEP)
    assert 4.0 <= ball.x <= 10.0


def test_a_skidding_ball_ends_up_rolling():
    ball = BallState(0, 0, vx=15.0)
    for _ in range(300):
        step(ball, STEP)
    assert ball.vx == pytest.approx(BALL_RADIUS * ball.wy)


@pytest.mark.parametrize("spin,side", [(50.0, 1), (-50.0, -1)])
def test_side_spin_curves_the_ball(spin, side):
    ball = BallState(0, 0, vx=25.0, vz=5.0, wz=spin)
    for _ in range(80):
        step(ball, STEP)
    assert ball.y * side > 1.0


def test_backspin_makes_the_ball_stay_up_longer():
    def flight(wy):
        return _fly_until_down(BallState(0, 0, vx=25.0, vz=8.0, wy=wy))[1]
    assert flight(-50.0) > flight(0.0) > flight(50.0)


def test_energy_never_increases():
    def energy(b):
        spin = b.wx ** 2 + b.wy ** 2 + b.wz ** 2
        return (0.5 * BALL_MASS * b.speed ** 2 + BALL_MASS * GRAVITY * b.z
                + 0.5 * (2 / 3) * BALL_MASS * BALL_RADIUS ** 2 * spin)
    ball = BallState(0, 0, vx=22.0, vy=4.0, vz=12.0, wx=10.0, wy=-30.0, wz=20.0)
    last = energy(ball)
    for _ in range(1500):
        step(ball, STEP)
        now = energy(ball)
        assert now <= last * (1 + 1e-4) + 1e-9
        last = now
    assert ball.speed == 0.0


def _shoot_at(y, z, speed=30.0):
    ball = BallState(98.0, y, z=z, vx=speed)
    hit = None
    for _ in range(200):
        step(ball, FINE_STEP)
        ball.z = z                    # isolate the collision from gravity
        hit = collide_with_frame(ball, PITCH) or hit
        if ball.x > 101 or ball.vx < 0:
            break
    return hit, ball


def test_post_and_crossbar_stop_a_hard_shot():
    hit, ball = _shoot_at(PITCH.goal_top + POST_RADIUS, 1.0)
    assert hit == "post" and ball.vx < 0
    hit, ball = _shoot_at(30.0, GOAL_HEIGHT + POST_RADIUS - BALL_RADIUS)
    assert hit == "crossbar" and ball.vx < 0


@pytest.mark.parametrize("y,z", [(30.0, 1.0), (30.0, 3.0), (35.0, 1.0)])
def test_shots_clear_of_the_frame_pass(y, z):
    hit, ball = _shoot_at(y, z)
    assert hit is None and ball.x > 101


def test_bounce_and_rolling_resistance_can_be_changed():
    def rebound(surface):
        ball = BallState(0, 0, z=2.0)
        while not ball.vz > 0 and ball.airborne:
            step(ball, 0.001, surface)
        return ball.vz

    def roll(surface):
        ball = BallState(0, 0, vx=8.0)
        while ball.speed > 0:
            step(ball, STEP, surface)
        return ball.x

    assert rebound(Surface(restitution=0.9)) > rebound(Surface()) > rebound(Surface(restitution=0.3)) > 0
    assert rebound(Surface(restitution=0.0)) == 0
    assert roll(Surface(rolling_deceleration=0.4)) > roll(Surface()) > roll(Surface(rolling_deceleration=3.0))


def test_crossbar_height_moves_the_bar():
    low = Pitch(100.0, 60.0, 26.34, 33.66, crossbar=1.8)
    ball = BallState(99.9, 30.0, z=1.8 + POST_RADIUS - BALL_RADIUS, vx=20.0)
    assert collide_with_frame(ball, PITCH) is None
    assert collide_with_frame(ball, low) == "crossbar"
