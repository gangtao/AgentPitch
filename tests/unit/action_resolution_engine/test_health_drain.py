"""
Tests for the per-tick health drain / recovery system (added 2026-04-23).

Verifies:
- _health_factor formula
- running costs condition, sprints most of all, and stamina decides how much
"""

from __future__ import annotations
from unittest.mock import MagicMock

from src.foundation.action_resolution_engine.engine import ActionResolutionEngine


def _engine_with_sim(health_max=100.0, drain_factor=1.0, health_floor=0.6):
    gsm = MagicMock()
    pms = MagicMock()
    sandbox = MagicMock()
    fallback_handler = MagicMock()
    gsm.seed = 42
    sim = MagicMock()
    sim.health_max = health_max
    sim.health_drain_factor = drain_factor
    sim.health_floor = health_floor
    gsm.config = MagicMock()
    gsm.config.simulation = sim
    return ActionResolutionEngine(gsm=gsm, pms=pms,
                                  sandbox=sandbox,
                                  fallback_handler=fallback_handler)


# -----------------------------------------------------------------------------
# health_factor formula
# -----------------------------------------------------------------------------


def test_health_factor_full_health_is_one():
    eng = _engine_with_sim()
    assert abs(eng._health_factor({"current_health": 100.0}) - 1.0) < 1e-9


def test_health_factor_at_zero_equals_floor():
    eng = _engine_with_sim(health_floor=0.6)
    assert abs(eng._health_factor({"current_health": 0.0}) - 0.6) < 1e-9


def test_health_factor_half_health_is_eighty_pct():
    eng = _engine_with_sim(health_floor=0.6)
    assert abs(eng._health_factor({"current_health": 50.0}) - 0.8) < 1e-9


def test_health_factor_missing_health_falls_back_to_one():
    """Defensive: when player_state has no current_health (mock-based
    older tests), the multiplier is a no-op."""
    eng = _engine_with_sim()
    assert eng._health_factor({}) == 1.0


# -----------------------------------------------------------------------------
# Running makes tired
# -----------------------------------------------------------------------------


def _cost(speed, stamina=14, **sim):
    """Condition lost in a tick at `speed` (m/s)."""
    engine = _engine_with_sim(**sim)
    lost = []
    engine.gsm.adjust_health.side_effect = lambda pid, delta: lost.append(-delta)
    engine._apply_health_drain({"players": {"team_a_0": {"stamina": stamina, "velocity": (0.1 * speed, 0.0)}}}, tick=1)
    return lost[0]


def test_sprinting_costs_more_than_jogging_and_nothing_is_free():
    assert _cost(9.0) > 3 * _cost(3.0) > 3 * _cost(0.0) > 0


def test_stamina_decides_how_much_a_player_feels_it():
    assert _cost(5.0, stamina=20) < 0.5 * _cost(5.0, stamina=14) < 0.35 * _cost(5.0, stamina=6)


def test_the_setting_scales_it():
    assert abs(_cost(5.0, drain_factor=2.0) - 2 * _cost(5.0)) < 1e-9
    assert _cost(5.0, drain_factor=0.0) == 0


def test_a_player_without_a_velocity_is_left_alone():
    engine = _engine_with_sim()
    engine._apply_health_drain({"players": {"team_a_0": {"stamina": 10}}}, tick=1)
    engine.gsm.adjust_health.assert_not_called()
