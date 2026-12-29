"""Tests for Arena series API endpoints.

Covers GET/POST/DELETE /api/arena and supporting helpers.
All filesystem I/O uses pytest tmp_path; subprocess spawning is mocked.
"""
from __future__ import annotations

import json
import time
import unittest.mock as mock
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api.http_server.app import create_app
from src.api.http_server.series_metadata import (
    series_dir,
    read_series_json,
    write_series_json,
    list_series,
)


# ───────────────────────────────────────────────────────────────────
# Fixtures
# ───────────────────────────────────────────────────────────────────

@pytest.fixture
def data_home(tmp_path: Path) -> Path:
    """Minimal data-home directory with required subdirectories."""
    dh = tmp_path / "data"
    (dh / "configs").mkdir(parents=True)
    (dh / "strategies").mkdir(parents=True)
    (dh / "matches").mkdir(parents=True)
    (dh / "arena").mkdir(parents=True)
    return dh


@pytest.fixture
def app(data_home: Path):
    """FastAPI app wired to the temp data_home."""
    return create_app(str(data_home), seed_defaults=False)


@pytest.fixture
def client(app) -> TestClient:
    return TestClient(app)


def _make_series_json(
    data_home: Path,
    series_id: str,
    started_iso: str = "2026-04-23T14:32:00Z",
    status: str = "complete",
    score: dict | None = None,
    matches: list | None = None,
    fmt: str = "3-match",
) -> dict:
    """Write a series directory + series.json and return the data dict."""
    arena_dir = data_home / "arena"
    s_dir = series_dir(arena_dir, series_id)
    s_dir.mkdir(parents=True, exist_ok=True)
    data = {
        "series_id":     series_id,
        "format":        fmt,
        "status":        status,
        "config_name":   "5v5",
        "started_iso":   started_iso,
        "completed_iso": None,
        "matches":       matches or [],
        "score":         score or {"team_a": 0, "team_b": 0, "ties": 0},
    }
    write_series_json(s_dir, data)
    return data


# ───────────────────────────────────────────────────────────────────
# series_metadata helpers (unit)
# ───────────────────────────────────────────────────────────────────

class TestSeriesMetadataHelpers:
    def test_series_dir_returns_correct_path(self, tmp_path: Path):
        arena = tmp_path / "arena"
        result = series_dir(arena, "abc-123")
        assert result == arena / "series_abc-123"

    def test_read_series_json_success(self, tmp_path: Path):
        s_dir = tmp_path / "series_x"
        s_dir.mkdir()
        data = {"series_id": "x", "status": "running"}
        write_series_json(s_dir, data)
        assert read_series_json(s_dir) == data

    def test_read_series_json_missing_raises(self, tmp_path: Path):
        s_dir = tmp_path / "series_missing"
        s_dir.mkdir()
        with pytest.raises(FileNotFoundError):
            read_series_json(s_dir)

    def test_write_series_json_atomic(self, tmp_path: Path):
        """write_series_json must not leave a .tmp file behind."""
        s_dir = tmp_path / "series_atomic"
        s_dir.mkdir()
        data = {"series_id": "atomic", "status": "running"}
        write_series_json(s_dir, data)
        assert (s_dir / "series.json").exists()
        assert not (s_dir / "series.json.tmp").exists()

    def test_list_series_empty_when_no_arena_dir(self, tmp_path: Path):
        arena = tmp_path / "missing_arena"
        assert list_series(arena) == []

    def test_list_series_empty_when_no_series_dirs(self, tmp_path: Path):
        arena = tmp_path / "arena"
        arena.mkdir()
        assert list_series(arena) == []

    def test_list_series_sorted_by_started_iso_desc(self, tmp_path: Path):
        arena = tmp_path / "arena"
        arena.mkdir()
        for sid, iso in [("a", "2026-04-20T10:00:00Z"), ("b", "2026-04-22T10:00:00Z")]:
            s = arena / f"series_{sid}"
            s.mkdir()
            write_series_json(s, {"series_id": sid, "started_iso": iso, "format": "3-match",
                                   "status": "complete", "config_name": "5v5",
                                   "completed_iso": None, "matches": [],
                                   "score": {"team_a": 0, "team_b": 0, "ties": 0}})
        result = list_series(arena)
        assert len(result) == 2
        assert result[0]["series_id"] == "b"  # newer first
        assert result[1]["series_id"] == "a"

    def test_list_series_skips_malformed_series_json(self, tmp_path: Path):
        arena = tmp_path / "arena"
        arena.mkdir()
        # Good series
        s_good = arena / "series_good"
        s_good.mkdir()
        write_series_json(s_good, {"series_id": "good", "started_iso": "2026-04-23T00:00:00Z",
                                    "format": "3-match", "status": "complete", "config_name": "x",
                                    "completed_iso": None, "matches": [],
                                    "score": {"team_a": 0, "team_b": 0, "ties": 0}})
        # Bad series (malformed JSON)
        s_bad = arena / "series_bad"
        s_bad.mkdir()
        (s_bad / "series.json").write_text("NOT JSON", encoding="utf-8")

        result = list_series(arena)
        assert len(result) == 1
        assert result[0]["series_id"] == "good"

    def test_list_series_skips_non_series_dirs(self, tmp_path: Path):
        arena = tmp_path / "arena"
        arena.mkdir()
        # A dir without the prefix should be ignored
        (arena / "matches").mkdir()
        assert list_series(arena) == []


# ───────────────────────────────────────────────────────────────────
# GET /api/arena
# ───────────────────────────────────────────────────────────────────

class TestGetArena:
    def test_get_arena_empty_list_when_no_arena_dir(self, data_home: Path, client: TestClient):
        """Returns [] when arena dir doesn't exist yet."""
        import shutil
        shutil.rmtree(data_home / "arena")
        response = client.get("/api/arena")
        assert response.status_code == 200
        assert response.json() == []

    def test_get_arena_empty_list_when_no_series(self, client: TestClient):
        """Returns [] when arena dir exists but contains no series subdirs."""
        response = client.get("/api/arena")
        assert response.status_code == 200
        assert response.json() == []

    def test_get_arena_returns_sorted_summaries(self, data_home: Path, client: TestClient):
        """Returns summaries sorted by started_iso desc."""
        _make_series_json(data_home, "older", started_iso="2026-04-20T10:00:00Z")
        _make_series_json(data_home, "newer", started_iso="2026-04-22T10:00:00Z")

        response = client.get("/api/arena")
        assert response.status_code == 200
        items = response.json()
        assert len(items) == 2
        assert items[0]["series_id"] == "newer"
        assert items[1]["series_id"] == "older"

    def test_get_arena_summary_shape(self, data_home: Path, client: TestClient):
        """Each summary has the expected keys."""
        _make_series_json(data_home, "test-series", score={"team_a": 2, "team_b": 1, "ties": 0})
        response = client.get("/api/arena")
        item = response.json()[0]
        for key in ("series_id", "format", "status", "config_name", "started_iso", "completed_iso", "score"):
            assert key in item, f"Missing key: {key}"


# ───────────────────────────────────────────────────────────────────
# GET /api/arena/{series_id}
# ───────────────────────────────────────────────────────────────────

class TestGetArenaSeries:
    def test_get_series_returns_200_with_full_data(self, data_home: Path, client: TestClient):
        """Returns full series.json including matches array."""
        matches = [{"match_number": 1, "match_id": "m1", "result": "team_a",
                    "final_score": {"team_a": 2, "team_b": 0}}]
        _make_series_json(data_home, "my-series", matches=matches)

        response = client.get("/api/arena/my-series")
        assert response.status_code == 200
        data = response.json()
        assert data["series_id"] == "my-series"
        assert len(data["matches"]) == 1
        assert data["matches"][0]["match_id"] == "m1"

    def test_get_series_returns_404_for_missing_series(self, client: TestClient):
        """Returns 404 when series directory does not exist."""
        response = client.get("/api/arena/nonexistent-series")
        assert response.status_code == 404

    def test_get_series_returns_404_for_missing_series_json(self, data_home: Path, client: TestClient):
        """Returns 404 when directory exists but series.json is absent."""
        s_dir = series_dir(data_home / "arena", "no-json")
        s_dir.mkdir(parents=True)
        # No series.json written
        response = client.get("/api/arena/no-json")
        assert response.status_code == 404


# ───────────────────────────────────────────────────────────────────
# POST /api/arena
# ───────────────────────────────────────────────────────────────────

class TestPostArena:
    BODY = {"config_name": "5v5", "format": "3-match", "strategy_a": "press", "strategy_b": "block"}

    @pytest.fixture(autouse=True)
    def files(self, data_home: Path):
        (data_home / "configs" / "5v5.yaml").write_text("match:\n  seed: 42\nteam_a: reds\nteam_b: blues\n", encoding="utf-8")
        (data_home / "strategies" / "press.py").write_text("def decide(g, p, h): return Hold()")
        (data_home / "strategies" / "block.js").write_text("function decide(g, p, h) { return Hold(); }")
        (data_home / "strategies" / "block.meta.json").write_text(json.dumps({
            "provider": "manual", "model": "hand-written", "language": "javascript",
            "created_by": "manual", "created_at": "2026-01-01T00:00:00Z", "last_modified_at": "2026-01-01T00:00:00Z"}))

    @pytest.fixture
    def spawn(self):
        with mock.patch("subprocess.Popen", return_value=mock.MagicMock(pid=99)) as popen:
            yield popen

    def test_series_plays_the_two_strategies(self, data_home: Path, client: TestClient, spawn):
        response = client.post("/api/arena", json=self.BODY)
        assert response.status_code == 201
        series_id = response.json()["series_id"]
        cmd = spawn.call_args[0][0]
        given = {flag: cmd[cmd.index(flag) + 1] for flag in ("--strategy-a", "--strategy-b", "--season-length", "--arena-id")}
        assert given["--strategy-a"].endswith("press.py")
        assert given["--strategy-b"].endswith("block.js")
        assert (given["--season-length"], given["--arena-id"]) == ("3", series_id)
        assert "--seed" not in cmd

        data = read_series_json(series_dir(data_home / "arena", series_id))
        assert data["strategies"] == {"team_a": "press", "team_b": "block"}
        assert (data["status"], data["matches"], data["score"]) == ("running", [], {"team_a": 0, "team_b": 0, "ties": 0})
        assert client.get("/api/arena").json()[0]["strategies"] == data["strategies"]

    def test_teams_bring_their_tactics(self, data_home: Path, client: TestClient, spawn):
        teams = data_home / "configs" / "teams"
        teams.mkdir()
        (teams / "reds.yaml").write_text("team_id: reds\nname: Reds\nstrategy: press\nplayers: []\n")
        (teams / "blues.yaml").write_text("team_id: blues\nname: Blues\nplayers: []\n")
        body = {"config_name": "5v5", "format": "3-match", "team_a": "reds"}
        response = client.post("/api/arena", json={**body, "team_b": "blues", "strategy_b": "block"})
        assert response.status_code == 201
        cmd = spawn.call_args[0][0]
        assert (cmd[cmd.index("--team-a") + 1], cmd[cmd.index("--team-b") + 1]) == ("reds", "blues")
        assert cmd[cmd.index("--strategy-a") + 1].endswith("press.py")
        assert client.get("/api/arena").json()[0]["names"] == {"team_a": "Reds", "team_b": "Blues (block)"}
        # Blues has no tactics, and there is no baseline here.
        response = client.post("/api/arena", json={**body, "team_b": "blues"})
        assert response.status_code == 404 and "Blues has no strategy" in response.json()["detail"]

    def test_length_and_seed(self, client: TestClient, spawn):
        assert client.post("/api/arena", json={**self.BODY, "format": "5-match", "seed_override": 7}).status_code == 201
        cmd = spawn.call_args[0][0]
        assert (cmd[cmd.index("--season-length") + 1], cmd[cmd.index("--seed") + 1]) == ("5", "7")

    @pytest.mark.parametrize("change, status", [
        ({"config_name": "ghost"}, 404),
        ({"strategy_a": "ghost"}, 404),
        ({"strategy_b": "../secret"}, 422),
        ({"format": "7-match"}, 422),
        ({"team_a_provider": "openai"}, 422),      # models write strategies, they do not play
    ])
    def test_bad_requests_start_nothing(self, data_home: Path, client: TestClient, spawn, change, status):
        assert client.post("/api/arena", json={**self.BODY, **change}).status_code == status
        assert not spawn.called
        assert not list((data_home / "arena").iterdir())


# ───────────────────────────────────────────────────────────────────
# DELETE /api/arena/{series_id}
# ───────────────────────────────────────────────────────────────────

class TestDeleteArenaSeries:
    def test_delete_series_returns_204_and_removes_dir(self, data_home: Path, client: TestClient):
        """204 returned and series directory is removed."""
        _make_series_json(data_home, "to-delete")
        s_dir = series_dir(data_home / "arena", "to-delete")
        assert s_dir.is_dir()

        response = client.delete("/api/arena/to-delete")
        assert response.status_code == 204
        assert not s_dir.exists()

    def test_delete_series_returns_404_when_not_found(self, client: TestClient):
        """404 when series directory doesn't exist."""
        response = client.delete("/api/arena/ghost-series")
        assert response.status_code == 404

    def test_delete_series_cascade_removes_match_dirs(self, data_home: Path, client: TestClient):
        """cascade=true removes associated match directories."""
        match_id = "match-abc"
        match_dir = data_home / "matches" / f"match_{match_id}"
        match_dir.mkdir(parents=True)
        (match_dir / "meta.json").write_text(json.dumps({"match_id": match_id}), encoding="utf-8")

        matches = [{"match_number": 1, "match_id": match_id, "result": "team_a",
                    "final_score": {"team_a": 1, "team_b": 0}}]
        _make_series_json(data_home, "cascade-series", matches=matches)

        response = client.delete("/api/arena/cascade-series?cascade=true")
        assert response.status_code == 204
        # Both the series dir and the match dir must be gone
        assert not series_dir(data_home / "arena", "cascade-series").exists()
        assert not match_dir.exists()

    def test_delete_series_cascade_tolerates_missing_match_dir(self, data_home: Path, client: TestClient):
        """cascade=true succeeds even when a listed match dir is already gone."""
        matches = [{"match_number": 1, "match_id": "already-deleted", "result": "tie",
                    "final_score": {"team_a": 1, "team_b": 1}}]
        _make_series_json(data_home, "grace-series", matches=matches)

        response = client.delete("/api/arena/grace-series?cascade=true")
        assert response.status_code == 204

    def test_delete_series_no_cascade_leaves_match_dirs(self, data_home: Path, client: TestClient):
        """cascade=false (default) does NOT remove associated match dirs."""
        match_id = "keep-me"
        match_dir = data_home / "matches" / f"match_{match_id}"
        match_dir.mkdir(parents=True)

        matches = [{"match_number": 1, "match_id": match_id, "result": "team_b",
                    "final_score": {"team_a": 0, "team_b": 2}}]
        _make_series_json(data_home, "no-cascade-series", matches=matches)

        response = client.delete("/api/arena/no-cascade-series")
        assert response.status_code == 204
        # Match dir should still exist
        assert match_dir.exists()
