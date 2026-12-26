"""Issue #220 — tiredness, injuries and fouls follow the length of the match."""
import pytest

from src.foundation.action import Move
from tests.integration.action_resolution_engine.test_physics_3d import build  # noqa: F401


def _length(gsm, minutes, reference=18.0):
    gsm.config = gsm.config.model_copy(update={
        "match": gsm.config.match.model_copy(update={"duration_minutes": minutes}),
        "simulation": gsm.config.simulation.model_copy(update={"reference_minutes": reference})})


@pytest.mark.parametrize("minutes, reference, scale", [
    (18, 18.0, 1.0), (45, 18.0, 0.4), (9, 18.0, 2.0), (3, 18.0, 2.0), (45, 0.0, 1.0)])
def test_scale(build, minutes, reference, scale):  # noqa: F811
    gsm, are, _ = build()
    _length(gsm, minutes, reference)
    assert are._match_scale() == pytest.approx(scale)


def test_players_tire_more_slowly_in_a_longer_match(build):  # noqa: F811
    lost = {}
    for minutes in (18, 36):
        gsm, are, sandbox = build()
        _length(gsm, minutes)
        before = gsm.state.players["team_a_4"]["current_health"]
        for tick in range(1, 40):
            sandbox.actions["team_a_4"] = Move(1.0, 0.0, 1.0)
            are.resolve_tick(tick, [])
        lost[minutes] = before - gsm.state.players["team_a_4"]["current_health"]
    assert lost[18] > 0 and lost[36] == pytest.approx(lost[18] / 2, rel=0.1)


def test_fouls_get_rarer_per_minute_but_not_more_frequent_in_short_matches(build):  # noqa: F811
    chance = {}
    for minutes in (5, 18, 45):
        gsm, are, _ = build()
        _length(gsm, minutes)
        chance[minutes] = are._foul_probability(0.3, "team_b_3", "team_b", (50.0, 30.0), gsm.build_tick_snapshot())
    assert chance[5] == chance[18] > chance[45] > 0.4 * chance[18]
