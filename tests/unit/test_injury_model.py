"""Issue #102 — injury model (pure functions) and GSM state transitions."""

from types import SimpleNamespace

import pytest

from src.core.game_state_manager import GameStateManager
from src.core.injury_model import performance_factor, roll_injury, vulnerability
from src.core.substitution_manager import SubstitutionManager
from tests.unit.test_substitution_manager import TOTAL, _bench, _ons, _squad

FACTORS = (0.9, 0.75, 0.45)


def _roll(p, tick, pid="team_a_1", seed=1, position=(1.0, 2.0)):
    return roll_injury(p, seed, tick, pid, "strain", 0.27, 0.10, position)


def test_probability_bounds():
    assert all(_roll(0.0, t) == "none" for t in range(200))
    assert all(_roll(1.0, t) != "none" for t in range(200))


def test_severity_split_matches_the_shares():
    rolls = [_roll(1.0, t) for t in range(5000)]
    assert rolls.count("major") / 5000 == pytest.approx(0.10, abs=0.02)
    assert rolls.count("minor") / 5000 == pytest.approx(0.27, abs=0.02)


def test_deterministic_but_specific_to_the_fixture():
    here = [_roll(0.05, t) for t in range(2000)]
    assert here == [_roll(0.05, t) for t in range(2000)]
    assert here != [_roll(0.05, t, position=(3.0, 2.0)) for t in range(2000)]


def test_tired_and_fragile_players_are_more_vulnerable():
    fresh = vulnerability({"stamina": 10, "current_health": 100.0}, 100.0)
    assert fresh == pytest.approx(1.0)
    assert vulnerability({"stamina": 10, "current_health": 20.0}, 100.0) > fresh
    assert vulnerability({"stamina": 3, "current_health": 100.0}, 100.0) > fresh
    assert vulnerability({"stamina": 20, "current_health": 100.0}, 100.0) < fresh


def test_performance_factor_gets_worse_with_severity():
    values = [performance_factor({"injury_severity": s}, *FACTORS)
              for s in ("none", "knock", "minor", "major")]
    assert values == [1.0, 0.9, 0.75, 0.45]
    assert performance_factor({}, *FACTORS) == 1.0


class TestStateTransitions:
    @pytest.fixture
    def gsm(self):
        g = GameStateManager.__new__(GameStateManager)
        g.state = SimpleNamespace(
            players={"p": {"team": "team_a", "injury_severity": "none", "injury_until": None,
                           "sent_off": False, "has_ball": True}},
            ball={"carrier_id": "p", "possession": "team_a"})
        return g

    def test_knock_recovers_after_its_duration(self, gsm):
        assert gsm.injure("p", "knock", tick=10, knock_ticks=5)
        gsm.recover_knocks(14)
        assert gsm.state.players["p"]["injury_severity"] == "knock"
        gsm.recover_knocks(15)
        assert gsm.state.players["p"]["injury_severity"] == "none"

    def test_minor_does_not_recover(self, gsm):
        gsm.injure("p", "minor", tick=10, knock_ticks=5)
        gsm.recover_knocks(10_000)
        assert gsm.state.players["p"]["injury_severity"] == "minor"

    def test_injuries_only_get_worse(self, gsm):
        gsm.injure("p", "minor", 10, 5)
        assert gsm.injure("p", "knock", 11, 5) is False
        assert gsm.injure("p", "major", 12, 5) is True
        assert gsm.state.players["p"]["injury_severity"] == "major"

    def test_withdrawal_drops_the_ball_and_leaves_the_pitch(self, gsm):
        gsm.withdraw("p")
        assert gsm.state.players["p"]["sent_off"] is True
        assert gsm.state.ball["carrier_id"] is None


class TestSubstitutionPriority:
    def _decide(self, bench, tick=100, **injuries):
        squad = _squad(team_a_4=5.0)
        for pid, severity in injuries.items():
            squad[pid]["injury_severity"] = severity
        sim = SimpleNamespace(max_substitutions=5, substitution_windows=3,
                              extra_time_extra_substitution=True, sub_health_threshold=50.0)
        m = SubstitutionManager({"team_a": bench}, sim, TOTAL, 100.0, 0.6)
        return _ons(m.decide(squad, tick, "s1"))

    def test_injured_players_come_off_even_early(self):
        assert self._decide(_bench(["DEF"]), team_a_1="minor") == [
            ("team_a_1", "team_a_5", "injury")]

    def test_worst_injury_gets_the_last_substitute(self):
        assert self._decide(_bench(["DEF"]), team_a_1="minor", team_a_2="major") == [
            ("team_a_2", "team_a_5", "injury")]

    def test_injury_outranks_fatigue(self):
        assert self._decide(_bench(["DEF"]), tick=700, team_a_1="minor")[0][2] == "injury"

    def test_knocks_are_played_through(self):
        assert self._decide(_bench(["DEF"]), team_a_1="knock") == []
