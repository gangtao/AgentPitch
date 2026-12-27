"""The match the live view opens: one in progress first, else the newest finished one."""

from src.api.http_server.app import _latest_match_dir


def test_latest_match_dir_prefers_in_progress(tmp_path):
    """Test that _latest_match_dir prefers in-progress matches."""
    # Create an in-progress match (events.jsonl, no meta.json)
    in_progress_dir = tmp_path / "match_in_progress"
    in_progress_dir.mkdir()
    (in_progress_dir / "events.jsonl").write_text('{"tick": 0}\n')

    # Create a completed match (both events.jsonl and meta.json)
    completed_dir = tmp_path / "match_completed"
    completed_dir.mkdir()
    (completed_dir / "events.jsonl").write_text('{"tick": 0}\n')
    (completed_dir / "meta.json").write_text('{"match_id": "completed"}')

    # Should prefer in-progress over completed
    result = _latest_match_dir(tmp_path)
    assert result is not None
    match_dir, in_progress = result
    assert in_progress is True
    assert match_dir.name == "match_in_progress"


def test_latest_match_dir_falls_back_to_completed(tmp_path):
    """Test that _latest_match_dir falls back to completed matches."""
    # Create only a completed match
    completed_dir = tmp_path / "match_completed"
    completed_dir.mkdir()
    (completed_dir / "events.jsonl").write_text('{"tick": 0}\n')
    (completed_dir / "meta.json").write_text('{"match_id": "completed"}')

    # Should select the completed match
    result = _latest_match_dir(tmp_path)
    assert result is not None
    match_dir, in_progress = result
    assert in_progress is False
    assert match_dir.name == "match_completed"


def test_latest_match_dir_returns_none_for_no_matches(tmp_path):
    """Test that _latest_match_dir returns None when no matches exist."""
    # Empty directory
    result = _latest_match_dir(tmp_path)
    assert result is None
