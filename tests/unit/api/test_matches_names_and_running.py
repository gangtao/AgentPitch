"""The list of matches: who met in a cup or league, and what is being played now."""
import json
from unittest import mock

import pytest
from fastapi.testclient import TestClient

from src.api.http_server.app import create_app


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(str(tmp_path), seed_defaults=True))


def _play(home, match_id):
    folder = home / "matches" / f"match_{match_id}"
    folder.mkdir(parents=True)
    (folder / "meta.json").write_text(json.dumps({
        "match_id": match_id, "final_score": {"team_a": 1, "team_b": 0}, "tick_count": 600, "seed": 3,
        "teams": {"team_a": {"name": "Red Lions", "color": "#d62839"}, "team_b": {"name": "Blue Sharks"}}}))


def _cup(home, teams):
    folder = home / "cups" / "cup_c1"
    folder.mkdir(parents=True)
    (folder / "cup.json").write_text(json.dumps({
        "cup_id": "c1", "name": "Spring Cup", "status": "complete", "teams": teams,
        "rounds": [{"round_number": 1, "matches": [{"match_id": "cup-c1-R1M1", "team_a_slot": 1, "team_b_slot": 2}]}]}))


def test_a_cup_match_names_the_two_who_met(client, tmp_path):
    """Two strategies in the shirts of the config: the shirts would say the same in every match."""
    _play(tmp_path, "cup-c1-R1M1")
    _cup(tmp_path, [{"slot": 1, "strategy_name": "press"}, {"slot": 2, "strategy_name": "low", "team": "herons", "name": "Green Herons"}])
    [row] = client.get("/api/matches").json()
    assert row["contest"] == {"name": "Spring Cup", "team_a": "press", "team_b": "Green Herons"}


def test_other_matches_have_no_contest(client, tmp_path):
    _play(tmp_path, "m1")
    _play(tmp_path, "cup-gone-R1M1")     # its cup was deleted
    assert [row["contest"] for row in client.get("/api/matches").json()] == [None, None]


def test_a_result_shows_the_shirts(client, tmp_path):
    _play(tmp_path, "m1")
    assert client.get("/api/matches").json()[0]["team_colors"] == {"team_a": "#d62839", "team_b": None}      # old matches have none


def test_a_broken_cup_file_does_not_break_the_list(client, tmp_path):
    _play(tmp_path, "m1")
    (tmp_path / "cups" / "cup_x").mkdir(parents=True)
    (tmp_path / "cups" / "cup_x" / "cup.json").write_text('{"teams": [1, 2]}')
    assert len(client.get("/api/matches").json()) == 1


def test_a_match_that_is_being_played_is_listed_with_its_teams(client):
    process = mock.MagicMock(pid=1)
    process.poll.return_value = None
    with mock.patch("subprocess.Popen", return_value=process):
        assert client.post("/api/matches", json={"config_name": "11v11-18min", "match_id": "m1", "team_a": "red", "team_b": "blue"}).status_code == 202
    [row] = client.get("/api/matches/running").json()
    assert (row["match_id"], row["team_names"]) == ("m1", {"team_a": "Red Lions", "team_b": "Blue Sharks"})
    assert client.get("/api/matches/m1/status").json()["team_names"] == row["team_names"]

    process.poll.return_value = 0
    assert client.get("/api/matches/running").json() == []


def test_a_strategy_for_today_does_not_change_the_name_on_the_scoreboard(client):
    client.post("/api/strategies", json={"name": "press", "source": "def decide(g, p, h):\n    return Hold()\n"})
    process = mock.MagicMock(pid=1)
    process.poll.return_value = None
    with mock.patch("subprocess.Popen", return_value=process):
        client.post("/api/matches", json={"config_name": "11v11-18min", "match_id": "m1", "team_a": "red", "team_b": "blue", "strategy_a": "press"})
    assert client.get("/api/matches/running").json()[0]["team_names"]["team_a"] == "Red Lions"
