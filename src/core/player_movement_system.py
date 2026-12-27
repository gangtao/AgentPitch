# src/core/player_movement_system.py

from __future__ import annotations
import math

# Field constants (defaults; loaded from config in production)
FIELD_WIDTH = 100.0
FIELD_HEIGHT = 60.0

# Numerical safety threshold for near-zero direction vectors (EC-PMS-01)
_DIRECTION_EPSILON = 1e-6

# Real-world speed calibration (per ADR-0014, 2026-04-22).
# Field is interpreted as 100m wide. At tick_rate=10/s, max player speed
# (attribute=20) maps to 10 m/s = 1 unit/tick (Olympic-sprinter range).
# Formula: move_dist_per_tick = speed_ratio * player_speed * MOVE_UNIT_PER_TICK.
# Assumes tick_rate=10. If ever made variable, this should become tick_rate-aware.
MOVE_UNIT_PER_TICK = 0.05


def compute_move_result(
    current_pos: tuple[float, float],
    action: dict,
    player_speed: int,
    field_width: float = FIELD_WIDTH,
    field_height: float = FIELD_HEIGHT,
) -> tuple[float, float]:
    """Where a player is after this tick's move.

    Implements GDD Formula 1: move_dist = clamp(speed_ratio, 0, 1) * player.speed,
    move_result = current_pos + normalize(dx, dy) * move_dist, clamped to field bounds.

    Args:
        current_pos: player's current (x, y) position.
        action: action dict with at least "type" ("move" or "hold"). For "move",
                also contains "dx", "dy" (direction vector), "speed" (speed ratio 0-1).
        player_speed: player's speed attribute (1-20).
        field_width / field_height: pitch dimensions for boundary clamp.

    Returns:
        move_result tuple (x, y) — within field bounds.
    """
    # Hold() pass-through (Rule 5)
    if action.get("type") != "move":
        return current_pos

    dx = action.get("dx", 0.0)
    dy = action.get("dy", 0.0)
    speed_ratio = action.get("speed", 0.0)

    # EC-PMS-01: near-zero direction vector → no movement
    magnitude = math.sqrt(dx * dx + dy * dy)
    if magnitude < _DIRECTION_EPSILON:
        return current_pos

    # AC-PMS-02: clamp speed_ratio to [0, 1] as internal safety net
    clamped_ratio = max(0.0, min(1.0, speed_ratio))

    # Formula 1 (per ADR-0014): move_dist = clamp(speed_ratio, 0, 1) * player.speed * MOVE_UNIT_PER_TICK
    # MOVE_UNIT_PER_TICK = 0.05 calibrates so that at tick_rate=10, max speed=20
    # → 1 unit/tick → 10 m/s (real Olympic-sprinter top speed).
    move_dist = clamped_ratio * player_speed * MOVE_UNIT_PER_TICK

    # Normalize direction
    nx = dx / magnitude
    ny = dy / magnitude

    # Apply movement
    new_x = current_pos[0] + nx * move_dist
    new_y = current_pos[1] + ny * move_dist

    # AC-PMS-03: post-movement boundary clamp (functional)
    clamped_x = max(0.0, min(field_width, new_x))
    clamped_y = max(0.0, min(field_height, new_y))

    return (clamped_x, clamped_y)


# Tuning knob (default; loaded from config in production)
DRIBBLE_RANGE = 1.5
_DRIBBLE_RANGE_SQ = DRIBBLE_RANGE * DRIBBLE_RANGE  # squared, recomputed per module load


def detect_dribble_target(
    final_pos: tuple[float, float],
    player_state: dict,
    action: dict,
    game_state_snapshot: dict,
    dribble_range: float = DRIBBLE_RANGE,
) -> str | None:
    """Detect dribble contest eligibility — return target opponent's player_id or None.

    Implements GDD Formula 4: contest fires iff
    (action.type == "move") AND (player_state["has_ball"]) AND
    (at least one opponent within DRIBBLE_RANGE of final_pos).

    Tie-break (EC-PMS-08): ascending lexicographic player_id (ADR-0004).
    Distance comparison: squared Euclidean — no sqrt.

    Args:
        final_pos: where the ball carrier is after his move.
        player_state: includes "has_ball" and "team".
        action: action dict; only "move" actions can trigger contests.
        game_state_snapshot: includes "players" dict with all 10 player positions/teams.
        dribble_range: contest radius (default DRIBBLE_RANGE=1.5).

    Returns:
        Opponent player_id with minimum squared distance, or None if no contest.
    """
    # Condition 1: action was Move (not Hold)
    if action.get("type") != "move":
        return None

    # Condition 2: player has the ball
    if not player_state.get("has_ball"):
        return None

    # Condition 3: at least one opponent within DRIBBLE_RANGE
    own_team = player_state.get("team")
    range_sq = dribble_range * dribble_range

    candidates = []  # list of (squared_distance, opponent_player_id)
    for opp_pid, opp_state in game_state_snapshot.get("players", {}).items():
        if opp_state.get("team") == own_team:
            continue  # skip same-team players
        opp_pos = opp_state.get("position")
        if opp_pos is None:
            continue
        dx = opp_pos[0] - final_pos[0]
        dy = opp_pos[1] - final_pos[1]
        dist_sq = dx * dx + dy * dy
        if dist_sq < range_sq:
            candidates.append((dist_sq, opp_pid))

    if not candidates:
        return None

    # Sort by (squared_distance, player_id) — lexicographic player_id tie-break (EC-PMS-08)
    candidates.sort(key=lambda c: (c[0], c[1]))
    return candidates[0][1]


def resolve_movement(
    player_id: str,
    action: dict,
    player_state: dict,
    game_state_snapshot: dict,
    field_width: float = FIELD_WIDTH,
    field_height: float = FIELD_HEIGHT,
    dribble_range: float = DRIBBLE_RANGE,
) -> tuple[tuple[float, float], str | None]:
    """Public PMS entry point. Movement, then dribble detection.

    Per ADR-0009 compute-all-then-commit: this function reads from the snapshot
    and returns positions; ARE commits via gsm.apply_move() after collecting all
    10 players' results.

    Args:
        player_id: the acting player's id (for documentation; not used in computation
                   except as input to dribble detection's tie-break).
        action: the validated action dict.
        player_state: dict with "position", "speed", "has_ball", "team".
        game_state_snapshot: dict with "players" subdict (all 10 players' positions/teams).
        field_width / field_height / dribble_range: tuning knobs (defaults from module).

    Returns:
        (final_pos, dribble_target) per GDD Rule 7.

    Determinism: pure function — same inputs always produce same output.
    """
    final_pos = compute_move_result(
        player_state["position"], action, player_state["speed"], field_width, field_height
    )
    dribble_target = detect_dribble_target(
        final_pos, player_state, action, game_state_snapshot, dribble_range
    )

    return (final_pos, dribble_target)
