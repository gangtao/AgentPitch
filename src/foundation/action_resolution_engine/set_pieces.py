"""Free kicks near the goal and penalty kicks (3D physics only, issues #169 and #170).

Pure functions: where the wall stands, who takes the kick, where a penalty goes.
"""
from __future__ import annotations

import math
from typing import Any

# A free kick this close to the goal is a set piece: a specialist takes it,
# the defenders build a wall and both teams get time to take up positions.
SET_PIECE_RANGE = 34.0
SET_PIECE_TICKS = 30
QUICK_FREE_KICK_TICKS = 10
SPECIALIST_RANGE = 25.0          # how far a specialist walks to the ball
WALL_DISTANCE = 9.4              # Law 13 asks for 9.15 m
WALL_SPACING = 0.65

PENALTY_TICKS = 45               # everyone leaves the area, the taker walks up
CORNER_TICKS = 55                # before a corner: time for everybody to take up a place
PENALTY_CLEAR_DEPTH = 17.0       # distance from the goal line the others must keep
PENALTY_SPEED = 24.0             # m/s
PENALTY_XG = 0.76
PENALTY_WIDE_SHARE = 0.25        # of the penalties that do not go in: off target
PENALTY_HELD_SHARE = 0.35        # of the saved penalties: caught


def wall_size(distance: float, offset: float) -> int:
    """Players in the wall for a kick `distance` from the goal, `offset` to the side."""
    if distance > SET_PIECE_RANGE:
        return 0
    central = offset < 0.65 * distance
    if distance < 24.0:
        return 5 if central else 3
    if distance < 29.0:
        return 4 if central else 2
    return 3 if central else 1


def wall_spots(ball: tuple[float, float], goal_x: float, goal_y: float, half_goal: float,
               width: float, height: float) -> list[tuple[float, float]]:
    """Shoulder to shoulder on the line from the ball to the near half of the goal."""
    offset = ball[1] - goal_y
    n = wall_size(math.hypot(goal_x - ball[0], offset), abs(offset))
    aim_y = goal_y + math.copysign(0.5 * half_goal, offset)
    dx, dy = goal_x - ball[0], aim_y - ball[1]
    length = math.hypot(dx, dy)
    if not n or length < 1e-6:
        return []
    ux, uy = dx / length, dy / length
    spots = []
    for i in range(n):
        side = (i - (n - 1) / 2.0) * WALL_SPACING
        x = ball[0] + ux * WALL_DISTANCE - uy * side
        y = ball[1] + uy * WALL_DISTANCE + ux * side
        spots.append((max(0.3, min(width - 0.3, x)), max(0.3, min(height - 0.3, y))))
    return spots


def build_wall(players: dict[str, dict], team: str, spots: list[tuple[float, float]]) -> dict[str, tuple[float, float]]:
    """Send the nearest outfield players of `team` to the wall."""
    wall: dict[str, tuple[float, float]] = {}
    for spot in spots:
        free = [(math.dist(p["position"], spot), pid) for pid, p in players.items()
                if p["team"] == team and p.get("role") != "GK" and pid not in wall
                and not p.get("sent_off", False)]
        if free:
            wall[min(free)[1]] = spot
    return wall


def specialist(players: dict[str, dict], team: str, ball: tuple[float, float]) -> str | None:
    """Best striker of a dead ball among the outfield players who are not too far away."""
    rated = []
    for pid, p in players.items():
        away = math.dist(p["position"], ball)
        if p["team"] != team or p.get("role") == "GK" or p.get("sent_off", False) or away > SPECIALIST_RANGE:
            continue
        rating = p.get("shooting", p["skill"]) + p.get("passing", p["skill"]) + p["skill"]
        rated.append((-rating, away, pid))
    return min(rated)[2] if rated else None


def penalty_plan(goal_chance: float, draw: Any, half_goal: float, crossbar: float) -> dict:
    """Decide how a penalty ends and where the ball goes.

    `draw(name)` returns a number in [0, 1). The result has `outcome` ("goal",
    "saved" or "missed"), `side` (offset from the middle of the goal) and `height`.
    """
    chance = draw("penalty_kick")
    side = 1.0 if draw("penalty_side") < 0.5 else -1.0
    spread, lift = draw("penalty_spread"), draw("penalty_height")
    if chance < goal_chance:
        return {"outcome": "goal", "side": side * half_goal * (0.45 + 0.43 * spread),
                "height": 0.15 + 0.65 * crossbar * lift}
    if draw("penalty_miss") < PENALTY_WIDE_SHARE:
        if lift < 0.5:
            return {"outcome": "missed", "side": side * half_goal * spread, "height": crossbar + 0.4 + lift}
        return {"outcome": "missed", "side": side * (half_goal + 0.4 + 1.2 * spread), "height": 1.5 * lift}
    return {"outcome": "saved", "side": side * half_goal * (0.2 + 0.45 * spread), "height": 0.15 + 1.2 * lift}
