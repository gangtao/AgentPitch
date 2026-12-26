"""The tactics guide and the hint in the LLM form (issue #238)."""
import pytest
from fastapi.testclient import TestClient

from src.api.http_server.app import create_app


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(str(tmp_path), seed_defaults=False))


def test_guide(client):
    groups = client.get("/api/tactics").json()["groups"]
    roles = next(group for group in groups if group["id"] == "roles")["topics"]
    nine = next(topic for topic in roles if topic["title"] == "False nine")
    assert nine["id"] == "roles-false-nine" and "伪9" in nine["aliases"] and nine["choice"]


def test_hint_says_what_the_model_gets(client):
    body = client.post("/api/tactics/match", json={"prompt": "Formation: 4-3-3.\nStyle: High press."}).json()
    named = [t["title"] for t in body["topics"] if t["named"]]
    assert named == ["4-3-3", "High press"]
    assert "Mezzala" in [t["title"] for t in body["topics"] if not t["named"]]
    plain = client.post("/api/tactics/match", json={"prompt": "play well"}).json()
    assert plain["topics"] == [] and 0 < plain["chars"] < body["chars"]


def test_skill_download(client):
    response = client.get("/api/tactics/skill.zip")
    assert response.headers["content-type"] == "application/zip" and response.content[:2] == b"PK"
