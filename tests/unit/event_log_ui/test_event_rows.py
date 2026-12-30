"""What the event feed says: names of people, not coordinates or words of the engine."""
import json
from pathlib import Path

import pytest

from tests.lang import speak

quickjs = pytest.importorskip("quickjs")
APP, VIEWER = Path("src/api/http_server/static/app.js"), Path("tools/match-viewer.html")
START, END = "// Parts of one event that could stand alone", "function extractPhaseTransitionRows"


def _code(path):
    text = path.read_text(encoding="utf-8")
    return text[text.index(START):text.index(END)]


def _labels(*actions, positions=None, language="en"):
    context = speak(quickjs.Context(), language)
    context.eval("""const FIELD_W = 105, FIELD_H = 68; let _labelTick = 0; const _playerLabels = {};
        const _nameTakers = () => {}, _refreshPlayerLabels = () => {}, _ingestSubstitutions = () => {},
              _indexGoals = () => {}, _indexStops = () => {};
        const _label = (id) => id.toUpperCase(), _teamName = (side) => side === "team_a" ? "Red Lions" : "Blue Sharks";""")
    context.eval(_code(APP))
    tick = {"tick": 5, "player_positions": positions or {}, "actions": list(actions)}
    return json.loads(context.eval(f"JSON.stringify(extractEventRows([{json.dumps(tick)}]).map((r) => r.label))"))


def _act(player, action, result="ok", **details):
    return {"player_id": player, "team": "team_a", "action": action, "result": result, "details": details}


def test_both_viewers_tell_a_match_in_the_same_words():
    assert _code(APP) == _code(VIEWER)


def test_a_pass_names_the_man_it_is_for():
    assert _labels(_act("leo", "Pass", landing_pos=[40, 30], receiver="rex")) == ["Pass by LEO to REX"]


def test_a_pass_for_nobody_says_how_far_it_goes():
    assert _labels(_act("leo", "Pass", landing_pos=[40, 30], loft=8), positions={"leo": [10, 30]}) == ["Lofted pass by LEO, 30\u00a0m"]


def test_a_foul_is_one_event_with_both_men():
    tackle = _act("cub", "Tackle", "foul", fouled_player="hook")
    restart = _act("system", "Hold", foul=True, offender_id="cub", restart_type="free_kick_foul", restart_team="team_b",
                   kicker_id="ray", card="yellow")
    assert _labels(tackle, restart) == ["Foul by CUB on HOOK — Yellow card — free kick by RAY"]
    assert _labels(tackle) == ["Tackle by CUB: foul on HOOK"]


def test_the_side_of_a_throw_in_fits_the_pitch():
    throw = lambda y: _labels(_act("system", "Hold", out_of_bounds=True, restart_type="throw_in", restart_team="team_a",  # noqa: E731
                                   kicker_id="cub", restart_spot=[50, y]))
    assert throw(67.5) == ["Throw-in by CUB from bottom side"]
    assert throw(0.5) == ["Throw-in by CUB from top side"]
    assert throw(59.5) == ["Throw-in by CUB"]


def test_the_same_events_in_chinese():
    """Whole sentences: the man who acts comes first, and nothing English is left between the names."""
    restart = _act("system", "Hold", foul=True, offender_id="cub", restart_type="free_kick_foul", restart_team="team_b", kicker_id="ray", card="yellow")
    assert _labels(_act("leo", "Pass", landing_pos=[40, 30], receiver="rex"), language="zh-CN") == ["LEO 传给 REX"]
    assert _labels(_act("cub", "Tackle", "foul", fouled_player="hook"), restart, language="zh-CN") == ["CUB 对 HOOK 犯规，黄牌，RAY 主罚任意球"]


def _shown(feed, *rows):
    app = APP.read_text(encoding="utf-8")
    context = quickjs.Context()
    context.eval("let _level = 'all', teamFilter = 'all';" + app[app.index("const MOMENTS = {"):app.index("// The parts of the match a level plays")]
                 + app[app.index("let _feed = "):app.index("const _feedRows")] + f"_feed = {json.dumps(feed)};")
    return json.loads(context.eval(f"JSON.stringify(_settleShots({json.dumps(rows)}).filter(_filterRow).map((r) => r.tick))"))


def test_the_list_begins_with_the_key_events():
    row = lambda tick, cls, **more: {"tick": tick, "cls": cls, "team": "team_a", **more}  # noqa: E731
    rows = [row(1, "ev-phase"), row(2, "ev-pass"), row(100, "ev-shot"), row(110, "ev-goal"), row(200, "ev-shot"), row(300, "ev-tackle"),
            row(400, "ev-pickup", kind="sub"), row(500, "ev-phase-major")]
    assert _shown("key", *rows) == [110, 200, 400, 500], "the shot that went in is told by the goal"
    assert _shown("all", *rows) == [r["tick"] for r in rows]


def test_advantage_is_told_and_so_is_what_became_of_it():
    foul = _act("cub", "Tackle", "foul", fouled_player="hook", advantage="played")
    back = _act("system", "Hold", foul=True, offender_id="cub", victim="hook", advantage="called_back", restart_type="free_kick_foul", restart_team="team_b", kicker_id="ray", card=None)
    late = _act("system", "Hold", cards=[{"player": "cub", "card": "yellow", "sent_off": False}])
    assert _labels(foul) == ["Advantage: foul by CUB on HOOK, play goes on"]
    assert _labels(back)[0].startswith("No advantage, called back") and "Foul by CUB on HOOK" in _labels(back)[0]
    assert _labels(late) == ["Card for an earlier foul: CUB"]
    assert _labels(foul, language="zh-CN") == ["有利进攻：CUB 对 HOOK 犯规，比赛继续"]
