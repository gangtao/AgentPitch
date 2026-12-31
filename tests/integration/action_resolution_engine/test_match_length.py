"""Issue #220 — tiredness, injuries and goals follow the length of the match."""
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


def test_scoring_is_easier_the_shorter_the_match(build):  # noqa: F811
    """Fewer chances, as many goals (#319)."""
    ease = {}
    for minutes in (9, 18, 45, 90):
        gsm, are, _ = build()
        _length(gsm, minutes)
        ease[minutes] = are._finishing()
    assert ease[9] > ease[18] > ease[45] > ease[90] > 0.0
    gsm, are, _ = build()
    _length(gsm, 18, reference=0.0)
    assert are._finishing() == 1.0, "switched off: as the physics have it"




def test_a_small_pitch_needs_no_help(build):  # noqa: F811
    """Five a side on 60 m: chances come all the time. Helped like the big pitch, a match ended 10:8."""
    ease = {}
    for length in (60.0, 80.0, 105.0):
        gsm, are, _ = build()
        _length(gsm, 18)
        gsm.state.field["team_a_goal_x"], gsm.state.field["team_b_goal_x"] = 0.0, length
        ease[length] = are._finishing()
    assert ease[60.0] == 1.0 < ease[80.0] < ease[105.0]


def test_how_long_a_taker_may_wait_for_his_men(build):  # noqa: F811
    """Until they are there and somebody is free: longer than at a kick-off, where all are in place, and longer in a longer match, as in reality."""
    may = {}
    for minutes in (18, 90):
        gsm, are, _ = build(reference_minutes=18.0)
        _length(gsm, minutes)
        for kind in ("kick_off", "goal_kick", "corner_kick", "throw_in", "free_kick"):
            are._restart = {"type": kind, "team": "team_a", "spot": (50.0, 30.0)}
            may[minutes, kind] = are._restart_auto_kick_ticks()
    assert may[18, "kick_off"] == 20 < min(may[18, kind] for kind in ("goal_kick", "corner_kick", "throw_in", "free_kick"))
    assert may[90, "throw_in"] == 5 * may[18, "throw_in"]
    are._restart["type"], quiet = "throw_in", []
    for x in (10.0, 50.0):
        are._restart["spot"] = (x, 0.0)
        quiet.append(are._restart_auto_kick_ticks())
    assert quiet[0] < quiet[1], "far from both goals nobody is in a hurry"
