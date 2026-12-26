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
    assert tactics["red"] == {"strategy": "baseline", "source": "team"}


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


def test_a_match_needs_only_teams(client, spawn):
    response = client.post("/api/matches", json={"config_name": "11v11", "team_b": "red5", "match_id": "m1"})
    assert response.status_code == 202
    cmd = spawn.call_args[0][0]
    assert (cmd[cmd.index("--team-a") + 1], cmd[cmd.index("--team-b") + 1]) == ("red", "red5")   # red: from the config
    assert cmd[cmd.index("--strategy-a") + 1].endswith("baseline.py")


def test_cup_and_league_of_teams(client, spawn):
    teams = [{"team": slug} for slug in ("red", "blue", "red5", "blue5")]
    cup = client.post("/api/cups", json={"name": "C", "config_name": "11v11", "bracket_size": 4, "entrants": teams}).json()
    entries = client.get(f"/api/cups/{cup['cup_id']}").json()["teams"]
    assert {(e["team"], e["name"]) for e in entries} >= {("red", "Red Lions"), ("blue", "Blue Sharks")}
    league = client.post("/api/leagues", json={"name": "L", "config_name": "11v11", "entrants": teams}).json()
    assert {row["name"] for row in client.get(f"/api/leagues/{league['league_id']}").json()["standings"]} >= {"Red Lions"}
    again = client.post(f"/api/cups/{cup['cup_id']}/rerun")
    entries = client.get(f"/api/cups/{again.json()['cup_id']}").json()["teams"]
    assert {e.get("team") for e in entries} == {"red", "blue", "red5", "blue5"}


def test_the_squad_goes_to_the_model(client):
    async def fake(*cmd, **_):
        fake.cmd = cmd
        raise FileNotFoundError("stop here")
    with mock.patch("asyncio.create_subprocess_exec", fake):
        client.post("/api/strategies/generate", json={"name": "x", "prompt": "Press high.", "provider": "p", "model": "m", "team": "red"})
    prompt = fake.cmd[fake.cmd.index("--prompt") + 1]
    assert prompt.startswith("Press high.") and "for the team Red Lions" in prompt and "0: GK Leo" in prompt
