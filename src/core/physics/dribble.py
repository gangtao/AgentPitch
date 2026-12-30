"""The ball at a man's feet: a ball like any other, which rolls and slows down, and changes its way only when he touches it.

He plays it where he will be with his next step. No touch makes it much faster or slower than he runs, so a pass is taken
along in the direction it came from and does not turn round by itself. Pure functions in metres and seconds, no randomness.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

from src.core.physics.players import ball_ahead

REACH = 1.0                 # metres from the middle of his body at which his foot still gets to the ball
LOST = 1.9                  # further away than that it is nobody's ball
CLOSE = 0.4                 # how far in front of him he has it when he stands; for a run see ball_ahead()
BESIDE = 0.4                # so far to the side a ball that comes from behind goes past him, not through his legs
STRIDE = 0.4                # seconds from one touch to the next
SOONEST = 0.2               # two touches are never closer together
FIRM = 3.0                  # metres a second a touch can change the ball against the way he runs
STRETCHED = 5.0             # the same for a leg stretched out to win it
SLOWS = 0.8                 # metres a second lost every second on the grass
FALL = 9.81
STANDS = 0.7                # metres a second: slower than that he stands


@dataclass
class Feet:
    """The ball of the man who has it: how it moves (metres a second), and when he last touched it."""

    man: str
    vx: float
    vy: float
    vz: float = 0.0
    since: float = 9.0              # seconds since his last touch
    heading: float | None = None    # where he last ran
    stretched: float = 0.0          # seconds for which he still reaches for a ball he has just won


def roll(place: tuple[float, float], height: float, feet: Feet, dt: float) -> tuple[tuple[float, float], float]:
    """Where the ball is `dt` later if he leaves it alone."""
    speed = math.hypot(feet.vx, feet.vy)
    if height > 0.0 or feet.vz > 0.0:
        feet.vz -= FALL * dt
        height += feet.vz * dt
        if height <= 0.0:
            height, feet.vz = 0.0, 0.0
    slower = max(0.0, 1.0 - SLOWS * dt / speed) if speed > 1e-6 else 0.0
    way = 0.5 * (1.0 + slower) * dt
    place = (place[0] + feet.vx * way, place[1] + feet.vy * way)
    feet.vx, feet.vy = feet.vx * slower, feet.vy * slower
    feet.since += dt
    feet.stretched = max(0.0, feet.stretched - dt)
    return place, height


def _wanted(gap: tuple[float, float], heading: float, speed: float) -> tuple[float, float]:
    """Where he wants the ball at his next touch, seen from himself. `gap`: where it is now."""
    c, s = math.cos(heading), math.sin(heading)
    ahead, side = gap[0] * c + gap[1] * s, -gap[0] * s + gap[1] * c
    far = max(CLOSE, ball_ahead(speed))
    if ahead < 0.1 and abs(side) < BESIDE:
        # It is behind him or under him: round his body first.
        far, side = 0.5 * far, math.copysign(BESIDE, side)
    else:
        side = max(-0.18, min(0.18, side))
    return far * c - side * s, far * s + side * c


def touch(place: tuple[float, float], height: float, feet: Feet, man: tuple[float, float],
          run: tuple[float, float], *, first: bool = False, keep_in: Callable[[tuple[float, float]], tuple[float, float]] | None = None) -> bool:
    """He plays the ball if he can and wants to. Did he touch it?

    `run` is his speed as a vector. The `first` touch takes a ball down wherever he met it, also with his chest or thigh:
    that takes the pace off it, and it drops in front of him. `keep_in` moves a place beyond the lines back onto the pitch.
    """
    speed = math.hypot(*run)
    if speed > STANDS or feet.heading is None:
        feet.heading = math.atan2(run[1], run[0]) if speed > 0.05 else (feet.heading or 0.0)
    gap = (place[0] - man[0], place[1] - man[1])
    away = math.hypot(*gap)
    reach = LOST if feet.stretched > 0.0 else REACH
    if not first and (feet.since < SOONEST - 1e-6 or away > reach or height > 0.9):
        return False
    if speed <= STANDS:
        # He stands: the ball rests in front of a foot, wherever that is.
        if not first and 0.2 <= away <= 0.65 and math.hypot(feet.vx - run[0], feet.vy - run[1]) < 0.4:
            feet.vx, feet.vy = run
            return False
        way = (gap[0] / away, gap[1] / away) if away > 0.05 else (math.cos(feet.heading), math.sin(feet.heading))
        want = (way[0] * CLOSE, way[1] * CLOSE)
    else:
        want = _wanted(gap, feet.heading, speed)
    if keep_in is not None:
        then = (man[0] + run[0] * STRIDE, man[1] + run[1] * STRIDE)
        if math.dist(keep_in(then), then) < 0.5:        # who runs over the line himself takes the ball with him
            spot = keep_in((then[0] + want[0], then[1] + want[1]))
            want = (spot[0] - then[0], spot[1] - then[1])
    miss = (want[0] - gap[0], want[1] - gap[1])
    runs_off = math.hypot(gap[0] + (feet.vx - run[0]) * STRIDE - want[0], gap[1] + (feet.vy - run[1]) * STRIDE - want[1])
    if not first and feet.since < STRIDE - 1e-6 and runs_off < 0.35:
        return False                    # it is on its way to where he wants it
    if not first and runs_off < 0.08:
        return False
    push = (miss[0] / STRIDE, miss[1] / STRIDE)
    most = STRETCHED if first or feet.stretched > 0.0 else FIRM
    hard = math.hypot(*push)
    if hard > most:
        push = (push[0] * most / hard, push[1] * most / hard)
    feet.vx, feet.vy, feet.since = run[0] + push[0], run[1] + push[1], 0.0
    return True
