"""Half-time and full-time in the replay: the panel shows the same figures as the match statistics."""
import json
from pathlib import Path

import pytest

from src.api.http_server.match_stats import compute_match_stats

quickjs = pytest.importorskip("quickjs")
APP_FOLDER = Path("src/api/http_server/static")
APP = (APP_FOLDER / "app.js").read_text(encoding="utf-8")


def _function(name):
    start = APP.index(f"function {name}(")
    return APP[start:APP.index("\n}\n", start) + 3]


def _js(expression, **values):
    context = quickjs.Context()
    context.eval("".join(f"const {key} = {json.dumps(value)};" for key, value in values.items())
                 + _function("_halfBetween"))
    return json.loads(context.eval(f"JSON.stringify({expression})"))


def _report(call):
    context = quickjs.Context()
    context.eval("var window = globalThis;" + (APP_FOLDER / "broadcast.js").read_text(encoding="utf-8") + (APP_FOLDER / "report.js").read_text(encoding="utf-8"))
    return json.loads(context.eval(f"JSON.stringify(MatchReport.{call})"))


PHASES = [{"tick": 0, "old_phase": "pre_match", "new_phase": "kick_off"}, {"tick": 5400, "old_phase": "in_play", "new_phase": "half_time"},
          {"tick": 5460, "old_phase": "half_time", "new_phase": "kick_off"}]


@pytest.mark.parametrize("start, end, half", [(5398, 5399, None), (5399, 5400, 5400), (5400, 5460, None), (5000, 6200, 5400), (5460, 5461, None)])
def test_playback_rests_once_at_half_time(start, end, half):
    assert _js(f"_halfBetween({start}, {end})", _phaseTransitions=PHASES) == half


def test_a_match_that_is_still_running_has_no_half_time_yet():
    assert _js("_halfBetween(100, 101)", _phaseTransitions=PHASES[:1]) is None


def _act(pid, action="Hold", **details):
    return {"player_id": pid, "team": pid[:6], "action": action, "result": "ok", "details": details}


def test_the_figures_are_those_of_the_match_statistics():
    moments = [
        [_act("team_a_9", "Shoot")], [_act("team_b_0", goalkeeper_save="success", saved_from="team_a_9")],
        [_act("team_b_9", "Shoot")], [_act("team_a_0", goalkeeper_save="failed", goal_scored="team_b", scored_by="team_b_9")],
        [_act("system", out_of_bounds=True, restart_type="corner_kick", restart_team="team_a")],
        [_act("system", held_too_long="team_a_0", restart_type="corner_kick", restart_team="team_b")],
        [_act("system", foul=True, offender_id="team_b_4", restart_type="free_kick", restart_team="team_a", card="yellow")],
        [_act("system", foul=True, offender_id="team_b_4", restart_type="penalty_kick", restart_team="team_a", penalty_outcome="goal", scored_by="team_a_9")],
    ]
    ticks = [{"tick": n, "ball_possession": "team_a" if n % 4 else "team_b", "actions": actions} for n, actions in enumerate(moments)]
    roster = {team: {"name": team, "roster": [{"player_id": f"{team}_{n}", "name": str(n), "role": "GK" if n == 0 else "FWD"} for n in range(11)]}
              for team in ("team_a", "team_b")}
    stats = compute_match_stats(ticks, {"teams": roster, "final_score": {"team_a": 1, "team_b": 1}})["teams"]
    figures = _report(f"teamsOf({json.dumps(ticks)}, 99)")
    for team in ("team_a", "team_b"):
        his = stats[team]
        assert {key: figures[team][key] for key in ("possession", "shots", "on_target", "corners", "fouls", "yellow", "goals", "saves")} == {
            "possession": round(his["possession_pct"]), "shots": his["shots"], "on_target": his["shots_on_target"], "corners": his["oob_corners"],
            "fouls": his["fouls"], "yellow": his["yellow_cards"], "goals": his["goals"], "saves": his["gk_saves_caught"] + his["gk_saves_parried"]}
    assert figures["team_a"]["on_target"] == 2 and figures["team_b"]["corners"] == 1
    assert _report(f"teamsOf({json.dumps(ticks)}, 0)")["team_a"]["on_target"] == 0
