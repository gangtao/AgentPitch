"""What happens when two players run into each other (issue #329).

Players are discs with a mass that meet with their momentum. The result follows
from mass, speed, angle, footing and strength; nobody is steered. SI units, pure
functions, no randomness.
"""

from __future__ import annotations

import math
from typing import Any

# Bodies are nearly inelastic; players bump and stay together.
BODY_RESTITUTION = 0.1
# Arms and shirts: a glancing hit also slows both along the line of contact.
BODY_FRICTION = 0.25
# Against the ground a man on his feet is harder to move than his mass alone. Share of it that his
# feet add at strength 0, and twice as much at 20: always, and on top of that when he stands still. Gone at BRACE_SPEED (m/s).
BRACE_RUNNING = 0.12
BRACE_STANDING = 0.36
BRACE_SPEED = 5.0
# Nobody braces himself against what comes from behind while he runs.
BRACE_FROM_BEHIND = 0.3
# Team-mates see each other and give way.
TEAM_MATE_SHARE = 0.25
# Change of speed (m/s) in one hit that a man of strength 0 takes without a false step, what every
# point of strength adds, and how much less it is from behind. Whoever runs into another sees it coming
# and takes it with arms and shoulder. FALL times as much brings a man down.
STEADY = 2.4
STEADY_PER_POINT = 0.05
UNSEEN = 0.35
PREPARED = 1.5
# By how much (m/s) one must close in faster than the other to be the one who ran into him.
RAN_INTO = 0.5
FALL = 1.7
# Fastest two players come together or are pushed (m/s): pairs further apart than that takes them in a tick cannot meet.
CLOSING_SPEED = 25.0


def from_behind(vx: float, vy: float, px: float, py: float) -> float:
    """How much a push along (px, py), a unit vector, comes from behind: 0 from the front, from the
    side or for a man who stands, 1 for one who runs in the very direction he is pushed in."""
    speed = math.hypot(vx, vy)
    if speed < 1e-6:
        return 0.0
    return max(0.0, (vx * px + vy * py) / speed) * min(1.0, speed / 3.0)


def inertia(mass: float, strength: float, speed: float, behind: float) -> float:
    """What a player weighs in a contact (kg): his body, and what his feet hold against it."""
    standing = max(0.0, 1.0 - speed / BRACE_SPEED)
    brace = (1.0 + strength / 20.0) * (BRACE_RUNNING + BRACE_STANDING * standing)
    return mass * (1.0 + brace * (1.0 - (1.0 - BRACE_FROM_BEHIND) * behind))


def steadiness(strength: float, behind: float, was_hit: bool = True) -> float:
    """Sudden change of speed (m/s) a player takes without losing his footing."""
    return (STEADY + STEADY_PER_POINT * strength) * (1.0 - UNSEEN * behind if was_hit else PREPARED)


def near_pairs(bodies: dict[str, Any], gap: float, dt: float) -> list[tuple[str, Any, str, Any]]:
    """Pairs that may touch within `dt`, in player-id order, hence deterministic."""
    reach = gap + CLOSING_SPEED * dt
    ordered = sorted(bodies.items())
    found = []
    for i, (name, a) in enumerate(ordered):
        x, y = a.x, a.y
        for other, b in ordered[i + 1:]:
            if abs(b.x - x) < reach and abs(b.y - y) < reach and not (a.down or b.down):
                found.append((name, a, other, b))
    return found


def meet(name: str, a: Any, other: str, b: Any, gap: float) -> bool:
    """Resolve the contact of two bodies, if there is one. Writes the change of speed into both."""
    dx, dy = b.x - a.x, b.y - a.y
    if abs(dx) >= gap or abs(dy) >= gap:
        return False
    d = math.hypot(dx, dy)
    if d >= gap:
        return False
    nx, ny = (dx / d, dy / d) if d > 1e-6 else (1.0, 0.0)
    behind_a, behind_b = from_behind(a.vx, a.vy, -nx, -ny), from_behind(b.vx, b.vy, nx, ny)
    ma = inertia(a.mass, a.strength, math.hypot(a.vx, a.vy), behind_a)
    mb = inertia(b.mass, b.strength, math.hypot(b.vx, b.vy), behind_b)
    total = ma + mb
    rx, ry = b.vx - a.vx, b.vy - a.vy
    closing = rx * nx + ry * ny
    if closing < 0.0:
        impulse = -(1.0 + BODY_RESTITUTION) * closing * ma * mb / total
        along = ry * nx - rx * ny
        rub = min(BODY_FRICTION * impulse, abs(along) * ma * mb / total)
        mates = a.side is not None and a.side == b.side
        if mates:
            impulse, rub = impulse * TEAM_MATE_SHARE, 0.0
        rub = math.copysign(rub, along)
        jx, jy = impulse * nx + rub * ny, impulse * ny - rub * nx
        if not mates:
            # Whoever closed in faster ran into the other; if both did, neither was run into.
            lead = a.vx * nx + a.vy * ny + b.vx * nx + b.vy * ny
            _feel(a, -jx / ma, -jy / ma, other, lead < -RAN_INTO, behind_a)
            _feel(b, jx / mb, jy / mb, name, lead > RAN_INTO, behind_b)
        a.vx -= jx / ma
        a.vy -= jy / ma
        b.vx += jx / mb
        b.vy += jy / mb
    overlap = gap - d
    a.x -= nx * overlap * mb / total
    a.y -= ny * overlap * mb / total
    b.x += nx * overlap * ma / total
    b.y += ny * overlap * ma / total
    return True


def _feel(body: Any, dvx: float, dvy: float, by: str, was_hit: bool, behind: float) -> None:
    """Add up what a body goes through in a tick, and remember who came at him and from where."""
    body.jolt = (body.jolt[0] + dvx, body.jolt[1] + dvy)
    change = math.hypot(dvx, dvy)
    if change > body.hardest:
        body.hardest, body.met, body.was_hit, body.behind = change, by, was_hit, behind


def shaken(body: Any) -> float:
    """How hard a tick was on a player: below 1 he keeps his footing, from 1 he stumbles, from FALL he goes down."""
    return math.hypot(*body.jolt) / steadiness(body.strength, body.behind, body.was_hit)


def hold_off(mass: float, strength: float, other_mass: float, other_strength: float) -> float:
    """How well a man on his feet keeps another off with his body: 1 against his equal, above it
    when he is the heavier and stronger one."""
    return inertia(mass, strength, 1.0, 0.0) / inertia(other_mass, other_strength, 1.0, 0.0)


def in_the_way(man: tuple[float, float], other: tuple[float, float], spot: tuple[float, float],
               width: float = 0.45) -> float:
    """How far a man's body stands between another and a spot: 1 right in the way, 0 not at all."""
    lx, ly = spot[0] - other[0], spot[1] - other[1]
    length = lx * lx + ly * ly
    if length < 1e-9:
        return 0.0
    share = ((man[0] - other[0]) * lx + (man[1] - other[1]) * ly) / length
    if share <= 0.0:
        return 0.0
    share = min(1.0, share)
    off = math.hypot(other[0] + share * lx - man[0], other[1] + share * ly - man[1])
    return max(0.0, 1.0 - off / width)
