"""Issue #143 — a strategy that crashes during the match must not fail silently."""
import json
from pathlib import Path

import pytest

from src.api.http_server.match_stats import compute_match_stats
from src.foundation.config_models import MatchConfig, MatchParams, OutputConfig
from src.orchestration.tick_engine import TickEngine
from tests.integration.action_resolution_engine.test_realism_issue_30 import _team

BASELINE = Path("tests/fixtures/simple_strategy.py").read_text(encoding="utf-8")
# Works until tick 50, then player 2 asks for a key that does not exist.
CRASHES = BASELINE.replace("def decide(", "def plan(") + '''

def decide(game_state, player_state, history):
    if game_state["my_player_id"] == "team_a_2" and game_state["tick"] > 50:
        return game_state["cross"]
    return plan(game_state, player_state, history)
'''


@pytest.fixture(scope="module")
def played(tmp_path_factory):
    out = tmp_path_factory.mktemp("errors")
    config = MatchConfig(
        match=MatchParams(seed=5, tick_rate=10, duration_minutes=1, field_width=100.0, field_height=60.0,
                          match_id="errors"),
        output=OutputConfig(log_dir=str(out)), team_a=_team("team_a"), team_b=_team("team_b"))
    TickEngine().run_match(config, team_codes={"team_a": CRASHES, "team_b": BASELINE})
    folder = next(out.iterdir())
    events = [json.loads(line) for line in (folder / "events.jsonl").read_text().splitlines()]
    return events, json.loads((folder / "meta.json").read_text())


def test_match_statistics_count_the_failures(played):
    events, meta = played
    stats = compute_match_stats(events, meta)
    assert stats["teams"]["team_a"]["callback_failures"] > 100
    assert stats["players"]["team_a_2"]["callback_failures"] == stats["teams"]["team_a"]["callback_failures"]
    assert stats["teams"]["team_b"]["callback_failures"] == 0
    assert meta["fallback_count"] > 0
