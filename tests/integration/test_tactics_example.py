"""Issue #179 — the example in the soccer-tactics skill plays in the real sandbox."""
import json
import re

import pytest

from src.foundation.config_models import (
    MatchConfig, MatchParams, OutputConfig, PlayerConfig, TeamConfig,
)
from src.foundation.system_prompt_builder import tactics
from src.orchestration.tick_engine import TickEngine

SHAPES = {5: ("GK", "DEF", "MID", "MID", "FWD"),
          11: ("GK", *["DEF"] * 4, *["MID"] * 3, *["FWD"] * 3)}


@pytest.mark.parametrize("size", [5, 11])
def test_the_example_plays_a_match_without_errors(tmp_path, size):
    code = re.search(r"```python\n(.*?)```", tactics.code_patterns(), re.DOTALL)[1]
    teams = {}
    for slot in ("team_a", "team_b"):
        players = [PlayerConfig(player_id=f"{slot}_{i}", role=role, speed=12, skill=12, strength=12,
                                save=14 if role == "GK" else 0, discipline=10, dribbling=12)
                   for i, role in enumerate(SHAPES[size])]
        teams[slot] = TeamConfig(team_id=slot, name=slot, color="#112233", players=players)
    config = MatchConfig(match=MatchParams(seed=5, tick_rate=10, duration_minutes=2, field_width=100.0,
                                           field_height=60.0, match_id="example"),
                         output=OutputConfig(log_dir=str(tmp_path)), **teams)
    TickEngine().run_match(config, team_codes={"team_a": code, "team_b": code})
    ticks = [json.loads(line) for line in
             next(tmp_path.glob("*/events.jsonl")).read_text(encoding="utf-8").splitlines()]
    actions = [a for t in ticks for a in t["actions"]]
    assert not [a for a in actions if a["details"].get("fallback_substituted")]
    assert sum(a["action"] == "Pass" and a["result"] == "ok" for a in actions) > 10
    # nobody stands still in a crowd around the ball: the team keeps its shape
    spread = [max(p[1] for q, p in t["player_positions"].items() if q.startswith("team_a"))
              - min(p[1] for q, p in t["player_positions"].items() if q.startswith("team_a")) for t in ticks[100:]]
    assert sum(spread) / len(spread) > 20
