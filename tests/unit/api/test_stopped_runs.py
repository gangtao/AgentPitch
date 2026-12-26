"""Issue #225 — a series, cup or league whose process has gone does not run for ever."""
import json

import pytest
from fastapi.testclient import TestClient

from src.api.http_server.app import create_app


class _Process:
    def __init__(self, code):
        self.code, self.stopped = code, False

    def poll(self):
        return self.code

    def terminate(self):
        self.stopped = True


CASES = [("arena", "series", "/api/arena"), ("cups", "cup", "/api/cups"), ("leagues", "league", "/api/leagues")]


def _write(root, folder, kind, status="running", **more):
    path = root / folder / f"{kind}_x1" / f"{kind}.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({f"{kind}_id": "x1", "name": "n", "status": status, **more}))
    return path


@pytest.mark.parametrize("folder, kind, url", CASES)
def test_left_over_from_an_earlier_server(tmp_path, folder, kind, url):
    path = _write(tmp_path, folder, kind)
    client = TestClient(create_app(log_dir=str(tmp_path), seed_defaults=False))
    assert client.get(url).json()[0]["status"] == "errored"
    assert "server stopped" in json.loads(path.read_text())["error"]


@pytest.mark.parametrize("folder, kind, url", CASES)
@pytest.mark.parametrize("code, status", [(None, "running"), (1, "errored")])
def test_process_ended_early(tmp_path, folder, kind, url, code, status):
    app = create_app(log_dir=str(tmp_path), seed_defaults=False)
    path = _write(tmp_path, folder, kind)
    runs = getattr(app.state, "running_series" if kind == "series" else f"running_{kind}s")
    runs["x1"] = {"popen": _Process(code)}
    client = TestClient(app)
    assert client.get(url).json()[0]["status"] == status
    assert client.get(f"{url}/x1").json()["status"] == status
    assert ("exit code 1" in path.read_text()) == (code == 1)


@pytest.mark.parametrize("folder, kind, url", CASES)
def test_finished_ones_and_known_reasons_stay(tmp_path, folder, kind, url):
    done = _write(tmp_path, folder, kind, status="complete")
    before = done.read_text()
    create_app(log_dir=str(tmp_path), seed_defaults=False)
    assert done.read_text() == before


def test_series_records_why_it_failed(tmp_path):
    from src.orchestration.cli import _record_series_failure

    path = _write(tmp_path, "arena", "series")
    _record_series_failure(str(tmp_path / "arena"), "x1", "Team B: no strategy\n(no key)")
    data = json.loads(path.read_text())
    assert (data["status"], data["error"]) == ("errored", "Team B: no strategy (no key)")
    _record_series_failure(None, None, "not an arena run")  # nothing to record, no error


@pytest.mark.parametrize("cascade, left", [(False, True), (True, False)])
def test_delete_league(tmp_path, cascade, left):
    app = create_app(log_dir=str(tmp_path), seed_defaults=False)
    path = _write(tmp_path, "leagues", "league", matchdays=[{"matches": [{"match_id": "m1"}, {}]}])
    match = tmp_path / "matches" / "match_m1"
    match.mkdir(parents=True)
    process = _Process(None)
    app.state.running_leagues["x1"] = {"popen": process}
    client = TestClient(app)
    assert client.delete(f"/api/leagues/x1?cascade={str(cascade).lower()}").status_code == 204
    assert process.stopped and not path.exists() and match.exists() == left
    assert client.delete("/api/leagues/x1").status_code == 404
