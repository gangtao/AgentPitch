"""While somebody watches, list, timeline and report know nothing that has not happened yet."""
import json
import random
import re
from pathlib import Path

import pytest

from src.api.http_server.match_stats import compute_match_stats

quickjs = pytest.importorskip("quickjs")
STATIC, VIEWER = Path("src/api/http_server/static"), Path("tools/match-viewer.html")
APP = (STATIC / "app.js").read_text(encoding="utf-8")


def _reveal(script):
    """What is shown of rows and marks at the ticks 10, 20 … 100 in a match of 100 ticks."""
    context = quickjs.Context()
    context.eval("""const tr = (key) => key, shown = (list) => list.filter((r) => !r.el.away).length, el = () => ({ away: true, set hidden(v) { this.away = v; }, removeAttribute() { this.away = false; } });
        const none = { hidden: false, textContent: "" }, eventList = { querySelector: () => none }, aheadButton = { hidden: false };
        let lastRealTick = 100, _following = false, _known = 0, _ahead = false, buttons = 0;
        const _levelButtons = () => { buttons++; };"""
        + "".join(re.findall(r"^const _(?:seenAll|tellAll) = .*$", APP, re.M))
        + "const _feedRows = [], _marks = []; let _shownRows = 0, _shownMarks = 0; for (let t = 10; t <= 100; t += 10) { _feedRows.push({ tick: t, el: el() }); _marks.push({ tick: t, el: el() }); }"
        + APP[APP.index("function _reveal(tick) {"):APP.index("function _setAhead(on)")])
    return json.loads(context.eval(f"(() => {{ {script}; return JSON.stringify([shown(_feedRows), shown(_marks), none.hidden, none.textContent, aheadButton.hidden]); }})()"))


def test_only_what_has_happened_is_shown():
    assert _reveal("_reveal(5)") == [0, 0, False, "match.none_yet", False]
    assert _reveal("_reveal(35)") == [3, 3, True, "match.none_yet", False]


def test_who_goes_back_keeps_what_he_has_seen():
    assert _reveal("_reveal(60); _reveal(20)")[:2] == [6, 6]


def test_the_end_and_the_switch_show_everything():
    assert _reveal("_reveal(100)") == [10, 10, True, "match.nothing", True]
    assert _reveal("_ahead = true; _reveal(20)")[:2] == [10, 10]


def test_a_match_that_is_still_played_has_no_end_yet():
    assert _reveal("_following = true; _reveal(100)")[4] is False


@pytest.mark.parametrize("source", [STATIC / "app.js", VIEWER], ids=lambda p: p.name)
def test_the_final_score_is_not_shown_while_a_match_loads(source):
    assert "final_score.team_a" not in source.read_text(encoding="utf-8").split("function ingestRosters")[-1]


def test_the_switch_is_remembered_also_where_nothing_can_be_stored():
    assert APP.count('localStorage.getItem("agentpitch.ahead")') == 1
    assert 'try { localStorage.setItem("agentpitch.ahead"' in APP and 'try { _ahead = localStorage' in APP


def test_the_browser_counts_as_the_server_does():
    """match-count.js is a second copy of match_stats.py: the tables of the players come from it."""
    rng = random.Random(4)
    men = [f"{team}_{n}" for team in ("team_a", "team_b") for n in range(11)]
    act = lambda pid, action="Move", result="ok", **details: {"player_id": pid, "team": pid[:6], "action": action, "result": result, "details": details}  # noqa: E731
    one = lambda: rng.choice(men)  # noqa: E731
    kinds = [lambda: act(one(), "Pass"), lambda: act(one(), "Shoot", xg=0.125), lambda: act(one(), "Tackle", rng.choice(["controlled", "blocked", "failed", "out_of_range"])),
             lambda: act(one(), "Clear"), lambda: act(one(), dribble_result=rng.choice(["success", "failed"]), dribble_target=one()),
             lambda: act("team_a_0", goalkeeper_save=rng.choice(["success", "blocked"]), saved_from="team_b_9"),
             lambda: act("team_b_0", goalkeeper_save="failed", goal_scored="team_a", scored_by="team_a_9"),
             lambda: act("system", foul=True, offender_id=one(), restart_team="team_a", restart_type="free_kick_foul", card=rng.choice([None, "yellow", "red"])),
             lambda: act("system", offside=True, offender_id=one(), restart_team="team_b", restart_type="free_kick_offside"),
             lambda: act("system", out_of_bounds=True, restart_team="team_b", restart_type=rng.choice(["corner_kick", "goal_kick", "throw_in"]))]
    ticks = [{"tick": n, "ball_possession": rng.choice(["team_a", "team_b", None]), "actions": [rng.choice(kinds)()],
              "player_positions": {pid: [rng.randint(0, 100), rng.randint(0, 60)] for pid in men}} for n in range(400)]
    ticks[200]["actions"].append(act("system", "Substitution", substitution=True, team="team_a", slot="team_a_9", player_on="team_a_14", player_off="team_a_9"))
    squad = lambda team, numbers: [{"player_id": f"{team}_{n}", "name": f"P{n}", "number": n + 1, "role": "GK" if n == 0 else "MID"} for n in numbers]  # noqa: E731
    meta = {"match_id": "m", "teams": {team: {"team_id": team, "name": team, "roster": squad(team, range(11)), "bench": squad(team, [14])} for team in ("team_a", "team_b")}}
    context = quickjs.Context()
    context.eval((STATIC / "match-count.js").read_text(encoding="utf-8"))
    ours, theirs = json.loads(context.eval(f"JSON.stringify(computeMatchStats({json.dumps(ticks)}, {json.dumps(meta)}))")), compute_match_stats(ticks, meta)
    for part in ("teams", "players"):
        for who, figures in theirs[part].items():
            for key, value in figures.items():
                if key.startswith("penalties") and part == "players":
                    continue                # in no table
                assert ours[part][who].get(key) == (pytest.approx(value, abs=0.11) if isinstance(value, float) else value), (who, key)
