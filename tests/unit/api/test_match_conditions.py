"""A match config holds the conditions of a match, and no teams (issue #328)."""
import json
from pathlib import Path
from unittest import mock

import pytest
import yaml
from fastapi.testclient import TestClient

from src import tactics_pack
from src.api.http_server import match_configs
from src.api.http_server.app import create_app
from src.foundation.config_loader import ConfigError, load_config

CONDITIONS = {"seed": 1, "tick_rate": 10, "duration_minutes": 18, "field_width": 105.0, "field_height": 68.0}
TEAMS = {"team_a": "red", "team_b": "blue"}
BUILT_IN = list(match_configs.BUILT_IN)


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(str(tmp_path), seed_defaults=True))


@pytest.fixture
def spawn():
    with mock.patch("subprocess.Popen", return_value=mock.MagicMock(pid=1)) as popen:
        yield popen


def names(client):
    return [c["name"] for c in client.get("/api/config/match").json()]


def write(home: Path, name: str, content: dict) -> None:
    (home / "configs" / f"{name}.yaml").write_text(yaml.safe_dump({"output": {"log_dir": "./logs"}, **content}))


def install_pack(home: Path, **configs: dict) -> None:
    team = {"team_id": "otters", "name": "Otters", "players": [{"role": "GK"}] + [{"role": "DEF"}] * 10}
    files = {"teams/otters.yaml": team, "teams/herons.yaml": {**team, "team_id": "herons", "name": "Herons"},
             **{f"configs/{name}.yaml": content for name, content in configs.items()}}
    data = tactics_pack.pack_bytes({"id": "river", "name": "River League", "version": "1", "kind": "league"},
                                   {name: yaml.safe_dump(content).encode() for name, content in files.items()})
    tactics_pack.install(home, tactics_pack.read_pack(data))


def test_built_in_configs_say_in_their_name_what_they_are():
    for name, config in match_configs.BUILT_IN.items():
        n, minutes = config["match"]["players_per_side"], config["match"]["duration_minutes"]
        assert name == f"{n}v{n}-{minutes}min" and set(config) == {"match"}
    assert match_configs.BUILT_IN["11v11-18min"]["match"]["field_width"] == 105.0


def test_the_list_shows_conditions(client):
    assert names(client) == BUILT_IN
    first = client.get("/api/config/match").json()[0]["summary"]
    assert first == {"players": 11, "duration_min": 18, "tick_rate": 10, "field_w": 105.0, "field_h": 68.0, "seed": 42}


def test_a_config_is_saved_without_teams(client, tmp_path):
    assert client.put("/api/config/match/7v7-20min", json={"match": {**CONDITIONS, "players_per_side": 7}}).status_code == 200
    saved = yaml.safe_load((tmp_path / "configs" / "7v7-20min.yaml").read_text())
    assert set(saved) == {"match", "output"} and saved["match"]["players_per_side"] == 7
    assert names(client) == [*BUILT_IN, "7v7-20min"]
    assert client.put("/api/config/match/x", json={"match": {**CONDITIONS, "players_per_side": 12}}).status_code == 422


@pytest.mark.parametrize("url, body", [
    ("/api/matches", {"match_id": "m", "team_a": "red", "team_b": "red5"}),
    ("/api/arena", {"format": "3-match", "team_a": "red5", "team_b": "red"}),
    ("/api/cups", {"name": "C", "bracket_size": 4, "entrants": [{"team": t} for t in ("red", "blue", "red5", "blue")]}),
    ("/api/leagues", {"name": "L", "entrants": [{"team": "red"}, {"team": "red5"}]}),
])
def test_every_team_must_have_the_players(client, spawn, url, body):
    said = client.post(url, json={"config_name": "11v11-18min", **body})
    assert said.status_code == 422 and said.json()["detail"] == "Red Lions (5) starts with 5 players, and 11v11-18min is 11 against 11"
    assert said.json()["code"] == "config.team_size"
    spawn.assert_not_called()


def test_a_strategy_alone_needs_the_teams_of_an_old_config(client, spawn, tmp_path):
    body = {"match_id": "m", "strategy_a": "baseline", "strategy_b": "baseline"}
    assert client.post("/api/matches", json={"config_name": "11v11-18min", **body}).json()["code"] == "config.no_squad"
    write(tmp_path, "old", {"match": CONDITIONS, **TEAMS})
    assert client.post("/api/matches", json={"config_name": "old", **body}).status_code == 202


def test_configs_from_before_still_open_and_play(client, spawn, tmp_path):
    write(tmp_path, "derby", {"match": {**CONDITIONS, "duration_minutes": 30}, **TEAMS})
    write(tmp_path, "inline", {"match": CONDITIONS, "team_a": {"name": "A", "players": [{"role": "GK"}] * 7},
                               "team_b": {"name": "B", "players": [{"role": "GK"}] * 7}})
    listed = {c["name"]: c["summary"]["players"] for c in client.get("/api/config/match").json()}
    assert (listed["derby"], listed["inline"]) == (11, 7)
    assert client.get("/api/config/match/derby").json()["match"]["players_per_side"] == 11
    assert "team_a" not in client.get("/api/config/match/inline").json()
    assert client.post("/api/matches", json={"config_name": "derby", "match_id": "m"}).status_code == 202
    cmd = spawn.call_args[0][0]
    assert cmd[cmd.index("--team-a") + 1] == "red"


def test_a_pack_that_repeats_a_built_in_config_does_not_clutter_the_list(client, spawn, tmp_path):
    teams = {"team_a": "otters", "team_b": "herons"}
    install_pack(tmp_path, **{"river-18min": {"match": CONDITIONS, **teams}, "long": {"match": {**CONDITIONS, "duration_minutes": 30}, **teams}})
    assert names(client) == [*BUILT_IN, "long"]
    # it is still there, opens and plays by its name
    assert client.get("/api/config/match/river-18min").status_code == 200
    assert client.post("/api/matches", json={"config_name": "river-18min", "match_id": "m"}).status_code == 202
    # and is shown when the built-in one is something else, or gone
    changed = {"match": {**match_configs.BUILT_IN["11v11-18min"]["match"], "duration_minutes": 20}}
    client.put("/api/config/match/11v11-18min", json=changed)
    assert "river-18min" in names(client)


def test_what_the_user_made_is_always_in_the_list(client, tmp_path):
    client.put("/api/config/match/my-final", json={"match": {**CONDITIONS, "players_per_side": 11}})
    assert "my-final" in names(client)
    install_pack(tmp_path, **{"river-18min": {"match": CONDITIONS, "team_a": "otters", "team_b": "herons"}})
    client.put("/api/config/match/river-18min", json={"match": {**CONDITIONS, "players_per_side": 11}})
    assert "river-18min" in names(client)         # saved by the user, so it is the user's


def test_the_built_in_configs_of_older_versions_give_way(client, tmp_path):
    old = {"match": {**CONDITIONS, "field_width": 100.0, "field_height": 60.0}, **TEAMS}
    write(tmp_path, "11v11", old)
    assert names(client) == BUILT_IN and client.get("/api/config/match/11v11").status_code == 200
    write(tmp_path, "11v11", {**old, "match": {**old["match"], "duration_minutes": 45}})
    assert "11v11" in names(client)


def test_the_command_line(client, tmp_path):
    path = str(tmp_path / "configs" / "11v11-18min.yaml")
    assert load_config(path, teams=TEAMS).team_a.name == "Red Lions"
    with pytest.raises(ConfigError, match="--team-a and --team-b"):
        load_config(path)
    with pytest.raises(ConfigError, match="starts with 5 players, the match config says 11 per side"):
        load_config(path, teams={**TEAMS, "team_b": "blue5"})
    write(tmp_path, "old", {"match": CONDITIONS, **TEAMS})
    assert load_config(str(tmp_path / "configs" / "old.yaml")).team_b.name == "Blue Sharks"


@pytest.mark.parametrize("match, taken, name", [
    ({}, [], "11v11-18min"),
    ({}, ["11v11-18min"], "11v11-18min-105x68"),
    ({"field_width": 60.5, "players_per_side": 7}, ["7v7-18min", "7v7-18min-60_5x68"], "7v7-18min-60_5x68-2"),
])
def test_the_name_proposed_for_a_new_config(match, taken, name):
    quickjs = pytest.importorskip("quickjs")
    code = Path("src/api/http_server/static/config-match.js").read_text(encoding="utf-8")
    code = code[code.index("export function nameFor"):]
    context = quickjs.Context()
    context.eval(code[len("export "):code.index("\n}\n") + 2])
    values = {**CONDITIONS, "field_width": 105, "field_height": 68, "players_per_side": 11, **match}
    assert context.eval(f"nameFor({json.dumps(values)}, {json.dumps(taken)})") == name


def test_the_form_has_no_teams():
    code = Path("src/api/http_server/static/config-match.js").read_text(encoding="utf-8")
    assert "match-team" not in code and "/api/config/teams" not in code and "players_per_side" in code
