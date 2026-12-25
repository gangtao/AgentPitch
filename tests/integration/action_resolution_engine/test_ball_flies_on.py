"""Issue #158 — the ball does not freeze on the line."""
import json

import pytest

from tests.integration.action_resolution_engine.test_physics_3d import _loose_ball, _place, build  # noqa: F401


def _follow(gsm, are, ticks=130):
    """Seen positions of the ball until play restarts, and the restart record."""
    seen, restart = [], None
    for tick in range(1, ticks):
        record = are.resolve_tick(tick, [])
        restart = restart or record.get("system")
        dead = are.ball_out_of_play()
        if dead:
            seen.append((*dead[0], dead[1]))
        elif seen:
            return seen, restart, tick
    raise AssertionError("play never restarted")


def test_a_ball_over_the_touchline_rolls_on_to_the_boards(build):
    gsm, are, _ = build()
    _loose_ball(gsm, are, (50.0, 4.0), (0.0, -12.0))
    seen, restart, _ = _follow(gsm, are)
    assert restart["restart_type"] == "throw_in"
    assert seen[0][1] <= 0.0
    assert -4.1 <= min(y for _, y, _ in seen) < -2.5
    steps = [abs(b[1] - a[1]) for a, b in zip(seen, seen[1:])]
    assert max(steps) < 1.5, "it moves, it does not jump"


def test_the_match_itself_already_has_the_ball_on_the_spot(build):
    """Strategies prepare for the restart, whatever the pictures show."""
    gsm, are, _ = build()
    _loose_ball(gsm, are, (50.0, 1.0), (0.0, -12.0))
    are.resolve_tick(1, [])
    x, y = gsm.state.ball["position"]
    assert 0.0 <= y <= 1.0 and 48.0 < x < 52.0


def test_play_does_not_restart_at_once(build):
    gsm, are, _ = build()
    _place(gsm, team_b_2=(50.0, 0.6))                # the taker is already there
    _loose_ball(gsm, are, (50.0, 1.4), (0.0, -25.0), by="team_a_4", height=2.7)
    _, _, restarted = _follow(gsm, are)
    assert restarted >= 15


def test_a_high_ball_flies_into_the_stands(build):
    gsm, are, _ = build()
    _loose_ball(gsm, are, (97.0, 45.0), (22.0, 0.0), height=2.7, vertical=6.0)
    seen, restart, _ = _follow(gsm, are)
    assert restart["restart_type"] == "goal_kick"
    assert max(x for x, _, _ in seen) > 104.5


def test_a_goal_ends_in_the_net(build):
    gsm, are, _ = build()
    _place(gsm, team_b_0=(99.0, 5.0))
    _loose_ball(gsm, are, (96.0, 30.0), (25.0, 3.0), height=0.5)
    for tick in range(1, 6):
        are.resolve_tick(tick, [])
        if gsm.state.score["team_a"]:
            break
    seen = []
    for _ in range(25):
        are.pause_tick()
        seen.append(are.ball_out_of_play())
    assert all(100.0 < x <= 102.0 and 26.3 < y < 33.7 for (x, y), _ in seen)
    assert seen[-1][1] < 0.3, "it drops to the ground"
    assert abs(seen[-1][0][0] - seen[-2][0][0]) < 0.05


def test_a_recorded_match_shows_the_flight(tmp_path):
    from tests.integration.test_match_summary_feedback import MatchConfig, TickEngine
    from src.foundation.config_models import MatchParams, OutputConfig
    from tests.integration.action_resolution_engine.test_realism_issue_30 import _team
    from pathlib import Path

    config = MatchConfig(
        match=MatchParams(seed=5, tick_rate=10, duration_minutes=2, field_width=100.0, field_height=60.0,
                          match_id="out"),
        output=OutputConfig(log_dir=str(tmp_path)), team_a=_team("team_a"), team_b=_team("team_b"))
    code = Path("src/strategy/baseline.py").read_text(encoding="utf-8")
    TickEngine().run_match(config, team_codes={"team_a": code, "team_b": code})
    ticks = [json.loads(line) for line in (next(tmp_path.iterdir()) / "events.jsonl").read_text().splitlines()]
    assert [t["tick"] for t in ticks] == sorted({t["tick"] for t in ticks})
    outside = [t for t in ticks if not (0 <= t["ball_position"][0] <= 100 and 0 <= t["ball_position"][1] <= 60)]
    assert outside
    assert all(t["ball_possession"] is None for t in outside)
    goals = [i for i, t in enumerate(ticks) if any(a["details"].get("goal_scored") for a in t["actions"])]
    for i in goals:
        after = ticks[i + 1:i + 10]
        assert all(t["ball_position"][0] < 0 or t["ball_position"][0] > 100 for t in after)


@pytest.mark.parametrize("flat", [True])
def test_the_flat_model_is_unchanged(build, flat):
    gsm, are, _ = build(physics_3d_enabled=False)
    assert are.ball_out_of_play() is None
    are.pause_tick()
