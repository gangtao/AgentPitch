"""Issue #102 — injuries through the real engine, substitutions and log."""

from __future__ import annotations

import pytest

import src.core.player_movement_system as pms
from src.core.physics.players import top_speed
from src.api.http_server.match_stats import compute_match_stats
from src.core.game_state_manager import GameStateManager
from src.foundation.action import Move, Pass, Shoot, Tackle
from src.foundation.action_resolution_engine import ActionResolutionEngine
from src.foundation.formation_and_role_system import compute_anchors
from src.orchestration.tick_engine import TickEngine
from tests.integration.action_resolution_engine.test_realism_issue_30 import ScriptedSandbox
from tests.integration.test_substitutions_match import _config, _play

QUIET = {"injury_base_rate": 0.0, "fouls_enabled": False}


@pytest.fixture
def build(tmp_path):
    def _build(**sim):
        cfg = _config(tmp_path, **{**QUIET, **sim})
        gsm = GameStateManager(cfg, compute_anchors(cfg))
        gsm.state.phase = "IN_PLAY"
        sandbox = ScriptedSandbox()
        return gsm, ActionResolutionEngine(gsm, pms, sandbox, None), sandbox
    return _build


def _hurt(gsm, pid, severity):
    gsm.injure(pid, severity, 0, 10_000)


class TestPerformance:
    @pytest.mark.parametrize("severity,factor", [("knock", 0.9), ("minor", 0.75), ("major", 0.45)])
    def test_running_slows_by_the_severity_factor(self, build, severity, factor):
        gsm, are, sandbox = build(injuries_enabled=False)
        player = gsm.state.players["team_a_3"]
        player["position"] = (40.0, 5.0)   # clear of everyone
        _hurt(gsm, "team_a_3", severity)
        sandbox.actions["team_a_3"] = Move(1.0, 0.0, 1.0)
        for tick in range(1, 50):          # until he is at full speed
            are.resolve_tick(tick, [])
        assert player["velocity"][0] == pytest.approx(0.1 * top_speed(14) * factor, rel=0.02)

    def test_passing_gets_less_accurate(self, build):
        def error(severity):
            total = 0.0
            for tick in range(1, 60):
                gsm, are, sandbox = build(injuries_enabled=False)
                if severity:
                    _hurt(gsm, "team_a_3", severity)
                gsm.transfer_possession(None, "team_a_3")
                sandbox.actions["team_a_3"] = Pass((70.0, 30.0), 10)
                x, y = are.resolve_tick(tick, [])["team_a_3"]["landing_pos"]
                total += ((x - 70.0) ** 2 + (y - 30.0) ** 2) ** 0.5
            return total
        assert error("major") > error("minor") > error(None)

    def test_shooting_tackling_and_saving_share_the_factor(self, build):
        gsm, are, _ = build()
        for pid in ("team_a_0", "team_a_1", "team_a_4"):
            # The engine reads players through both of these views.
            views = (lambda: gsm.build_tick_snapshot()["players"][pid],
                     lambda: gsm.build_player_state(pid))
            fit = [are._health_factor(view()) for view in views]
            _hurt(gsm, pid, "minor")
            assert [are._health_factor(view()) for view in views] == [
                pytest.approx(f * 0.75) for f in fit]

    def test_injured_keeper_saves_less(self, build):
        def saves(severity):
            gsm, are, _ = build()
            if severity:
                _hurt(gsm, "team_b_0", severity)
            snap = gsm.build_tick_snapshot()
            return sum(are._attempt_goalkeeper_save("team_b_0", (100.0, 33.0), (3.0, 0.0), snap, t)[0]
                       != "missed" for t in range(1500))
        assert saves("major") < saves(None)


class TestOccurrence:
    def _tackle(self, build, **sim):
        gsm, are, sandbox = build(injury_tackle_prob=1.0, **sim)
        gsm.state.players["team_a_3"]["position"] = (50.0, 30.0)
        gsm.state.players["team_b_3"]["position"] = (51.2, 30.0)
        gsm.transfer_possession(None, "team_a_3")
        sandbox.actions["team_b_3"] = Tackle("team_a_3")
        return gsm, are, are.resolve_tick(20, [])

    def test_challenge_injures_the_tackled_player(self, build):
        gsm, _, records = self._tackle(build, injury_major_share=0.0, injury_minor_share=1.0)
        assert records["team_a_3"]["injury"] == "minor"
        assert records["team_a_3"]["injured_by"] == "team_b_3"
        assert gsm.state.players["team_a_3"]["injury_severity"] == "minor"
        assert "system" not in records

    def test_major_injury_stops_play_with_a_dropped_ball(self, build):
        gsm, are, records = self._tackle(build, injury_major_share=1.0)
        system = records["system"]
        assert system["restart_type"] == "dropped_ball"
        assert system["injured_player"] == "team_a_3"
        assert system["kicker_id"] != "team_a_3"
        assert are.dead_ball() == (20, system["kicker_id"])

    def test_disabled(self, build):
        _, _, records = self._tackle(build, injuries_enabled=False, injury_major_share=1.0)
        assert not any("injury" in r for r in records.values())

    def test_strain_needs_a_sprint(self, build):
        gsm, are, sandbox = build(injury_base_rate=1.0, injury_major_share=0.0)
        sandbox.actions["team_a_3"] = Move(1.0, 0.0, 1.0)
        sandbox.actions["team_a_2"] = Move(1.0, 0.0, 0.5)
        records = are.resolve_tick(1, [])
        assert records["team_a_3"]["injury_cause"] == "strain"
        assert "injury" not in records["team_a_2"]


class TestManDown:
    def _stoppage(self, build, *, hurt, bench=True):
        gsm, _, _ = build()
        engine = TickEngine()
        if bench:
            engine._subs = engine._build_substitution_manager(gsm.config, gsm)
        for pid in hurt:
            _hurt(gsm, pid, "major")
        return gsm, engine._replace_players(gsm, {}, "s1", False, frozenset()) + engine._withdraw_injured(gsm, frozenset())

    def test_replaced_when_a_change_is_available(self, build):
        gsm, events = self._stoppage(build, hurt=["team_a_1"])
        assert [(e["player_off"], e["reason"]) for e in events] == [("team_a_1", "injury")]
        assert gsm.state.players["team_a_1"]["injury_severity"] == "none"
        assert len(gsm.build_tick_snapshot()["players"]) == 10

    def test_leaves_the_team_short_without_a_bench(self, build):
        gsm, events = self._stoppage(build, hurt=["team_a_1"], bench=False)
        assert events[0]["withdrawal"] is True
        assert "team_a_1" not in gsm.build_tick_snapshot()["players"]
        assert gsm.state.players["team_a_1"]["yellow_cards"] == 0

    def test_keeper_plays_on_without_a_replacement(self, build):
        gsm, events = self._stoppage(build, hurt=["team_a_0"], bench=False)
        assert events == [] and "team_a_0" in gsm.build_tick_snapshot()["players"]

    def test_team_is_not_reduced_below_the_minimum(self, build):
        gsm, events = self._stoppage(
            build, hurt=["team_a_1", "team_a_2", "team_a_3", "team_a_4"], bench=False)
        assert len(events) == 2      # 5 → 3 players, 60% of the line-up


def test_full_match_is_reproducible_and_counted(tmp_path):
    knobs = dict(injury_tackle_prob=0.9, injury_base_rate=0.02)     # so many that even a quiet match has some
    events, meta = _play(_config(tmp_path / "a", **knobs))
    again, _ = _play(_config(tmp_path / "b", **knobs))
    assert events == again
    logged = [a for e in events for a in e["actions"] if a["details"].get("injury")]
    assert logged
    stats = compute_match_stats(events, meta)
    assert sum(t["injuries"] for t in stats["teams"].values()) == len(logged)
    assert sum(p["injuries"] for p in stats["players"].values()) == len(logged)
