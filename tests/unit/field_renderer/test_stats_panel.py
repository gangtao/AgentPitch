"""The statistics of a match: the same table in the app and in exported replays."""
import json
import re
from pathlib import Path

import pytest

from tests.lang import speak

quickjs = pytest.importorskip("quickjs")
APP, VIEWER = Path("src/api/http_server/static/match-stats.js"), Path("tools/match-viewer.html")
START, END = "function _teamSummaryHtml(", "  function _esc("


def _code(path):
    text = path.read_text(encoding="utf-8")
    return text[text.index(START):text.index(END)]


def _table(**player):
    context = speak(quickjs.Context())
    context.eval("function _esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;'); }" + _code(APP))
    players = {"team_a_0": {"name": "Leo", "number": 1, "role": "GK", "ticks_played": 10, **player}}
    html = context.eval(f"_teamPlayerTableHtml('team_a', 'Lions <b>', Object.entries({json.dumps(players)}))")
    titles = re.findall(r"<th(?: class=\"[\w-]+\"| title=\"[^\"]+\")>([^<]+)</th>", html)
    cells = re.findall(r"<td[^>]*>([^<]*)</td>", html)
    return dict(zip(titles[1:], cells)), html


def test_both_viewers_have_the_same_table():
    assert _code(APP) == _code(VIEWER)


def test_what_was_won_comes_before_all_attempts():
    """The heading said won / attempted, the numbers were the other way round."""
    row, _ = _table(tackles_successful=1, tackles_attempted=4, dribbles_successful=2, dribbles_attempted=3,
                    gk_saves_caught=5, gk_saves_parried=2)
    assert (row["Tkl"], row["Drb"], row["Sav"]) == ("1/4", "2/3", "5/7")


def test_errors_of_the_strategy_only_when_there_are_any():
    assert "Err" not in _table(callback_failures=0)[0]
    assert _table(callback_failures=3)[0]["Err"] == "3"


def test_the_name_of_a_team_is_not_html():
    assert "<b>" not in _table()[1]
