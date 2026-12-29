"""Flight, bounce, roll and goal-frame collisions of a football.

`BallState.z` is the height of the LOWEST point of the ball, so a ball lying on
the grass has z = 0 and its centre at z = BALL_RADIUS.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

GRAVITY = 9.81
BALL_RADIUS = 0.11
BALL_MASS = 0.43
AIR_DENSITY = 1.2
_AREA = math.pi * BALL_RADIUS ** 2
# Acceleration per (m/s)² for a force coefficient of 1.
_AERO = 0.5 * AIR_DENSITY * _AREA / BALL_MASS
DRAG_COEFFICIENT = 0.22
MAX_LIFT_COEFFICIENT = 0.35

# FIFA's quality test drops a ball from 2 m onto grass and wants a rebound of
# 0.6-1.0 m, i.e. a restitution between 0.55 and 0.71.
RESTITUTION = 0.62
BOUNCE_FRICTION = 0.45
# A freshly struck ground pass skids first, then rolls.
SKID_FRICTION = 0.25
# m/s². This value reproduces FIFA's 4-10 m ball-roll test.
ROLLING_DECELERATION = 0.9
# Below this vertical speed a bounce is over and the ball stays down.
SETTLE_SPEED = 0.6
STOP_SPEED = 0.15


@dataclass(frozen=True)
class Surface:
    """What a match can change about the grass and the ball (issue #131)."""

    restitution: float = RESTITUTION
    rolling_deceleration: float = ROLLING_DECELERATION


GRASS = Surface()

GOAL_HEIGHT = 2.44
POST_RADIUS = 0.06
FRAME_RESTITUTION = 0.55

STEP = 0.01
# Near the goal frame a hard shot would jump over a post in one normal step.
FINE_STEP = 0.0025


@dataclass(slots=True)
class BallState:
    """Mutable kinematic state. Spin is an angular velocity vector in rad/s."""

    x: float
    y: float
    z: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    vz: float = 0.0
    wx: float = 0.0
    wy: float = 0.0
    wz: float = 0.0

    @property
    def speed(self) -> float:
        return math.sqrt(self.vx ** 2 + self.vy ** 2 + self.vz ** 2)

    @property
    def airborne(self) -> bool:
        return self.z > 0.0 or self.vz > 0.0

    def copy(self) -> "BallState":
        return BallState(self.x, self.y, self.z, self.vx, self.vy, self.vz,
                         self.wx, self.wy, self.wz)


def step(ball: BallState, dt: float, surface: Surface = GRASS) -> None:
    """Advance `ball` in place by `dt` seconds on an open pitch."""
    if ball.z > 0.0 or ball.vz > 0.0:       # airborne
        _fly(ball, dt, surface)
    else:
        _roll(ball, dt, surface)


def _fly(b: BallState, dt: float, surface: Surface) -> None:
    v = math.sqrt(b.vx ** 2 + b.vy ** 2 + b.vz ** 2)
    ax = ay = 0.0
    az = -GRAVITY
    if v > 1e-9:
        drag = _AERO * DRAG_COEFFICIENT * v
        ax -= drag * b.vx
        ay -= drag * b.vy
        az -= drag * b.vz
        # Magnus force along ω × v.
        cx = b.wy * b.vz - b.wz * b.vy
        cy = b.wz * b.vx - b.wx * b.vz
        cz = b.wx * b.vy - b.wy * b.vx
        c = math.sqrt(cx * cx + cy * cy + cz * cz)
        if c > 1e-9:
            # c / v is the spin rate perpendicular to the motion.
            lift = min(MAX_LIFT_COEFFICIENT, BALL_RADIUS * c / (v * v)) * _AERO * v * v
            ax += lift * cx / c
            ay += lift * cy / c
            az += lift * cz / c
    b.x += (b.vx + 0.5 * ax * dt) * dt
    b.y += (b.vy + 0.5 * ay * dt) * dt
    b.z += (b.vz + 0.5 * az * dt) * dt
    b.vx += ax * dt
    b.vy += ay * dt
    b.vz += az * dt
    if b.z <= 0.0 and b.vz <= 0.0:
        _bounce(b, surface.restitution)


def _bounce(b: BallState, restitution: float) -> None:
    impact = -b.vz
    b.z = 0.0
    b.vz = restitution * impact
    _grip(b, BOUNCE_FRICTION * (1.0 + restitution) * impact)
    if b.vz < SETTLE_SPEED:
        b.vz = 0.0


def _grip(b: BallState, limit: float) -> float:
    """Friction impulse at the ground contact, at most `limit` m/s.

    Changes velocity and spin of a hollow sphere toward rolling; returns the
    remaining slip speed.
    """
    ux = b.vx - BALL_RADIUS * b.wy
    uy = b.vy + BALL_RADIUS * b.wx
    slip = math.sqrt(ux * ux + uy * uy)
    if slip < 1e-9:
        return 0.0
    # 0.4 of the slip is the impulse that brings a hollow sphere to rolling.
    j = min(limit, 0.4 * slip)
    jx, jy = -j * ux / slip, -j * uy / slip
    b.vx += jx
    b.vy += jy
    b.wx += 1.5 / BALL_RADIUS * jy
    b.wy -= 1.5 / BALL_RADIUS * jx
    return slip - 2.5 * j


def _roll(b: BallState, dt: float, surface: Surface) -> None:
    v = math.sqrt(b.vx ** 2 + b.vy ** 2)
    if v < STOP_SPEED:
        b.vx = b.vy = b.wx = b.wy = b.wz = 0.0
        return
    b.x += b.vx * dt
    b.y += b.vy * dt
    slip = _grip(b, SKID_FRICTION * GRAVITY * dt)
    slow = _AERO * DRAG_COEFFICIENT * v * v
    if slip < 1e-6:
        slow += surface.rolling_deceleration
    keep = max(0.0, 1.0 - slow * dt / v)
    b.vx *= keep
    b.vy *= keep
    if slip < 1e-6:
        b.wx, b.wy = -b.vy / BALL_RADIUS, b.vx / BALL_RADIUS


@dataclass(frozen=True)
class Pitch:
    """Geometry the ball interacts with."""

    width: float
    height: float
    goal_bottom: float
    goal_top: float
    crossbar: float = GOAL_HEIGHT


def collide_with_frame(b: BallState, pitch: Pitch) -> str | None:
    """Bounce the ball off a post or crossbar it overlaps.

    Returns "post", "crossbar" or None. Only a ball moving into the frame is
    affected, so a contact is never counted twice.
    """
    goal_x = 0.0 if b.x < pitch.width / 2.0 else pitch.width
    contact = BALL_RADIUS + POST_RADIUS
    dx = b.x - goal_x
    if abs(dx) > contact:
        return None
    centre_z = b.z + BALL_RADIUS

    if centre_z <= pitch.crossbar + POST_RADIUS:
        for post_y in (pitch.goal_bottom - POST_RADIUS, pitch.goal_top + POST_RADIUS):
            dy = b.y - post_y
            d = math.sqrt(dx * dx + dy * dy)
            if d < contact and _reflect(b, (dx, dy, 0.0), d):
                return "post"

    if pitch.goal_bottom - POST_RADIUS <= b.y <= pitch.goal_top + POST_RADIUS:
        dz = centre_z - (pitch.crossbar + POST_RADIUS)
        d = math.sqrt(dx * dx + dz * dz)
        if d < contact and _reflect(b, (dx, 0.0, dz), d):
            return "crossbar"
    return None


def _reflect(b: BallState, normal: tuple[float, float, float], length: float) -> bool:
    if length < 1e-9:
        return False
    nx, ny, nz = (c / length for c in normal)
    vn = b.vx * nx + b.vy * ny + b.vz * nz
    if vn >= 0.0:
        return False
    j = -(1.0 + FRAME_RESTITUTION) * vn
    b.vx += j * nx
    b.vy += j * ny
    b.vz += j * nz
    return True


def near_frame(b: BallState, pitch: Pitch) -> bool:
    return ((b.x < 1.0 or b.x > pitch.width - 1.0)
            and pitch.goal_bottom - 0.6 < b.y < pitch.goal_top + 0.6
            and b.z < pitch.crossbar + 0.6)
