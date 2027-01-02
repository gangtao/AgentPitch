"""Turn a kicker's intent ("this target, this hard") into a launch velocity.

The solvers run the real flight model, so what they promise is what happens.
Results for passes are cached on a 0.5 m grid: a match needs only a few dozen
distinct solutions.
"""

from __future__ import annotations

import math
from functools import lru_cache

from src.core.physics.ball import GRASS, STEP, BallState, Surface, step

_MAX_FLIGHT_STEPS = 700          # 7 s — longer than any kick in play
_GRID = 0.5
MIN_KICK_SPEED = 3.0


def _snap(value: float, grid: float = _GRID) -> float:
    return max(grid, round(value / grid) * grid)


def arrival_speed(distance: float) -> float:
    """Pace (m/s) at which a ground pass should reach its target."""
    return max(7.0, min(13.0, 6.0 + 0.25 * distance))


@lru_cache(maxsize=512)
def _ground_speed(distance: float, surface: Surface) -> float:
    target = arrival_speed(distance)
    lo, hi = MIN_KICK_SPEED, 40.0
    for _ in range(18):
        mid = (lo + hi) / 2.0
        if _speed_after(mid, distance, surface) < target:
            lo = mid
        else:
            hi = mid
    return hi


def _speed_after(launch: float, distance: float, surface: Surface) -> float:
    ball = BallState(0.0, 0.0, vx=launch)
    for _ in range(_MAX_FLIGHT_STEPS):
        if ball.x >= distance:
            return ball.speed
        if ball.vx <= 0.0:
            return 0.0
        step(ball, STEP, surface)
    return 0.0


def ground_pass_speed(distance: float, max_speed: float, surface: Surface = GRASS) -> float:
    """Launch speed for a pass along the grass, limited by the kicker's power."""
    return min(max_speed, _ground_speed(_snap(distance), surface))


@lru_cache(maxsize=256)
def _rest_speed(distance: float, surface: Surface) -> float:
    low, high = 0.5, 25.0
    for _ in range(12):
        middle = 0.5 * (low + high)
        low, high = (low, middle) if _speed_after(middle, distance, surface) > 0.0 else (middle, high)
    return high


def rest_speed(distance: float, surface: Surface = GRASS) -> float:
    """Launch speed for a ball that rolls just as far as `distance` and stops there."""
    return _rest_speed(max(0.5, round(distance, 0)), surface)


def loft_angle(distance: float) -> float:
    """Natural launch angle (degrees) of a lofted pass over `distance`."""
    return max(20.0, min(36.0, 15.0 + 0.38 * distance))


@lru_cache(maxsize=1024)
def _loft_speed(distance: float, angle: float, start_height: float) -> float:
    lo, hi = MIN_KICK_SPEED, 45.0
    for _ in range(18):
        mid = (lo + hi) / 2.0
        if carry(mid, angle, start_height) < distance:
            lo = mid
        else:
            hi = mid
    return hi


def carry(speed: float, angle: float, start_height: float = 0.0) -> float:
    """Horizontal distance (m) to the first bounce."""
    a = math.radians(angle)
    ball = BallState(0.0, 0.0, z=start_height, vx=speed * math.cos(a), vz=speed * math.sin(a))
    last = ball.x
    for _ in range(_MAX_FLIGHT_STEPS):
        falling = ball.vz < 0.0
        step(ball, STEP)
        if falling and ball.vz >= 0.0:
            return ball.x
        last = ball.x
    return last


def lofted_pass_speed(distance: float, angle: float, max_speed: float,
                      start_height: float = 0.0) -> float:
    """Launch speed whose first bounce is `distance` away, limited by power."""
    return min(max_speed, _loft_speed(_snap(distance), _snap(angle, 1.0), start_height))


@lru_cache(maxsize=1024)
def curled(distance: float, angle: float, max_speed: float, spin_z: float) -> tuple[float, float]:
    """(speed, azimuth in radians against the straight line) of a lofted ball with side spin whose first bounce is `distance` away."""
    speed, azimuth, a = lofted_pass_speed(distance, angle, max_speed), 0.0, math.radians(angle)
    for _ in range(5):
        ball = BallState(0.0, 0.0, vx=speed * math.cos(a) * math.cos(azimuth), vy=speed * math.cos(a) * math.sin(azimuth), vz=speed * math.sin(a), wz=spin_z)
        last = (0.0, 0.0)
        for _ in range(_MAX_FLIGHT_STEPS):
            falling = ball.vz < 0.0
            step(ball, STEP)
            if falling and ball.vz >= 0.0:
                break
            last = (ball.x, ball.y)
        azimuth -= math.atan2(last[1], max(0.1, last[0]))
        speed = min(max_speed, speed * (distance / max(0.5, math.hypot(*last))) ** 0.5)
    return speed, azimuth


def travel_time(velocity: tuple[float, float, float], height: float, distance: float,
                surface: Surface = GRASS) -> float:
    """Seconds until a kicked ball has covered `distance` along the ground."""
    ball = BallState(0.0, 0.0, z=height, vx=math.hypot(velocity[0], velocity[1]), vz=velocity[2])
    for i in range(_MAX_FLIGHT_STEPS // 2):
        if ball.x >= distance or ball.vx <= 0.0:
            return i * 2 * STEP
        step(ball, 2 * STEP, surface)
    return _MAX_FLIGHT_STEPS * STEP


def shot_velocity(origin: tuple[float, float], target: tuple[float, float], height: float,
                  speed: float, spin_z: float = 0.0) -> tuple[float, float, float]:
    """Velocity that sends the ball at `speed` through `height` above `target`.

    Corrects elevation for gravity and drag, and direction for a curling ball.
    When the target is out of reach the ball simply falls short.
    """
    dx, dy = target[0] - origin[0], target[1] - origin[1]
    distance = max(0.5, math.hypot(dx, dy))
    ux, uy = dx / distance, dy / distance
    elevation = math.atan2(height, distance) + 0.5 * 9.81 * distance / max(1.0, speed * speed)
    azimuth = 0.0
    for _ in range(6):
        miss_z, miss_side = _miss(distance, height, speed, elevation, azimuth, spin_z)
        if abs(miss_z) < 0.02 and abs(miss_side) < 0.02:
            break
        elevation = max(-0.05, min(0.8, elevation - miss_z / distance))
        azimuth -= miss_side / distance
    c = math.cos(elevation) * speed
    along, side = c * math.cos(azimuth), c * math.sin(azimuth)
    return (along * ux - side * uy, along * uy + side * ux, math.sin(elevation) * speed)


def _miss(distance, height, speed, elevation, azimuth, spin_z) -> tuple[float, float]:
    c = math.cos(elevation) * speed
    ball = BallState(0.0, 0.0, vx=c * math.cos(azimuth), vy=c * math.sin(azimuth),
                     vz=math.sin(elevation) * speed, wz=spin_z)
    for _ in range(_MAX_FLIGHT_STEPS):
        px, py, pz = ball.x, ball.y, ball.z
        step(ball, STEP)
        if ball.x >= distance:
            f = (distance - px) / (ball.x - px)
            return pz + f * (ball.z - pz) - height, py + f * (ball.y - py)
        if ball.vx <= 0.1:
            break
    return -height, ball.y
