"""Issue #101 — substitutions through the real engine, log and statistics."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from src.match_recording import read_ticks
from src.api.http_server.match_stats import compute_match_stats
from src.core.game_state_manager import GameStateManager
from src.foundation.config_loader import load_config
from src.foundation.config_models import (
    MatchConfig, MatchParams, OutputConfig, PlayerConfig, SimulationConfig, TeamConfig,
)
from src.foundation.formation_and_role_system import compute_anchors
from src.orchestration.tick_engine import TickEngine
from src.tactic import compile_tactic

BASELINE = compile_tactic("{}")      # the base tactic, for a squad of any size
ROLES = ["GK", "DEF", "DEF", "MID", "FWD"]


def _pc(pid, role, **kw):
    base = dict(speed=14, skill=12, strength=12, save=12 if role == "GK" else 0,
                discipline=10, dribbling=10, stamina=4)
    return PlayerConfig(player_id=pid, role=role, name=pid.upper(), **{**base, **kw})


def _team(tid, bench=("GK", "DEF", "MID", "FWD")):
    return TeamConfig(
        team_id=tid.replace("_", "-"), name=tid,
        players=[_pc(f"{tid}_{i}", r) for i, r in enumerate(ROLES)],
        bench=[_pc(f"{tid}_{5 + i}", r, number=20 + i) for i, r in enumerate(bench)])


def _config(tmp_path, seed=3, bench=("GK", "DEF", "MID", "FWD"), minutes=1, **sim):
    return MatchConfig(
        match=MatchParams(seed=seed, tick_rate=10, duration_minutes=minutes,
                          field_width=100.0, field_height=60.0, match_id="subs"),
        simulation=SimulationConfig(**sim), output=OutputConfig(log_dir=str(tmp_path)),
        team_a=_team("team_a", bench), team_b=_team("team_b", bench))


def _play(cfg, code=BASELINE):
    TickEngine().run_match(cfg, team_codes={"team_a": code, "team_b": code})
    d = Path(cfg.output.log_dir) / "match_subs"
    events = list(read_ticks(d))
    return events, json.loads((d / "meta.json").read_text())


@pytest.fixture(scope="module")
def played(tmp_path_factory):
    """One finished match shared by the read-only assertions."""
    # A seed with a dead ball late enough: with the wrong one nobody gets the chance to change.
    return _play(_config(tmp_path_factory.mktemp("subs"), minutes=3, seed=4))


def _subs(events):
    return [(e["tick"], a["details"]) for e in events for a in e["actions"]
            if a["action"] == "Substitution"]


class TestGsm:
    def test_bench_is_not_on_the_pitch(self, tmp_path):
        cfg = _config(tmp_path)
        gsm = GameStateManager(cfg, compute_anchors(cfg))
        assert set(gsm.build_tick_snapshot()["players"]) == {
            f"{t}_{i}" for t in ("team_a", "team_b") for i in range(5)}
        assert len(gsm.benches["team_a"]) == 4

    def test_swap_starts_fresh_in_the_same_slot(self, tmp_path):
        cfg = _config(tmp_path)
        gsm = GameStateManager(cfg, compute_anchors(cfg))
        old = gsm.state.players["team_a_1"]
        old.update(current_health=10.0, yellow_cards=1, last_action_tick=5, position=(20.0, 50.0))
        gsm.transfer_possession(None, "team_a_1")
        off = gsm.substitute("team_a_1", gsm.benches["team_a"][2])   # a MID into a DEF slot

        new = gsm.state.players["team_a_1"]
        assert off == "team_a_1" and gsm.occupants["team_a_1"] == "team_a_7"
        assert (new["current_health"], new["yellow_cards"], new["number"]) == (100.0, 0, 22)
        assert new["role"] == "DEF"
        assert new["position"] == (50.0, 60.0)
        assert new["formation_position"] == old["formation_position"]
        assert gsm.state.ball["carrier_id"] is None
        assert gsm.build_player_state("team_a_1")["cooldown_remaining"] == 0


class TestMatch:
    def test_changes_are_logged_within_the_limits(self, played):
        events, meta = played
        subs = _subs(events)
        assert subs, "a tired 5-a-side team with a bench should make changes"
        for team in ("team_a", "team_b"):
            mine = [(t, d) for t, d in subs if d["team"] == team]
            assert len(mine) <= 4                       # bench size
            assert len({t for t, _ in mine}) <= 4       # 3 windows + half-time
            on = [d["player_on"] for _, d in mine]
            assert len(on) == len(set(on))              # nobody returns
        assert [p["player_id"] for p in meta["teams"]["team_a"]["bench"]] == [
            f"team_a_{i}" for i in range(5, 9)]

    def test_how_a_player_looks_is_stored_and_changes_nothing(self, tmp_path):
        looks = [{"skin": 4, "hair": "none"}, {"build": "strong", "beard": False}]
        played = []
        for name, (first, sub) in {"plain": (None, None), "looks": looks}.items():
            folder = tmp_path / name
            folder.mkdir()
            cfg = _config(folder, minutes=1)
            raw = yaml.safe_load(cfg.model_dump_json())
            raw["output"]["log_dir"] = str(folder)
            team = raw["team_a"]
            team["players"][3]["look"], team["bench"][1]["look"] = first, sub
            played.append(_play(MatchConfig.model_validate_json(json.dumps(raw))))
        (plain, before), (same, after) = played
        assert "look" not in before["teams"]["team_a"]["roster"][3]
        assert after["teams"]["team_a"]["roster"][3]["look"] == looks[0] and after["teams"]["team_a"]["bench"][1]["look"] == looks[1]
        assert [t["player_positions"] for t in plain] == [t["player_positions"] for t in same]

    def test_the_tactic_says_when(self, tmp_path):
        first = {}
        for when in ("early", "late"):
            events, _ = _play(_config(tmp_path / when, minutes=9, injuries_enabled=False), compile_tactic(f"team: {{substitutions: {when}}}"))
            first[when] = next((tick for tick, _ in _subs(events)), len(events))      # late in a short match there may be no stoppage left
        assert first["early"] < first["late"]
        events, _ = _play(_config(tmp_path / "never", minutes=3, injuries_enabled=False), compile_tactic("team: {substitutions: only_when_hurt}"))
        assert not [d for _, d in _subs(events) if d["reason"] == "tactical"]

    def test_a_strategy_may_ask_all_the_time(self, tmp_path):
        """Only a stoppage lets somebody on, and the limits hold."""
        code = "def decide(g, me, history):\n    if g['restart_kicker'] == g['my_player_id']:\n        return Pass(target_pos=(50.0, 1.0), power=20)\n    return Substitute()\n"
        events, _ = _play(_config(tmp_path), code)
        for team in ("team_a", "team_b"):
            assert 0 < len([1 for _, d in _subs(events) if d["team"] == team]) <= 4

    def test_deterministic(self, played, tmp_path):
        a, _ = played
        b, _ = _play(_config(tmp_path, minutes=3))
        assert _subs(a) == _subs(b) and a[-1] == b[-1]

    @pytest.mark.parametrize("kwargs", [{"substitutions_enabled": False}, {"bench": ()}])
    def test_no_changes_when_disabled_or_without_bench(self, tmp_path, kwargs):
        events, _ = _play(_config(tmp_path, **kwargs))
        assert _subs(events) == []

    def test_statistics_belong_to_people_not_slots(self, played):
        events, meta = played
        stats = compute_match_stats(events, meta)
        tick, sub = _subs(events)[0]
        on, off = stats["players"][sub["player_on"]], stats["players"][sub["player_off"]]
        assert on["started"] is False and off["started"] is True
        assert on["ticks_played"] + off["ticks_played"] <= len(events)
        assert off["ticks_played"] == sum(1 for e in events if e["tick"] < tick)
        assert stats["teams"][sub["team"]]["substitutions"] >= 1
        # Entering at the halfway line is not distance run by the old player.
        assert off["distance_run"] < 1.0 * off["ticks_played"]


def test_stats_resolve_scorer_after_a_substitution():
    meta = {"match_id": "m", "teams": {
        "team_a": {"roster": [{"player_id": "team_a_4", "role": "FWD", "number": 9}],
                   "bench": [{"player_id": "team_a_5", "role": "FWD", "number": 19}]},
        "team_b": {"roster": [{"player_id": "team_b_0", "role": "GK", "number": 1}]}}}

    def goal(tick):
        return {"tick": tick, "player_positions": {}, "actions": [
            {"player_id": "team_b_0", "team": "team_b", "action": "Hold", "result": "ok",
             "details": {"goal_scored": "team_a", "scored_by": "team_a_4"}}]}
    swap = {"tick": 2, "player_positions": {}, "actions": [
        {"player_id": "system", "team": "system", "action": "Substitution", "result": "ok",
         "details": {"substitution": True, "team": "team_a", "slot": "team_a_4",
                     "player_off": "team_a_4", "player_on": "team_a_5", "reason": "fatigue"}}]}
    stats = compute_match_stats([goal(1), swap, goal(3)], meta)
    assert stats["players"]["team_a_4"]["goals"] == 1
    assert stats["players"]["team_a_5"]["goals"] == 1


class TestConfig:
    def _write(self, tmp_path, bench):
        teams = tmp_path / "teams"
        teams.mkdir()
        for slug in ("red", "blue"):
            team = {"team_id": slug, "name": slug, "players": [{"role": r} for r in ROLES]}
            if bench is not None:
                team["bench"] = bench
            (teams / f"{slug}.yaml").write_text(yaml.safe_dump(team))
        path = tmp_path / "m.yaml"
        path.write_text(yaml.safe_dump({
            "match": {"seed": 1, "tick_rate": 10, "duration_minutes": 1,
                      "field_width": 100.0, "field_height": 60.0, "match_id": "m"},
            "output": {"log_dir": str(tmp_path / "logs")}, "team_a": "red", "team_b": "blue"}))
        return str(path)

    def test_bench_ids_continue_after_the_starters(self, tmp_path):
        cfg = load_config(self._write(tmp_path, [{"role": "DEF"}, {"role": "FWD", "name": "Zed"}]))
        assert [(p.player_id, p.name) for p in cfg.team_b.bench] == [
            ("team_b_5", "Player 6"), ("team_b_6", "Zed")]

    def test_bench_is_optional(self, tmp_path):
        assert load_config(self._write(tmp_path, None)).team_a.bench == []

    def test_bench_size_is_limited(self):
        with pytest.raises(ValidationError):
            _team("team_a", bench=("DEF",) * 16)
def test_play_waits_until_the_change_is_made(played):
    """The man goes off, then the other one comes on, then the ball is played: it used to be a line in the log only."""
    events, _ = played
    seen = 0
    for i, t in enumerate(events):
        for a in t["actions"]:
            d = a["details"]
            if not d.get("substitution") or "on_tick" not in d:
                continue
            seen += 1
            assert d["off_tick"] <= d["on_tick"] and 15 <= d["on_tick"] - t["tick"] <= 90
            meanwhile = [e for e in events[i:] if e["tick"] < d["on_tick"]]
            assert not any(e["ball_possession"] and x["action"] in ("Pass", "Shoot") and x["result"] == "ok" for e in meanwhile[1:] for x in e["actions"])
            spots = [e["player_positions"][d["slot"]] for e in meanwhile if d["slot"] in e["player_positions"]]
            assert all(abs(x - 50.0) < 6.0 and min(y, 60.0 - y) < 1.5 for x, y in spots), spots[:3]
    assert seen
