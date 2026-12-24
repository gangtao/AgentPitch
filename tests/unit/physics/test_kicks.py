"""Issue #129 — kick solvers deliver the ball where the kicker aims."""

import math

import pytest

from src.core.physics import kicks
from src.core.physics.ball import STEP, BallState, Surface, step


@pytest.mark.parametrize("distance", [6.0, 15.0, 30.0])
def test_ground_pass_arrives_at_a_controllable_pace(distance):
    ball = BallState(0, 0, vx=kicks.ground_pass_speed(distance, 40.0))
    while ball.x < distance:
        step(ball, STEP)
    assert ball.z == 0.0
    assert ball.speed == pytest.approx(kicks.arrival_speed(distance), rel=0.1)


def test_a_weak_kick_does_not_get_there():
    ball = BallState(0, 0, vx=kicks.ground_pass_speed(40.0, 8.0))
    while ball.speed > 0:
        step(ball, STEP)
    assert ball.x < 40.0


@pytest.mark.parametrize("distance", [15.0, 30.0, 50.0])
def test_lofted_pass_lands_on_target(distance):
    angle = kicks.loft_angle(distance)
    speed = kicks.lofted_pass_speed(distance, angle, 45.0)
    assert kicks.carry(speed, angle) == pytest.approx(distance, abs=0.6)


@pytest.mark.parametrize("target,height,speed,spin", [
    ((100.0, 30.0), 0.5, 30.0, 0.0),
    ((100.0, 33.0), 2.0, 25.0, 0.0),
    ((0.0, 28.0), 1.0, 28.0, 0.0),
    ((100.0, 27.0), 1.5, 26.0, 60.0),
])
def test_shot_passes_through_the_aim_point(target, height, speed, spin):
    origin = (80.0, 25.0) if target[0] == 100.0 else (18.0, 35.0)
    vx, vy, vz = kicks.shot_velocity(origin, target, height, speed, spin)
    assert math.sqrt(vx ** 2 + vy ** 2 + vz ** 2) == pytest.approx(speed)
    ball = BallState(*origin, vx=vx, vy=vy, vz=vz, wz=spin)
    while abs(ball.x - origin[0]) < abs(target[0] - origin[0]):
        step(ball, STEP)
    assert ball.y == pytest.approx(target[1], abs=0.2)
    assert ball.z == pytest.approx(height, abs=0.2)


@pytest.mark.parametrize("deceleration", [0.3, 0.9, 3.0])
def test_ground_pass_adapts_to_the_pitch(deceleration):
    surface = Surface(rolling_deceleration=deceleration)
    ball = BallState(0, 0, vx=kicks.ground_pass_speed(20.0, 40.0, surface))
    while ball.x < 20.0:
        step(ball, STEP, surface)
    assert ball.speed == pytest.approx(kicks.arrival_speed(20.0), rel=0.1)
