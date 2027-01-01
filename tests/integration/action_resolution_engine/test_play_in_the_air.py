"""Issue #131 — height, jumping, heading and the configurable ball physics."""

from __future__ import annotations

import pytest

from src.core.game_state_manager import GameStateManager
from src.foundation.action import Clear, Pass, Shoot
from src.foundation.action_resolution_engine.physics3d import BallState
from src.foundation.config_models import (
    MatchConfig, MatchParams, OutputConfig, PlayerConfig, SimulationConfig, TeamConfig,
)
from src.foundation.formation_and_role_system import compute_anchors
from tests.integration.action_resolution_engine.test_physics_3d import (  # noqa: F401
    _kick, _loose_ball, _place, build,
)


def _wins(build, tick_height, seeds=60, **attributes):
    """How often each of two players level with the ball gets his head to it."""
    won = {"team_a_3": 0, "team_b_3": 0}
    for seed in range(seeds):
        gsm, are, _ = build(seed=seed)
        # In midfield: headers there are flicks, not shots.
        _place(gsm, team_a_3=(50.0, 29.62), team_b_3=(50.0, 30.38))
        for pid, values in attributes.items():
            gsm.state.players[pid].update(values)
        _loose_ball(gsm, are, (49.5, 30.0), (8.0, 0.0), height=tick_height, by="team_a_4")
        record = are.resolve_tick(1, [])
        for pid in won:
            r = record.get(pid, {})
            won[pid] += bool(r.get("header")) or r.get("ball_pickup") == "success"
    return won


def test_only_the_tall_player_reaches_a_high_ball(build):
    won = _wins(build, 2.45, team_a_3=dict(height_cm=195, jumping=14),
                team_b_3=dict(height_cm=170, jumping=10))
    assert won["team_b_3"] == 0 and won["team_a_3"] >= 20


@pytest.mark.parametrize("better", [dict(height_cm=195), dict(jumping=20)])
def test_height_and_jump_win_duels_both_can_reach(build, better):
    plain = dict(height_cm=180, jumping=10, strength=12, heading=12)
    won = _wins(build, 2.1, team_a_3={**plain, **better}, team_b_3=plain)
    assert won["team_a_3"] > 1.5 * won["team_b_3"] > 0


def test_better_heading_puts_more_headers_on_target(build):
    def goals(heading):
        scored = 0
        for seed in range(120):
            gsm, are, _ = build(seed=seed)
            _place(gsm, team_a_4=(90.0, 30.0), team_b_0=(60.0, 5.0))      # empty goal
            gsm.state.players["team_a_4"].update(height_cm=190, heading=heading, skill=10)
            _loose_ball(gsm, are, (90.0, 29.0), (0.0, 10.0), height=2.0, by="team_a_3")
            for tick in range(1, 14):
                are.resolve_tick(tick, [])
                if gsm.state.score["team_a"]:
                    scored += 1
                    break
        return scored
    assert goals(20) > 1.2 * goals(2)


@pytest.mark.parametrize("opponent, height", [((90.0, 30.7), 2.0), ((60.0, 58.0), 2.5)])
def test_a_header_under_pressure_or_at_full_stretch_goes_astray_more_often(build, opponent, height):
    """Alone and in good time he is as sure as ever; with a man at his shoulder, or only just reaching it, he is not."""
    def on_target(opponent, height):
        hit = 0
        for seed in range(150):
            gsm, are, _ = build(seed=seed)
            _place(gsm, team_a_4=(90.0, 30.0), team_b_3=opponent, team_b_0=(60.0, 5.0))      # empty goal
            man = gsm.state.players["team_a_4"]
            man.update(height_cm=185, jumping=14, heading=12, skill=12)
            ball = BallState(90.0, 30.0, height)
            hard = are.physics._awkward(ball, man, gsm.state.players)
            are.physics._header_at_goal(ball, "team_a_4", man, 100.0, are.physics._pitch(), 10.0, 1, Shoot(angle=10.0, power=15, height=0.6), hard)
            gsm.state.players["team_b_3"]["position"] = (60.0, 58.0)      # it is his presence that counts here, not a block
            for tick in range(2, 14):
                are.resolve_tick(tick, [])
                if gsm.state.score["team_a"]:
                    hit += 1
                    break
        return hit
    assert on_target(opponent, height) < 0.93 * on_target((60.0, 58.0), 2.0)


def test_headers_can_be_switched_off(build):
    gsm, are, _ = build(headers_enabled=False)
    _place(gsm, team_a_3=(50.0, 30.0))
    _loose_ball(gsm, are, (49.5, 30.0), (8.0, 0.0), height=1.8, by="team_a_4")
    are.resolve_tick(1, [])
    assert gsm.state.ball["carrier_id"] is None and gsm.state.ball["velocity"][0] > 0.7


def test_a_slow_pitch_stops_the_ball_sooner(build):
    def rolled(resistance):
        gsm, are, _ = build(ball_rolling_resistance=resistance)
        _loose_ball(gsm, are, (20.0, 30.0), (10.0, 0.0))
        for tick in range(1, 100):
            are.resolve_tick(tick, [])
        return gsm.state.ball["position"][0]
    assert rolled(0.4) > rolled(0.9) + 5 > rolled(3.0) + 10


def test_passes_still_arrive_on_a_slow_pitch(build):
    gsm, are, sandbox = build(ball_rolling_resistance=3.0)
    _place(gsm, team_a_2=(30.0, 30.0), team_a_3=(45.0, 30.0))
    gsm.state.players["team_a_2"].update(passing=20, skill=20)
    _kick(gsm, are, sandbox, "team_a_2", Pass((45.0, 30.0), 18), chaser="team_a_3")
    assert gsm.state.ball["carrier_id"] == "team_a_3"


def _match(tmp_path, striker=None, **sim):
    base = dict(speed=12, skill=11, strength=13, save=0, discipline=12, dribbling=12)
    roles = ["GK", "DEF", "DEF", "MID", "FWD"]

    def team(tid):
        players = [PlayerConfig(player_id=f"{tid}_{i}", role=r, **{**base, "save": 15 if r == "GK" else 0},
                                **(striker or {} if r == "FWD" else {}))
                   for i, r in enumerate(roles)]
        return TeamConfig(team_id=tid, name=tid, players=players)
    cfg = MatchConfig(match=MatchParams(seed=1, tick_rate=10, duration_minutes=5, field_width=100.0,
                                        field_height=60.0, match_id="m"),
                      simulation=SimulationConfig(**sim), output=OutputConfig(log_dir=str(tmp_path)),
                      team_a=team("team_a"), team_b=team("team_b"))
    return GameStateManager(cfg, compute_anchors(cfg))


def test_missing_attributes_fall_back(tmp_path):
    gsm = _match(tmp_path)
    fwd, keeper = gsm.build_player_state("team_a_4"), gsm.build_player_state("team_a_0")
    assert (fwd["height_cm"], fwd["jumping"], fwd["heading"]) == (181, 13, 11)
    assert keeper["height_cm"] == 188


def test_configured_attributes_reach_the_strategies(tmp_path):
    gsm = _match(tmp_path, dict(height_cm=196, jumping=17, heading=19), crossbar_height=2.0)
    snap = gsm.build_tick_snapshot()
    for view in (gsm.build_player_state("team_a_4"), snap["players"]["team_a_4"]):
        assert (view["height_cm"], view["jumping"], view["heading"]) == (196, 17, 19)
    assert snap["field"]["crossbar_height"] == 2.0


def test_two_team_mates_do_not_head_the_same_ball_at_once(build):  # noqa: F811
    """The second one has no time to react to the header next to him (#319)."""
    for seed in range(40):
        gsm, are, sandbox = build(seed=seed)
        _place(gsm, team_b_2=(94.0, 30.0), team_b_3=(94.6, 30.4))
        _loose_ball(gsm, are, (92.0, 24.0), (4.0, 12.0), height=2.3, vertical=0.5, by="team_a_4")
        for pid in ("team_b_2", "team_b_3"):
            sandbox.actions[pid] = Clear(angle=20.0, power=18)
        heads = [tick for tick in range(1, 8) for pid, r in are.resolve_tick(tick, []).items() if pid.startswith("team_b") and r.get("header")]
        assert len(heads) < 2 or heads[1] - heads[0] > 2, (seed, heads)


@pytest.mark.parametrize("kicker, blocker, scorer", [
    ("team_b_0", "team_a_4", "team_a_4"),        # a goalkeeper's pass off a forward into the net: the forward has scored
    ("team_a_4", "team_b_3", "team_a_4"),        # a shot off a defender is still the shooter's goal
    ("team_b_4", "team_b_3", "team_b_4"),        # off a team-mate: an own goal
])
def test_whose_goal_it_is_after_a_block(build, kicker, blocker, scorer):
    gsm, are, _ = build()
    field = gsm.state.field
    goal_x = field["team_b_goal_x"]
    way = 1.0 if goal_x > field["width"] / 2 else -1.0
    _loose_ball(gsm, are, (goal_x - 1.0 * way, (field["goal_top"] + field["goal_bottom"]) / 2.0), (20.0 * way, 0.0), by=kicker)
    are._blocked_by = (kicker, blocker)
    for pid, player in gsm.state.players.items():
        player["position"] = (field["width"] / 2, 2.0 + 2.0 * int(pid.rsplit("_", 1)[1]))
    goals = [r["scored_by"] for tick in range(1, 6) for r in are.resolve_tick(tick, []).values() if r.get("goal_scored") == "team_a"]
    assert goals[:1] == [scorer]


def test_a_short_match_helps_a_header_as_it_helps_a_shot(build, monkeypatch):  # noqa: F811
    """Fewer chances, as many goals: that holds for the head as well as for the foot (#437)."""
    def goals(easier):
        scored = 0
        for seed in range(120):
            gsm, are, _ = build(seed=seed)
            monkeypatch.setattr(are, "_finishing", lambda: easier)
            _place(gsm, team_a_4=(90.0, 30.0), team_b_0=(60.0, 5.0))      # empty goal
            gsm.state.players["team_a_4"].update(height_cm=190, heading=10, skill=10)
            _loose_ball(gsm, are, (90.0, 29.0), (0.0, 10.0), height=2.0, by="team_a_3")
            for tick in range(1, 14):
                are.resolve_tick(tick, [])
                if gsm.state.score["team_a"]:
                    scored += 1
                    break
        return scored
    assert goals(16.0) > 1.15 * goals(1.0)
