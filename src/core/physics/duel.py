"""Who gets to the ball: a man has it at his feet, another wants it. Pure functions in metres, no randomness.

What counts is the ball, not how close the two men are: how far the other's foot has to go to it, whether a body is in
the way, and whether the man who has it can play it himself at this moment.
"""
from __future__ import annotations

import math

Spot = tuple[float, float]

FOOT = 1.5                  # metres from the middle of his body at which a man still gets a foot to the ball, a step included
AROUND = 0.6                # metres further he has to reach round his equal who stands in between
OPEN = 0.35                 # so far on one side of the man the ball is quite open to that side, on the other quite covered


def cover(man: Spot, ball: Spot, other: Spot) -> float:
    """How far the man who has the ball stands between it and the other: 0 it lies open to him, 1 he sees only a back."""
    x, y = other[0] - man[0], other[1] - man[1]
    away = math.hypot(x, y)
    if away < 1e-6:
        return 0.5
    towards = ((ball[0] - man[0]) * x + (ball[1] - man[1]) * y) / away
    return max(0.0, min(1.0, 0.5 - 0.5 * towards / OPEN))


def way(man: Spot, ball: Spot, other: Spot, hold_off: float = 1.0) -> float:
    """How far the other's foot has to go to the ball. `hold_off`: how well the man's body keeps him off, 1 against his equal."""
    return math.dist(other, ball) + AROUND * hold_off * cover(man, ball, other)


def guard(ball_from_man: float, since: float, stride: float, reach: float) -> float:
    """How soon the man can play it himself: 0 he has just pushed it on, 1 his foot is on it again. Out of his reach it is anybody's."""
    if ball_from_man > reach:
        return 0.0
    ready = max(0.0, min(1.0, since / max(0.1, stride)))
    # A ball close to his foot is his at any time.
    close = max(0.0, min(1.0, (0.9 - ball_from_man) / 0.5))
    return max(ready, close)


def alone(ball_from_man: float, reach: float) -> float:
    """What is left of the man's hold on a ball that he has pushed out of his own reach: 1 nothing is lost, the further the less."""
    return max(0.4, 1.0 - 0.5 * max(0.0, ball_from_man - reach))


def hold(away: float, guarded: float) -> float:
    """What place and moment are worth to the man who has the ball: 1 on average.

    `away` is the way() of the other: at the end of his reach he only pokes at it. `guarded` is guard().
    """
    return max(0.3, 1.0 + 0.8 * (away - 1.05)) * (0.8 + 0.35 * guarded)
