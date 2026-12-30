"""The ball at a man's feet: a ball like any other, which rolls and slows down, and changes its way only when he touches it.

He plays it where he will be with his next step, and how he does it is his choice: long touches when there is grass in
front of him and he runs, short ones in a crowd, the ball on the foot away from the man next to him. No touch makes it much
faster or slower than he runs, so a pass is taken along in the direction it came from and does not turn round by itself.
Pure functions in metres and seconds, no randomness.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

from src.core.physics.players import ball_ahead

REACH = 1.1                 # metres from the middle of his body at which his foot still gets to the ball
LOST = 1.9                  # further away than that it is nobody's ball
CLOSE = 0.4                 # how far in front of him he has it when he stands; for a run see ball_ahead()
NEXT = 0.8                  # never further than that at the next touch: there his foot meets it in full stride
BESIDE = 0.4                # so far to the side a ball that comes from behind goes past him, not through his legs
STRIDE = 0.4                # seconds from one touch to the next
LONG_STRIDE = 1.0           # the same at a sprint with nobody in front of him
SHORT_STRIDE = 0.3          # ... and with men around him
SOONEST = 0.2               # two touches are never closer together
FIRM = 3.0                  # metres a second a touch can change the ball against the way he runs
HARDEST = 5.8               # ... and altogether, the pace it had included
STRETCHED = 5.0             # the same for a leg stretched out to win it
TURNS = 6.0                 # metres a second he can change his run in a second
SLOWS = 0.8                 # metres a second lost every second on the grass
AIR = 0.012                 # ... and in the air in front of it, for each (m/s)²
FALL = 9.81
BRAKES = 6.0                # metres a second lost every second by a man who stops as fast as he can
TO_TURN = 0.6               # seconds he needs after a touch to turn with the ball before a line
STANDS = 0.7                # metres a second: slower than that he stands
AWAY = 0.28                 # so far beside his line he takes it past the side of a man who is next to him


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
    stride: float = STRIDE          # seconds until he wants to touch it again
    too_far: float = 0.0            # by how much (m/s) his last touch was too long


@dataclass(frozen=True)
class Style:
    """How he plays the ball now."""

    stride: float = STRIDE
    share: float = 1.0                              # of the usual distance in front of him
    threat: tuple[float, float] | None = None       # where the next opponent is, seen from him
    shields: float = 0.0                            # how well he keeps it on the other side of his body, 0 to 1


def style(speed: float, technique: float, room: float, threat: tuple[float, float] | None) -> Style:
    """His choice. `room`: metres of grass in front of him; `threat`: the nearest opponent, seen from him."""
    near = math.hypot(*threat) if threat else 9.0
    crowd = max(0.0, min(1.0, (3.5 - near) / 2.0))
    skill = max(0.2, min(1.0, (technique - 2.0) / 16.0))
    free = max(0.0, min(1.0, (min(room, near + 2.0) - 5.0) / 6.0)) * max(0.0, min(1.0, (speed - 4.0) / 3.0))
    stride = STRIDE + (LONG_STRIDE - STRIDE) * free - (STRIDE - SHORT_STRIDE) * crowd * skill
    return Style(stride, 1.0 - 0.3 * crowd * skill, threat if near < 3.5 else None, skill * max(0.0, min(1.0, (3.5 - near) / 1.5)))


def runs_away(technique: float) -> float:
    """Metres a second too much with which a ball gets out of his reach at full tilt. A clumsy man is slower with the ball
    than without it, so he has more in hand when he has to run after it."""
    return 1.0 + 1.2 * (20.0 - technique) / 14.0


def _slowing(speed: float) -> float:
    return SLOWS + AIR * speed * speed


def roll(place: tuple[float, float], height: float, feet: Feet, dt: float) -> tuple[tuple[float, float], float]:
    """Where the ball is `dt` later if he leaves it alone."""
    speed = math.hypot(feet.vx, feet.vy)
    if height > 0.0 or feet.vz > 0.0:
        feet.vz -= FALL * dt
        height += feet.vz * dt
        if height <= 0.0:
            height, feet.vz = 0.0, 0.0
    slower = max(0.0, 1.0 - _slowing(speed) * dt / speed) if speed > 1e-6 else 0.0
    way = 0.5 * (1.0 + slower) * dt
    place = (place[0] + feet.vx * way, place[1] + feet.vy * way)
    feet.vx, feet.vy = feet.vx * slower, feet.vy * slower
    feet.since += dt
    feet.stretched = max(0.0, feet.stretched - dt)
    return place, height


def _wanted(gap: tuple[float, float], heading: float, speed: float, how: Style) -> tuple[float, float]:
    """Where he wants the ball at his next touch, seen from himself. `gap`: where it is now."""
    c, s = math.cos(heading), math.sin(heading)
    ahead, side = gap[0] * c + gap[1] * s, -gap[0] * s + gap[1] * c
    far = max(CLOSE, min(NEXT, ball_ahead(speed)) * how.share)
    if ahead < 0.1 and abs(side) < BESIDE:
        # It is behind him or under him: round his body first.
        far, side = 0.5 * far, math.copysign(BESIDE, side)
    else:
        side = max(-0.18, min(0.18, side))
        if how.threat is not None:
            # On the foot away from the man next to him; one who stands right in front of him is on neither side.
            beside = (-how.threat[0] * s + how.threat[1] * c) / (math.hypot(*how.threat) + 1e-6)
            if abs(beside) > 0.25:
                side += (-math.copysign(AWAY, beside) - side) * how.shields
    return far * c - side * s, far * s + side * c


def _runs_over(man: tuple[float, float], to: tuple[float, float], keep_in: Callable[[tuple[float, float]], tuple[float, float]]) -> bool:
    """Is he so fast so close to a line that he does not mean to stop before it?"""
    far = (man[0] + 20.0 * to[0], man[1] + 20.0 * to[1])
    kept = keep_in(far)
    return any(kept[k] != far[k] and to[k] ** 2 > 2.0 * BRAKES * abs(kept[k] - man[k]) for k in (0, 1))


def after_it(place: tuple[float, float], feet: Feet, man: tuple[float, float], run: tuple[float, float],
             wants: tuple[float, float]) -> tuple[float, float]:
    """The speed at which he runs so that he meets his ball again.

    Once he has pushed it he goes where it goes: only with the next touch he can stop with it or turn. If he gets there
    with the run he `wants`, he does as he likes.
    """
    soon = max(SOONEST, min(0.6, feet.stride - feet.since))
    pace = math.hypot(feet.vx, feet.vy)
    rolls = soon * max(0.5, 1.0 - 0.5 * _slowing(pace) * soon / pace) if pace > 1e-6 else 0.0
    ball = (place[0] - man[0] + feet.vx * rolls, place[1] - man[1] + feet.vy * rolls)
    dx, dy = wants[0] - run[0], wants[1] - run[1]
    k = min(1.0, 0.5 * TURNS * soon / (math.hypot(dx, dy) + 1e-9))
    gap = (ball[0] - (run[0] + k * dx) * soon, ball[1] - (run[1] + k * dy) * soon)
    away = math.hypot(*gap)
    if away <= NEXT:
        return wants
    far = math.hypot(*ball)
    share = max(0.0, 1.0 - 0.6 / far)
    return ball[0] * share / soon, ball[1] * share / soon


def _shielded(gap: tuple[float, float], away: float, how: Style) -> tuple[float, float] | None:
    """He stands with a man next to him: where does the ball go so that his body is in between? None: it lies well there."""
    tx, ty = how.threat
    near = math.hypot(tx, ty) + 1e-6
    if (gap[0] * tx + gap[1] * ty) / near < -0.3 * how.shields * away:
        return None
    # Round his body, never through him, and only so far with one touch.
    now, to = math.atan2(gap[1], gap[0]), math.atan2(-ty, -tx)
    turn = (to - now + math.pi) % (2.0 * math.pi) - math.pi
    most = 0.5 + 0.9 * how.shields
    turn = max(-most, min(most, turn))
    return CLOSE * math.cos(now + turn), CLOSE * math.sin(now + turn)


def touch(place: tuple[float, float], height: float, feet: Feet, man: tuple[float, float],
          run: tuple[float, float], *, first: bool = False, keep_in: Callable[[tuple[float, float]], tuple[float, float]] | None = None,
          to: tuple[float, float] | None = None, how: Style = Style(), slip: tuple[float, float] = (0.0, 0.0)) -> bool:
    """He plays the ball if he can and wants to. Did he touch it?

    `run` is his speed as a vector, `to` the speed he wants: at a cut the ball goes there first and he after it. The `first`
    touch takes a ball down wherever he met it, also with his chest or thigh: that takes the pace off it, and it drops in
    front of him. `keep_in` moves a place beyond the lines back onto the pitch. `slip` is what goes wrong with this touch,
    in metres a second along his way and to the side of it.
    """
    stride = how.stride
    soon = run
    if to is not None:
        dx, dy = to[0] - run[0], to[1] - run[1]
        k = min(1.0, TURNS * stride / (math.hypot(dx, dy) + 1e-9))
        soon = (run[0] + dx * k, run[1] + dy * k)
    speed = math.hypot(*soon)
    if speed > STANDS or feet.heading is None:
        feet.heading = math.atan2(soon[1], soon[0]) if speed > 0.05 else (feet.heading or 0.0)
    gap = (place[0] - man[0], place[1] - man[1])
    away = math.hypot(*gap)
    reach = LOST if feet.stretched > 0.0 else REACH
    if not first and (feet.since < SOONEST - 1e-6 or away > reach or height > 0.9):
        return False
    if speed <= STANDS:
        # He stands: the ball rests in front of a foot, wherever that is, but not where another gets at it.
        want = _shielded(gap, away, how) if how.threat is not None and away > 0.05 else None
        if want is None:
            if not first and 0.2 <= away <= 0.65 and math.hypot(feet.vx - run[0], feet.vy - run[1]) < 0.4:
                feet.vx, feet.vy = run
                return False
            way = (gap[0] / away, gap[1] / away) if away > 0.05 else (math.cos(feet.heading), math.sin(feet.heading))
            want = (way[0] * CLOSE, way[1] * CLOSE)
    else:
        want = _wanted(gap, feet.heading, speed, how)
    left = max(0.1, feet.stride - feet.since)

    def his_way(seconds: float) -> tuple[float, float]:
        part = 0.5 * min(1.0, seconds / stride)
        return seconds * (run[0] + part * (soon[0] - run[0])), seconds * (run[1] + part * (soon[1] - run[1]))

    if keep_in is not None and _runs_over(man, to or run, keep_in):
        keep_in = None                  # who runs over the line himself takes the ball with him
    if keep_in is not None:
        his = his_way(stride)
        then = (man[0] + his[0], man[1] + his[1])
        spot = keep_in((then[0] + want[0], then[1] + want[1]))
        want = (spot[0] - then[0], spot[1] - then[1])
    pace = math.hypot(feet.vx, feet.vy)
    rolls = left * (1.0 - 0.5 * _slowing(pace) * left / pace) if pace > _slowing(pace) * left else 0.5 * pace / _slowing(max(pace, 0.1))
    his = his_way(left)
    runs_off = math.hypot(gap[0] + feet.vx * rolls - his[0] - want[0], gap[1] + feet.vy * rolls - his[1] - want[1])
    if not first and feet.since < feet.stride - 1e-6 and runs_off < 0.35:
        return False                    # it is on its way to where he wants it
    if not first and runs_off < 0.08:
        return False
    his = his_way(stride)
    ball = ((his[0] + want[0] - gap[0]) / stride, (his[1] + want[1] - gap[1]) / stride)
    pace = math.hypot(*ball)
    if pace > 1e-6:
        # It slows down on its way: so much harder he plays it.
        harder = 1.0 + 0.5 * _slowing(pace) * stride / pace if pace > STANDS else 1.0
        ball = (ball[0] * harder, ball[1] * harder)
        if keep_in is not None:
            # Towards a line he pushes it only so hard that he can still hold it up or turn with it.
            later = (stride + TO_TURN) / harder
            far = (place[0] + ball[0] * later, place[1] + ball[1] * later)
            kept = keep_in(far)
            if kept != far:
                ball = (ball[0] + (kept[0] - far[0]) / later, ball[1] + (kept[1] - far[1]) / later)
    push = (ball[0] - run[0], ball[1] - run[1])
    most = STRETCHED if first or feet.stretched > 0.0 else FIRM
    hard = math.hypot(*push)
    if hard > most:
        push = (push[0] * most / hard, push[1] * most / hard)
    c, s = math.cos(feet.heading), math.sin(feet.heading)
    vx = run[0] + push[0] + slip[0] * c - slip[1] * s
    vy = run[1] + push[1] + slip[0] * s + slip[1] * c
    # A touch on the run is no kick: that much it changes the way of the ball, and not more.
    much = math.hypot(vx - feet.vx, vy - feet.vy)
    k = 1.0 if first or feet.stretched > 0.0 else min(1.0, HARDEST / (much + 1e-9))
    feet.vx, feet.vy = feet.vx + k * (vx - feet.vx), feet.vy + k * (vy - feet.vy)
    feet.since, feet.stride, feet.too_far = 0.0, stride, slip[0]
    return True
