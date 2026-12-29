"""Law 12: a keeper with the ball in his hands cannot be challenged, and has eight seconds to release it."""

from unittest.mock import Mock

import pytest

from src.foundation.action import Tackle
from src.foundation.action_resolution_engine.engine import ActionResolutionEngine

FIELD = {"width": 105.0, "height": 68.0, "team_a_goal_x": 0.0, "team_b_goal_x": 105.0,
         "goal_top": 37.66, "goal_bottom": 30.34}


@pytest.fixture
def match():
    """(engine, snapshot): the keeper of team_a stands in his box, an opponent next to him."""
    engine = ActionResolutionEngine(Mock(), Mock(), Mock(), Mock())
    engine.gsm.seed = 42
    engine.gsm.get_last_action_tick.return_value = -10**9
    engine.gsm.config.match.tick_rate = 10
    players = {"team_a_0": {"player_id": "team_a_0", "team": "team_a", "position": (8.0, 30.0), "role": "GK"},
               "team_a_4": {"player_id": "team_a_4", "team": "team_a", "position": (20.0, 30.0), "role": "DEF"},
               "team_b_9": {"player_id": "team_b_9", "team": "team_b", "position": (9.0, 30.0), "role": "FWD"}}
    ball = {"position": (8.0, 30.0), "velocity": (0.0, 0.0), "carrier_id": None}
    engine.dribble_consumed = set()
    engine.gsm.state.players = players
    engine.gsm.state.ball = dict(ball)
    return engine, {"ball": ball, "field": FIELD, "players": players}


@pytest.mark.parametrize("kicker, position, hands", [
    ("team_b_9", (8.0, 30.0), True), (None, (8.0, 30.0), True),
    ("team_a_4", (8.0, 30.0), False),       # a pass back
    ("team_b_9", (20.0, 30.0), False),      # outside his box
])
def test_when_he_may_pick_it_up(match, kicker, position, hands):
    engine, snap = match
    snap["players"]["team_a_0"]["position"] = position
    engine._last_ball_action_pid = kicker
    engine.physics.advance_ball = Mock(return_value={"event": "controlled", "by": "team_a_0"})
    records, _ = engine._resolve_phase7(snap, 10)
    assert records["team_a_0"].get("in_hands", False) is hands
    assert engine.gsm.take_in_hands.called is hands


def test_nobody_else_uses_his_hands(match):
    engine, snap = match
    assert not engine._may_use_hands("team_a_4", snap)


def test_he_cannot_be_tackled(match):
    engine, snap = match
    engine.gsm.state.ball.update(carrier_id="team_a_0", in_hands=True)
    snap["ball"]["carrier_id"] = "team_a_0"
    records = engine._resolve_phase6({"team_b_9": Tackle(target_player_id="team_a_0", force=0.5)}, snap, 10)
    assert records["team_b_9"]["result"] == "in_hands"
    engine.gsm.transfer_possession.assert_not_called()


@pytest.mark.parametrize("ticks, corner", [(80, False), (81, True)])
def test_after_eight_seconds_it_is_a_corner(match, ticks, corner):
    engine, snap = match
    engine.gsm.state.ball.update(carrier_id="team_a_0", in_hands=True)
    engine._hands_since, engine._begin_restart = 100, Mock()
    records = {}
    engine._keeper_with_the_ball(snap, 100 + ticks, records)
    assert engine._begin_restart.called is corner
    if corner:
        assert records["system"]["restart_spot"] == (0.0, 0.0)
        assert (records["system"]["restart_type"], records["system"]["restart_team"]) == ("corner_kick", "team_b")


def test_outside_his_box_it_is_at_his_feet(match):
    engine, snap = match
    engine.gsm.state.ball.update(carrier_id="team_a_0", in_hands=True)
    snap["players"]["team_a_0"]["position"] = (18.0, 30.0)
    engine._keeper_with_the_ball(snap, 101, {})
    assert engine.gsm.state.ball["in_hands"] is False
