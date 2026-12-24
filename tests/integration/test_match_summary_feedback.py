"""Issue #141 — the evolution prompt must describe the match that was played."""
import re

import pytest

from src.api.http_server.match_stats import compute_match_stats
from src.core.match_log_system import ActionRecord, MatchLog, TickRecord
from src.core.match_report import analyse, render
from src.foundation.config_models import MatchConfig
from src.orchestration.tick_engine import TickEngine


@pytest.fixture(scope="module")
def played(tmp_path_factory):
    import json
    from pathlib import Path

    from tests.integration.action_resolution_engine.test_realism_issue_30 import _team
    from src.foundation.config_models import MatchParams, OutputConfig

    out = tmp_path_factory.mktemp("summary")
    config = MatchConfig(
        match=MatchParams(seed=5, tick_rate=10, duration_minutes=2, field_width=100.0, field_height=60.0,
                          match_id="summary"),
        output=OutputConfig(log_dir=str(out)), team_a=_team("team_a"), team_b=_team("team_b"))
    code = Path("src/strategy/baseline.py").read_text(encoding="utf-8")
    log = TickEngine().run_match(config, team_codes={"team_a": code, "team_b": code})
    folder = next(out.iterdir())
    events = [json.loads(line) for line in (folder / "events.jsonl").read_text().splitlines()]
    stats = compute_match_stats(events, json.loads((folder / "meta.json").read_text()))["teams"]
    return log, stats


def _section(summary: str, title: str) -> str:
    return summary.split(title, 1)[1].split("\n\n", 1)[0]


@pytest.mark.parametrize("team, title", [("team_a", "TEAM A:"), ("team_b", "TEAM B:")])
def test_summary_agrees_with_the_match_statistics(played, team, title):
    log, stats = played
    section = _section(log.generate_summary(), title)
    shots, goals, on_target = map(int, re.search(
        r"Shots: (\d+) attempted, (\d+) goals, (\d+) on target", section).groups())
    assert (shots, goals, on_target) == (
        stats[team]["shots"], stats[team]["goals"], stats[team]["shots_on_target"])
    passes, completed = map(int, re.search(r"Passes: (\d+) attempted, (\d+) success", section).groups())
    assert 0 < completed <= passes == stats[team]["passes_attempted"]


def test_summary_says_whose_strategy_it_is(played):
    log, _ = played
    summary = log.generate_summary(team_id="team_b")
    assert "The strategy to improve played as team_b" in summary
    assert "TEAM B: (your strategy)" in summary
    assert "TEAM A: (opponent)" in summary


def test_routine_passes_are_not_key_events(played):
    log, _ = played
    assert not re.search(r"\] (pass|clearance|tackle)$", log.generate_summary(), flags=re.M)


def _tick(tick, *actions, positions=None):
    return TickRecord(tick=tick, ball_position=(50.0, 30.0), ball_possession=None, score={"team_a": 0, "team_b": 0},
                      actions=[ActionRecord(player_id=p, team=p[:6], action=a, result=r, details=d)
                               for p, a, r, d in actions],
                      is_key_event=False, event_type=None, player_positions=positions or {})


def test_report_follows_a_move_to_the_goal():
    ticks = [
        _tick(1, ("team_a_2", "Pass", "ok", {"landing_pos": (50.0, 30.0)}), positions={"team_a_2": [10.0, 30.0]}),
        _tick(9, ("team_a_7", "Move", "ok", {"ball_pickup": "success"})),
        _tick(20, ("team_a_7", "Pass", "ok", {"landing_pos": (60.0, 30.0)}), positions={"team_a_7": [50.0, 30.0]}),
        _tick(24, ("team_a_9", "Move", "ok", {"ball_pickup": "success"})),
        _tick(30, ("team_a_9", "Shoot", "ok", {"shot_distance": 11.0})),
        _tick(33, ("team_b_0", "Hold", "ok", {"goal_scored": "team_a", "scored_by": "team_a_9"})),
        _tick(50, ("team_b_3", "Pass", "ok", {"landing_pos": (40.0, 30.0)}), positions={"team_b_3": [50.0, 30.0]}),
        _tick(55, ("team_a_4", "Move", "ok", {"ball_pickup": "success"})),
        _tick(60, ("team_a_4", "Pass", "cooldown_blocked", {})),
    ]
    a, b = analyse(ticks).values()
    assert (a.passes, a.completed, a.long_passes, a.long_completed) == (2, 2, 1, 1)
    assert (b.passes, b.completed) == (1, 0)
    assert a.goal_lines == ["[33] team_a: team_a_9 shot from 11 units, 2 passes in the move"]
    assert "  Shots by distance to goal: under 12: 1 (1 goals)" in render(a)
