"""Free kicks near the goal and penalty kicks (issues #169 and #170).

Pure functions: where a penalty goes and how it ends.
"""
from __future__ import annotations

import math
from typing import Any

# A free kick this close to the goal is a set piece: both teams get time to
# take up positions. In tracking data of real matches it takes about 40 s, and
# nine or ten defenders are back; a match here is five times as short. Whether to build a wall is up to the defenders.
SET_PIECE_RANGE = 42.0
SET_PIECE_TICKS = 75
# Any other free kick, also after an offside, takes 22 to 25 s in reality, a goal kick about 25 s. That is when
# everybody walks back to his side of the ball: without this time the forwards still stand behind the defenders.
FREE_KICK_TICKS = 45
GOAL_KICK_TICKS = 50
# After a foul away from the goal the ball has to be brought back, the fouled man gets up, and everybody walks to his place.
QUICK_FREE_KICK_TICKS = 45
CARD_TICKS = 80                  # with a card: he walks there, shows it, writes it down, and the offender goes
# So much longer than at other restarts the taker may wait until his men are there (real corners take 29 s, goal kicks 25, throw-ins 9).
MAY_WAIT_TICKS = {"throw_in": 30, "corner_kick": 30, "goal_kick": 45, "free_kick": 15}
QUIET_THROW_TICKS, QUIET_THROW_FROM = 15, 30.0      # and so much more for a throw-in as many metres from both goal lines

# Substitutions: the board goes up, the man goes off, the other one comes on and takes his place. Half a minute in reality.
CHANGE_BOARD = 1.5               # seconds until he has seen that it is him
CHANGE_JOG, CHANGE_WALK = 3.0, 1.8      # m/s: how he goes off, and how a hurt man does
CHANGE_LONGEST = 9.0             # seconds until he is off at the latest
CHANGE_SETTLES = 25              # ticks the substitute gets before play goes on
CHANGE_APART = 1.3               # metres between substitutes who wait side by side
CHANGE_MEETS = 12.0              # so near to the halfway line he leaves where the other one comes on

PENALTY_TICKS = 80               # everyone leaves the area and lines up along it, the taker walks up; a minute in reality
CORNER_TICKS = 55                # before a corner: time for everybody to take up a place
PENALTY_CLEAR_DEPTH = 17.0       # distance from the goal line the others must keep
PENALTY_SPEED = 24.0             # m/s
PENALTY_XG = 0.76
PENALTY_WIDE_SHARE = 0.25        # of the penalties that do not go in: off target
PENALTY_HELD_SHARE = 0.35        # of the saved penalties: caught
PENALTY_MIDDLE = 0.25            # share of the way to the post that counts as the middle
PENALTY_GUESSED = 0.18           # what it changes when the keeper goes the right or the wrong way
PENALTY_WAITED = 0.25            # and when he stays and the ball comes straight at him


def way_out(dx: float, dy: float, to_goal: tuple[float, float]) -> tuple[float, float]:
    """Which way an opponent leaves the ball he must keep away from: out of the circle, but on the side of his own goal.

    dx, dy: from the ball to him; to_goal: from the ball to the middle of his own goal. Nobody retreats by running on
    towards the other goal, or into the corner beside his own: who stands there goes round the ball.
    """
    home = math.atan2(to_goal[1], to_goal[0])
    if math.hypot(dx, dy) < 2.0:
        return math.cos(home), math.sin(home)
    out = math.atan2(dy, dx)
    turn = math.remainder(out - home, 2.0 * math.pi)        # 0: his way out is the way home, pi: he stands beyond the ball
    turn = math.copysign(max(0.0, abs(turn) - math.radians(75.0)), turn)
    return math.cos(home + turn), math.sin(home + turn)


def penalty_side(angle: float | None, distance: float, half_goal: float, upfield: float) -> int | None:
    """Where the taker aims: 1 or -1 for the side with larger or smaller y, 0 for the middle, None if he does not say."""
    if angle is None:
        return None
    aim = upfield * distance * math.tan(math.radians(max(-60.0, min(60.0, angle))))
    return 0 if abs(aim) < PENALTY_MIDDLE * half_goal else 1 if aim > 0 else -1


def penalty_odds(chance: float, side: int, dive: int) -> float:
    """The chance to score once both have chosen. Whoever does not know what the other does gets `chance` on average."""
    if chance >= 1.0:
        return 1.0
    if not dive:       # the keeper waits: a ball into the middle is his
        return max(0.0, chance - (PENALTY_WAITED if side == 0 else 0.0))
    return max(0.0, min(0.98, chance + (-PENALTY_GUESSED if side == dive else PENALTY_GUESSED)))


def penalty_plan(goal_chance: float, draw: Any, half_goal: float, crossbar: float,
                 side: int | None = None, dive: int = 0) -> dict:
    """Decide how a penalty ends and where the ball goes.

    `side` is where the taker aims (see `penalty_side`), `dive` where the keeper throws himself
    (1, -1, or 0 when he waits). `draw(name)` returns a number in [0, 1). The result has `outcome` ("goal",
    "saved" or "missed"), `side` (offset from the middle of the goal) and `height`.
    """
    chance = draw("penalty_kick")
    if side is None:
        side = 1 if draw("penalty_side") < 0.5 else -1
    goal_chance = penalty_odds(goal_chance, side, dive)
    spread, lift = draw("penalty_spread"), draw("penalty_height")
    middle = side == 0
    if middle:
        side = 1 if spread < 0.5 else -1
    if chance < goal_chance:
        return {"outcome": "goal", "side": side * half_goal * (0.12 * spread if middle else 0.45 + 0.43 * spread),
                "height": 0.15 + 0.65 * crossbar * lift}
    if draw("penalty_miss") < PENALTY_WIDE_SHARE:
        if lift < 0.5 or middle:
            return {"outcome": "missed", "side": side * half_goal * (0.12 if middle else 1.0) * spread,
                    "height": crossbar + 0.4 + lift}
        return {"outcome": "missed", "side": side * (half_goal + 0.4 + 1.2 * spread), "height": 1.5 * lift}
    return {"outcome": "saved", "side": side * half_goal * (0.12 * spread if middle else 0.2 + 0.45 * spread),
            "height": 0.15 + 1.2 * lift}
