"""The graphics over the match picture: score, captions, line-ups (static/broadcast.js, broadcast.css)."""
import json
import random
import re
from pathlib import Path

import pytest

from src.api.http_server.match_stats import compute_match_stats
from src.tactic import compile_tactic, outline
from src.tactic.presets import FORMATIONS

STATIC, VIEWER = Path("src/api/http_server/static"), Path("tools/match-viewer.html")
SCRIPT = (STATIC / "broadcast.js").read_text(encoding="utf-8")


def _call(name, *args):
    quickjs = pytest.importorskip("quickjs")
    context = quickjs.Context()
    context.eval("var window = globalThis;" + SCRIPT)
    return json.loads(context.eval(f"JSON.stringify(Broadcast.{name}({', '.join(json.dumps(a) for a in args)}))"))


# ── The same in both viewers ─────────────────────────────────────────


@pytest.mark.parametrize("part, tag", [("broadcast.js", "script"), ("broadcast.css", "style"), ("report.js", "script"), ("report.css", "style"),
                                       ("match-count.js", "script"), ("match-stats.js", "script")])
def test_an_exported_replay_carries_the_same_graphics(part, tag):
    html = VIEWER.read_text(encoding="utf-8")
    start = html.index(f"<{tag}>\n", html.index(f"<!-- BEGIN {part}")) + len(tag) + 3
    assert html[start:html.index(f"</{tag}>\n", start)] == (STATIC / part).read_text(encoding="utf-8")


@pytest.mark.parametrize("start, end", [
    ('<div class="score-bug"', '<div id="match-waiting-overlay"'), ('<div class="view-controls">', '<div class="scrub">')])
def test_both_pages_have_the_same_graphics_and_controls(start, end):
    pages = [page.read_text(encoding="utf-8") for page in (STATIC / "index.html", VIEWER)]
    parts = [" ".join(page[page.index(start):page.index(end)].split()) for page in pages]
    assert parts[0] == parts[1]


def test_both_viewers_have_the_same_style():
    """Rules of app.css that the replay does not need are missing there; no other may differ."""
    lines = lambda text: [line.strip() for line in re.sub(r"/\*.*?\*/", "", text, flags=re.S).splitlines() if line.strip()]  # noqa: E731
    html = VIEWER.read_text(encoding="utf-8")
    there = set(lines(html[html.index("/* ── INLINE: app.css"):html.index("<!-- BEGIN broadcast.css")]))
    only_app = re.compile(r"\.body:has\(\.match-waiting-overlay|\.evt\.ev-foul|grid-template-columns: minmax\(0, 1fr\);")
    app = lines((STATIC / "app.css").read_text(encoding="utf-8"))
    assert [line for line in app if line not in there and not only_app.match(line)] == []


# ── Clock and period ─────────────────────────────────────────────────

PHASES = [{"tick": 0, "old_phase": "pre_match", "new_phase": "kick_off"}, {"tick": 5400, "old_phase": "in_play", "new_phase": "half_time"},
          {"tick": 5460, "old_phase": "half_time", "new_phase": "kick_off"}]
LATE = [PHASES[0], {**PHASES[1], "tick": 5500}, {**PHASES[2], "tick": 5560}]        # a penalty as time ran out
EXTRA = [*PHASES, {"tick": 10800, "old_phase": "full_time", "new_phase": "et_first_half"}, {"tick": 12600, "old_phase": "in_play", "new_phase": "et_half_time"},
         {"tick": 12660, "old_phase": "half_time", "new_phase": "et_second_half"}]


@pytest.mark.parametrize("phases, tick, last, name, added", [
    (PHASES, 0, 10799, "first_half", 0), (PHASES, 5400, 10799, "half_time", 0), (PHASES, 5460, 10799, "second_half", 0),
    (PHASES, 10798, 10799, "second_half", 0), (PHASES, 10799, 10799, "full_time", 0),
    (LATE, 5400, 10799, "first_half", 1), (LATE, 5490, 10799, "first_half", 1), (LATE, 5560, 10799, "second_half", 0),
    (PHASES, 10850, 10860, "second_half", 1),
    (EXTRA, 11000, 14400, "extra_time", 0), (EXTRA, 12600, 14400, "half_time", 0), (EXTRA, 13000, 14400, "extra_time", 0), (EXTRA, 14400, 14400, "full_time", 0),
    (PHASES[:1], 900, 900, "first_half", 0),         # still being played, and the reader is at the end
])
def test_the_part_of_the_match(phases, tick, last, name, added):
    assert _call("periodAt", phases, tick, 10800, last) == {"name": name, "added": added}


# ── Goals ────────────────────────────────────────────────────────────


def _act(pid, action="Hold", result="ok", **details):
    return {"player_id": pid, "team": pid[:6], "action": action, "result": result, "details": details}


def test_a_goal_has_its_scorer_and_assist():
    ticks = [{"tick": 1, "actions": [_act("team_a_7", "Pass")]}, {"tick": 5, "actions": [_act("team_a_9", "Shoot")]},
             {"tick": 9, "actions": [_act("team_b_0", goal_scored="team_a", scored_by="team_a_9")]}]
    assert _call("goalsOf", ticks) == [{"tick": 9, "team": "team_a", "scorer": "team_a_9", "assist": "team_a_7", "penalty": False, "own": False}]
    own = [{"tick": 9, "actions": [_act("team_b_0", goal_scored="team_a", scored_by="team_b_4")]}]
    assert _call("goalsOf", own)[0]["own"] is True


def test_assists_are_those_of_the_match_statistics():
    dice = random.Random(3)
    pid = lambda: f"team_{dice.choice('ab')}_{dice.randrange(1, 4)}"  # noqa: E731
    things = [lambda: _act(pid(), "Pass", dice.choice(["ok", "failed"])), lambda: _act(pid(), "Shoot"), lambda: _act(pid(), "Clear"),
              lambda: _act(pid(), "Tackle", dice.choice(["out_of_range", "controlled"])),
              lambda: _act(pid(), "Move", dribble_result=dice.choice(["success", "failed"]), first_touch=dice.random() < 0.5),
              lambda: _act("team_b_0", goalkeeper_save="blocked"), lambda: _act("system", out_of_bounds=True)]
    ticks, last = [], None
    for n in range(4000):
        if last and last["action"] == "Shoot" and dice.random() < 0.7:
            action = _act("team_b_0", goal_scored=last["team"], scored_by=last["player_id"])
        else:
            action = things[dice.choice([0, 0, 0, 1, 1, 1, 2, 3, 4, 5, 6])]()
        last = action
        ticks.append({"tick": n, "ball_possession": None, "actions": [action]})
    roster = {team: {"name": team, "roster": [{"player_id": f"{team}_{n}", "name": str(n), "role": "GK" if n == 0 else "FWD"} for n in range(4)]}
              for team in ("team_a", "team_b")}
    players = compute_match_stats(ticks, {"teams": roster, "final_score": {"team_a": 0, "team_b": 0}})["players"]
    goals = _call("goalsOf", ticks)
    assert sum(1 for g in goals if g["assist"]) > 50
    for who, his in players.items():
        assert his["assists"] == sum(1 for g in goals if g["assist"] == who), who


# ── Line-ups ─────────────────────────────────────────────────────────


def test_the_squad_says_the_formation_when_the_recording_has_no_tactic():
    squad = [{"role": role} for role in ["GK"] + ["DEF"] * 4 + ["MID"] * 3 + ["FWD"] * 3]
    found = _call("formationOf", squad, None)
    assert found["name"] == "4-3-3"
    assert [round(p["side"], 2) for p in found["places"]] == [0.5, 0.2, 0.4, 0.6, 0.8, 0.25, 0.5, 0.75, 0.25, 0.5, 0.75]
    assert _call("formationOf", [{"role": r} for r in ("GK", "DEF", "DEF", "MID", "FWD")], None)["name"] == "2-1-1"


@pytest.mark.parametrize("formation", FORMATIONS)
def test_no_two_men_of_a_formation_cover_each_other(formation):
    text = f"formation: {formation}\nstyle: high_press\nteam:\n  mentality: attacking\n  tempo: fast\n"
    tactic = outline(text)
    assert (tactic["formation"], tactic["style"], tactic["settings"]) == (formation, "high_press", {"mentality": "attacking"})
    assert repr([tuple(p) for p in tactic["places"]]) in compile_tactic(text)
    places = _call("formationOf", [{"role": "MID"}] * 11, tactic)["places"]
    assert all(0.05 < p["side"] < 0.95 and 0 < p["depth"] < 1 for p in places)
    # A shirt with its name: on 1000 × 480 pixels for both halves it takes about 70 × 52.
    for i, a in enumerate(places):
        for b in places[i + 1:]:
            assert abs(a["depth"] - b["depth"]) * 500 > 70 or abs(a["side"] - b["side"]) * 480 > 52, (a, b)


def test_an_outline_says_only_what_the_description_says():
    assert outline("name: x") == {}


# ── Set pieces ───────────────────────────────────────────────────────


def test_a_set_piece_lasts_until_just_after_the_kick():
    ticks = [{"tick": 10, "actions": [_act("team_a_1", restart_type="corner_kick")]}, {"tick": 40, "actions": [_act("team_a_2", "Pass")]},
             {"tick": 60, "actions": [_act("system", restart_type="throw_in")]}, {"tick": 70, "actions": [_act("team_a_2", "Pass")]},
             {"tick": 200, "actions": [_act("system", restart_type="free_kick_foul")]}]
    assert _call("setPiecesOf", ticks) == [[10, 52], [200, 300]]


# ── The crowd ────────────────────────────────────────────────────────


def test_the_fans_of_the_team_that_did_it_get_up():
    def at(tick, *actions):
        return {"tick": tick, "ball_position": [100, 34], "actions": list(actions)}

    ticks = [at(10, _act("team_a_9", "Shoot", xg=0.2)), at(16, _act("team_b_0", goal_scored="team_a")),
             at(200, _act("team_b_9", "Shoot", xg=0.1)), at(208, _act("system", restart_type="goal_kick")),
             at(300, _act("team_b_9", "Shoot", xg=0.01)), at(308, _act("system", restart_type="goal_kick")),
             at(400, _act("system", restart_type="goal_kick"))]
    goal, near = _call("excitementOf", ticks)
    assert (goal["team"], goal["much"], goal["from"], goal["at"]) == ("team_a", 1, 16, [100, 34])
    assert near["team"] == "team_b" and 0 < near["much"] < 1 and (near["from"], near["to"]) == (200, 220), "from the shot until it is over"
