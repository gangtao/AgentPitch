"""Engine-level defensive shape (issue #30, findings 1 and 7).

Positioning is owned by generated `decide()` code, and its defensive quality
varies wildly between teams: back lines were routinely caught on the wrong side
of the ball. When a team is out of possession this module bends the movement of
players who are too far up the pitch back toward their own goal. It acts on the
x-axis only, scales with how far out of position the player is, and never
touches the player closest to the ball, so pressing and lateral decisions stay
with the strategy.
"""

from __future__ import annotations

from src.foundation.action import Hold, Move

# How far ahead of the ball (measured from the own goal) each role may stay
# while defending. Negative = must be goal-side of the ball by that margin.
ROLE_LINE_OFFSET: dict[str, float] = {"DEF": -6.0, "MID": 4.0, "FWD": 22.0}

# Defenders are never pulled closer than this to their own goal line.
MIN_LINE_DEPTH = 6.0

# Being this many units beyond the line applies the full correction.
FULL_CORRECTION_EXCESS = 10.0

# Ticks of ball travel toward the own goal the line reacts to in advance.
ANTICIPATION_TICKS = 6.0

# Players this close to the ball are contesting it — leave them alone.
ENGAGED_RADIUS = 4.0


# A keeper without the ball may not stray further than this from the goal line,
# whichever team has possession (one keeper was measured 55 u out).
KEEPER_MAX_DEPTH = 20.0


# Keeper angle (issue #41): applies to a keeper this close to the goal line…
KEEPER_LINE_DEPTH = 12.0
# …while the ball is at least this far from them…
KEEPER_FREE_RADIUS = 12.0
# …and lets them deviate this much from the ideal spot.
KEEPER_ANGLE_TOLERANCE = 0.8
# He never leaves the goal for an angle: at most this far from its centre.
KEEPER_WIDEST = 2.8
# With the ball further out than this a cross is coming, not a shot: anywhere
# between the near post and the centre is fine.
CROSS_WIDTH = 16.0


def _dist(a, b) -> float:
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def corrected_actions(
    actions: dict,
    players: dict[str, dict],
    ball_pos: tuple[float, float],
    team: str,
    own_goal_x: float,
    strength: float,
    ball_velocity: tuple[float, float] = (0.0, 0.0),
) -> dict[str, Move]:
    """Return replacement Move actions for `team`'s out-of-position players.

    Args:
        actions: validated actions of every player this tick.
        players: snapshot players (position / role / team).
        ball_pos: current ball position.
        team: the team WITHOUT the ball.
        own_goal_x: x of the goal `team` currently defends.
        strength: 0..1 cap on how much of the motion the engine may take over.
        ball_velocity: current ball velocity; a ball travelling toward the own
            goal moves the line back before it arrives.
    """
    if strength <= 0.0:
        return {}
    squad = {pid: p for pid, p in players.items()
             if p.get("team") == team and p.get("role") in ROLE_LINE_OFFSET}
    if not squad:
        return {}

    presser = min(sorted(squad), key=lambda pid: _dist(squad[pid]["position"], ball_pos))
    ball_depth = abs(ball_pos[0] - own_goal_x)
    approach = ball_velocity[0] * (1.0 if own_goal_x > ball_pos[0] else -1.0)
    line_depth = ball_depth - max(0.0, approach) * ANTICIPATION_TICKS
    fixed: dict[str, Move] = {}

    for pid, p in squad.items():
        action = actions.get(pid)
        if pid == presser or not isinstance(action, (Move, Hold)):
            continue
        pos = p["position"]
        if _dist(pos, ball_pos) < ENGAGED_RADIUS:
            continue
        line = max(MIN_LINE_DEPTH, line_depth + ROLE_LINE_OFFSET[p["role"]])
        excess = abs(pos[0] - own_goal_x) - line
        if excess <= 0.0:
            continue

        w = strength * min(1.0, excess / FULL_CORRECTION_EXCESS)
        toward_goal = 1.0 if own_goal_x > pos[0] else -1.0
        vx = vy = 0.0
        if isinstance(action, Move):
            mag = (action.dx ** 2 + action.dy ** 2) ** 0.5
            if mag > 1e-9:
                vx = action.dx / mag * action.speed
                vy = action.dy / mag * action.speed
        vx = (1.0 - w) * vx + w * toward_goal
        vy = (1.0 - w) * vy
        speed = min(1.0, (vx * vx + vy * vy) ** 0.5)
        if speed < 1e-6:
            continue
        fixed[pid] = Move(dx=vx, dy=vy, speed=speed)
    return fixed


def keeper_recall(actions: dict, players: dict[str, dict],
                  goal_x: dict[str, float]) -> dict[str, Move]:
    """Send any keeper who left the area without the ball back to the goal."""
    recalled: dict[str, Move] = {}
    for pid, p in players.items():
        own_goal_x = goal_x.get(p.get("team"))
        if (p.get("role") != "GK" or p.get("has_ball") or own_goal_x is None
                or not isinstance(actions.get(pid), (Move, Hold))):
            continue
        offset = own_goal_x - p["position"][0]
        if abs(offset) > KEEPER_MAX_DEPTH:
            recalled[pid] = Move(dx=offset, dy=0.0, speed=1.0)
    return recalled


def keeper_angle(actions: dict, players: dict[str, dict], goal_x: dict[str, float],
                 goal_center_y: float, ball_pos: tuple[float, float],
                 unit_per_speed: float) -> dict[str, Move | Hold]:
    """Keep each keeper near the line from the ball to the centre of the goal.

    Only the y-coordinate is corrected; how far to come out stays the
    strategy's choice. `unit_per_speed` is the distance one speed point covers
    per tick at full speed.
    """
    fixed: dict[str, Move | Hold] = {}
    for pid, p in players.items():
        own_goal_x = goal_x.get(p.get("team"))
        action = actions.get(pid)
        if (p.get("role") != "GK" or p.get("has_ball") or own_goal_x is None
                or not isinstance(action, (Move, Hold))):
            continue
        x, y = p["position"]
        depth = abs(x - own_goal_x)
        ball_depth = abs(ball_pos[0] - own_goal_x)
        wide = abs(ball_pos[1] - goal_center_y) > CROSS_WIDTH
        if (depth > KEEPER_LINE_DEPTH or ball_depth <= depth and not wide
                or _dist((x, y), ball_pos) < KEEPER_FREE_RADIUS):
            continue
        offset = (ball_pos[1] - goal_center_y) * depth / max(ball_depth, 0.1)
        offset = max(-KEEPER_WIDEST, min(KEEPER_WIDEST, offset))
        spots = [goal_center_y + offset]
        if wide:
            spots.append(goal_center_y)
        reach = p["speed"] * unit_per_speed
        dx = dy = 0.0
        if isinstance(action, Move):
            mag = (action.dx ** 2 + action.dy ** 2) ** 0.5
            if mag > 1e-9:
                dx = action.dx / mag * action.speed * reach
                dy = action.dy / mag * action.speed * reach
        wanted = max(min(spots) - KEEPER_ANGLE_TOLERANCE,
                     min(max(spots) + KEEPER_ANGLE_TOLERANCE, y + dy))
        if abs(wanted - (y + dy)) < 1e-6:
            continue
        dy = wanted - y
        step = (dx * dx + dy * dy) ** 0.5
        fixed[pid] = Move(dx=dx, dy=dy, speed=min(1.0, step / reach)) if step > 1e-6 else Hold()
    return fixed
