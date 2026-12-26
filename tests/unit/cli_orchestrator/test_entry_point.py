"""Tests for CLI Story 001: entry point + argparse + load_config."""
from __future__ import annotations
import sys
from unittest.mock import MagicMock, patch

import pytest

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
    monkeypatch.setattr("src.orchestration.cli.load_config", lambda p: (_ for _ in ()).throw(FileNotFoundError("nope")))
    with pytest.raises(SystemExit) as ei:
        main()
    assert ei.value.code == 1
    captured = capsys.readouterr()
    assert "config load failed" in captured.err


def test_no_async_before_load_config(monkeypatch):
    """asyncio.run called only AFTER load_config succeeds."""
    monkeypatch.setattr(sys, "argv", ["agent_pitch", "run", "--config", "ok.yaml", "--season-length", "1", "--baseline", "s.py"])
    monkeypatch.setattr("src.orchestration.cli.load_config", lambda p: MagicMock())
    asyncio_run_spy = MagicMock()
    monkeypatch.setattr("src.orchestration.cli.asyncio.run", asyncio_run_spy)
    main()
    assert asyncio_run_spy.call_count == 1


def test_run_season_invoked_with_args(monkeypatch):
    """The strategies of both teams reach the season loop."""
    monkeypatch.setattr(sys, "argv", ["agent_pitch", "run", "--config", "x.yaml", "--season-length", "5",
                                      "--strategy-a", "a.py", "--strategy-b", "b.js"])
    config, seen = MagicMock(), {}
    monkeypatch.setattr("src.orchestration.cli.load_config", lambda p: config)

    async def fake_run_season(*args, **kwargs):
        seen.update(kwargs, args=args)
    monkeypatch.setattr("src.orchestration.cli._run_season", fake_run_season)
    main()
    assert seen["args"] == ("x.yaml", 5, config)
    assert (seen["strategy_a_path"], seen["strategy_b_path"], seen["baseline_path"]) == ("a.py", "b.js", None)


@pytest.mark.parametrize("given", [[], ["--strategy-a", "a.py"]])
def test_a_match_needs_strategies(monkeypatch, capsys, given):
    """Without strategies for both teams there is nothing to play (issue #236)."""
    monkeypatch.setattr(sys, "argv", ["agent_pitch", "run", "--config", "x.yaml", "--season-length", "1", *given])
    monkeypatch.setattr("src.orchestration.cli.load_config", lambda p: MagicMock())
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
    assert "--strategy-a and --strategy-b" in capsys.readouterr().err
