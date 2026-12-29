"""`agent-pitch run` with the real engine: only files in, only match records out."""
from __future__ import annotations

import asyncio
import json

from src.orchestration.cli import _run_season
from tests.unit.game_state_manager.conftest import _create_test_config

HOLD_STRATEGY = """\
def decide(game_state, player_state, history):
    return Hold()
"""


def test_explicit_strategy_mode_skips_global_strategy_archive(tmp_path):
    """The code goes to the engine directly. Each match keeps a snapshot of it,
    and nothing else is written."""
    strat_a = tmp_path / "user_strategy_a.py"
    strat_b = tmp_path / "user_strategy_b.py"
    strat_a.write_text(HOLD_STRATEGY)
    strat_b.write_text(HOLD_STRATEGY)

    config = _create_test_config(
        seed=42, tick_rate=10, duration_minutes=1,
        log_dir=str(tmp_path), match_id="explicit_test",
    )

    asyncio.run(_run_season(
        "ignored.yaml", 1, config,
        strategy_a_path=str(strat_a),
        strategy_b_path=str(strat_b),
    ))

    # Match dir + per-match snapshots exist.
    match_dir = tmp_path / "match_explicit_test"
    assert (match_dir / "events.jsonl.gz").exists()
    assert (match_dir / "meta.json").exists()
    assert (match_dir / "strategy_team_a.py").read_text() == HOLD_STRATEGY
    assert (match_dir / "strategy_team_b.py").read_text() == HOLD_STRATEGY

    # Critically: the global archive is NOT touched.
    assert not (tmp_path / "strategies").exists(), (
        "a match writes nothing outside its own directory"
    )


def test_series_plays_different_matches(tmp_path):
    """Each match of a series is recorded on its own, with its own seed."""
    strategy = tmp_path / "hold.py"
    strategy.write_text(HOLD_STRATEGY)
    folder = tmp_path / "arena" / "series_s1"
    folder.mkdir(parents=True)
    (folder / "series.json").write_text(json.dumps({"status": "running", "matches": []}))
    config = _create_test_config(seed=42, tick_rate=10, duration_minutes=1, log_dir=str(tmp_path), match_id="x")

    asyncio.run(_run_season("ignored.yaml", 3, config, strategy_a_path=str(strategy), strategy_b_path=str(strategy),
                            arena_id="s1", arena_dir=str(tmp_path / "arena")))

    for number in (1, 2, 3):
        meta = json.loads((tmp_path / f"match_s1-m{number}" / "meta.json").read_text())
        assert meta["match_id"] == f"s1-m{number}"
    series = json.loads((folder / "series.json").read_text())
    assert series["status"] == "complete" and len(series["matches"]) == 3
