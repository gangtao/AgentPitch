"""`agent-pitch run` plays the given strategies and never changes them (issue #236)."""
from __future__ import annotations

import asyncio
import json
import sys
from unittest.mock import MagicMock

import pytest

from src.orchestration.cli import _run_season, main
from tests.unit.game_state_manager.conftest import _create_test_config


@pytest.fixture
def strategies(tmp_path):
    paths = {}
    for side, name in (("a", "press.py"), ("b", "block.js")):
        path = tmp_path / "strategies" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(f"// {side}")
        paths[f"strategy_{side}_path"] = str(path)
    return paths


@pytest.fixture
def engine(monkeypatch):
    """TickEngine whose matches end 2:1."""
    instance = MagicMock()
    instance.run_match.return_value._final_state = {"final_score": {"team_a": 2, "team_b": 1}}
    monkeypatch.setattr("src.orchestration.tick_engine.TickEngine", MagicMock(return_value=instance))
    return instance


@pytest.fixture
def config(tmp_path):
    return _create_test_config(seed=42, log_dir=str(tmp_path), match_id="m")


def play(config, matches, **kwargs):
    asyncio.run(_run_season("x.yaml", matches, config, **kwargs))


def test_every_match_plays_the_same_strategies(engine, config, strategies, capsys):
    play(config, 3, **strategies)
    calls = engine.run_match.call_args_list
    assert len(calls) == 3
    for call in calls:
        assert call.kwargs["team_codes"] == {"team_a": "// a", "team_b": "// b"}
        assert call.kwargs["team_languages"] == {"team_a": "python", "team_b": "javascript"}
    out = capsys.readouterr().out
    assert "match 1/3 starting" in out and "match 3/3 complete | team_a 2 - team_b 1" in out
    assert "season complete | 3 matches played" in out


def test_every_match_has_its_own_seed(engine, config, strategies):
    """With one seed for all, the matches of a series would be copies."""
    play(config, 3, **strategies)
    assert [c.args[0].match.seed for c in engine.run_match.call_args_list] == [42, 43, 44]


def test_baseline_is_used_by_both_teams(engine, config, strategies):
    play(config, 1, baseline_path=strategies["strategy_a_path"])
    assert engine.run_match.call_args.kwargs["team_codes"] == {"team_a": "// a", "team_b": "// a"}


def test_series_file_records_results_and_seeds(engine, config, strategies, tmp_path):
    folder = tmp_path / "arena" / "series_s1"
    folder.mkdir(parents=True)
    (folder / "series.json").write_text(json.dumps({"status": "running", "matches": []}))
    play(config, 3, arena_id="s1", arena_dir=str(tmp_path / "arena"), **strategies)

    series = json.loads((folder / "series.json").read_text())
    assert series["status"] == "complete" and series["score"]["team_a"] == 3
    assert [(m["match_id"], m["seed"]) for m in series["matches"]] == [("s1-m1", 42), ("s1-m2", 43), ("s1-m3", 44)]
    events = [json.loads(line)["event"] for line in (folder / "events.jsonl").read_text().splitlines()]
    assert events == ["match-started", "match-completed"] * 3


def test_engine_errors_are_not_hidden(engine, config, strategies):
    engine.run_match.side_effect = RuntimeError("fatal sim error")
    with pytest.raises(RuntimeError, match="fatal sim error"):
        play(config, 1, **strategies)


def test_match_modules_do_not_load_the_llm_pipelines():
    """A match must not need a model: importing the season loop loads no provider."""
    import subprocess
    code = ("import sys, src.orchestration.cli, src.orchestration.tick_engine; "
            "print([m for m in sys.modules if 'provider_abstraction.' in m or 'code_generation' in m or 'evolution' in m])")
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert result.stdout.strip() == "[]"


@pytest.mark.parametrize("stop, code", [(KeyboardInterrupt, 130)])
def test_stopping_a_season(monkeypatch, config, stop, code, capsys):
    monkeypatch.setattr(sys, "argv", ["agent_pitch", "run", "--config", "x.yaml", "--season-length", "1", "--baseline", "s.py"])
    monkeypatch.setattr("src.orchestration.cli.load_config", lambda p: config)

    def interrupted(coroutine):
        coroutine.close()
        raise stop
    monkeypatch.setattr("src.orchestration.cli.asyncio.run", interrupted)
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == code
    assert "[agent_pitch] Season aborted." in capsys.readouterr().out
