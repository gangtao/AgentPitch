"""In-match injuries (issue #102).

Pure functions: when a player gets hurt, how badly, and how much it costs.
Every roll goes through hash_01, so a seed always produces the same injuries.

Severities, mildest first:
    knock — transient, wears off completely after a while
    minor — lasts for the rest of the match, the player can go on
    major — play is stopped; the player must be replaced or leave the pitch

Robustness is derived from the existing `stamina` rating rather than a new
attribute, and tired players are hurt more easily.
"""

from __future__ import annotations

from typing import Any

from src.foundation.simulation_utils import hash_01

NONE, KNOCK, MINOR, MAJOR = "none", "knock", "minor", "major"
SEVERITY_ORDER = {NONE: 0, KNOCK: 1, MINOR: 2, MAJOR: 3}

# How much more dangerous a challenge is than an ordinary fair one.
CHALLENGE_FORCE = {
    "controlled": 1.0, "blocked": 1.0, "failed": 1.0,
    "careless": 2.0, "reckless": 4.0, "excessive_force": 8.0,
}
# Only a run at or above this speed ratio can cause a non-contact injury.
SPRINT_SPEED = 0.8
# An exhausted player is this much more likely to get hurt than a fresh one.
FATIGUE_WEIGHT = 1.5


def vulnerability(player: dict[str, Any], health_max: float) -> float:
    """Risk multiplier: 1.0 for a fresh player with stamina 10."""
    robustness = 1.5 - player.get("stamina", 10) / 20.0
    health = player.get("current_health", health_max) / max(1e-6, health_max)
    return robustness * (1.0 + FATIGUE_WEIGHT * (1.0 - health))


def roll_injury(probability: float, seed: int, tick: int, player_id: str, cause: str,
                minor_share: float, major_share: float,
                position: tuple[float, float] = (0.0, 0.0)) -> str:
    """Return the severity of this incident, NONE most of the time.

    `position` salts the draw. Sprinting players are rolled every tick, so
    without it two fixtures played with the same seed would injure the same
    slot at the same tick.
    """
    salt = f"{position[0]:.3f},{position[1]:.3f}"
    if hash_01(seed, tick, player_id, f"injury_{cause}", salt) >= probability:
        return NONE
    draw = hash_01(seed, tick, player_id, "injury_severity", salt)
    if draw < major_share:
        return MAJOR
    if draw < major_share + minor_share:
        return MINOR
    return KNOCK


def performance_factor(player: dict[str, Any], knock: float, minor: float, major: float) -> float:
    """Single multiplier applied to everything the player does."""
    return {KNOCK: knock, MINOR: minor, MAJOR: major}.get(player.get("injury_severity"), 1.0)
