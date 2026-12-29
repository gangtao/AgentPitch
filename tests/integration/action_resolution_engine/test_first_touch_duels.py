"""Issue #261 — a challenge at the first touch is a tackle, not a take-on."""
import json
from pathlib import Path

import pytest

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
    for seed in range(8, 16):       # a take-on is rare: these simple teams pass early
        config = MatchConfig(
            match=MatchParams(seed=seed, tick_rate=10, duration_minutes=8, field_width=100.0, field_height=60.0, match_id="duels"),
            output=OutputConfig(log_dir=str(tmp_path / str(seed))), team_a=_team("team_a"), team_b=_team("team_b"))
        TickEngine().run_match(config, team_codes={"team_a": code, "team_b": code})
        got = {}
        for line in next((tmp_path / str(seed)).glob("*/events.jsonl")).read_text().splitlines():
            tick = json.loads(line)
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
