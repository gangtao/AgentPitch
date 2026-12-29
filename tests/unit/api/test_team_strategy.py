"""Teams and their tactics over HTTP (issue #239)."""
from unittest import mock

import pytest
import yaml
from fastapi.testclient import TestClient

from src.api.http_server.app import create_app


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(str(tmp_path), seed_defaults=True))


@pytest.fixture
def spawn():
    with mock.patch("subprocess.Popen", return_value=mock.MagicMock(pid=1)) as popen:
        yield popen


def test_built_in_teams_play_the_baseline(client):
    tactics = client.get("/api/config/teams").json()["tactics"]
    assert (tactics["red"]["strategy"], tactics["red"]["source"], tactics["red"]["formation"]) == ("baseline", "team", "auto")
    assert tactics["red"]["description"].startswith("The base tactic")


def test_a_new_installation_can_play_at_once(client, spawn):
    """Every team has a strategy of its own that exists, and for every config there are two teams."""
    library = client.get("/api/config/teams").json()
    assert library["teams"] and {t["source"] for t in library["tactics"].values()} == {"team"}
    configs = client.get("/api/config/match").json()
    assert [c["name"] for c in configs] == ["11v11-18min", "11v11-90min", "5v5-18min"]
    for config in configs:
        home, away = [slug for slug, team in library["teams"].items() if len(team["players"]) == config["summary"]["players"]][:2]
        body = {"config_name": config["name"], "match_id": f"m-{config['name']}", "team_a": home, "team_b": away}
        assert client.post("/api/matches", json=body).status_code == 202


def test_duplicate_a_team(client):
    response = client.post("/api/config/teams/red/copy")
    assert (response.status_code, response.json()) == (201, {"slug": "red_copy", "name": "Red Lions copy"})
    before = client.get("/api/config/teams/red").json()
    assert client.get("/api/config/teams/red_copy").json() == {**before, "team_id": "red_copy", "name": "Red Lions copy"}
    assert client.post("/api/config/teams/ghosts/copy").status_code == 404


@pytest.fixture
def old_config(client, tmp_path):
    """The config that versions before #328 wrote: with two teams."""
    (tmp_path / "configs" / "11v11.yaml").write_text(yaml.safe_dump({
        "match": {"seed": 42, "tick_rate": 10, "duration_minutes": 18, "field_width": 100.0, "field_height": 60.0},
        "output": {"log_dir": "./logs"}, "team_a": "red", "team_b": "blue"}))


def test_older_clients_may_still_name_a_strategy(client, spawn, old_config):
    client.post("/api/strategies", json={"name": "press", "source": "def decide(g, p, h):\n    return Hold()\n"})
    match = {"config_name": "11v11", "match_id": "m1", "team_a": "red", "strategy_a": "press"}
    assert client.post("/api/matches", json=match).status_code == 202
    cmd = spawn.call_args[0][0]
    assert cmd[cmd.index("--strategy-a") + 1].endswith("press.py")
    cup = client.post("/api/cups", json={"name": "C", "config_name": "11v11", "bracket_size": 4,
                                         "strategies": ["press", "baseline"] * 2}).json()
    assert {t["name"] for t in client.get(f"/api/cups/{cup['cup_id']}").json()["teams"]} == {"press", "baseline"}


def test_a_config_that_names_a_strategy_still_opens(client, tmp_path, old_config):
    path = tmp_path / "configs" / "11v11.yaml"
    path.write_text(path.read_text() + "strategy_a: press\n")
    config = client.get("/api/config/match/11v11").json()
    assert config["team_a"] == "red" and "strategy_a" not in config


def test_give_a_team_its_tactics(client, tmp_path):
    client.post("/api/strategies", json={"name": "press", "source": "def decide(g, p, h):\n    return Hold()\n"})
    before = client.get("/api/config/teams/red").json()
    response = client.put("/api/config/teams/red/strategy", json={"strategy": "press"})
    assert response.json()["tactics"] == {"strategy": "press", "source": "team"}
    assert client.get("/api/config/teams/red").json() == {**before, "strategy": "press"}

    assert client.put("/api/config/teams/red/strategy", json={"strategy": "ghost"}).status_code == 404
    assert client.put("/api/config/teams/ghosts/strategy", json={"strategy": "press"}).status_code == 404
    assert client.put("/api/config/teams/red/strategy", json={"strategy": None}).json()["tactics"]["source"] == "baseline"
    assert "strategy" not in yaml.safe_load((tmp_path / "configs" / "teams" / "red.yaml").read_text())


def test_a_match_needs_only_teams(client, spawn, old_config):
    response = client.post("/api/matches", json={"config_name": "11v11", "team_b": "red5", "match_id": "m1"})
    assert response.status_code == 202
    cmd = spawn.call_args[0][0]
    assert (cmd[cmd.index("--team-a") + 1], cmd[cmd.index("--team-b") + 1]) == ("red", "red5")   # red: from the config
    assert cmd[cmd.index("--strategy-a") + 1].endswith("baseline.yaml")


def test_cup_and_league_of_teams(client, spawn, old_config):
    teams = [{"team": slug} for slug in ("red", "blue", "red5", "blue5")]
    cup = client.post("/api/cups", json={"name": "C", "config_name": "11v11", "bracket_size": 4, "entrants": teams}).json()
    entries = client.get(f"/api/cups/{cup['cup_id']}").json()["teams"]
    assert {(e["team"], e["name"]) for e in entries} >= {("red", "Red Lions"), ("blue", "Blue Sharks")}
    league = client.post("/api/leagues", json={"name": "L", "config_name": "11v11", "entrants": teams}).json()
    assert {row["name"] for row in client.get(f"/api/leagues/{league['league_id']}").json()["standings"]} >= {"Red Lions"}


def test_the_squad_goes_to_the_model(client):
    async def fake(*cmd, **_):
        fake.cmd = cmd
        raise FileNotFoundError("stop here")
    with mock.patch("asyncio.create_subprocess_exec", fake):
        client.post("/api/strategies/generate", json={"name": "x", "prompt": "Press high.", "provider": "p", "model": "m", "team": "red"})
    prompt = fake.cmd[fake.cmd.index("--prompt") + 1]
    assert prompt.startswith("Press high.") and "for the team Red Lions" in prompt and "0: GK Leo" in prompt


def test_a_described_tactic_says_what_it_is_called(client):
    client.post("/api/strategies", json={"name": "river_press", "language": "tactic", "source": "name: River  press\nformation: 4-3-3\n"})
    assert client.get("/api/strategies/river_press").json()["title"] == "River press"
    client.post("/api/strategies", json={"name": "code", "source": "def decide(g, p, h):\n    return Hold()\n"})
    assert client.get("/api/strategies/code").json()["title"] == ""
