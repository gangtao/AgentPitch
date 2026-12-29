"""Phase 7: what the engine records when something happens to a loose ball."""

from unittest.mock import Mock

import pytest

from src.foundation.action_resolution_engine.engine import ActionResolutionEngine
from src.foundation.simulation_utils import hash_01

FIELD = {"width": 100.0, "height": 60.0, "team_a_goal_x": 0.0, "team_b_goal_x": 100.0,
         "goal_top": 35.0, "goal_bottom": 25.0}


@pytest.fixture
def loose():
    """(engine, snapshot) with the ball in the middle and nobody on it."""
    engine = ActionResolutionEngine(Mock(), Mock(), Mock(), Mock())
    engine.gsm.seed = 42
    engine.gsm.get_last_action_tick.return_value = -10**9
    snap = {"ball": {"position": (50.0, 30.0), "velocity": (0.0, 0.0), "carrier_id": None}, "field": FIELD,
            "players": {"team_a_0": {"player_id": "team_a_0", "team": "team_a", "position": (50.0, 30.0), "role": "FWD"},
                        "team_b_2": {"player_id": "team_b_2", "team": "team_b", "position": (98.0, 30.0), "role": "GK"}}}
    return engine, snap


def test_nothing_happens(loose):
    engine, snap = loose
    assert engine._resolve_phase7(snap, 10) == ({}, {})


def test_pickup(loose):
    engine, snap = loose
    engine._last_ball_action_pid = "team_b_2"
    engine.physics.advance_ball.return_value = {"event": "controlled", "by": "team_a_0"}
    assert engine._resolve_phase7(snap, 10) == ({"team_a_0": {"ball_pickup": "success", "reason": "ok"}}, {})
    engine.gsm.transfer_possession.assert_called_once_with(None, "team_a_0")
    assert engine.gsm.record_action_cooldown.call_args.args[:2] == ("team_a_0", 10)
    assert engine._last_ball_action_pid is None


def test_players_on_cooldown_cannot_play_the_ball(loose):
    engine, snap = loose
    engine.gsm.config.simulation.action_cooldown_ticks = 5
    engine.gsm.cooldown_ticks.return_value = 5
    engine.gsm.get_last_action_tick.side_effect = lambda pid: 8 if pid == "team_a_0" else -10**9
    engine._resolve_phase7(snap, 10)
    assert engine.physics.advance_ball.call_args.args[2] == {"team_a_0"}


def test_a_ball_just_kicked_is_left_alone(loose):
    engine, snap = loose
    engine._ball_just_passed = True
    assert engine._resolve_phase7(snap, 10) == ({}, {})
    engine.physics.advance_ball.assert_not_called()


@pytest.mark.parametrize("distance,saved", [(12.0, True), (None, False)])
def test_only_a_shot_that_is_caught_is_a_save(loose, distance, saved):
    engine, snap = loose
    engine._last_ball_action_pid, engine._last_shot_distance = "team_a_0", distance
    engine.physics.advance_ball.return_value = {"event": "caught", "by": "team_b_2"}
    records, goals = engine._resolve_phase7(snap, 10)
    assert goals == ({"team_b_2": {"goalkeeper_save": "success", "reason": "skill_sufficient",
                                   "saved_from": "team_a_0", "in_hands": True}} if saved else {})
    assert records == ({} if saved else {"team_b_2": {"ball_pickup": "success", "reason": "claimed", "in_hands": True}})


@pytest.mark.parametrize("keeper", [True, False])
def test_goal(loose, keeper):
    engine, snap = loose
    if not keeper:
        del snap["players"]["team_b_2"]
    engine._last_ball_action_pid = "team_a_0"
    engine.physics.advance_ball.return_value = {"event": "goal", "position": (100.0, 30.0), "height": 1.0}
    _, goals = engine._resolve_phase7(snap, 10)
    record = goals["team_b_2" if keeper else "system"]
    assert (record["goal_scored"], record["scored_by"]) == ("team_a", "team_a_0")
    assert record["reason"] == ("skill_insufficient" if keeper else "no_goalkeeper")
    engine.gsm.record_goal.assert_called_once_with("team_a")


class TestGoalkeeperSaveFormula:
    """Test ARE GDD Rule 14a goalkeeper save formula."""

    def setup_method(self):
        """Set up test fixtures."""
        self.mock_gsm = Mock()
        self.engine = ActionResolutionEngine(Mock(), Mock(), Mock(), Mock())
        self.engine.gsm = self.mock_gsm
        self.mock_gsm.seed = 42

        self.snap = {
            "players": {
                "team_b_2": {"player_id": "team_b_2", "team": "team_b", "position": (85.0, 30.0), "position_type": "GK"}
            }
        }

    # AC-F3-01: Save probability formula (post-ADR-0018: 3-state, post-2026-06-08: GK_SAVE_WEIGHT)
    def test_save_probability_formula(self):
        """AC-F3-01 (ADR-0018, 2026-04-22 + spec gk-save-rate-tuning, 2026-06-08):
        F3 now uses eff_save (blended save+skill) weighted by GK_SAVE_WEIGHT.
        Returns (outcome_str, reason). With default gk_caught_share=0.60:
          draw < save_prob * 0.60          → "caught"
          draw < save_prob                 → "blocked" (parry)
          else                             → "missed" (goal)
        """
        from src.foundation.action_resolution_engine.engine import GK_SAVE_WEIGHT

        self.mock_gsm.build_player_state.return_value = {"skill": 15}

        outcome, reason = self.engine._attempt_goalkeeper_save(
            "team_b_2", (90.0, 30.0), (3.0, 0.0), self.snap, 10
        )

        # gk_save falls back to skill=15 → eff_save = (2*15 + 15)/3 = 15
        eff_save = (2.0 * 15 + 15) / 3.0
        save_prob = (GK_SAVE_WEIGHT * eff_save) / (GK_SAVE_WEIGHT * eff_save + 3.0 + 5.0)
        caught_threshold = save_prob * 0.60  # default gk_caught_share
        draw = hash_01(42, 10, "team_b_2", "goalkeeper_save")
        if draw < caught_threshold:
            assert outcome == "caught"
            assert reason == "skill_sufficient"
        elif draw < save_prob:
            assert outcome == "blocked"
            assert reason == "parried"
        else:
            assert outcome == "missed"
            assert reason == "skill_insufficient"

    # AC-F3-02: Deterministic hash_01 usage
    def test_deterministic_hash01_usage(self):
        """AC-F3-02: Same inputs produce same save result due to hash_01."""
        self.mock_gsm.build_player_state.return_value = {"skill": 10}

        result1 = self.engine._attempt_goalkeeper_save(
            "team_b_2", (90.0, 30.0), (2.0, 0.0), self.snap, 5
        )
        result2 = self.engine._attempt_goalkeeper_save(
            "team_b_2", (90.0, 30.0), (2.0, 0.0), self.snap, 5
        )

        assert result1 == result2  # Deterministic

    def test_save_uses_save_attribute_and_weight(self):
        """A keeper's dedicated `save` rating drives the save prob (blended
        with skill, weighted by GK_SAVE_WEIGHT), not generic `skill` alone."""
        from src.foundation.action_resolution_engine.engine import GK_SAVE_WEIGHT

        self.mock_gsm.build_player_state.return_value = {"skill": 10, "save": 18}

        outcome, reason = self.engine._attempt_goalkeeper_save(
            "team_b_2", (90.0, 30.0), (3.0, 0.0), self.snap, 10
        )

        eff_save = (2.0 * 18 + 10) / 3.0  # uses save=18, not skill=10
        save_prob = (GK_SAVE_WEIGHT * eff_save) / (GK_SAVE_WEIGHT * eff_save + 3.0 + 5.0)
        caught_threshold = save_prob * 0.60
        draw = hash_01(42, 10, "team_b_2", "goalkeeper_save")
        if draw < caught_threshold:
            assert outcome == "caught"
        elif draw < save_prob:
            assert outcome == "blocked"
        else:
            assert outcome == "missed"
