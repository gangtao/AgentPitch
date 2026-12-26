"""Issue #226 — whole matches reach the viewer, quickly."""
import json

import pytest
from fastapi.testclient import TestClient

from src.api.http_server.app import create_app


@pytest.fixture
def client(tmp_path):
    folder = tmp_path / "matches" / "match_long"
    folder.mkdir(parents=True)
    (folder / "meta.json").write_text(json.dumps({"match_id": "long", "total_ticks": 10800}))
    (folder / "events.jsonl").write_text("".join(json.dumps({"tick": t, "ball_height": 0.5}) + "\n" for t in range(10800)))
    return TestClient(create_app(log_dir=str(tmp_path), seed_defaults=False)), folder


def test_pages_cover_the_match(client):
    http, _ = client
    ticks = []
    for offset in (0, 10000):
        page = http.get(f"/api/match/ticks?match_id=long&limit=10000&offset={offset}").json()
        assert (page["total_ticks"], page["offset"], page["limit"]) == (10800, offset, 10000)
        ticks += page["ticks"]
    assert [t["tick"] for t in ticks] == list(range(10800))
    assert http.get("/api/match/ticks?match_id=long&offset=20000").json()["ticks"] == []


def test_numbers_a_browser_cannot_read_are_replaced(client):
    http, folder = client
    (folder / "events.jsonl").write_text('{"tick": 0, "x": NaN}\n\n{"tick": 1, "x": 2.5}\n')
    page = http.get("/api/match/ticks?match_id=long")
    assert "NaN" not in page.text and [t["tick"] for t in page.json()["ticks"]] == [0, 1]
