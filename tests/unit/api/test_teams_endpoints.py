"""Tests for /api/config/teams REST endpoints (Task E2)."""
import pytest
import tempfile
from pathlib import Path
from fastapi.testclient import TestClient
import yaml

from src.api.http_server.app import create_app


def _valid_team(team_id: str = "red", name: str = "Red Lions") -> dict:
    """Return a minimal valid TeamConfigPayload-shaped dict."""
    return {
        "team_id": team_id,
        "name": name,
        "players": [
            {"role": "GK", "save": 16, "name": "GK"},
            {"role": "DEF"},
            {"role": "DEF"},
            {"role": "MID"},
            {"role": "FWD"},
        ],
    }


@pytest.fixture
def temp_dir():
    """Provide an empty tmp data_home (no configs dir pre-created)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def client(temp_dir):
    """TestClient with seed_defaults=False so we control the data layout."""
    app = create_app(str(temp_dir), seed_defaults=False)
    return TestClient(app)


# ---------------------------------------------------------------------------
# GET /api/config/teams (list)
# ---------------------------------------------------------------------------

def test_list_teams_empty_when_dir_missing(client):
    """GET /api/config/teams returns {"teams": {}} when teams dir absent."""
    resp = client.get("/api/config/teams")
    assert resp.status_code == 200
    assert resp.json() == {"teams": {}, "tactics": {}}


def test_list_teams_populated(client, temp_dir):
    """GET /api/config/teams returns all teams keyed by slug."""
    teams_dir = temp_dir / "configs" / "teams"
    teams_dir.mkdir(parents=True)

    red = _valid_team("red", "Red Lions")
    blue = _valid_team("blue", "Blue Tigers")
    with open(teams_dir / "red.yaml", "w") as f:
        yaml.safe_dump(red, f)
    with open(teams_dir / "blue.yaml", "w") as f:
        yaml.safe_dump(blue, f)

    resp = client.get("/api/config/teams")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body["teams"].keys()) == {"red", "blue"}
    assert body["teams"]["red"]["name"] == "Red Lions"
    assert body["teams"]["blue"]["name"] == "Blue Tigers"


# ---------------------------------------------------------------------------
# GET /api/config/teams/{slug}
# ---------------------------------------------------------------------------

def test_get_team_happy_path(client, temp_dir):
    teams_dir = temp_dir / "configs" / "teams"
    teams_dir.mkdir(parents=True)
    payload = _valid_team("red", "Red Lions")
    with open(teams_dir / "red.yaml", "w") as f:
        yaml.safe_dump(payload, f)

    resp = client.get("/api/config/teams/red")
    assert resp.status_code == 200
    body = resp.json()
    assert body["team_id"] == "red"
    assert body["name"] == "Red Lions"
    assert len(body["players"]) == 5


def test_get_team_missing_returns_404(client):
    resp = client.get("/api/config/teams/nope")
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"]


# ---------------------------------------------------------------------------
# PUT /api/config/teams/{slug}
# ---------------------------------------------------------------------------

def test_put_team_creates_new(client, temp_dir):
    resp = client.put("/api/config/teams/red", json=_valid_team("red"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["slug"] == "red"
    assert body["created"] is True
    assert "modified_iso" in body

    # File written
    saved = temp_dir / "configs" / "teams" / "red.yaml"
    assert saved.exists()
    with open(saved) as f:
        on_disk = yaml.safe_load(f)
    assert on_disk["team_id"] == "red"
    assert on_disk["name"] == "Red Lions"


def test_put_team_updates_existing(client, temp_dir):
    # First PUT creates
    resp1 = client.put("/api/config/teams/red", json=_valid_team("red", "Red Lions"))
    assert resp1.status_code == 200
    assert resp1.json()["created"] is True

    # Second PUT updates
    updated = _valid_team("red", "Red Dragons")
    resp2 = client.put("/api/config/teams/red", json=updated)
    assert resp2.status_code == 200
    body = resp2.json()
    assert body["slug"] == "red"
    assert body["created"] is False

    # Disk reflects new name
    saved = temp_dir / "configs" / "teams" / "red.yaml"
    with open(saved) as f:
        on_disk = yaml.safe_load(f)
    assert on_disk["name"] == "Red Dragons"


def test_put_team_400_when_team_id_mismatches_slug(client):
    payload = _valid_team("red", "Red Lions")
    resp = client.put("/api/config/teams/blue", json=payload)
    assert resp.status_code == 400
    assert "team_id" in resp.json()["detail"]


def test_put_team_422_when_too_few_players(client):
    bad = {
        "team_id": "red",
        "name": "Red",
        "players": [
            {"role": "GK", "save": 16},
            {"role": "DEF"},
        ],
    }
    resp = client.put("/api/config/teams/red", json=bad)
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# DELETE /api/config/teams/{slug}
# ---------------------------------------------------------------------------

def test_delete_team_happy_path(client, temp_dir):
    teams_dir = temp_dir / "configs" / "teams"
    teams_dir.mkdir(parents=True)
    with open(teams_dir / "red.yaml", "w") as f:
        yaml.safe_dump(_valid_team("red"), f)

    resp = client.delete("/api/config/teams/red")
    assert resp.status_code == 200
    body = resp.json()
    assert body == {"slug": "red", "deleted": True}
    assert not (teams_dir / "red.yaml").exists()


def test_delete_team_missing_returns_404(client):
    resp = client.delete("/api/config/teams/nope")
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"]


def test_a_team_in_a_config_from_before_can_be_deleted(client, temp_dir):
    """A config holds conditions; teams in old ones do not hold a team back (issue #328)."""
    teams_dir = temp_dir / "configs" / "teams"
    teams_dir.mkdir(parents=True)
    with open(teams_dir / "red.yaml", "w") as f:
        yaml.safe_dump(_valid_team("red"), f)

    # Create a match config that references team red
    configs_dir = temp_dir / "configs"
    match_yaml = {
        "team_a": "red",
        "team_b": "blue",
        "match": {"match_id": "example"},
    }
    with open(configs_dir / "example.yaml", "w") as f:
        yaml.safe_dump(match_yaml, f)

    assert client.delete("/api/config/teams/red").status_code == 200
    assert client.get("/api/config/match").json()[0]["summary"]["players"] is None



def test_bench_round_trips_and_is_omitted_when_absent(client):
    """Issue #101: the bench survives PUT → GET; teams without one stay clean."""
    team = _valid_team()
    assert client.put("/api/config/teams/red", json=team).status_code == 200
    assert "bench" not in client.get("/api/config/teams/red").json()
    team["bench"] = [{"role": "FWD", "name": "Nova", "penalty": 15}]
    assert client.put("/api/config/teams/red", json=team).status_code == 200
    assert client.get("/api/config/teams/red").json()["bench"] == team["bench"]
    team["bench"] = [{"role": "FWD"}] * 16
    assert client.put("/api/config/teams/red", json=team).status_code == 422


def test_aerial_attributes_round_trip_and_are_bounded(client):
    """Issue #131: height, jumping and heading survive PUT → GET."""
    team = _valid_team()
    team["players"][1].update(height_cm=193, jumping=17, heading=18)
    assert client.put("/api/config/teams/red", json=team).status_code == 200
    saved = client.get("/api/config/teams/red").json()["players"][1]
    assert (saved["height_cm"], saved["jumping"], saved["heading"]) == (193, 17, 18)
    for bad in (dict(height_cm=120), dict(jumping=0), dict(heading=21)):
        broken = _valid_team()
        broken["players"][1].update(bad)
        assert client.put("/api/config/teams/red", json=broken).status_code == 422


def test_looks_round_trip_and_typos_are_refused(client):
    team = _valid_team()
    team["players"][1]["look"] = {"skin": 5, "hair": "none", "beard": False}
    assert client.put("/api/config/teams/red", json=team).status_code == 200
    saved = client.get("/api/config/teams/red").json()["players"]
    assert saved[1]["look"] == team["players"][1]["look"] and "look" not in saved[2]
    for bad in ({"skin": 7}, {"hair": "green"}, {"build": "tall"}, {"hiar": "red"}):
        broken = _valid_team()
        broken["players"][1]["look"] = bad
        assert client.put("/api/config/teams/red", json=broken).status_code == 422


def test_mental_attributes_round_trip_and_are_bounded(client):
    """Issue #216."""
    mental = dict(vision=18, decisions=7, composure=12, anticipation=15, off_ball=9, positioning=11, flair=20, teamwork=16, temperament=6)
    team = _valid_team()
    team["players"][1].update(mental)
    assert client.put("/api/config/teams/red", json=team).status_code == 200
    saved = client.get("/api/config/teams/red").json()["players"][1]
    assert {k: saved[k] for k in mental} == mental
    for key in mental:
        broken = _valid_team()
        broken["players"][1][key] = 21
        assert client.put("/api/config/teams/red", json=broken).status_code == 422


def test_the_default_teams_are_rated_and_a_copy_without_ratings_gets_them(tmp_path):
    """The men of a line were all the same, and with decisions of 8 they stood on the ball."""
    from src.api.http_server.app import _seed_default_data
    from src.api.http_server.default_teams import DEFAULT_TEAMS
    from src.foundation.config_models import PlayerConfig
    teams = tmp_path / "configs" / "teams"
    teams.mkdir(parents=True)
    bare = {**DEFAULT_TEAMS["red"], **{line: [{"name": p["name"], "role": p["role"]} for p in DEFAULT_TEAMS["red"][line]] for line in ("players", "bench")}}
    mine = {**bare, "color": "#123456"}
    (teams / "red.yaml").write_text(yaml.safe_dump(bare))
    (teams / "blue.yaml").write_text(yaml.safe_dump({**mine, "team_id": "blue"}))
    _seed_default_data(tmp_path)
    assert yaml.safe_load((teams / "red.yaml").read_text()) == DEFAULT_TEAMS["red"]
    assert yaml.safe_load((teams / "blue.yaml").read_text())["color"] == "#123456"            # somebody's own
    for slug, team in DEFAULT_TEAMS.items():
        men = team["players"] + team.get("bench", [])
        assert all(8 <= p["decisions"] <= 18 and set(p) - {"role", "name"} <= set(PlayerConfig.model_fields) for p in men)
        assert len({tuple(p[k] for k in ("speed", "skill", "strength", "decisions", "passing")) for p in men}) == len(men)
        shipped = yaml.safe_load((Path("data/configs/teams") / f"{slug}.yaml").read_text())
        assert shipped == {key: value for key, value in team.items() if key != "strategy"}
