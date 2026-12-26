"""Issue #30 — engine-level defensive shape (pure functions)."""

import pytest

from src.foundation.action import Hold, Move, Tackle
from src.foundation.action_resolution_engine.defensive_shape import (
    ENGAGED_RADIUS,
    corrected_actions,
    keeper_recall,
)

BALL = (30.0, 30.0)


def _p(role, x, y=10.0, team="team_a", **extra):
    return {"role": role, "position": (x, y), "team": team, **extra}


def _squad(def_x):
    return {
        "team_a_0": _p("GK", 3.0, 30.0),
        "team_a_1": _p("DEF", def_x),
        "team_a_2": _p("MID", 28.0, 31.0),   # nearest the ball → the presser
        "team_b_0": _p("FWD", 30.0, 30.0, team="team_b"),
    }


def _fix(players, actions, **kw):
    args = dict(ball_pos=BALL, team="team_a", own_goal_x=0.0, strength=0.8)
    return corrected_actions(actions, players, **{**args, **kw})


def test_defender_beyond_the_ball_runs_back_even_if_holding():
    out = _fix(_squad(50.0), {"team_a_1": Hold()})
    assert out["team_a_1"].dx < 0
    assert out["team_a_1"].speed == pytest.approx(0.8)


def test_defender_already_goal_side_is_untouched():
    assert _fix(_squad(15.0), {"team_a_1": Move(1.0, 0.0, 1.0)}) == {}


def test_correction_is_mirrored_for_the_other_goal():
    players = {pid: {**p, "position": (100.0 - p["position"][0], p["position"][1])}
               for pid, p in _squad(50.0).items()}
    out = _fix(players, {"team_a_1": Hold()}, ball_pos=(70.0, 30.0), own_goal_x=100.0)
    assert out["team_a_1"].dx > 0


def test_nearest_player_and_engaged_players_are_exempt():
    players = _squad(50.0)
    players["team_a_3"] = _p("DEF", BALL[0] + ENGAGED_RADIUS - 0.5, 30.0)
    out = _fix(players, {pid: Move(1.0, 0.0, 1.0) for pid in players})
    assert set(out) == {"team_a_1"}


def test_lateral_intent_survives():
    out = _fix(_squad(50.0), {"team_a_1": Move(0.0, 1.0, 1.0)})
    assert out["team_a_1"].dy > 0


def test_non_movement_actions_and_opponents_are_never_replaced():
    players = _squad(50.0)
    assert _fix(players, {"team_a_1": Tackle("team_b_0"), "team_b_0": Hold()}) == {}


def test_zero_strength_disables():
    assert _fix(_squad(50.0), {"team_a_1": Hold()}, strength=0.0) == {}


def test_line_reacts_to_a_ball_travelling_toward_goal():
    players = _squad(22.0)
    assert _fix(players, {"team_a_1": Hold()}) == {}
    assert "team_a_1" in _fix(players, {"team_a_1": Hold()}, ball_velocity=(-2.0, 0.0))


@pytest.mark.parametrize("x,has_ball,recalled", [(55.0, False, True), (55.0, True, False), (12.0, False, False)])
def test_keeper_recall(x, has_ball, recalled):
    players = {"team_a_0": _p("GK", x, has_ball=has_ball)}
    out = keeper_recall({"team_a_0": Hold()}, players, {"team_a": 0.0})
    assert ("team_a_0" in out) is recalled


class TestKeeperAngle:
    """Issue #41 — keepers stay off their posts."""

    def _fix(self, action, *, y=26.0, x=2.0, ball=(50.0, 5.0), **player):
        from src.foundation.action_resolution_engine.defensive_shape import keeper_angle
        players = {"team_a_0": _p("GK", x, y, speed=12, **player)}
        return keeper_angle({"team_a_0": action}, players, {"team_a": 0.0}, 30.0, ball, 0.05)

    def test_keeper_at_the_post_moves_toward_the_middle(self):
        move = self._fix(Hold())["team_a_0"]
        assert move.dy > 0 and move.dx == 0

    def test_ideal_spot_lies_between_ball_and_goal_centre(self):
        # Ball at depth 20, 10 below centre; keeper at depth 4 → 2 below centre.
        assert self._fix(Hold(), x=4.0, y=28.0, ball=(20.0, 20.0)) == {}
        assert self._fix(Hold(), x=4.0, y=30.0, ball=(20.0, 20.0))["team_a_0"].dy < 0

    @pytest.mark.parametrize("ball", [(0.5, 0.5), (3.0, 5.0)])
    def test_a_ball_at_the_goal_line_does_not_pull_him_out_of_the_goal(self, ball):
        # Corner or cross: from the middle to just inside the near post is fine ...
        assert self._fix(Hold(), x=1.0, y=30.0, ball=ball) == {}
        assert self._fix(Hold(), x=1.0, y=27.0, ball=ball) == {}
        # ... but not outside the goal, where the straight line would put him.
        assert self._fix(Hold(), x=1.0, y=21.0, ball=ball)["team_a_0"].dy > 0

    def test_depth_remains_the_strategys_choice(self):
        move = self._fix(Move(dx=1.0, dy=-1.0, speed=1.0))["team_a_0"]
        assert move.dx > 0 and move.dy > 0

    def test_never_faster_than_the_keeper_can_run(self):
        assert self._fix(Move(dx=0.0, dy=-1.0, speed=1.0), y=20.0)["team_a_0"].speed == 1.0

    @pytest.mark.parametrize("kw", [
        {"ball": (8.0, 26.0)},        # close enough to challenge for
        {"x": 18.0},                  # already off the line
        {"has_ball": True},
    ])
    def test_left_alone_when_involved(self, kw):
        assert self._fix(Hold(), **kw) == {}
