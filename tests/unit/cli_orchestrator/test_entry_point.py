"""Tests for CLI Story 001: entry point + argparse + load_config."""
from __future__ import annotations
import sys
from unittest.mock import MagicMock, patch

import pytest
import yaml

from src.orchestration.cli import main, _run_season, _build_parser


def test_main_importable():
    """AC-CLI-01: main is importable and callable."""
    assert callable(main)


def test_argparse_missing_args_exits_2(monkeypatch):
    """AC-CLI-02: missing required args → usage error + exit 2."""
    monkeypatch.setattr(sys, "argv", ["agent_pitch"])
    with pytest.raises(SystemExit) as ei:
        main()
    assert ei.value.code == 2


def test_argparse_missing_season_length_exits_2(monkeypatch):
    """Missing --season-length → exit 2."""
    monkeypatch.setattr(sys, "argv", ["agent_pitch", "run", "--config", "x.yaml"])
    with pytest.raises(SystemExit) as ei:
        main()
    assert ei.value.code == 2


def test_argparse_zero_season_length_exits_2(monkeypatch):
    """--season-length 0 → exit 2."""
    monkeypatch.setattr(sys, "argv", ["agent_pitch", "run", "--config", "x.yaml", "--season-length", "0"])
    with pytest.raises(SystemExit) as ei:
        main()
    assert ei.value.code == 2


def test_argparse_negative_season_length_exits_2(monkeypatch):
    """--season-length -5 → exit 2."""
    monkeypatch.setattr(sys, "argv", ["agent_pitch", "run", "--config", "x.yaml", "--season-length", "-5"])
    with pytest.raises(SystemExit) as ei:
        main()
    assert ei.value.code == 2


def test_load_config_failure_exits_1(monkeypatch, capsys):
    """AC: load_config exception → stderr + sys.exit(1)."""
    monkeypatch.setattr(sys, "argv", ["agent_pitch", "run", "--config", "missing.yaml", "--season-length", "1"])
    monkeypatch.setattr("src.orchestration.cli.load_config", lambda p, teams=None: (_ for _ in ()).throw(FileNotFoundError("nope")))
    with pytest.raises(SystemExit) as ei:
        main()
    assert ei.value.code == 1
    captured = capsys.readouterr()
    assert "config load failed" in captured.err


def test_no_async_before_load_config(monkeypatch):
    """asyncio.run called only AFTER load_config succeeds."""
    monkeypatch.setattr(sys, "argv", ["agent_pitch", "run", "--config", "ok.yaml", "--season-length", "1", "--baseline", "s.py"])
    monkeypatch.setattr("src.orchestration.cli.load_config", lambda p, teams=None: MagicMock())
    asyncio_run_spy = MagicMock()
    monkeypatch.setattr("src.orchestration.cli.asyncio.run", asyncio_run_spy)
    main()
    assert asyncio_run_spy.call_count == 1


def test_run_season_invoked_with_args(monkeypatch):
    """The strategies of both teams reach the season loop."""
    monkeypatch.setattr(sys, "argv", ["agent_pitch", "run", "--config", "x.yaml", "--season-length", "5",
                                      "--strategy-a", "a.py", "--strategy-b", "b.js"])
    config, seen = MagicMock(), {}
    monkeypatch.setattr("src.orchestration.cli.load_config", lambda p, teams=None: config)

    async def fake_run_season(*args, **kwargs):
        seen.update(kwargs, args=args)
    monkeypatch.setattr("src.orchestration.cli._run_season", fake_run_season)
    main()
    assert seen["args"] == ("x.yaml", 5, config)
    assert (seen["strategy_a_path"], seen["strategy_b_path"]) == ("a.py", "b.js")


@pytest.fixture
def data_home(tmp_path):
    """Match config of red against blue; red has tactics, gold too, blue has none."""
    (tmp_path / "configs" / "teams").mkdir(parents=True)
    (tmp_path / "strategies").mkdir()
    (tmp_path / "strategies" / "press.js").write_text("// press")
    players = [{"role": role} for role in ("GK", "DEF", "DEF", "MID", "FWD")]
    for slug, strategy in (("red", "press"), ("gold", "press"), ("blue", None)):
        team = {"team_id": slug, "name": slug.title(), "players": players, **({"strategy": strategy} if strategy else {})}
        (tmp_path / "configs" / "teams" / f"{slug}.yaml").write_text(yaml.safe_dump(team))
    (tmp_path / "configs" / "5v5.yaml").write_text(yaml.safe_dump({
        "match": {"seed": 1, "tick_rate": 10, "duration_minutes": 1, "field_width": 60.0, "field_height": 40.0},
        "output": {"log_dir": str(tmp_path / "matches")}, "team_a": "red", "team_b": "blue"}))
    return tmp_path


def run(monkeypatch, data_home, *args):
    """Arguments that the season loop gets."""
    seen = {}

    async def fake_run_season(config_path, season_length, config, **kwargs):
        seen.update(kwargs, config=config)
    monkeypatch.setattr("src.orchestration.cli._run_season", fake_run_season)
    monkeypatch.setattr(sys, "argv", ["agent_pitch", "run", "--config", str(data_home / "configs" / "5v5.yaml"),
                                      "--season-length", "1", *args])
    main()
    return seen


def test_a_team_brings_its_players_and_tactics(monkeypatch, data_home):
    seen = run(monkeypatch, data_home, "--team-b", "gold")
    assert (seen["config"].team_a.name, seen["config"].team_b.name) == ("Red", "Gold")
    assert seen["strategy_a_path"].endswith("press.js") and seen["strategy_b_path"].endswith("press.js")


def test_a_given_strategy_replaces_the_teams_own(monkeypatch, data_home):
    seen = run(monkeypatch, data_home, "--strategy-a", "other.py", "--strategy-b", "b.py")
    assert (seen["strategy_a_path"], seen["strategy_b_path"]) == ("other.py", "b.py")
    seen = run(monkeypatch, data_home, "--baseline", "same.py")
    assert (seen["strategy_a_path"], seen["strategy_b_path"]) == ("same.py", "same.py")


def test_a_team_without_tactics_plays_the_baseline(monkeypatch, data_home, capsys):
    """... and there is nothing to play without a baseline (issue #236)."""
    with pytest.raises(SystemExit) as error:
        run(monkeypatch, data_home)
    assert error.value.code == 2
    assert "Blue has no strategy. Use --strategy-b" in capsys.readouterr().err
    (data_home / "strategies" / "baseline.py").write_text("# baseline")
    assert run(monkeypatch, data_home)["strategy_b_path"].endswith("baseline.py")
