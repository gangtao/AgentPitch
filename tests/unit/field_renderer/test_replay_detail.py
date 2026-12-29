"""What a replay plays: everything, the key moments, or the goals (issue #279)."""
import json
from pathlib import Path

import pytest

quickjs = pytest.importorskip("quickjs")
START, END = "// ── Level of detail (issue #279)", "// ── End of level of detail"


def _block(path):
    text = Path(path).read_text(encoding="utf-8")
    return text[text.index(START):text.index(END)]


SOURCE = _block("src/api/http_server/static/app.js")


def _js(expression):
    context = quickjs.Context()
    context.eval(SOURCE)
    return json.loads(context.eval(f"JSON.stringify({expression})"))


def _row(tick, cls, label="", kind=None):
    return {"tick": tick, "cls": cls, "label": label, "kind": kind}


ROWS = [_row(0, "ev-phase", "KICK-OFF"), _row(400, "ev-pass", "PASS"), _row(500, "ev-shot", "SHOT"), _row(505, "ev-save", "SAVE"),
        _row(800, "ev-oob", "THROW-IN"), _row(1000, "ev-foul", "FOUL"), _row(1500, "ev-offside", "OFFSIDE"), _row(2000, "ev-oob", "CORNER", "corner"),
        _row(2500, "ev-pickup", "SUB A on for B", "sub"), _row(3000, "ev-shot", "SHOT"), _row(3004, "ev-goal", "GOAL"), _row(5400, "ev-phase-major", "HALF-TIME")]


def _clips(level, rows=ROWS, last=10799):
    return _js(f"_clipsFor({json.dumps(rows)}, '{level}', 0, {last})")


def test_both_viewers_play_the_same_parts():
    assert SOURCE == _block("tools/match-viewer.html")


def test_everything_has_no_parts_to_choose_from():
    assert _clips("all") == []
    assert _js("_nextTick([], 41, false)") == 42


def test_goals_come_with_their_build_up():
    [[start, end]] = _clips("goals")
    assert start <= 3004 - 100 and 3004 + 20 <= end


def test_key_moments_leave_out_the_rest():
    clips = _clips("key")
    shown = lambda tick: any(a <= tick <= b for a, b in clips)  # noqa: E731
    assert all(shown(t) for t in (500, 505, 1000, 1500, 2000, 2500, 3000, 3004))
    assert not any(shown(t) for t in (0, 400, 800, 5400))


def test_moments_close_together_are_one_part():
    clips = _clips("key")
    assert all(a[1] < b[0] for a, b in zip(clips, clips[1:]))
    assert len([c for c in clips if c[0] <= 500 <= c[1]]) == 1


def test_parts_stay_inside_the_match():
    assert _clips("goals", [_row(30, "ev-goal"), _row(995, "ev-goal")], 999) == [[0, 58], [875, 999]]


def test_playback_goes_from_part_to_part_and_then_ends():
    clips = "[[100, 103], [500, 502]]"
    assert [_js(f"_nextTick({clips}, {t}, false)") for t in (20, 100, 102, 103, 501, 502)] == [100, 101, 103, 500, 502, None]


def test_a_viewer_who_went_elsewhere_is_left_there():
    assert _js("_nextTick([[100, 103]], 20, true)") == 21


def test_the_feed_follows_the_level():
    count = lambda level: _js(f"{json.dumps(ROWS)}.filter((e) => _inLevel(e, '{level}')).map((e) => e.label)")  # noqa: E731
    assert len(count("all")) == len(ROWS)
    assert count("goals") == ["GOAL", "HALF-TIME"]
    assert "SUB A on for B" in count("key") and "PASS" not in count("key") and "THROW-IN" not in count("key")
