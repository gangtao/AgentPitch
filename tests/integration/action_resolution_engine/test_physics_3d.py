"""Issue #129 — 3D play on real subsystems."""

from __future__ import annotations

import math

import pytest

import src.core.player_movement_system as pms
from src.core.game_state_manager import GameStateManager
from src.foundation.action import Action, Clear, Move, Pass, Shoot
from src.foundation.action_resolution_engine import ActionResolutionEngine
from src.foundation.config_models import MatchConfig, MatchParams, OutputConfig, SimulationConfig
from src.foundation.formation_and_role_system import compute_anchors
from tests.integration.action_resolution_engine.test_realism_issue_30 import (
    ScriptedSandbox, _team,
)

QUIET = dict(reference_minutes=0.0, injuries_enabled=False, advantage_enabled=False)


@pytest.fixture
def build(tmp_path):
    def _build(seed=7, **sim):
        cfg = MatchConfig(
            match=MatchParams(seed=seed, tick_rate=10, duration_minutes=5,
                              field_width=100.0, field_height=60.0, match_id="m"),
            simulation=SimulationConfig(**{**QUIET, **sim}),
            output=OutputConfig(log_dir=str(tmp_path)),
            team_a=_team("team_a"), team_b=_team("team_b"))
        gsm = GameStateManager(cfg, compute_anchors(cfg))
        gsm.state.phase = "IN_PLAY"
        # Out of the way unless a test places them.
        for i, pid in enumerate(sorted(gsm.state.players)):
            gsm.state.players[pid]["position"] = (3.0 + 2.0 * i, 58.0)
        sandbox = ScriptedSandbox()
        return gsm, ActionResolutionEngine(gsm, pms, sandbox, None), sandbox
    return _build


def _place(gsm, **spots):
    for pid, pos in spots.items():
        gsm.state.players[pid]["position"] = pos


def _kick(gsm, are, sandbox, pid, action, ticks=40, stop_on_control=True, chaser=None):
    """Play `action`, then let the ball run. Returns the ball states per tick.

    `chaser` runs to the ball once it is played; everybody else stands still.
    """
    gsm.transfer_possession(None, pid)
    gsm.update_ball_position(gsm.state.players[pid]["position"])
    sandbox.actions[pid] = action
    records = [are.resolve_tick(1, [])]
    del sandbox.actions[pid]
    trace = []
    for tick in range(2, ticks):
        if chaser:
            (x, y), (bx, by) = gsm.state.players[chaser]["position"], gsm.state.ball["position"]
            sandbox.actions[chaser] = Move(bx - x, by - y, 0.6)
        records.append(are.resolve_tick(tick, []))
        trace.append(dict(gsm.state.ball))
        if stop_on_control and gsm.state.ball["carrier_id"]:
            break
    return trace, records


def _loose_ball(gsm, are, position, velocity, height=0.0, vertical=0.0, by="team_a_4"):
    """A ball in flight, in m/s, last played by `by`."""
    gsm.transfer_possession(gsm.state.ball["carrier_id"], None)
    gsm.update_ball_position(position)
    gsm.update_ball_velocity((velocity[0] * 0.1, velocity[1] * 0.1), height=height,
                             vertical_velocity=vertical * 0.1)
    are._last_touching_team, are._last_ball_action_pid = by[:6], by


class TestKicks:
    def test_ground_pass_stays_down_and_reaches_the_receiver(self, build):
        gsm, are, sandbox = build()
        _place(gsm, team_a_2=(30.0, 30.0), team_a_3=(45.0, 30.0))
        gsm.state.players["team_a_2"].update(passing=20, skill=20)
        trace, records = _kick(gsm, are, sandbox, "team_a_2", Pass((45.0, 30.0), 14), chaser="team_a_3")
        assert records[0]["team_a_2"]["receiver"] == "team_a_3"
        assert max(b["height"] for b in trace) == 0.0
        assert gsm.state.ball["carrier_id"] == "team_a_3"

    def test_loft_clears_an_opponent_in_the_lane(self, build):
        gsm, are, sandbox = build()
        _place(gsm, team_a_2=(30.0, 30.0), team_a_3=(55.0, 30.0), team_b_2=(41.0, 30.0))
        trace, records = _kick(gsm, are, sandbox, "team_a_2", Pass((55.0, 30.0), 16))
        assert records[0]["team_a_2"]["loft"] > 15
        over_him = [b["height"] for b in trace if abs(b["position"][0] - 41.0) < 1.5]
        assert over_him and min(over_him) > 2.35

    def test_strategy_can_force_the_trajectory(self, build):
        for loft, airborne in ((0, False), (35, True)):
            gsm, are, sandbox = build()
            _place(gsm, team_a_2=(30.0, 30.0), team_a_3=(50.0, 30.0))
            trace, _ = _kick(gsm, are, sandbox, "team_a_2", Pass((50.0, 30.0), 14, loft=loft))
            assert (max(b["height"] for b in trace) > 2.0) is airborne

    def test_a_pass_goes_where_the_strategy_aims(self, build):
        for target in ((45.0, 20.0), (53.0, 20.0)):      # behind the runner, or into his path
            gsm, are, sandbox = build()
            _place(gsm, team_a_2=(30.0, 30.0), team_a_3=(45.0, 20.0))
            gsm.state.players["team_a_3"]["velocity"] = (0.7, 0.0)
            gsm.state.players["team_a_2"].update(passing=16, skill=16)
            _, records = _kick(gsm, are, sandbox, "team_a_2", Pass(target, 14), ticks=2)
            record = records[0]["team_a_2"]
            assert math.dist(record["landing_pos"], target) < 5.0      # his own error only
            assert record["receiver"] == "team_a_3"

    def test_a_missed_pass_runs_out_for_a_throw_in(self, build):
        gsm, are, sandbox = build()
        _place(gsm, team_a_2=(50.0, 14.0))
        for i, pid in enumerate(sorted(p for p in gsm.state.players if p != "team_a_2")):
            _place(gsm, **{pid: (2.0 + 2 * i, 59.0)})
        _, records = _kick(gsm, are, sandbox, "team_a_2", Pass((50.0, 2.0), 12))
        restarts = [r["system"]["restart_type"] for r in records if "system" in r]
        assert restarts == ["throw_in"]

    def test_clearance_flies_high_and_far(self, build):
        gsm, are, sandbox = build()
        _place(gsm, team_a_1=(12.0, 30.0))
        trace, _ = _kick(gsm, are, sandbox, "team_a_1", Clear(0.0, 16), ticks=32)
        assert max(b["height"] for b in trace) > 5.0
        assert max(b["position"][0] for b in trace) > 45.0


@pytest.fixture
def no_scatter(monkeypatch):
    """A man with 20 in everything hits what he aims at. In a match nobody does."""
    monkeypatch.setattr("src.foundation.action_resolution_engine.engine.SHOT_ERROR", 0.0)


@pytest.mark.usefixtures("no_scatter")
class TestShots:
    def _shot(self, build, action, **kw):
        gsm, are, sandbox = build(**kw)
        _place(gsm, team_a_4=(88.0, 30.0), team_b_0=(60.0, 5.0))      # empty goal
        for key in ("shooting", "skill"):
            gsm.state.players["team_a_4"][key] = 20
        _, records = _kick(gsm, are, sandbox, "team_a_4", action, ticks=15)
        return gsm, records

    def test_low_shot_goes_in(self, build):
        gsm, _ = self._shot(build, Shoot(0.0, 16))
        assert gsm.state.score["team_a"] == 1

    def test_shot_aimed_over_the_bar_is_a_goal_kick(self, build):
        gsm, records = self._shot(build, Shoot(0.0, 16, height=3.5))
        assert gsm.state.score["team_a"] == 0
        out = next(r["system"] for r in records if "system" in r)
        assert out["over_bar"] and out["restart_type"] == "goal_kick"

    def test_crossbar_sends_the_ball_back(self, build):
        gsm, are, _ = build()
        _place(gsm, team_b_0=(60.0, 5.0))
        _loose_ball(gsm, are, (97.0, 30.0), (25.0, 0.0), height=2.44 - 0.05, vertical=0.6)
        records = are.resolve_tick(1, [])
        for tick in range(2, 4):
            records.update(are.resolve_tick(tick, []))
        assert records["system"]["goal_frame"] == "crossbar"
        assert gsm.state.score["team_a"] == 0

    def test_curve_bends_the_flight(self, build):
        paths = {}
        for curve in (0.0, 1.0):
            gsm, are, sandbox = build()
            _place(gsm, team_a_4=(75.0, 30.0), team_b_0=(60.0, 5.0))
            for key in ("shooting", "skill"):
                gsm.state.players["team_a_4"][key] = 20
            trace, _ = _kick(gsm, are, sandbox, "team_a_4", Shoot(0.0, 14, curve=curve), ticks=8)
            paths[curve] = [b["position"][1] for b in trace]
        assert max(abs(y - 30.0) for y in paths[0.0]) < 0.05
        assert min(paths[1.0]) < 29.5

    def _curled(self, build, curve, foot="right"):
        gsm, are, sandbox = build()
        _place(gsm, team_a_4=(50.0, 30.0))
        for key in ("passing", "skill", "strength"):
            gsm.state.players["team_a_4"][key] = 20
        gsm.state.players["team_a_4"]["foot"] = foot
        trace, records = _kick(gsm, are, sandbox, "team_a_4", Pass((85.0, 30.0), 18, loft=25.0, curve=curve), ticks=26)
        bounce = next(n for n in range(2, len(trace)) if trace[n]["height"] < 0.6 and trace[n]["vertical_velocity"] >= 0.0 or trace[n]["height"] < 0.15)
        return [b["position"] for b in trace[:bounce + 1]], records[0]["team_a_4"]

    def test_a_curled_pass_takes_a_bow_and_comes_down_where_it_was_aimed(self, build):
        """A right foot turns it to the left: from there, kicked along +x, towards smaller y. So it sets out to the other side."""
        straight, plain = self._curled(build, 0.0)
        bow, record = self._curled(build, -0.8)
        assert max(y for _, y in bow) > max(y for _, y in straight) + 1.5
        assert abs(bow[-1][1] - straight[-1][1]) < 0.8 and abs(bow[-1][0] - straight[-1][0]) < 2.5
        assert record["curve"] == -0.8 and record["foot"] == "right" and "curve" not in plain

    def test_the_foot_decides_which_way_it_turns(self, build):
        against = max(abs(y - 30.0) for _, y in self._curled(build, 0.8)[0])
        with_it = max(abs(y - 30.0) for _, y in self._curled(build, 0.8, foot="left")[0])
        assert with_it > 1.5 and against < 0.6 * with_it

    def test_a_pass_in_the_form_of_other_languages_may_have_a_curve(self):
        assert Action.from_tagged({"type": "Pass", "target_pos": [1, 2], "power": 9, "loft": 24, "curve": -0.8}) == Pass((1.0, 2.0), 9, 24.0, -0.8)
        assert Action.from_tagged({"type": "Pass", "target_pos": [1, 2], "power": 9}).curve == 0.0


class TestKeeper:
    def _save_rate(self, build, keeper_y, distance):
        saved = 0
        for seed in range(80):
            gsm, are, _ = build(seed=seed)
            _place(gsm, team_b_0=(99.0, keeper_y))
            _loose_ball(gsm, are, (100.0 - distance, 30.0), (26.0, 0.0), height=0.5, vertical=2.5)
            for tick in range(1, 25):
                are.resolve_tick(tick, [])
                if gsm.state.score["team_a"]:
                    break
            saved += not gsm.state.score["team_a"]
        return saved / 80

    def test_a_shot_at_the_keeper_is_saved_more_often_than_one_he_must_dive_for(self, build):
        assert self._save_rate(build, 30.0, 18.0) > self._save_rate(build, 32.5, 18.0) + 0.15

    def test_more_time_to_react_means_more_saves(self, build):
        assert self._save_rate(build, 32.5, 25.0) > self._save_rate(build, 32.5, 9.0) + 0.1


class TestHeight:
    def test_a_high_ball_passes_over_a_player(self, build):
        gsm, are, _ = build()
        _place(gsm, team_b_2=(52.0, 30.0))
        _loose_ball(gsm, are, (50.0, 30.0), (20.0, 0.0), height=4.0)
        are.resolve_tick(1, [])
        are.resolve_tick(2, [])
        assert gsm.state.ball["carrier_id"] is None
        assert gsm.state.ball["velocity"][0] > 1.8

    def test_cross_is_headed_at_goal(self, build):
        shots = 0
        for seed in range(20):
            gsm, are, _ = build(seed=seed)
            _place(gsm, team_a_4=(93.0, 30.0), team_b_0=(99.5, 30.0))
            _loose_ball(gsm, are, (93.0, 28.0), (0.0, 12.0), height=1.9, by="team_a_3")
            for tick in range(1, 4):
                rec = are.resolve_tick(tick, []).get("team_a_4", {})
                if rec.get("header"):
                    assert rec["action"] == "Shoot" and 0 < rec["xg"] < 0.6
                    shots += 1
                    break
        assert shots >= 10

    def test_fast_ball_cannot_tunnel_through_a_player(self, build):
        touched = 0
        for seed in range(60):
            gsm, are, _ = build(seed=seed)
            _place(gsm, team_b_2=(51.6, 30.0))           # between two tick positions
            _loose_ball(gsm, are, (50.0, 30.0), (33.0, 0.0), height=0.3)
            rec = are.resolve_tick(1, []).get("team_b_2", {})
            touched += "ball_pickup" in rec or "shot_deflection" in rec
        assert touched >= 5


class TestMovement:
    def test_players_accelerate_and_glide_to_a_stop(self, build):
        gsm, are, sandbox = build()
        _place(gsm, team_a_3=(30.0, 15.0))
        sandbox.actions["team_a_3"] = Move(1.0, 0.0, 1.0)
        speeds = []
        for tick in range(1, 25):
            are.resolve_tick(tick, [])
            speeds.append(gsm.state.players["team_a_3"]["velocity"][0])
        rounded = [round(s, 2) for s in speeds]
        assert speeds[0] < 0.1 and rounded == sorted(rounded)
        assert speeds[-1] == pytest.approx(0.91, abs=0.01)      # speed 16: 9.1 m/s
        del sandbox.actions["team_a_3"]
        x = gsm.state.players["team_a_3"]["position"][0]
        for tick in range(25, 45):
            are.resolve_tick(tick, [])
        assert gsm.state.players["team_a_3"]["velocity"] == (0.0, 0.0)
        assert 2.5 < gsm.state.players["team_a_3"]["position"][0] - x < 5.0

class TestContract:
    def test_strategies_see_height_and_momentum_next_to_the_old_fields(self, build):
        gsm, are, sandbox = build()
        _loose_ball(gsm, are, (50.0, 30.0), (10.0, 0.0), height=3.0, vertical=2.0)
        are.resolve_tick(1, [])
        ball = sandbox.seen["team_a_1"]["ball"]
        assert ball["position"] == (50.0, 30.0) and len(ball["velocity"]) == 2
        assert ball["height"] == 3.0 and ball["vertical_velocity"] == pytest.approx(0.2)
        assert gsm.build_player_state("team_a_1")["velocity"] == (0.0, 0.0)

    def test_other_languages_can_pass_the_new_parameters(self):
        chip = Action.from_tagged({"type": "Pass", "target_pos": [1, 2], "power": 9, "loft": 30})
        assert chip == Pass((1.0, 2.0), 9, loft=30.0)
        shot = Action.from_tagged({"type": "Shoot", "angle": 0, "power": 9, "height": 2, "curve": -1})
        assert shot == Shoot(0.0, 9, height=2.0, curve=-1.0)
        assert Action.from_tagged({"type": "Shoot", "angle": 0, "power": 9}) == Shoot(0.0, 9)

    def test_invalid_optional_parameters_fall_back_to_the_engine(self, build):
        gsm, are, sandbox = build()
        _place(gsm, team_a_2=(30.0, 30.0), team_a_3=(45.0, 30.0))
        _, records = _kick(gsm, are, sandbox, "team_a_2",
                           Pass((45.0, 30.0), 14, loft=float("nan")), ticks=2)
        assert records[0]["team_a_2"]["action"] == "Pass"
        assert "loft" not in records[0]["team_a_2"]

class TestOnlyShotsAreSaved:
    """Issue #181 — a pass that the keeper stops is no save and no shot on target."""

    def _stops(self, build, action, seeds=40):
        found = []
        for seed in range(seeds):
            gsm, are, sandbox = build(seed=seed)
            _place(gsm, team_a_4=(82.0, 30.0), team_b_0=(99.0, 30.0))
            _, records = _kick(gsm, are, sandbox, "team_a_4", action, ticks=25)
            found += [r["team_b_0"] for r in records if {
                "goalkeeper_save", "ball_pickup", "shot_deflection"} & set(r.get("team_b_0", {}))]
        return found

    def test_a_hard_pass_into_the_goal_is_collected(self, build):
        stops = self._stops(build, Pass((99.9, 30.0), 20))
        assert stops
        assert not [s for s in stops if s.get("goalkeeper_save") in ("success", "blocked")]
        assert [s for s in stops if s.get("reason") == "claimed"]

    def test_a_shot_is_still_a_save(self, build):
        stops = self._stops(build, Shoot(0.0, 20))
        saves = [s for s in stops if s.get("goalkeeper_save") in ("success", "blocked")]
        assert saves and all(s["saved_from"] == "team_a_4" for s in saves)


def test_a_defender_who_has_to_turn_loses_the_duel_more_often(build):
    """Issue #302: what counts is how much of his own run he has to change to stay with the man on the ball."""
    _, are, _ = build()
    footing = lambda carrier, defender: are.physics.footing({"velocity": carrier}, {"velocity": defender})  # noqa: E731
    along, waits = footing((0.5, 0.0), (0.45, 0.05)), footing((0.7, 0.0), (0.0, 0.0))
    a_little, rushes_past = footing((0.0, 0.3), (-0.3, 0.0)), footing((0.0, 0.3), (-0.5, 0.0))
    assert along > 1.0 and waits > 1.0
    assert 0.5 < rushes_past < a_little < 1.0


def test_nobody_is_pushed_who_already_makes_way_at_a_free_kick(build):
    """The engine enforces the 9.15 m. How a defender gets there is his own business (issue #304)."""
    gsm, are, sandbox = build()
    _place(gsm, team_b_3=(74.0, 30.0), team_b_2=(74.0, 33.0))
    gsm.update_ball_position((70.0, 30.0))
    are._apply_foul_free_kick("team_b", "team_a", (70.0, 30.0), "team_b_3", gsm.build_tick_snapshot(), 0, {})
    moves = are._restart_moves(gsm.build_tick_snapshot(), {"team_b_3": Move(dx=1.0, dy=0.2, speed=1.0), "team_b_2": Move(dx=-1.0, dy=0.0, speed=1.0)}, 1)
    assert "team_b_3" not in moves and "team_b_2" in moves


def test_opponents_leave_the_area_at_a_goal_kick(build):
    """Law 16, whatever their strategy says: they go the shortest way, and our own men may stay."""
    gsm, are, _ = build()
    _place(gsm, team_b_3=(8.0, 30.0), team_b_2=(4.0, 46.0), team_b_1=(30.0, 30.0), team_a_3=(8.0, 34.0))
    are._restart = {"type": "goal_kick", "team": "team_a", "spot": (5.5, 30.0)}
    moves = {pid: move for pid, (move, _) in are._restart_moves(gsm.build_tick_snapshot(), {}, 1).items()}
    assert (moves["team_b_3"].dx, moves["team_b_3"].dy) == (1.0, 0.0) and moves["team_b_2"].dy == 1.0
    assert "team_b_1" not in moves and "team_a_3" not in moves
