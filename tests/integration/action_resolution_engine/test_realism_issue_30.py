"""Issue #30 — walk-in restarts, Clear, xG and long-shot saves on real subsystems."""

from __future__ import annotations

import math

import pytest

import src.core.player_movement_system as pms
from src.core.game_state_manager import GameStateManager
from src.foundation.action import Clear, Hold, Shoot
from src.foundation.action_resolution_engine import ActionResolutionEngine
from src.foundation.action_resolution_engine.engine import expected_goals
from src.foundation.action_resolution_engine.set_pieces import way_out
from src.foundation.config_models import (
    MatchConfig, MatchParams, OutputConfig, PlayerConfig, SimulationConfig, TeamConfig,
)
from src.foundation.formation_and_role_system import compute_anchors
from src.foundation.sandbox import ExecutionStatus
from src.foundation.sandbox.result import SandboxResult

ROLES = ["GK", "DEF", "DEF", "MID", "FWD"]


class ScriptedSandbox:
    """Returns the scripted action per player; Hold otherwise."""

    def __init__(self):
        self.actions = {}
        self.seen = {}

    def execute(self, pid, game_state, player_state, history):
        self.seen[pid] = game_state
        return SandboxResult(status=ExecutionStatus.SUCCESS, action=self.actions.get(pid, Hold()))


def _team(tid):
    return TeamConfig(team_id=tid.replace("_", "-"), name=tid, players=[
        PlayerConfig(player_id=f"{tid}_{i}", role=r, speed=16, skill=14, strength=16,
                     save=14 if r == "GK" else 0, discipline=10, dribbling=10)
        for i, r in enumerate(ROLES)])


@pytest.fixture
def build(tmp_path):
    def _build(**sim):
        cfg = MatchConfig(
            match=MatchParams(seed=7, tick_rate=10, duration_minutes=5,
                              field_width=100.0, field_height=60.0, match_id="m"),
            simulation=SimulationConfig(**sim),
            output=OutputConfig(log_dir=str(tmp_path)),
            team_a=_team("team_a"), team_b=_team("team_b"))
        gsm = GameStateManager(cfg, compute_anchors(cfg))
        gsm.state.phase = "IN_PLAY"
        sandbox = ScriptedSandbox()
        return gsm, ActionResolutionEngine(gsm, pms, sandbox, None), sandbox
    return _build


def _throw_in(gsm, are, x=50.0):
    """Ball leaves over the top touchline, last touched by team_a."""
    gsm.transfer_possession(None, None)
    gsm.state.ball.update(position=(x, 59.5), velocity=(0.0, 2.0), carrier_id=None, possession=None)
    are._last_touching_team = "team_a"
    return are.resolve_tick(1, [])


class TestWalkInRestart:
    def test_taker_runs_to_the_ball_without_teleporting(self, build):
        gsm, are, sandbox = build()
        rec = _throw_in(gsm, are)["system"]
        kicker, spot = rec["kicker_id"], rec["restart_spot"]
        assert rec["restart_type"] == "throw_in"
        assert gsm.state.ball["carrier_id"] is None
        assert math.dist(gsm.state.players[kicker]["position"], spot) > 5

        steps = []
        for tick in range(2, 120):
            before = gsm.state.players[kicker]["position"]
            are.resolve_tick(tick, [])
            steps.append(math.dist(before, gsm.state.players[kicker]["position"]))
            if gsm.state.ball["carrier_id"] == kicker:
                break
        assert gsm.state.ball["carrier_id"] == kicker
        assert max(steps) < 1.5
        assert are._pending_kick[0] == kicker

    def test_ball_is_dead_and_taker_announced_while_walking(self, build):
        gsm, are, sandbox = build()
        rec = _throw_in(gsm, are)["system"]
        gsm.state.players["team_a_1"]["position"] = rec["restart_spot"]  # standing on the ball
        are.resolve_tick(2, [])
        assert gsm.state.ball["carrier_id"] is None
        assert gsm.state.ball["position"] == rec["restart_spot"]
        assert sandbox.seen["team_b_0"]["restart_kicker"] == rec["kicker_id"]

    def test_opponents_walk_out_of_the_exclusion_zone(self, build):
        gsm, are, _ = build()
        rec = _throw_in(gsm, are)["system"]
        sx, sy = rec["restart_spot"]
        gsm.state.players["team_a_1"]["position"] = (sx + 0.5, sy)
        out = are.resolve_tick(2, [])
        assert out["team_a_1"]["engine_move"] == "restart_retreat"
        assert gsm.state.players["team_a_1"]["position"][0] < sx + 0.5      # towards his own goal, not on past the ball

    @pytest.mark.parametrize("dx, dy", [(0.0, 0.0), (6.0, 0.0), (6.0, -3.0), (0.0, 7.0), (-5.0, 2.0)])
    @pytest.mark.parametrize("home", [1.0, -1.0])
    def test_the_way_out_leads_out_and_home(self, dx, dy, home):
        """Nobody keeps his distance by running on towards the other goal (free kick after an offside)."""
        x, y = dx, dy
        for _ in range(200):
            if math.hypot(x, y) >= 9.15:
                break
            step = way_out(x, y, (home * 50.0, 0.0))
            x, y = x + 0.5 * step[0], y + 0.5 * step[1]
        assert math.hypot(x, y) >= 9.15
        assert x * home >= min(dx * home, 0.0) - 3.0

    def test_at_the_corner_flag_nobody_is_sent_into_the_corner(self):
        """Free kick 7 m from the goal line and 1 m from the touchline: he leaves towards his goal, along the line."""
        x, y = -2.0, -1.0                       # from the ball: between it and the corner flag
        for _ in range(60):
            step = way_out(x, y, (-7.0, 33.0))
            x, y = max(-7.0, x + 0.4 * step[0]), max(-1.0, y + 0.4 * step[1])
            if math.hypot(x, y) >= 9.15:
                break
        assert math.hypot(x, y) >= 9.15 and y > 5.0

    def test_time_limit_places_the_taker(self, build):
        gsm, are, _ = build(restart_walk_max_ticks=3)
        kicker = _throw_in(gsm, are)["system"]["kicker_id"]
        for tick in range(2, 5):
            are.resolve_tick(tick, [])
        assert gsm.state.ball["carrier_id"] == kicker

    def test_disabled_restores_instant_restart(self, build):
        gsm, are, _ = build(restart_walk_in_enabled=False)
        rec = _throw_in(gsm, are)["system"]
        assert gsm.state.ball["carrier_id"] == rec["kicker_id"]
        x, y = gsm.state.players[rec["kicker_id"]]["position"]
        assert x == rec["restart_spot"][0] and abs(y - rec["restart_spot"][1]) < 1.0, "just outside the line"

    def test_sent_off_player_never_takes_a_restart(self, build):
        gsm, are, _ = build()
        first = _throw_in(gsm, are)["system"]["kicker_id"]
        gsm2, are2, _ = build()
        gsm2.state.players[first]["sent_off"] = True
        assert _throw_in(gsm2, are2)["system"]["kicker_id"] != first

    def test_kickoff_cancels_a_pending_walk(self, build):
        gsm, are, _ = build()
        _throw_in(gsm, are)
        gsm._assign_kickoff_ball("team_a")
        are.resolve_tick(2, [])
        assert are._restart_walk is None


class TestClear:
    @pytest.mark.parametrize("carrier,direction", [("team_a_1", 1), ("team_b_1", -1)])
    def test_goes_upfield_for_both_teams(self, build, carrier, direction):
        gsm, are, sandbox = build()
        gsm.transfer_possession(None, carrier)
        sandbox.actions[carrier] = Clear(angle=0.0, power=20)
        rec = are.resolve_tick(1, [])[carrier]
        assert rec["action"] == "Clear" and "xg" not in rec
        assert gsm.state.ball["velocity"][0] * direction > 0
        reach = abs(rec["landing_pos"][0] - gsm.state.players[carrier]["position"][0])
        assert reach > 30

    @pytest.mark.parametrize("carrier", ["team_a_1", "team_b_1"])
    def test_positive_angle_steers_to_larger_y(self, build, carrier):
        gsm, are, sandbox = build()
        gsm.transfer_possession(None, carrier)
        sandbox.actions[carrier] = Clear(angle=60.0, power=10)
        are.resolve_tick(1, [])
        assert gsm.state.ball["velocity"][1] > 0

    @pytest.mark.parametrize("bad", [Clear(angle=float("nan")), Clear(angle=(1, 0)), Clear(power="x")])
    def test_malformed_values_become_hold(self, build, bad):
        gsm, are, sandbox = build()
        gsm.transfer_possession(None, "team_a_1")
        sandbox.actions["team_a_1"] = bad
        assert are.resolve_tick(1, [])["team_a_1"]["action"] == "Hold"

    def test_counts_as_taking_a_restart(self, build):
        gsm, are, sandbox = build()
        gsm.transfer_possession(None, "team_a_1")
        are._pending_kick = ("team_a_1", 0)
        sandbox.actions["team_a_1"] = Clear()
        are.resolve_tick(1, [])
        assert are._pending_kick is None and gsm.state.ball["carrier_id"] is None


class TestShotQuality:
    def test_xg_falls_with_distance_and_rises_with_angle(self):
        assert expected_goals(6, 1.1) > expected_goals(11, 0.64) > expected_goals(25, 0.29)
        assert expected_goals(11, 0.64) == pytest.approx(0.19, abs=0.03)
        assert expected_goals(30, 0.24) < 0.03

    def test_shot_record_carries_distance_and_xg(self, build):
        gsm, are, sandbox = build()
        gsm.state.players["team_a_4"]["position"] = (89.0, 30.0)
        gsm.transfer_possession(None, "team_a_4")
        sandbox.actions["team_a_4"] = Shoot(angle=0.0, power=16)
        rec = are.resolve_tick(1, [])["team_a_4"]
        assert rec["shot_distance"] == pytest.approx(11.0, abs=0.1)
        assert 0.15 < rec["xg"] < 0.25
