"""Player motion with inertia and body contact."""

from __future__ import annotations

import math
from dataclasses import dataclass

# Top speed is 0.5 m/s per rating point: 20 → 10 m/s.
TOP_SPEED_PER_POINT = 0.5
# Elite players reach roughly 5-7 m/s² off the mark and brake a little harder.
BASE_ACCELERATION = 4.0
ACCELERATION_PER_SPEED_POINT = 0.15
BRAKING = 8.5
# Bodies are nearly inelastic; players bump and stay together.
BODY_RESTITUTION = 0.1
# Two sprinters close in on each other by 2 m per tick and would swap places
# without touching; in quarter ticks they cannot.
SUBSTEPS = 4


@dataclass(slots=True)
class Body:
    """One player's motion this tick. `wanted` is the velocity they aim for."""

    x: float
    y: float
    vx: float
    vy: float
    wanted: tuple[float, float]
    acceleration: float
    mass: float


def acceleration_for(speed_rating: float) -> float:
    return BASE_ACCELERATION + ACCELERATION_PER_SPEED_POINT * speed_rating


# Sprinting (issue #156). Below the first share of his top speed a player gets
# his breath back, above the second he uses up his sprint energy (0-100).
RECOVERY_PACE = 0.55
SPRINT_PACE = 0.65
SECONDS_TO_RECOVER = 24.0
# Speed that is left when the energy is gone, and the level at which it starts to show.
TIRED_SPEED = 0.70
FRESH_ENERGY = 30.0


def sprint_speed_share(energy: float) -> float:
    """Share of his top speed a player can still run with this much sprint energy."""
    return TIRED_SPEED + (1.0 - TIRED_SPEED) * min(1.0, energy / FRESH_ENERGY)


def sprint_energy_after(energy: float, pace: float, stamina: float, seconds: float, sprint_seconds: float) -> float:
    """Sprint energy after `seconds` at `pace` (share of top speed).

    A player of stamina 10 can sprint flat out for `sprint_seconds`; one of 20
    lasts 40% longer and recovers 40% faster.
    """
    endurance = 0.6 + 0.04 * stamina
    if pace > SPRINT_PACE:
        effort = ((pace - SPRINT_PACE) / (1.0 - SPRINT_PACE)) ** 1.5
        energy -= 100.0 * effort * seconds / (sprint_seconds * endurance)
    elif pace < RECOVERY_PACE:
        rest = 1.0 - 0.5 * pace / RECOVERY_PACE
        energy += 100.0 * rest * seconds * endurance / SECONDS_TO_RECOVER
    return max(0.0, min(100.0, energy))


def technique(player: dict) -> float:
    """How well a player runs with the ball (1-20)."""
    return (2.0 * player["dribbling"] + player["skill"]) / 3.0


def carrying_share(ball_technique: float) -> float:
    """Share of his top speed a player keeps with the ball at his feet: 97% at
    technique 20, 85% at 10, 80% at 6."""
    return 0.72 + 0.0125 * ball_technique


def running_control(speed: float, ball_technique: float) -> float:
    """How well the ball is protected at `speed` (m/s), 1 = standing.

    From 2.5 m/s on, every stride takes the ball further from the foot. At full
    sprint a player of technique 20 loses 10% of his duel strength, one of 10
    loses 30%.
    """
    pace = max(0.0, min(1.0, (speed - 2.5) / 6.0))
    return 1.0 - pace * (0.5 - 0.02 * ball_technique)


def heavy_touch_share(speed: float, ball_technique: float) -> float:
    """Relative chance of pushing the ball too far, 0 up to 4 m/s."""
    return max(0.0, min(1.5, (speed - 4.0) / 4.0)) * (1.3 - ball_technique / 20.0)


def kick_rush(speed: float, turn: float, kick_technique: float) -> float:
    """Extra error of a ball played on the run: 0 = standing, 0.8 = doubled or nearly so.

    `turn` is the angle (rad) between the run and the kick: playing the ball
    back across the body is harder than playing it ahead.
    """
    pace = max(0.0, min(1.2, (speed - 1.5) / 5.0))
    return pace * (1.0 + 0.25 * (1.0 - math.cos(turn))) * (1.4 - kick_technique / 20.0)


def mass_for(strength_rating: float, height_cm: float = 180.0) -> float:
    """Body mass in kg: 63 kg at strength 1, 88 kg at strength 20 for a player
    of 180 cm, and 0.6 kg more or less for every centimetre."""
    return 62.0 + 1.3 * strength_rating + 0.6 * (height_cm - 180.0)


def jump_height(jumping_rating: float) -> float:
    """How far (m) a running jump lifts a player: 0.55 m at rating 10."""
    return 0.30 + 0.025 * jumping_rating


def head_reach(height_cm: float, jumping_rating: float) -> float:
    """Highest ball (m, its lowest point) a player can head."""
    return height_cm / 100.0 + jump_height(jumping_rating)


def hand_reach(height_cm: float, jumping_rating: float) -> float:
    """Highest ball (m, its lowest point) a goalkeeper gets his hands to."""
    return 1.17 * height_cm / 100.0 + jump_height(jumping_rating)


def braking_speed(distance: float, top_speed: float) -> float:
    """Fastest speed from which a player can still stop within `distance`."""
    return min(top_speed, math.sqrt(max(0.0, 2.0 * 0.8 * BRAKING * distance)))


def advance(bodies: dict[str, Body], dt: float, min_separation: float,
            width: float, height: float) -> None:
    """Move every body in place by one tick and resolve contacts on the way."""
    for _ in range(SUBSTEPS):
        _move(bodies, dt / SUBSTEPS, width, height)
        if min_separation > 0.0:
            _separate(bodies, min_separation, width, height)


def _move(bodies: dict[str, Body], dt: float, width: float, height: float) -> None:
    for b in bodies.values():
        dvx, dvy = b.wanted[0] - b.vx, b.wanted[1] - b.vy
        change = math.hypot(dvx, dvy)
        slowing = b.wanted[0] ** 2 + b.wanted[1] ** 2 < b.vx ** 2 + b.vy ** 2
        limit = (BRAKING if slowing else b.acceleration) * dt
        scale = 1.0 if change <= limit else limit / change
        old = (b.vx, b.vy)
        b.vx += dvx * scale
        b.vy += dvy * scale
        b.x += 0.5 * (old[0] + b.vx) * dt
        b.y += 0.5 * (old[1] + b.vy) * dt
        _keep_on_pitch(b, width, height)


def _keep_on_pitch(b: Body, width: float, height: float) -> None:
    if not 0.0 <= b.x <= width:
        b.x = max(0.0, min(width, b.x))
        b.vx = 0.0
    if not 0.0 <= b.y <= height:
        b.y = max(0.0, min(height, b.y))
        b.vy = 0.0


def _separate(bodies: dict[str, Body], gap: float, width: float, height: float) -> None:
    """Sequential pairwise contacts in player-id order, hence deterministic."""
    ordered = [bodies[pid] for pid in sorted(bodies)]
    for i, a in enumerate(ordered):
        for b in ordered[i + 1:]:
            dx = b.x - a.x
            if abs(dx) >= gap:
                continue
            dy = b.y - a.y
            if abs(dy) >= gap:
                continue
            d = math.hypot(dx, dy)
            if d >= gap:
                continue
            nx, ny = (dx / d, dy / d) if d > 1e-6 else (1.0, 0.0)
            total = a.mass + b.mass
            closing = (b.vx - a.vx) * nx + (b.vy - a.vy) * ny
            if closing < 0.0:
                impulse = -(1.0 + BODY_RESTITUTION) * closing * a.mass * b.mass / total
                a.vx -= impulse / a.mass * nx
                a.vy -= impulse / a.mass * ny
                b.vx += impulse / b.mass * nx
                b.vy += impulse / b.mass * ny
            overlap = gap - d
            a.x -= nx * overlap * b.mass / total
            a.y -= ny * overlap * b.mass / total
            b.x += nx * overlap * a.mass / total
            b.y += ny * overlap * a.mass / total
            _keep_on_pitch(a, width, height)
            _keep_on_pitch(b, width, height)
