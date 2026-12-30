"""Goalkeeping: too few shots in a match to see it there, so the same shots go at a good and a poor keeper."""
from src.foundation.action import Pass, Shoot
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


def test_a_keeper_who_dived_has_to_get_up_first(build):  # noqa: F811
    """He keeps the ball in his hands, but he cannot throw it lying down."""
    seen = 0
    for seed in range(60):
        gsm, are, sandbox = build(seed)
        width, middle = gsm.state.field_width, gsm.state.field_height / 2.0
        _place(gsm, team_a_4=(width - 20.0, middle), team_b_0=(width - 1.5, middle))
        gsm.state.players["team_b_0"]["save"] = 20
        gsm.state.players["team_a_4"].update(shooting=20, skill=20)
        _, records = _kick(gsm, are, sandbox, "team_a_4", Shoot(5.0, 14), ticks=25)
        if "'goalkeeper_save': 'success'" not in str(records) or not are.physics.is_down("team_b_0"):
            continue                    # beaten, or straight at him
        seen += 1
        assert gsm.state.ball["carrier_id"] == "team_b_0"
        sandbox.actions = {"team_b_0": Pass((width - 30.0, middle), 8)}
        for tick in range(40, 48):
            are.resolve_tick(tick, [])
        assert gsm.state.ball["carrier_id"] == "team_b_0"
        for tick in range(48, 70):
            are.resolve_tick(tick, [])
        assert gsm.state.ball["carrier_id"] != "team_b_0"
    assert seen >= 3


def test_a_good_shooter_scores_more_from_the_same_place(build):  # noqa: F811
    for distance in (16.0, 22.0):
        goals = dict.fromkeys((6, 18), 0)
        for rating in goals:
            for seed in range(60):
                gsm, are, sandbox = build(seed)
                gsm.config = gsm.config.model_copy(update={"match": gsm.config.match.model_copy(update={"duration_minutes": 18})})
                width, middle = gsm.state.field_width, gsm.state.field_height / 2.0
                _place(gsm, team_a_4=(width - distance, middle), team_b_0=(width - 1.5, middle))
                gsm.state.players["team_a_4"].update(shooting=rating, skill=rating)
                # Aimed at the corner as far as his ability allows, as the tactic does it.
                beside = 3.0 if rating > 10 else 2.2
                angle = 57.3 * beside / distance * (1 if seed % 2 else -1)
                _kick(gsm, are, sandbox, "team_a_4", Shoot(angle, 17, height=0.5), ticks=25)
                goals[rating] += gsm.state.score["team_a"]
        assert goals[18] > 1.25 * goals[6], (distance, goals)
