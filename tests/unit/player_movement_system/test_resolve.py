from __future__ import annotations

import pytest
from src.core.player_movement_system import (
    resolve_movement,
    FIELD_WIDTH,
    FIELD_HEIGHT,
    DRIBBLE_RANGE
)


def test_return_type():
    """AC-6 (Return type — AC-PMS-15): returns tuple of (tuple[float, float], str | None)."""
    player_state = {
        "position": (50.0, 30.0),
        "formation_position": (50.0, 30.0),
        "speed": 10,
        "discipline": 10,
        "has_ball": False,
        "team": "team_a",
    }
    action = {"type": "hold"}
    game_state_snapshot = {"players": {}}

    result = resolve_movement("team_a_0", action, player_state, game_state_snapshot)

    # Verify return type structure
    assert isinstance(result, tuple)
    assert len(result) == 2

    final_pos, dribble_target = result
    assert isinstance(final_pos, tuple)
    assert len(final_pos) == 2
    assert isinstance(final_pos[0], float)
    assert isinstance(final_pos[1], float)
    assert dribble_target is None or isinstance(dribble_target, str)


def test_determinism():
    """AC-7 (Determinism — AC-PMS-17): identical inputs → identical outputs."""
    player_state = {
        "position": (50.0, 30.0),
        "formation_position": (40.0, 25.0),
        "speed": 10,
        "discipline": 15,
        "has_ball": True,
        "team": "team_a",
    }
    action = {"type": "move", "dx": 1, "dy": 1, "speed": 0.5}
    game_state_snapshot = {
        "players": {
            "team_b_0": {"position": (60.0, 35.0), "team": "team_b"}
        }
    }

    result_1 = resolve_movement("team_a_0", action, player_state, game_state_snapshot)
    result_2 = resolve_movement("team_a_0", action, player_state, game_state_snapshot)

    assert result_1 == result_2


def test_compute_all_then_commit():
    """AC-8 (Compute-all-then-commit — AC-PMS-16): A's result unaffected by subsequent snapshot mutation."""
    player_state = {
        "position": (50.0, 30.0),
        "formation_position": (50.0, 30.0),
        "speed": 10,
        "discipline": 10,
        "has_ball": False,
        "team": "team_a",
    }
    action = {"type": "move", "dx": 1, "dy": 0, "speed": 0.5}
    game_state_snapshot = {
        "players": {
            "team_a_0": {"position": (50.0, 30.0), "team": "team_a"},
            "team_a_1": {"position": (40.0, 30.0), "team": "team_a"},
        }
    }

    # Player A's resolve_movement call
    result_a = resolve_movement("team_a_0", action, player_state, game_state_snapshot)

    # Simulate commit phase: mutate snapshot's player B position
    game_state_snapshot["players"]["team_a_1"]["position"] = (45.0, 35.0)

    # Per ADR-0014: move_dist = 0.5 * 10 * 0.05 = 0.25, move_result = (50.25, 30)
    # Per ADR-0013 amendment: speed_ratio=0.5 == ACTIVE_SPEED_THRESHOLD,
    # counts as active intent → snap bypassed. final_pos = move_result.
    assert abs(result_a[0][0] - 50.25) < 1e-10
    assert abs(result_a[0][1] - 30.0) < 1e-10


def test_pure_function_no_mutation():
    """AC-11 (Pure function — no input mutation): inputs unchanged after call."""
    original_action = {"type": "move", "dx": 1, "dy": 0, "speed": 0.5}
    original_player_state = {
        "position": (50.0, 30.0),
        "formation_position": (40.0, 25.0),
        "speed": 10,
        "discipline": 10,
        "has_ball": False,
        "team": "team_a",
    }
    original_snapshot = {
        "players": {
            "team_b_0": {"position": (60.0, 35.0), "team": "team_b"}
        }
    }

    # Make copies to verify no mutation
    action = original_action.copy()
    player_state = original_player_state.copy()
    game_state_snapshot = {
        "players": {k: v.copy() for k, v in original_snapshot["players"].items()}
    }

    resolve_movement("team_a_0", action, player_state, game_state_snapshot)

    # Verify no mutation occurred
    assert action == original_action
    assert player_state == original_player_state
    assert game_state_snapshot == original_snapshot


def test_compose_with_movement_formula():
    """AC-12 (Compose with movement formula — round-trip): integration test of movement + snap.

    Per ADR-0013: discipline=10 → snap_force=0.10 (was 0.50).
    """
    player_state = {
        "position": (50.0, 30.0),
        "formation_position": (50.0, 30.0),
        "speed": 10,
        "discipline": 10,  # snap_force = 0.10 per ADR-0013
        "has_ball": False,
        "team": "team_a",
    }
    action = {"type": "move", "dx": 1, "dy": 0, "speed": 1.0}
    game_state_snapshot = {"players": {}}

    final_pos, dribble_target = resolve_movement("team_a_0", action, player_state, game_state_snapshot)

    # Per ADR-0014: move_dist = 1.0 * 10 * 0.05 = 0.5, move_result = (50.5, 30)
    # Per ADR-0013 amendment: active Move (speed=1.0 >= 0.5) bypasses snap.
    assert abs(final_pos[0] - 50.5) < 1e-10
    assert abs(final_pos[1] - 30.0) < 1e-10
    assert dribble_target is None


def test_compose_with_dribble():
    """AC-13 (Compose with dribble — round-trip): ball carrier triggers dribble within range.

    Per ADR-0013 amendment (2026-04-22): has_ball=True bypasses snap.
    Carrier moves to exactly move_result position with no anchor pull.
    """
    player_state = {
        "position": (30.0, 30.0),
        "formation_position": (30.0, 30.0),
        "speed": 20,  # max speed → 1.0 unit/tick at full ratio
        "discipline": 1,  # snap_force=0.01 — irrelevant for carrier
        "has_ball": True,
        "team": "team_a",
    }
    action = {"type": "move", "dx": 1, "dy": 0, "speed": 1.0}

    # Opponent within DRIBBLE_RANGE=1.5 of carrier's final position
    game_state_snapshot = {
        "players": {
            "team_b_0": {"position": (32.0, 30.0), "team": "team_b"}
        }
    }

    final_pos, dribble_target = resolve_movement("team_a_0", action, player_state, game_state_snapshot)

    # Per ADR-0014: move_dist = 1.0 * 20 * 0.05 = 1.0
    # Carrier bypasses snap → final_pos = move_result = (31, 30)
    # Distance from (31, 30) to opponent (32, 30) = 1.0 < DRIBBLE_RANGE=1.5
    assert dribble_target == "team_b_0"
    assert abs(final_pos[0] - 31.0) < 0.01
