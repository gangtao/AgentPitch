"""Goalkeeping: too few shots in a match to see it there, so the same shots go at a good and a poor keeper."""
from src.foundation.action import Pass, Shoot
from tests.integration.action_resolution_engine.test_physics_3d import _kick, _place, build  # noqa: F401


def _goals(build, save, distance, minutes, seeds=120):  # noqa: F811
    goals = 0
    for seed in range(seeds):
        gsm, are, sandbox = build(seed)
        gsm.config = gsm.config.model_copy(update={"match": gsm.config.match.model_copy(update={"duration_minutes": minutes})})
        width, middle = gsm.state.field_width, gsm.state.field_height / 2.0
        _place(gsm, team_a_4=(width - distance, middle), team_b_0=(width - 1.5, middle))
        gsm.state.players["team_b_0"]["save"] = save
        gsm.state.players["team_a_4"].update(shooting=14, skill=14, strength=14)
        angle = (5.0 if seed % 2 else 8.0) * (1 if seed % 4 < 2 else -1)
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
                beside = 4.3 if rating > 10 else 3.4
                angle = 57.3 * beside / distance * (1 if seed % 2 else -1)
                _kick(gsm, are, sandbox, "team_a_4", Shoot(angle, 17, height=0.5), ticks=25)
                goals[rating] += gsm.state.score["team_a"]
        assert goals[18] > 1.2 * goals[6], (distance, goals)


def _shots(build, beside, distance=14.0, seeds=80, run=0.0, out=1.5, **keeper):  # noqa: F811
    """Share of shots on target that go in, aimed `beside` metres next to the keeper. `run`: he still runs, away from the ball (m/s)."""
    goals = shots = 0
    for seed in range(seeds):
        gsm, are, sandbox = build(seed)
        gsm.config = gsm.config.model_copy(update={"match": gsm.config.match.model_copy(update={"duration_minutes": 18})})
        width, middle = gsm.state.field_width, gsm.state.field_height / 2.0
        _place(gsm, team_a_4=(width - distance, middle), team_b_0=(width - out, middle))
        gsm.state.players["team_b_0"].update(velocity=(0.0, -0.1 * run), **keeper)
        gsm.state.players["team_a_4"].update(shooting=20, skill=20, strength=14)
        at_goal = beside * distance / (distance - out)
        _, records = _kick(gsm, are, sandbox, "team_a_4", Shoot(57.3 * at_goal / distance, 16, height=0.8), ticks=25)
        goals += gsm.state.score["team_a"]
        shots += "goalkeeper_save" in str(records)
    assert shots > 0.4 * seeds
    return goals / shots


def test_a_ball_at_his_body_he_has_and_one_in_the_corner_seldom(build):  # noqa: F811
    assert _shots(build, 0.4) < 0.25
    assert _shots(build, 2.6) > 0.5


def test_he_saves_more_when_he_stands_than_on_the_wrong_foot(build):  # noqa: F811
    assert _shots(build, 1.6, distance=17.0, run=4.0) > _shots(build, 1.6, distance=17.0) + 0.1


def test_who_comes_out_makes_the_goal_small(build):  # noqa: F811
    """The same aim at the corner from 11 m: he on his line, or 5 m in front of it, where the ball passes nearer to him."""
    def scored(out):
        goals = 0
        for seed in range(80):
            gsm, are, sandbox = build(seed)
            gsm.config = gsm.config.model_copy(update={"match": gsm.config.match.model_copy(update={"duration_minutes": 18})})
            width, middle = gsm.state.field_width, gsm.state.field_height / 2.0
            _place(gsm, team_a_4=(width - 11.0, middle), team_b_0=(width - out, middle))
            gsm.state.players["team_a_4"].update(shooting=20, skill=20, strength=14)
            _kick(gsm, are, sandbox, "team_a_4", Shoot(57.3 * 2.6 / 11.0, 16, height=0.8), ticks=25)
            goals += gsm.state.score["team_a"]
        return goals
    assert scored(5.5) < scored(0.8) - 6


def test_what_he_cannot_hold_he_pushes_to_the_side(build):  # noqa: F811
    """A good one more surely than a poor one: seldom in front of the next striker."""
    from src.core.physics.ball import BallState
    def in_front(save):
        n = wide = 0
        for tick in range(400):
            gsm, are, _ = build(3)
            keeper = {**gsm.state.players["team_b_0"], "save": save, "skill": save, "position": (98.5, 30.0), "velocity": (0.0, 0.0), "player_id": "team_b_0"}
            are.physics._touch_tick = tick - 9
            if tick > 60 and n > 25:
                break
            got = are.physics._keeper_save(BallState(98.5, 31.2, 0.9, 22.0, 1.0, 0.0), "team_b_0", keeper, tick, False)
            if got and got["event"] == "parried" and not got["push_wide"]:
                vx, vy = gsm.state.ball["velocity"]
                n, wide = n + 1, wide + (abs(vy) > 0.6 * abs(vx) and vy > 0)
        return 1.0 - wide / max(1, n)
    assert in_front(18) < 0.4 and in_front(18) < in_front(6)


def test_a_keeper_takes_it_off_a_mans_feet_and_pulls_it_in(build):  # noqa: F811
    """The ball comes to his arms, it does not jump there."""
    import math
    from src.core.physics import dribble
    from src.foundation.action import Move
    won = 0
    for seed in range(60):
        gsm, are, sandbox = build(seed, fouls_enabled=False, heavy_touch_rate=0.0)
        width, middle = gsm.state.field_width, gsm.state.field_height / 2.0
        _place(gsm, team_a_4=(width - 8.0, middle), team_b_0=(width - 5.0, middle))
        gsm.state.players["team_a_4"]["velocity"] = (0.4, 0.0)
        gsm.transfer_possession(None, "team_a_4")
        gsm.update_ball_position((width - 7.0, middle))
        are.physics._feet = dribble.Feet("team_a_4", 5.0, 0.0, since=0.0)
        sandbox.actions = {"team_a_4": Move(1.0, 0.0, 0.5), "team_b_0": Move(-1.0, 0.0, 1.0)}
        places = [gsm.state.ball["position"]]
        for tick in range(50, 60):
            are.resolve_tick(tick, [])
            places.append(gsm.state.ball["position"])
            if gsm.state.ball.get("in_hands"):
                won += 1
                assert max(math.dist(a, b) for a, b in zip(places, places[1:])) < 1.35
                break
    assert won > 15
