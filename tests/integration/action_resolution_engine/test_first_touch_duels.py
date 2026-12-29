"""Issue #261 — a challenge at the first touch is a tackle, not a take-on."""
import json
from pathlib import Path

import pytest

from src.match_recording import read_ticks
from src.api.http_server.match_stats import compute_match_stats
from src.foundation.config_models import MatchConfig, MatchParams, OutputConfig
from src.orchestration.tick_engine import TickEngine
from tests.integration.action_resolution_engine.test_realism_issue_30 import _team

TEAMS = {"team_a": {"roster": [{"player_id": "team_a_1", "name": "A", "role": "MID"},
                               {"player_id": "team_a_2", "name": "C", "role": "MID"}]},
         "team_b": {"roster": [{"player_id": "team_b_1", "name": "B", "role": "DEF"}]}}


def _stats(*records):
    ticks = [{"tick": i, "actions": [{"player_id": pid, "team": pid[:6], "action": action, "result": "ok", "details": details}],
              "score": {"team_a": 0, "team_b": 0}, "player_positions": {}, "ball_position": [50, 30], "ball_possession": None}
             for i, (pid, action, details) in enumerate(records)]
    return compute_match_stats(ticks, {"teams": TEAMS, "final_score": {"team_a": 0, "team_b": 0}})["teams"]


@pytest.mark.parametrize("result, won", [("success", 0), ("failed", 1)])
def test_it_counts_for_the_defender_only(result, won):
    stats = _stats(("team_a_1", "Move", {"dribble_result": result, "dribble_target": "team_b_1", "first_touch": True}))
    assert stats["team_a"]["dribbles_attempted"] == stats["team_a"]["dribbles_successful"] == 0
    assert (stats["team_b"]["tackles_attempted"], stats["team_b"]["tackles_successful"]) == (1, won)


def test_a_take_on_later_still_counts():
    stats = _stats(("team_a_1", "Move", {"dribble_result": "success", "dribble_target": "team_b_1"}))
    assert (stats["team_a"]["dribbles_attempted"], stats["team_a"]["dribbles_successful"]) == (1, 1)


def test_recorded_matches_have_both_kinds(tmp_path):
    code = Path("tests/fixtures/simple_strategy.py").read_text(encoding="utf-8")
    kinds = set()
    for seed in range(8, 32):       # a take-on is rare: these simple teams pass early
        config = MatchConfig(
            match=MatchParams(seed=seed, tick_rate=10, duration_minutes=8, field_width=100.0, field_height=60.0, match_id="duels"),
            output=OutputConfig(log_dir=str(tmp_path / str(seed))), team_a=_team("team_a"), team_b=_team("team_b"))
        TickEngine().run_match(config, team_codes={"team_a": code, "team_b": code})
        got = {}
        for tick in read_ticks(tmp_path / str(seed) / "match_duels"):
            for record in tick["actions"]:
                details = record["details"]
                if details.get("dribble_result"):
                    kinds.add(bool(details.get("first_touch")))
                    if not details.get("first_touch"):
                        assert tick["tick"] - got.get(record["player_id"], -99) >= 5
                if details.get("ball_pickup") == "success":
                    got[record["player_id"]] = tick["tick"]
        if kinds == {True, False}:
            break
    assert kinds == {True, False}


@pytest.mark.parametrize("velocity, at, takes_on", [
    ((0.5, 0.0), (51.5, 30.0), True),          # runs at him
    ((0.5, 0.0), (47.0, 30.0), False),         # he comes from behind
    ((0.05, 0.0), (51.5, 30.0), False),        # stands and shields the ball
    ((-0.5, 0.0), (51.5, 30.0), False),        # turns away towards his own goal
    ((0.1, 0.5), (50.5, 31.5), False),         # along the line across the pitch
])
def test_only_who_runs_at_a_man_takes_him_on(velocity, at, takes_on):
    from src.foundation.action_resolution_engine.engine import ActionResolutionEngine
    engine = ActionResolutionEngine.__new__(ActionResolutionEngine)
    engine._ticks_per_second = lambda: 10.0
    field = {"width": 100.0, "team_a_goal_x": 0.0, "team_b_goal_x": 100.0}
    carrier = {"team": "team_a", "position": (50.0, 30.0), "velocity": velocity}
    assert engine._takes_on(carrier, {"position": at}, field) is takes_on
    turned = {"width": 100.0, "team_a_goal_x": 100.0, "team_b_goal_x": 0.0}
    mirrored = {"team": "team_a", "position": (50.0, 30.0), "velocity": (-velocity[0], velocity[1])}
    assert engine._takes_on(mirrored, {"position": (100.0 - at[0], at[1])}, turned) is takes_on, "the same after half-time"
