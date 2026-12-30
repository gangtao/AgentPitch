"""Described tactics in real matches: any team size, own code, changes, the library and packs (issue #293)."""
import json
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from src import tactics_pack as packs
from src.match_recording import read_ticks
from src.api.http_server import create_app
from src.foundation.config_models import MatchConfig, MatchParams, OutputConfig, PlayerConfig, SimulationConfig, TeamConfig
from src.orchestration.cli import _load_team_baseline
from src.orchestration.tick_engine import TickEngine
from src.strategy_library import list_strategies
from src.tactic import compile_tactic
from src.team_library import strategy_file

ELEVEN = ["GK"] + ["DEF"] * 4 + ["MID"] * 3 + ["FWD"] * 3
FIVE = ["GK", "DEF", "DEF", "MID", "FWD"]


def _play(tmp_path, roles, first, second="", minutes=1):
    def team(side):
        return TeamConfig(team_id=side.replace("_", "-"), name=side, players=[
            PlayerConfig(player_id=f"{side}_{i}", role=role, name=f"P{i}", speed=14, skill=13, strength=13, save=14 if role == "GK" else 0,
                         discipline=12, dribbling=12, stamina=14) for i, role in enumerate(roles)])

    small = len(roles) < 11
    config = MatchConfig(match=MatchParams(seed=4, tick_rate=10, duration_minutes=minutes, field_width=60.0 if small else 105.0,
                                           field_height=40.0 if small else 68.0, match_id="described"),
                         simulation=SimulationConfig(), output=OutputConfig(log_dir=str(tmp_path)), team_a=team("team_a"), team_b=team("team_b"))
    TickEngine().run_match(config, team_codes={"team_a": compile_tactic(first), "team_b": compile_tactic(second)})
    folder = tmp_path / "match_described"
    ticks = list(read_ticks(folder))
    wrong = {a["details"].get("error_message") or a["result"] for t in ticks for a in t["actions"] if str(a["result"]).startswith("callback")}
    assert json.loads((folder / "meta.json").read_text())["fallback_count"] == 0 and not wrong, wrong
    return ticks


@pytest.mark.parametrize("roles", [FIVE, ELEVEN], ids=["5v5", "11v11"])
def test_a_tactic_without_a_formation_plays_with_any_squad(tmp_path, roles):
    ticks = _play(tmp_path, roles, "style: high_press\nplayers: {forwards: {shooting: more}}")
    passes = {a["team"] for t in ticks for a in t["actions"] if a["action"] == "Pass"}
    assert passes == {"team_a", "team_b"}


def test_a_match_with_everything_in_it(tmp_path):
    text = """formation: 4-3-3
formation_without_ball: 4-5-1
team: {marking: man_to_man, pressers: three, after_losing_the_ball: counter_press, after_winning_the_ball: counter, corners: short}
players:
  DM: {role: anchor, look_for: [ST], mark: playmaker}
  LCB: {mark: 9}
  ST: {role: false_nine}
playmakers: DM
changes:
  - when: {from_minute: 45}
    team: {mentality: very_defensive, corner_defence: zonal}
"""
    ticks = _play(tmp_path, ELEVEN, text, "style: relational_play\nformation: 4-3-3\nteam: {marking: mixed}", minutes=2)
    assert len(ticks) > 1000


def test_own_code_replaces_one_decision(tmp_path):
    """The keeper of the first team walks to a corner flag; everybody else plays on."""
    code = """formation: 4-3-3
code: |
  def goalkeeper(g):
      return g["go"](g["at"](0.02, 2.0), 1.0)
"""
    ticks = _play(tmp_path, ELEVEN, code)
    x, y = ticks[250]["player_positions"]["team_a_0"]
    assert x < 6 and y < 6
    assert any(a["action"] == "Pass" and a["team"] == "team_a" for t in ticks for a in t["actions"])


def test_the_library_plays_a_description(tmp_path):
    folder = tmp_path / "strategies"
    folder.mkdir()
    (folder / "otters.yaml").write_text("name: Otters\nstyle: mid_block\n", encoding="utf-8")
    assert strategy_file(tmp_path, "otters") == folder / "otters.yaml"
    assert [(name, meta.language) for name, meta in list_strategies(tmp_path)] == [("otters", "tactic")]
    code, meta, language = _load_team_baseline("team_a", str(folder / "otters.yaml"))
    assert language == meta["language"] == "python" and "def decide(" in code
    (folder / "otters.yaml").write_text("style: mid_blok\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="did you mean 'mid_block'"):
        _load_team_baseline("team_a", str(folder / "otters.yaml"))


def test_the_api_saves_only_what_can_be_played(tmp_path):
    client = TestClient(create_app(log_dir=str(tmp_path), seed_defaults=False))
    made = client.post("/api/strategies", json={"name": "herons", "language": "tactic"})
    assert made.status_code == 201 and (tmp_path / "strategies/herons.yaml").exists()
    bad = client.put("/api/strategies/herons", json={"source": "team: {tempo: quick}"})
    assert bad.status_code == 422 and "team → tempo" in bad.json()["detail"]
    assert client.put("/api/strategies/herons", json={"source": "team: {tempo: fast}"}).status_code == 200
    assert client.get("/api/strategies/herons").json()["source"] == "team: {tempo: fast}"
    assert client.post("/api/strategies", json={"name": "x", "language": "tactic", "source": "a: ["}).status_code == 422
    assert client.post("/api/tactics/check", json={"source": "style: wing_play"}).json()["problem"] is None
    assert {s["id"] for s in client.get("/api/tactics/settings").json()["team"]} >= {"passing", "marking"}


def test_packs_carry_descriptions(tmp_path):
    team = yaml.safe_dump({"team_id": "otters", "name": "Otters", "strategy": "otters",
                           "players": [{"name": f"P{i}", "role": role} for i, role in enumerate(ELEVEN)]}).encode()
    info = {"id": "river-league", "name": "River League", "version": "1.0.0", "kind": "league"}
    files = {"teams/otters.yaml": team, "strategies/otters.yaml": b"style: direct_play\n"}
    packs.install(tmp_path, packs.read_pack(packs.pack_bytes(info, files)))
    assert Path(strategy_file(tmp_path, "otters")).read_text() == "style: direct_play\n"
    assert dict(list_strategies(tmp_path))["otters"].language == "tactic"
    with pytest.raises(packs.PackError, match="strategies/otters.yaml: style: unknown style"):
        packs.read_pack(packs.pack_bytes(info, {**files, "strategies/otters.yaml": b"style: total_football\n"}))


def test_the_team_defends_as_a_block(tmp_path):
    """Real back fours stand within 3.5 m of one line and the whole team is 26 m long (tracking data); nobody stands on a team-mate's toes."""
    from statistics import mean, median
    ticks = _play(tmp_path, ELEVEN, "formation: 4-3-3", "formation: 4-4-2", minutes=6)
    depth, length, close, owner, since = [], [], [], None, 0
    for t in ticks:
        if not t["ball_possession"]:
            continue
        if t["ball_possession"][:6] != owner:
            owner, since = t["ball_possession"][:6], t["tick"]
        men = {side: [p for pid, p in t["player_positions"].items() if pid[:6] == side and not pid.endswith("_0")] for side in ("team_a", "team_b")}
        close += [sum(abs(a[0] - b[0]) < 2 and abs(a[1] - b[1]) < 2 for i, a in enumerate(own) for b in own[:i]) for own in men.values()]
        side = "team_b" if owner == "team_a" else "team_a"
        goal = 0.0 if t["player_positions"][f"{side}_0"][0] < 52.5 else 105.0
        if t["tick"] - since > 50 and 45 < abs(t["ball_position"][0] - goal) < 65:
            x = sorted(abs(p[0] - goal) for p in men[side])
            depth.append(x[3] - x[0])
            length.append(x[-1] - x[0])
    assert len(depth) > 50
    assert median(depth) < 8.0 and median(length) < 37.0      # one short match: this varies between 27 and 36 m from match to match
    assert mean(close) < 0.2
