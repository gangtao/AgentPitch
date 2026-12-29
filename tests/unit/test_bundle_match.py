import base64
import gzip
import json
import re
import sys
import tempfile
from pathlib import Path

# Ensure tools/ is importable
sys.path.insert(0, str(Path(__file__).parents[2]))

from src.match_recording import decode
from tools.bundle_match import bundle_match, parse_match_dir


def _make_match_dir(tmp_path: Path, include_strategies: bool = False) -> Path:
    match_dir = tmp_path / "match_test123"
    match_dir.mkdir()
    meta = {
        "match_id": "test123",
        "final_score": {"team_a": 2, "team_b": 1},
        "tick_rate": 10,
        "total_ticks": 100,
        "teams": {"team_a": [], "team_b": []},
    }
    (match_dir / "meta.json").write_text(json.dumps(meta))
    events = "\n".join([
        json.dumps({"tick": i, "ball_possession": "team_a", "player_positions": {}, "actions": []})
        for i in range(3)
    ])
    (match_dir / "events.jsonl").write_text(events)
    if include_strategies:
        (match_dir / "strategy_team_a.py").write_text("def decide(): pass")
        (match_dir / "strategy_team_b.js").write_text("function decide() {}")
    return match_dir


def test_parse_match_dir_required_files(tmp_path):
    match_dir = _make_match_dir(tmp_path)
    result = parse_match_dir(match_dir)
    assert result["meta"]["match_id"] == "test123"
    assert len(result["ticks"]) == 3
    assert result["ticks"][0]["tick"] == 0
    assert result["strategies"] is None


def test_parse_match_dir_with_strategies(tmp_path):
    match_dir = _make_match_dir(tmp_path, include_strategies=True)
    result = parse_match_dir(match_dir)
    assert result["strategies"]["team_a"] == "def decide(): pass"
    assert result["strategies"]["team_b"] == "function decide() {}"


def _unpack(html: str) -> dict:
    packed = re.search(r'<body>\s*<script type="application/octet-stream" id="bundled-match">([^<]+)</script>', html)[1]
    match = json.loads(gzip.decompress(base64.b64decode(packed)))
    assert set(match) == {"meta", "recording"}
    return {"meta": match["meta"], "ticks": list(decode(match["recording"].encode().splitlines()))}


def test_the_match_is_packed_into_the_page(tmp_path):
    match = _unpack(bundle_match("<html><body><p>viewer</p></body></html>", parse_match_dir(_make_match_dir(tmp_path))))
    assert match["meta"]["match_id"] == "test123"
    assert [t["tick"] for t in match["ticks"]] == [0, 1, 2]


def test_a_replay_does_not_give_away_the_tactics(tmp_path):
    html = bundle_match("<html><body></body></html>", parse_match_dir(_make_match_dir(tmp_path, include_strategies=True)))
    assert "def decide" not in json.dumps(_unpack(html))


def test_only_routine_movement_is_left_out(tmp_path):
    def record(action, result="ok", **details):
        return {"player_id": "team_a_1", "team": "team_a", "action": action, "result": result,
                "details": {"action": action, "result": result, "tick": 7, **details}}
    told = [record("Pass"), record("Move", dribble_result="success"), record("Hold", fallback_substituted=True),
            record("Hold", "cooldown_blocked"), record("Hold", foul=True)]
    match_dir = _make_match_dir(tmp_path)
    (match_dir / "events.jsonl").write_text(json.dumps(
        {"tick": 7, "ball_position": [1.23456, 2.0], "score": {"team_a": 0, "team_b": 0}, "player_positions": {"team_a_1": [3.14159, 2.71828]},
         "actions": [record("Move"), record("Move", engine_move="restart_retreat"), *told, record("Hold")]}))
    (tick,) = _unpack(bundle_match("<body></body>", parse_match_dir(match_dir)))["ticks"]
    assert tick["actions"] == told
    assert tick["player_positions"]["team_a_1"] == [3.142, 2.718] and tick["ball_position"] == [1.235, 2.0]


def test_bundle_match_output_is_valid_html(tmp_path):
    match_dir = _make_match_dir(tmp_path)
    viewer_html = "<html><body></body></html>"
    output = bundle_match(viewer_html, parse_match_dir(match_dir))
    assert output.startswith("<html>")
    assert output.endswith("</html>")


def test_parse_match_dir_missing_meta_raises(tmp_path):
    match_dir = tmp_path / "match_bad"
    match_dir.mkdir()
    (match_dir / "events.jsonl").write_text('{"tick":0}\n')
    try:
        parse_match_dir(match_dir)
        assert False, "Should have raised FileNotFoundError"
    except FileNotFoundError:
        pass


def test_parse_match_dir_missing_events_raises(tmp_path):
    match_dir = tmp_path / "match_bad"
    match_dir.mkdir()
    (match_dir / "meta.json").write_text('{"match_id":"x"}')
    try:
        parse_match_dir(match_dir)
        assert False, "Should have raised FileNotFoundError"
    except FileNotFoundError:
        pass


def test_a_replay_carries_the_translated_names_of_its_teams(tmp_path):
    (tmp_path / "matches").mkdir()
    match_dir = _make_match_dir(tmp_path / "matches")
    meta = json.loads((match_dir / "meta.json").read_text())
    meta["teams"]["team_a"] = {"name": "Otters", "roster": []}
    (match_dir / "meta.json").write_text(json.dumps(meta))
    assert "names" not in parse_match_dir(match_dir)["meta"]
    (tmp_path / "packs").mkdir()
    names = {"texts": {}, "teams": {"Otters": "河獭队"}, "players": {}, "strategies": {}}
    (tmp_path / "packs/river.json").write_text(json.dumps({"info": {"id": "river"}, "files": {}, "languages": {"zh": names}}))
    assert _unpack(bundle_match("<body></body>", parse_match_dir(match_dir)))["meta"]["names"]["zh"]["teams"] == {"Otters": "河獭队"}
