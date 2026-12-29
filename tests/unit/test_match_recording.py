"""The recording on disk: written while the match runs, small, and read back whichever version wrote it."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src import match_recording
from src.api.http_server.app import create_app
from src.core.match_log_system import ActionRecord, MatchLog, TickRecord
from src.match_recording import FLUSH_TICKS, read_start, read_ticks

STATIC = Path("src/api/http_server/static")
PLAYERS = [f"{team}_{i}" for team in ("team_a", "team_b") for i in range(3)]


def _record(tick, player, action="Move", result="ok", **details):
    return ActionRecord(player, player[:6], action, result, {"action": action, "result": result, "tick": tick, **details})


def _tick(n: int) -> TickRecord:
    """Everything that can be in a tick: moves, holds, passes, the referee, a sending-off after tick 5, a pause at 8."""
    players = [p for p in PLAYERS if n <= 5 or p != "team_b_1"]
    actions = [_record(n, p, "Hold" if (i + n) % 4 == 0 else "Move") for i, p in enumerate(players)]
    event = None
    if n % 3 == 1:
        event, actions[2] = "pass", _record(n, players[2], "Pass", landing_pos=(12.3456789, 4.0), receiver="team_a_0")
    if n == 4:
        actions.insert(0, ActionRecord("system", "system", "Substitution", "ok", {"substitution": True, "slot": "team_a_1", "team": "team_a"}))
        actions.append(ActionRecord("system", "system", "Hold", "ok", {"out_of_bounds": True, "action": "Hold", "result": "ok", "tick": n}))
    if n == 7:
        actions[1] = _record(n, players[1], "Hold", fallback_substituted=True, error="ä")
    return TickRecord(
        tick=n, ball_position=(1 / 3 + n, 34.0), ball_height=0.125, ball_possession=(None, "team_a", "team_b")[n % 3],
        score={"team_a": n // 6, "team_b": 0}, player_positions={p: [i + n / 7, 60 - i / 3] for i, p in enumerate(players)},
        actions=[] if n == 8 else actions, is_key_event=event is not None or n == 9, event_type=event)


def _old(tr: TickRecord) -> dict:
    """The tick as version 1 wrote it."""
    return json.loads(json.dumps(MatchLog._tick_dict(tr)))


def _log(folder, ticks, close=True) -> MatchLog:
    log = MatchLog("m")
    log.set_match_meta({"total_ticks": 1000, "tick_rate": 10, "seed": 3})
    log.set_strategy_codes({"team_a": "a = 1"})
    log.open(str(folder))
    log.record_phase_transition(0, "pre_match", "kick_off")
    for n in range(ticks):
        log.record_tick(_tick(n))
    if close:
        log.finalize({"final_score": {"team_a": 1, "team_b": 0}})
        log.serialize(str(folder))
    return log


def _rounded(tick: dict) -> dict:
    return {**tick, "ball_position": [round(v, 3) for v in tick["ball_position"]],
            "player_positions": {p: [round(v, 3) for v in spot] for p, spot in tick["player_positions"].items()}}


def test_everything_comes_back_with_places_to_the_millimetre(tmp_path):
    log = _log(tmp_path, 12)
    assert list(read_ticks(log.match_dir)) == [_rounded(_old(_tick(n))) for n in range(12)]
    assert log._ticks == [], "they are on disk, not in memory"


def test_an_old_recording_reads_the_same(tmp_path):
    old = [_old(_tick(n)) for n in range(12)]
    (tmp_path / "events.jsonl").write_text("\n".join(map(json.dumps, old)))
    assert list(read_ticks(tmp_path)) == old
    plain = list(read_ticks(_log(tmp_path / "new", 12).match_dir, routine=False))
    assert plain == [_rounded(t) for t in read_ticks(tmp_path, routine=False)]
    assert not any(match_recording.is_routine(a) for t in plain for a in t["actions"])
    text = match_recording.to_text({}, old).encode()
    assert list(match_recording.decode(text.splitlines())) == [_rounded(t) for t in old]


def test_the_same_match_gives_the_same_bytes(tmp_path):
    first, second = (_log(tmp_path / name, 130).match_dir for name in "ab")
    for name in ("events.jsonl.gz", "meta.json"):
        assert (first / name).read_bytes() == (second / name).read_bytes()


def test_it_is_small():
    line = match_recording.Encoder().tick(_old(TickRecord(
        tick=5, ball_position=(50.123456789, 34.0), ball_possession="team_a", score={"team_a": 0, "team_b": 0},
        player_positions={p: [10 / 3, 20 / 3] for p in PLAYERS}, actions=[_record(5, p) for p in PLAYERS],
        is_key_event=False, event_type=None))).splitlines()[1]
    assert json.loads(line) == {"tick": 5, "ball": [50123, 34000, 0], "own": "team_a", "score": [0, 0], "pos": [3333, 6667] * 6}


def test_a_match_in_progress_and_one_that_was_cut_off_can_be_read(tmp_path):
    log = _log(tmp_path, FLUSH_TICKS + 7, close=False)
    folder = log.match_dir
    assert [t["tick"] for t in read_ticks(folder)] == list(range(FLUSH_TICKS))
    assert read_start(folder)["seed"] == 3 and match_recording.last_tick(folder / "events.jsonl.gz") == FLUSH_TICKS - 1
    assert not (folder / "meta.json").exists() and (folder / "strategy_team_a.py").read_text() == "a = 1"
    whole = (folder / "events.jsonl.gz").read_bytes()
    for size in (len(whole) - 1, len(whole) // 2, 30, 5, 0):
        (folder / "events.jsonl.gz").write_bytes(whole[:size])
        numbers = [t["tick"] for t in read_ticks(folder)]
        assert numbers == list(range(len(numbers)))
        assert len(numbers) > 5 or size < 100


def test_an_old_result_does_not_survive_a_new_match(tmp_path):
    folder = tmp_path / "match_m"
    folder.mkdir()
    for name in ("meta.json", "events.jsonl", "perf.jsonl"):
        (folder / name).write_text("{}")
    _log(tmp_path, 1, close=False)
    assert sorted(p.name for p in folder.iterdir()) == ["events.jsonl.gz", "strategy_team_a.py"]


def test_numbers_that_are_none(tmp_path):
    log = MatchLog("m")
    log.open(str(tmp_path))
    bad = float("nan")
    log.record_tick(TickRecord(0, (bad, 1.0), None, {"team_a": 0, "team_b": 0}, {"team_a_0": [bad, 2.0]},
                               [_record(0, "team_a_0", "Pass", landing_pos=(bad, 1.0))], False, None))
    log.finalize({})
    (tick,) = read_ticks(log.serialize(str(tmp_path)))
    assert tick["ball_position"] == [None, 1.0] and tick["player_positions"]["team_a_0"] == [None, 2.0]
    assert tick["actions"][0]["details"]["landing_pos"] == [None, 1.0]


def test_the_times_of_the_ticks_are_summed_up(tmp_path):
    log = MatchLog("m")
    for n in range(1, 101):
        log.record_tick_perf({"tick": n, "tick_total_ms": float(n), "snapshot_ms": 1.0, "callbacks_ms": n / 2,
                              "players": {"team_a_0": {"lang": "rust", "serial_ms": 0.5, "exec_ms": n / 10}}})
    log.finalize({})
    perf = json.loads((log.serialize(str(tmp_path)) / "perf.json").read_text())
    assert perf["active_ticks"] == 100
    assert perf["tick_total_ms"] == {"mean": 50.5, "p50": 50.5, "p95": 95.05, "p99": 99.01}
    assert perf["by_language"]["rust"]["exec_ms"]["p50"] == 5.05


# ── The server ───────────────────────────────────────────────────────

@pytest.fixture
def http(tmp_path):
    return TestClient(create_app(log_dir=str(tmp_path), seed_defaults=False))


def test_the_server_hands_out_the_recording(http, tmp_path):
    log = _log(tmp_path / "matches", 20)
    reply = http.get("/api/match/recording?match_id=m")
    assert reply.headers["content-encoding"] == "gzip", "as it is on disk"
    lines = reply.content.splitlines()
    assert http.get("/api/match/recording?match_id=m", headers={"accept-encoding": "identity"}).content == reply.content
    assert http.get("/api/match/recording?match_id=m&start=15").content.splitlines() == lines[15:]
    assert http.get(f"/api/match/recording?match_id=m&start={len(lines)}").content == b""
    ticks = http.get("/api/match/ticks?match_id=m&offset=3&limit=4").json()
    assert ticks["total_ticks"] == 1000 and ticks["ticks"] == list(read_ticks(log.match_dir))[3:7]
    assert http.get("/api/match/key-events?match_id=m").json()["total_key_events"] == sum(t["is_key_event"] for t in read_ticks(log.match_dir))
    assert http.get("/api/match/recording?match_id=other").status_code == 404


def test_an_old_recording_comes_in_pages(http, tmp_path):
    folder = tmp_path / "matches" / "match_old"
    folder.mkdir(parents=True)
    (folder / "meta.json").write_text("{}")
    (folder / "events.jsonl").write_text("".join(f'{{"tick": {n}, "x": {"NaN" if n == 1 else 2}}}\n' for n in range(10007)))
    first = http.get("/api/match/recording?match_id=old").text.splitlines()
    assert len(first) == 10000 and json.loads(first[1])["x"] is None
    assert len(http.get("/api/match/recording?match_id=old&start=10000").text.splitlines()) == 7


def test_a_match_in_progress_is_open_to_everybody(http, tmp_path):
    log = _log(tmp_path / "matches", FLUSH_TICKS, close=False)
    match = http.get("/api/match?match_id=m").json()
    assert (match["in_progress"], match["seed"], match["total_ticks"]) == (True, 3, 1000)
    assert http.get("/api/match").json()["match_id"] == "m"
    status = http.get("/api/matches/m/status").json()
    assert status["state"] == "running", "whoever started it: a cup, a league, the command line"
    assert status["progress"]["current_tick"] == FLUSH_TICKS - 1 and status["progress"]["percent"] == 5
    assert len(http.get("/api/match/recording?match_id=m").text.splitlines()) == FLUSH_TICKS + 4

    class Dead:
        poll = staticmethod(lambda: -9)

    http.app.state.running_matches["m"] = {"popen": Dead, "started_at": 0}
    assert [http.get("/api/matches/m/status").json()["state"] for _ in "12"] == ["exited"] * 2, "killed, whoever asks"
    http.app.state.running_matches.clear()
    os.utime(log.match_dir / "events.jsonl.gz", (1, 1))
    assert http.get("/api/matches/m/status").json()["state"] == "unknown", "cut off"
    assert http.get("/api/match").status_code == 404 and http.get("/api/match?match_id=m").status_code == 200


# ── The browser ──────────────────────────────────────────────────────

def test_both_viewers_read_recordings_with_the_same_code():
    script = (STATIC / "recording.js").read_text(encoding="utf-8")
    html = Path("tools/match-viewer.html").read_text(encoding="utf-8")
    start = html.index("<script>\n", html.index("<!-- BEGIN recording.js")) + len("<script>\n")
    assert html[start:html.index("</script>\n<!-- END recording.js", start)] == script
    page = (STATIC / "index.html").read_text(encoding="utf-8")
    assert page.index("/static/recording.js") < page.index("/static/app.js")


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_browser_reads_the_same_ticks(tmp_path):
    folder = _log(tmp_path, 12).match_dir
    text = b"\n".join(match_recording.read_lines(folder / "events.jsonl.gz")).decode()
    old = "\n".join(json.dumps(_old(_tick(n))) for n in range(12))
    script = f"""globalThis.window = globalThis; {(STATIC / 'recording.js').read_text(encoding='utf-8')}
      const read = (...parts) => {{ const r = new MatchRecording(); parts.forEach((p) => r.add(p)); return r; }};
      const plain = (r) => ({{ lines: r.lines, match: r.match, phases: r.phases, ticks: r.ticks.map(({{ _players, _places, ...t }}, i) => ({{ ...t, player_positions: r.ticks[i].player_positions }})) }});
      const text = {json.dumps(text)}, cut = text.indexOf("\\n", 900) + 1;
      console.log(JSON.stringify([read(text), read(text.slice(0, cut), text.slice(cut)), read({json.dumps(old)})].map(plain)));"""
    whole, parts, first_version = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert whole == parts and whole["match"]["seed"] == 3 and whole["lines"] == len(text.splitlines())
    assert whole["phases"] == [{"tick": 0, "old_phase": "pre_match", "new_phase": "kick_off"}]
    assert whole["ticks"] == list(read_ticks(folder, routine=False))
    assert [_rounded(t) for t in first_version["ticks"]] == whole["ticks"]
