"""Issue #135 — the better player must gain from being better."""
from unittest.mock import Mock

import pytest

from src.foundation.action_resolution_engine.engine import ActionResolutionEngine
from src.foundation.config_models import SimulationConfig


@pytest.fixture
def engine():
    gsm = Mock()
    gsm.config.simulation = SimulationConfig()
    return ActionResolutionEngine(gsm=gsm, pms=Mock(), bps=Mock(), sandbox=Mock(), fallback_handler=Mock())


def _snap(passer_skill=14, opponent=(90.0, 50.0)):
    passer = {"player_id": "team_a_1", "team": "team_a", "position": (20.0, 30.0), "skill": passer_skill}
    return passer, {"players": {"team_a_1": passer, "team_b_1": {"team": "team_b", "position": opponent}}}


class TestDuel:
    def test_equal_ratings_are_even(self, engine):
        assert engine._duel(12, 12) == pytest.approx(0.5)

    def test_quality_counts_for_more_than_a_plain_ratio(self, engine):
        assert engine._duel(18, 14) == pytest.approx(0.652, abs=0.005)
        engine.gsm.config.simulation = SimulationConfig(duel_contrast=1.0)
        assert engine._duel(18, 14) == pytest.approx(18 / 32)

    def test_chances_add_up_to_one(self, engine):
        assert engine._duel(5, 17) + engine._duel(17, 5) == pytest.approx(1.0)


def test_technique_protects_the_ball(engine):
    playmaker = {"strength": 10, "dribbling": 18, "skill": 19}
    stopper = {"strength": 18, "dribbling": 8, "skill": 11}
    assert engine._ball_security(playmaker) > engine._ball_security(stopper)
    assert engine._ball_security({"strength": 12}) == 12


class TestPassError:
    def test_grows_with_distance(self, engine):
        passer, snap = _snap()
        short, medium, long = (engine._pass_error_scale(passer, snap, (20.0 + d, 30.0)) for d in (8, 25, 45))
        assert short < 0.4
        assert medium == pytest.approx(1.0)
        assert 1.0 < long <= 1.6

    def test_grows_when_an_opponent_is_close(self, engine):
        free = engine._pass_error_scale(*_snap(), (45.0, 30.0))
        pressed = engine._pass_error_scale(*_snap(opponent=(21.0, 30.0)), (45.0, 30.0))
        assert pressed > 1.3 * free

    def test_skill_resists_pressure(self, engine):
        clumsy, calm = (engine._pass_error_scale(*_snap(skill, (21.0, 30.0)), (45.0, 30.0)) for skill in (8, 19))
        assert calm < clumsy
