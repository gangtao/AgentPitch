"""A shot is blocked by who gets there in time, not by everybody near its way."""
from src.foundation.action import Shoot
from tests.integration.action_resolution_engine.test_physics_3d import _kick, _place, build  # noqa: F401


def _blocks(build, ahead: float, aside: float, matches: int = 40) -> int:  # noqa: F811
    """How many shots a defender stops who stands so far ahead of the shooter and beside the line of the shot."""
    found = 0
    for seed in range(matches):
        gsm, are, sandbox = build(seed=seed)
        _place(gsm, team_a_4=(80.0, 30.0), team_b_2=(80.0 + ahead, 30.0 + aside))
        _, records = _kick(gsm, are, sandbox, "team_a_4", Shoot(angle=0.0, power=17, height=0.4), ticks=6)
        found += "shot_deflection" in str(records)
    return found


def test_a_shot_is_past_a_man_beside_the_shooter(build):  # noqa: F811
    assert _blocks(build, ahead=0.6, aside=1.3) == 0


def test_from_further_away_he_gets_a_leg_in(build):  # noqa: F811
    assert _blocks(build, ahead=8.0, aside=1.2) > 0
    assert _blocks(build, ahead=3.0, aside=0.2) > 8
