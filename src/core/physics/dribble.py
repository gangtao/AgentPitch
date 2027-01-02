"""The ball at a man's feet: a ball like any other, which rolls and slows down, and changes its way only when he touches it.

He pushes it on, runs at his own pace and is there again when it has slowed down. How long that takes is his choice: seconds
at a sprint into open grass, a third of a second in a crowd, where the ball goes from one foot to the other. Between two
touches he can change nothing: if he wants to go somewhere else he has to get to the ball first, and the ball goes there first.
Pure functions in metres and seconds, no randomness.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

REACH = 1.1                 # metres from the middle of his body at which his foot still gets to the ball
LOST = 1.9                  # further away than that it is nobody's ball, unless he has meant to push it that far
MARGIN = 0.8                # ... and then so much further than he meant to
CLOSE = 0.4                 # how far in front of him he has it when he stands
NEXT = 0.8                  # so far away he still turns it or stops it without waiting for it
BESIDE = 0.4                # so far to the side a ball that comes from behind goes past him, not through his legs
STRIDE = 0.4                # seconds until he touches it again, if nothing else is known
SHORTEST = 0.3              # ... and at the least, when he stands
SOONEST = 0.2               # two touches are never closer together
SETTLES = 0.55              # seconds to his next touch when he has only just got it; the longer he has it, the longer they may be
HARDEST = 6.0               # metres a second a touch can change the way of the ball
KNOCKED = 2.5               # ... and so much more when he knocks it far ahead into open grass
STRETCHED = 5.0             # the most against his own run, for a leg stretched out to win it or a first touch
TURNS = 5.0                 # metres a second he can change his run in a second
SLOWS = 0.9                 # metres a second lost every second on the grass
AIR = 0.012                 # ... and in the air in front of it, for each (m/s)²
SKIDS = 3.4                 # ... and as long as it slides, until it rolls
SLIDES = 2.0 / 7.0          # share of its speed that is lost until then: the boot that pushes it has stopped it turning
FALL = 9.81
BRAKES = 6.0                # metres a second lost every second by a man who stops as fast as he can
TO_TURN = 0.6               # seconds he needs after a touch to turn with the ball before a line
STANDS = 0.7                # metres a second: slower than that he stands
AWAY = 0.28                 # so far beside his line he takes it past the side of a man who is next to him
ROUND = 0.7                 # radians: a change of direction from which on it is a turn
BACK = 2.0                  # ... and from which on he goes past it and comes back
FAST = 5.5                  # metres a second: from there on he has to slow down before he can turn
CUTS = 0.5                  # seconds from one touch to the next in a turn
ROLLS = 0.9                 # ... and with a man next to him while he stands: with his sole from one foot to the other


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
    skid: float = 0.0               # metres a second it still loses before it rolls
    far: float = 0.0                # how far in front of him he means it to go
    side: float = 1.0               # to which side it goes with this touch: left and right in turn
    has: float = 0.0                # seconds since he got it
    pace: float = 0.0               # how fast he means to run after it


@dataclass(frozen=True)
class Style:
    """How he plays the ball now."""

    stride: float = STRIDE
    weaves: float = 0.05                            # metres to the left and right of his line, in turn
    threat: tuple[float, float] | None = None       # where the next opponent is, seen from him
    hardest: float = HARDEST                        # metres a second a touch changes the ball at the most
    shields: float = 0.0                            # how well he keeps it on the other side of his body, 0 to 1


def style(speed: float, technique: float, room: float, threat: tuple[float, float] | None, behind: bool = False) -> Style:
    """His choice. `room`: metres of grass in front of him; `threat`: the nearest opponent, seen from him, who may be `behind` him."""
    near = math.hypot(*threat) if threat else 9.0
    skill = max(0.2, min(1.0, (technique - 2.0) / 16.0))
    # Who comes from behind does not get at a ball in front of him.
    free = max(0.0, min(1.0, (min(room, near + (3.0 if behind else 0.0)) - 1.8) / 6.0))
    short = 0.48 - 0.16 * skill
    # A sprint with nobody in front of him: he knocks it far ahead and runs after it with his head up.
    open_ = max(0.0, min(1.0, (speed - 6.0) / 1.5)) * max(0.0, min(1.0, (room - 9.0) / 6.0))
    long = (1.1 + 0.17 * speed) * (1.15 - 0.3 * skill) + 1.6 * open_
    return Style(short + (long - short) * free, 0.04 + 0.12 * (1.0 - free), threat if near < 3.5 else None,
                 HARDEST + KNOCKED * open_, skill * max(0.0, min(1.0, (3.5 - near) / 1.5)))


def foot_at(speed: float) -> float:
    """How far in front of him his foot meets the ball."""
    return min(0.6, CLOSE + 0.025 * speed)


def runs_away(reserve: float, stride: float = 0.8) -> float:
    """Metres a second too much with which a ball gets out of his reach. `reserve`: how much faster (m/s) he could run after it
    than he runs now; `stride`: seconds until he means to have it again."""
    return 1.2 / max(0.5, stride) + 1.2 * max(0.0, reserve)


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
    slides = min(feet.skid, SKIDS * dt)
    feet.skid -= slides
    slower = max(0.0, 1.0 - (_slowing(speed) * dt + slides) / speed) if speed > 1e-6 else 0.0
    way = 0.5 * (1.0 + slower) * dt
    place = (place[0] + feet.vx * way, place[1] + feet.vy * way)
    feet.vx, feet.vy = feet.vx * slower, feet.vy * slower
    feet.since += dt
    feet.has += dt
    feet.stretched = max(0.0, feet.stretched - dt)
    return place, height


def _rolls(speed: float, skid: float, seconds: float) -> float:
    """How far a ball rolls in that time."""
    slides = min(seconds, skid / SKIDS)
    less = _slowing(0.8 * speed)
    speed -= 0.5 * SKIDS * slides * (2.0 * seconds - slides) / max(seconds, 1e-6)
    seconds = min(seconds, speed / less) if speed > 0.0 else 0.0
    return speed * seconds - 0.5 * less * seconds * seconds


def _runs(run: tuple[float, float], to: tuple[float, float], seconds: float) -> tuple[float, float]:
    """How far he gets in that time when he changes his `run` for the one he wants."""
    dx, dy = to[0] - run[0], to[1] - run[1]
    takes = math.hypot(dx, dy) / TURNS
    share = seconds - 0.5 * takes if takes < seconds else 0.5 * seconds * seconds / max(takes, 1e-9)
    return run[0] * seconds + dx * share, run[1] * seconds + dy * share


def _angle(a: float, b: float) -> float:
    return (b - a + math.pi) % (2.0 * math.pi) - math.pi


def _aside(heading: float, feet: Feet, how: Style) -> float:
    """How far to the right of his line the ball is to be at his next touch."""
    side = how.weaves * feet.side
    if how.threat is not None:
        # On the foot away from the man next to him; one who stands right in front of him is on neither side.
        beside = (-how.threat[0] * math.sin(heading) + how.threat[1] * math.cos(heading)) / (math.hypot(*how.threat) + 1e-6)
        if abs(beside) > 0.25:
            side += (-math.copysign(AWAY, beside) - side) * how.shields
    return side


def _runs_over(man: tuple[float, float], to: tuple[float, float], keep_in: Callable[[tuple[float, float]], tuple[float, float]]) -> bool:
    """Is he so fast so close to a line that he does not mean to stop before it?"""
    far = (man[0] + 20.0 * to[0], man[1] + 20.0 * to[1])
    kept = keep_in(far)
    return any(kept[k] != far[k] and to[k] ** 2 > 2.0 * BRAKES * abs(kept[k] - man[k]) for k in (0, 1))


def after_it(place: tuple[float, float], feet: Feet, man: tuple[float, float], run: tuple[float, float],
             wants: tuple[float, float]) -> tuple[float, float]:
    """The speed at which he runs so that he meets his ball again, at the pace he `wants`.

    Once he has pushed it he goes where it goes: only with the next touch he can stop with it or turn. He meets it where it
    lies in front of him on the way he wants to go.
    """
    gap = (place[0] - man[0], place[1] - man[1])
    pace, rolls = math.hypot(*wants), math.hypot(feet.vx, feet.vy)
    if pace <= STANDS:
        if math.hypot(gap[0] + 0.3 * feet.vx, gap[1] + 0.3 * feet.vy) <= NEXT:
            return wants
        pace, way = max(rolls + 0.5, 2.0), math.atan2(gap[1], gap[0])
    else:
        # Whoever has pushed it for a run has to run, even if he would rather slow down now, and after one that gets away still more.
        pace, way = max(pace, feet.pace, rolls + 0.3 if math.hypot(*gap) > max(NEXT, feet.far + 0.3) else 0.0), math.atan2(wants[1], wants[0])
    far = foot_at(pace) - 0.05
    ux, uy = (feet.vx / rolls, feet.vy / rolls) if rolls > 1e-6 else (0.0, 0.0)
    # As long as his foot will be at it in a moment he does as he likes: with that touch he turns or stops it.
    soon = max(0.1, SOONEST - feet.since)
    his, on = _runs(run, wants, soon), _rolls(rolls, feet.skid, soon)
    if math.hypot(gap[0] + ux * on - his[0], gap[1] + uy * on - his[1]) <= NEXT:
        return wants
    best = None
    for n in range(2, 41):
        t = 0.1 * n
        on = _rolls(rolls, feet.skid, t)
        x, y = gap[0] + ux * on - far * math.cos(way), gap[1] + uy * on - far * math.sin(way)
        best = (x / t, y / t)
        if math.hypot(x, y) <= pace * t:
            if n == 2 and abs(y * math.cos(way) - x * math.sin(way)) < 0.1:
                return wants                # he is there
            k = pace / max(1e-6, math.hypot(*best)) if n > 2 else 1.0
            return best[0] * k, best[1] * k
    k = (pace + rolls + 1.0) / max(1e-6, math.hypot(*best))         # not at this pace: as fast as he can
    return best[0] * k, best[1] * k


def _shielded(gap: tuple[float, float], away: float, feet: Feet, how: Style) -> tuple[float, float] | None:
    """He stands with a man next to him: where does the ball go so that his body is in between? None: it lies well there.

    He does not let it lie, either: he rolls it from one foot to the other.
    """
    tx, ty = how.threat
    well = (gap[0] * tx + gap[1] * ty) / (math.hypot(tx, ty) + 1e-6) < -0.3 * how.shields * away
    if well and (feet.since < ROLLS or how.shields < 0.3):
        return None
    # Round his body, never through him, and only so far with one touch.
    now, to = math.atan2(gap[1], gap[0]), math.atan2(-ty, -tx) + 0.5 * feet.side
    turn, most = _angle(now, to), 0.5 + 0.9 * how.shields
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
    to = run if to is None else to
    gap = (place[0] - man[0], place[1] - man[1])
    away, pace, rolls = math.hypot(*gap), math.hypot(*to), math.hypot(feet.vx, feet.vy)
    if pace > STANDS or feet.heading is None:
        feet.heading = math.atan2(to[1], to[0]) if pace > 0.05 else math.atan2(run[1], run[0]) if math.hypot(*run) > 0.05 else (feet.heading or 0.0)
    if not first and (feet.since < SOONEST - 1e-6 or away > (LOST if feet.stretched > 0.0 else REACH) or height > 0.9):
        return False
    heading, c, s = feet.heading, math.cos(feet.heading), math.sin(feet.heading)
    if pace <= STANDS:
        # He stands: the ball rests in front of a foot, wherever that is, but not where another gets at it.
        want = _shielded(gap, away, feet, how) if how.threat is not None and away > 0.05 else None
        if want is not None:
            feet.side = -feet.side
        else:
            still = math.hypot(feet.vx, feet.vy) < 0.4
            if not first and 0.2 <= away <= 0.65 and still:
                feet.vx = feet.vy = feet.skid = 0.0
                return False
            if not first and away > 0.65 and rolls < 0.4:
                return False                # he goes to it first
            way = (gap[0] / away, gap[1] / away) if away > 0.05 else (c, s)
            want = (way[0] * CLOSE, way[1] * CLOSE)
        stride = SHORTEST
        if not first and math.dist(want, gap) < 0.08 and rolls < 0.4:
            return False
        his = _runs(run, to, stride)
        goal = (his[0] + want[0] - gap[0], his[1] + want[1] - gap[1])
    else:
        ahead, side = gap[0] * c + gap[1] * s, -gap[0] * s + gap[1] * c
        foot, turn = foot_at(pace), abs(_angle(math.atan2(feet.vy, feet.vx), heading)) if rolls > 0.6 else 0.0
        back = abs(_angle(math.atan2(run[1], run[0]), heading)) if math.hypot(*run) > STANDS else 0.0
        if not first:
            soon = ahead + 0.1 * ((feet.vx - run[0]) * c + (feet.vy - run[1]) * s)
            there = ahead > 0.1 and min(ahead, soon) <= foot + 0.03 and abs(side) < NEXT
            other = away <= NEXT and (turn > ROUND or rolls > pace + 2.5 or ahead <= 0.1 and (back < ROUND or math.hypot(*run) < 2.0))
            if not other and away <= NEXT and keep_in is not None:
                # It would run over the line before he is at it.
                end = (place[0] + TO_TURN * feet.vx, place[1] + TO_TURN * feet.vy)
                other = keep_in(end) != end and not _runs_over(man, to, keep_in)
            # A ball he has just won he plays at once, wherever it is.
            if not (there or other or (feet.stretched > 0.0 and feet.since > 1.0)):
                return False
        elif height <= 0.05 and rolls < 0.5 * pace and ahead > foot + 0.2:
            return False                    # it lies there and waits for him
        feet.side = -feet.side
        stride = min(how.stride, SETTLES + (0.5 + 0.3 * (how.hardest - HARDEST)) * feet.has) if not first else min(how.stride, SETTLES)
        quicker = pace - math.hypot(*run)
        if quicker > 1.0:
            stride = min(stride, max(0.6, 2.2 - 0.4 * quicker))         # the first steps of a sprint are short, and so are the touches
        aside = _aside(heading, feet, how)
        if max(turn, back) > ROUND:
            # A turn is made of short touches: the ball goes where he can be with it in a moment, and he brakes and comes round.
            stride = min(stride, CUTS)
            slip = (0.3 * slip[0], 0.3 * slip[1])       # in full stride one pushes it too far, not in a turn
        if ahead < 0.1 or back > BACK:
            # It is beside him, behind him or will be: round his body, not through it.
            aside = math.copysign(max(BESIDE, min(0.6, abs(side))) if ahead < 0.1 else 0.3, side or aside)
        his = _runs(run, to, stride)
        if max(turn, back) > ROUND and math.hypot(*run) > FAST:
            # Nobody turns in full stride: as long as he brakes it stays in front of him, and with the next touch they come round.
            k = min(1.0, TURNS * stride / (math.hypot(to[0] - run[0], to[1] - run[1]) + 1e-9))
            way = math.atan2(run[1] + k * (to[1] - run[1]), run[0] + k * (to[0] - run[0]))
            c, s, aside = math.cos(way), math.sin(way), 0.0
        goal = (his[0] + foot * c - aside * s - gap[0], his[1] + foot * s + aside * c - gap[1])
    if keep_in is not None and _runs_over(man, to, keep_in):
        keep_in = None                  # who runs over the line himself takes the ball with him
    if keep_in is not None:
        # Towards a line he pushes it only so far that he can still hold it up or turn with it.
        more = 1.0 + TO_TURN / max(stride, SHORTEST) if pace > STANDS else 1.0
        end = (place[0] + more * goal[0], place[1] + more * goal[1])
        kept = keep_in(end)
        goal = (goal[0] + (kept[0] - end[0]) / more, goal[1] + (kept[1] - end[1]) / more)
    long = math.hypot(*goal)
    hard, skid = long / stride, 0.0
    if long > 1e-6:
        ux, uy = goal[0] / long, goal[1] / long
        for _ in range(4):              # it slides and slows down on its way: so much harder he plays it
            skid = SLIDES * min(hard, 1.5 * math.hypot(hard * ux - feet.vx, hard * uy - feet.vy))
            hard += (long - _rolls(hard, skid, stride)) / stride
        vx, vy = hard * ux, hard * uy
    else:
        vx = vy = 0.0
    if first or feet.stretched > 0.0:
        off = math.hypot(vx - run[0], vy - run[1])
        k = min(1.0, STRETCHED / (off + 1e-9))
        vx, vy = run[0] + k * (vx - run[0]), run[1] + k * (vy - run[1])
    far = math.hypot(vx - feet.vx, vy - feet.vy)
    k = 1.0 if first or feet.stretched > 0.0 else min(1.0, how.hardest / (far + 1e-9))
    vx, vy = feet.vx + k * (vx - feet.vx) + slip[0] * c - slip[1] * s, feet.vy + k * (vy - feet.vy) + slip[0] * s + slip[1] * c
    much = math.hypot(vx - feet.vx, vy - feet.vy)
    k = 1.0 if first or feet.stretched > 0.0 else min(1.0, max(how.hardest, 1.25 * HARDEST) / (much + 1e-9))
    feet.vx, feet.vy = feet.vx + k * (vx - feet.vx), feet.vy + k * (vy - feet.vy)
    feet.skid = 0.0 if height > 0.05 else SLIDES * min(1.5 * k * much, math.hypot(feet.vx, feet.vy))
    feet.far, rolls = 0.0, math.hypot(feet.vx - slip[0] * c, feet.vy - slip[0] * s)
    for share in (0.3, 0.5, 0.7):
        his, on = _runs(run, to, share * stride), _rolls(rolls, feet.skid, share * stride) / (rolls + 1e-9)
        feet.far = max(feet.far, math.hypot(gap[0] + on * (feet.vx - slip[0] * c) - his[0], gap[1] + on * (feet.vy - slip[0] * s) - his[1]))
    feet.since, feet.stride, feet.too_far, feet.pace = 0.0, stride, slip[0], pace
    return True
