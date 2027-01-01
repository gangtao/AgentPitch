"""Tackles, pokes and take-ons are about the ball at a man's feet, not about the distance of two men."""
import math

import pytest

from src.core.physics import dribble
from src.foundation.action import Hold, Move, Pass, Tackle
from tests.integration.action_resolution_engine.test_physics_3d import _place, build  # noqa: F401

RUN = Move(dx=1.0, dy=0.0, speed=0.5)


def _duel(build, seed, ball, defender, *, tackle=False, since=0.4, **sim):
    """A man jogs at (50, 30) with the ball at `ball`; the other is at `defender`."""
    gsm, are, sandbox = build(seed=seed, fouls_enabled=False, heavy_touch_rate=0.0, **sim)
    _place(gsm, team_a_4=(50.0, 30.0), team_b_2=defender)
    gsm.state.players["team_a_4"]["velocity"] = (0.4, 0.0)
    gsm.state.players["team_b_2"]["velocity"] = (0.4, 0.0)
    gsm.transfer_possession(None, "team_a_4")
    gsm.update_ball_position(ball)
    are.physics._feet = dribble.Feet("team_a_4", 4.0, 0.0, since=since)
    sandbox.actions["team_a_4"] = Hold() if tackle else RUN
    sandbox.actions["team_b_2"] = Tackle("team_a_4") if tackle else RUN
    return gsm, are, sandbox


def _lost(build, *where, n=200, **how):
    lost = 0
    for seed in range(n):
        gsm, are, _ = _duel(build, seed, *where, **how)
        are.resolve_tick(50, [])
        lost += gsm.state.ball["carrier_id"] != "team_a_4"
    return lost / n


@pytest.mark.parametrize("tackle", [False, True])
def test_his_body_in_between_keeps_the_ball(build, tackle):
    open_, shielded = (_lost(build, (50.5, 30.0), spot, tackle=tackle) for spot in ((51.4, 30.0), (49.1, 30.0)))
    assert open_ > 0.25 and shielded < 0.6 * open_


def test_nobody_wins_a_ball_he_does_not_reach(build):
    # 1.3 m from the man, as near as in the first case, but the ball is on the other side.
    assert _lost(build, (50.6, 30.0), (48.7, 30.0)) == 0.0
    assert _lost(build, (50.6, 30.0), (51.3, 30.0)) > 0.25


def test_just_after_a_touch_is_the_moment(build):
    """The same place of men and ball: he has just pushed it on, or his foot is at it again."""
    free, safe = (_lost(build, (50.85, 30.0), (51.9, 30.0), since=since, n=300) for since in (0.0, 0.3))
    assert free > safe + 0.03


def test_who_wins_it_gets_the_ball_from_where_it_was(build):
    seen = 0
    for seed in range(60):
        gsm, are, sandbox = _duel(build, seed, (50.6, 30.0), (51.5, 30.4))
        places = [gsm.state.ball["position"]]
        for tick in range(50, 58):
            are.resolve_tick(tick, [])
            places.append(gsm.state.ball["position"])
            if tick == 50 and gsm.state.ball["carrier_id"] != "team_b_2":
                break
        else:
            seen += 1
            steps = [math.dist(a, b) for a, b in zip(places, places[1:])]
            assert max(steps) < 1.1 and max(abs(b - a) for a, b in zip(steps, steps[1:])) < 0.75
    assert seen > 8


def test_a_nervous_man_passes_worse_with_somebody_on_him(build):
    def miss(composure, near):
        total = 0.0
        for seed in range(120):
            gsm, are, sandbox = build(seed=seed)
            _place(gsm, team_a_3=(65.0, 30.0), team_b_2=(50.0, 31.0 if near else 45.0))
            gsm.state.players["team_a_4"].update(position=(50.0, 30.0), passing=13, skill=13, composure=composure)
            gsm.transfer_possession(None, "team_a_4")
            gsm.update_ball_position((50.4, 30.0))
            sandbox.actions["team_a_4"] = Pass((65.0, 30.0), 15)
            x, y = are.resolve_tick(1, [])["team_a_4"]["landing_pos"]
            total += math.dist((x, y), (65.0, 30.0))
        return total
    assert miss(8, True) > 1.25 * miss(18, True)
    assert miss(8, False) == pytest.approx(miss(18, False))


def test_from_behind_through_the_man_is_a_foul_unless_he_pulls_out(build):
    def fouls(spot, force=1.0, **his):
        n = 0
        for seed in range(300):
            gsm, are, sandbox = build(seed=seed, heavy_touch_rate=0.0, tackle_foul_base=0.0, beaten_foul_base=0.0, tackle_blocked_floor=0.0)
            _place(gsm, team_a_4=(50.0, 30.0), team_b_2=spot)
            gsm.state.players["team_b_2"].update(strength=8, skill=8, velocity=(0.45, 0.0), **his)
            gsm.transfer_possession(None, "team_a_4")
            gsm.update_ball_position((50.7, 30.0))
            are.physics._feet = dribble.Feet("team_a_4", 0.0, 0.0)
            sandbox.actions["team_b_2"] = Tackle("team_a_4", force=force)
            n += are.resolve_tick(50, [])["team_b_2"].get("result") == "foul"
        return n / 300
    behind = fouls((48.8, 30.0))
    assert behind > 0.15 and fouls((51.8, 30.0)) == 0.0 and fouls((47.0, 30.0)) == 0.0       # in front of him, or too far off to touch him
    assert fouls((48.8, 30.0), force=0.4) < 0.5 * behind < behind < fouls((48.8, 30.0), temperament=6)
