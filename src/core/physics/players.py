"""Player motion with inertia and body contact."""

from __future__ import annotations

import math
from dataclasses import dataclass

from src.core.physics import contact

# Professionals are all quick: over a whole match most reach 30 to 35 km/h, the slowest
# about 27 and the fastest 36. Rating 8 → 7.3 m/s, 14 → 8.65 m/s, 20 → 10 m/s.
SLOWEST = 5.5
TOP_SPEED_PER_POINT = 0.225
# Elite players reach roughly 5-7 m/s² off the mark and brake a little harder.
BASE_ACCELERATION = 4.0
ACCELERATION_PER_SPEED_POINT = 0.15
OVERRUN = 3.0                    # m a man may run over a line: the boards are a metre further
TURNS_AT = 2.8                   # m over a line where he wants to have stopped
BRAKING = 8.5
# Grass slows a man who has gone down.
SLIDING = 5.0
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
    strength: float = 0.0
    side: str | None = None
    down: bool = False
    # What the contacts of this tick did to him (see contact.py).
    jolt: tuple[float, float] = (0.0, 0.0)
    hardest: float = 0.0
    met: str | None = None
    was_hit: bool = False
    behind: float = 0.0


def top_speed(speed_rating: float) -> float:
    """How fast (m/s) a fresh player can run."""
    return SLOWEST + TOP_SPEED_PER_POINT * speed_rating


def rating_for(speed: float) -> float:
    """The other way round, also for speeds below the slowest player."""
    return (speed - SLOWEST) / TOP_SPEED_PER_POINT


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


# Share of his top speed that a player loses when nothing is left of his condition.
TIRED_LEGS = 0.15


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


def ball_ahead(speed: float) -> float:
    """How far in front of a man (m) the ball at his feet is while he runs at `speed` (m/s).

    Under his sole when he stands, 40 cm ahead at a walk, 90 cm at a sprint; `motion3d.js` draws the touches around it.
    """
    return 0.4 * min(1.0, speed / 1.5) + 0.5 * max(0.0, min(1.0, (speed - 1.5) / 6.0))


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


RUN_UP = 2.5        # so much harder he strikes a ball that lies still and waits for him


def kick_power(strength_rating: float, run_up: bool = False) -> float:
    """The hardest kick (1-20) a player has in him. Technique does most of it, so a slight man still strikes a ball."""
    return 7.0 + 0.5 * strength_rating + (RUN_UP if run_up else 0.0)


OUTSIDE = 0.35      # with the outside of his boot he gives a ball so much of the spin that the inside gives it


def curl_of(foot: str, curve: float) -> tuple[float, str]:
    """(side spin he can give a pass, -1 to 1; the foot he does it with). Positive turns the flight from +x towards +y, to the kicker's right.

    The inside of the right foot turns a ball to the left, that of the left foot to the right. The other way he needs the outside.
    """
    curve = max(-1.0, min(1.0, curve))
    if foot == "both":
        return curve, "left" if curve > 0.0 else "right"
    inside = (curve > 0.0) == (foot == "left")
    return (curve if inside else max(-OUTSIDE, min(OUTSIDE, curve))), foot


def throw_speed(strength_rating: float) -> float:
    """How hard (m/s) a player throws the ball in: an ordinary man 23 m far, the few who are known for it more than 30."""
    return 11.5 + 0.42 * strength_rating


def jump_height(jumping_rating: float) -> float:
    """How far (m) a running jump lifts a player: 0.55 m at rating 10."""
    return 0.30 + 0.025 * jumping_rating


def head_reach(height_cm: float, jumping_rating: float) -> float:
    """Highest ball (m, its lowest point) a player can head."""
    return height_cm / 100.0 + jump_height(jumping_rating)


def hand_reach(height_cm: float, jumping_rating: float) -> float:
    """Highest ball (m, its lowest point) a goalkeeper gets his hands to."""
    return 1.17 * height_cm / 100.0 + jump_height(jumping_rating)


def stays_near(man: tuple[tuple[float, float], tuple[float, float]], wanted: tuple[float, float],
               width: float, height: float) -> tuple[float, float]:
    """Who runs over a line slows down in good time instead of running into the boards. `man`: his place and speed."""
    slower = list(wanted)
    for k, size in enumerate((width, height)):
        side = 1.0 if man[0][k] > size / 2.0 else -1.0
        over = (man[0][k] - (size if side > 0.0 else 0.0)) * side
        if over > -3.0 and slower[k] * side > 0.0:
            slower[k] = side * min(slower[k] * side, math.sqrt(max(0.0, 2.0 * 0.8 * BRAKING * (TURNS_AT - over))))
    return slower[0], slower[1]


def braking_speed(distance: float, top_speed: float) -> float:
    """Fastest speed from which a player can still stop within `distance`."""
    return min(top_speed, math.sqrt(max(0.0, 2.0 * 0.8 * BRAKING * distance)))


def advance(bodies: dict[str, Body], dt: float, min_separation: float,
            width: float, height: float) -> None:
    """Move every body in place by one tick and resolve contacts on the way."""
    pairs = contact.near_pairs(bodies, min_separation, dt) if min_separation > 0.0 else []
    for _ in range(SUBSTEPS):
        _move(bodies, dt / SUBSTEPS, width, height)
        for name, a, other, b in pairs:
            if contact.meet(name, a, other, b, min_separation):
                _keep_on_pitch(a, width, height)
                _keep_on_pitch(b, width, height)


def _move(bodies: dict[str, Body], dt: float, width: float, height: float) -> None:
    for b in bodies.values():
        dvx, dvy = b.wanted[0] - b.vx, b.wanted[1] - b.vy
        change = math.hypot(dvx, dvy)
        slowing = b.wanted[0] ** 2 + b.wanted[1] ** 2 < b.vx ** 2 + b.vy ** 2
        limit = (SLIDING if b.down else BRAKING if slowing else b.acceleration) * dt
        scale = 1.0 if change <= limit else limit / change
        old = (b.vx, b.vy)
        b.vx += dvx * scale
        b.vy += dvy * scale
        b.x += 0.5 * (old[0] + b.vx) * dt
        b.y += 0.5 * (old[1] + b.vy) * dt
        _keep_on_pitch(b, width, height)


def _keep_on_pitch(b: Body, width: float, height: float) -> None:
    """The lines are paint, not walls: who comes too fast runs over them, up to the boards."""
    if not -OVERRUN <= b.x <= width + OVERRUN:
        b.x = max(-OVERRUN, min(width + OVERRUN, b.x))
        b.vx = 0.0
    if not -OVERRUN <= b.y <= height + OVERRUN:
        b.y = max(-OVERRUN, min(height + OVERRUN, b.y))
        b.vy = 0.0
