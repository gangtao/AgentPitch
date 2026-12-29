"""Goalkeeping: too few shots in a match to see it there, so the same shots go at a good and a poor keeper."""
from src.foundation.action import Shoot
from tests.integration.action_resolution_engine.test_physics_3d import _kick, _place, build  # noqa: F401


def _goals(build, save, distance, minutes, seeds=50):  # noqa: F811
    goals = 0
    for seed in range(seeds):
        gsm, are, sandbox = build(seed)
        gsm.config = gsm.config.model_copy(update={"match": gsm.config.match.model_copy(update={"duration_minutes": minutes})})
        width, middle = gsm.state.field_width, gsm.state.field_height / 2.0
        _place(gsm, team_a_4=(width - distance, middle), team_b_0=(width - 1.5, middle))
        gsm.state.players["team_b_0"]["save"] = save
        gsm.state.players["team_a_4"].update(shooting=14, skill=14, strength=14)
        angle = (3.0 if seed % 2 else 6.0) * (1 if seed % 4 < 2 else -1)
        _kick(gsm, are, sandbox, "team_a_4", Shoot(angle, 16), ticks=25)
        goals += gsm.state.score["team_a"]
    return goals


def test_a_good_keeper_concedes_less(build):  # noqa: F811
    for minutes in (18, 90):
        poor, good = (_goals(build, save, 16.0, minutes) for save in (8, 18))
        assert good < 0.85 * poor, (minutes, poor, good)
