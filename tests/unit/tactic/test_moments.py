"""The first seconds after the ball has changed sides: who runs, who looks first, and what the coach's word changes."""
import pytest

from src.foundation.sandbox.namespace import make_restricted_globals
from src.orchestration.cli.generate_strategy import _smoke_situations
from src.tactic import compile_tactic

ROLES = ["GK"] + ["DEF"] * 4 + ["MID"] * 3 + ["FWD"] * 3
OURS = [(8, 34), (52, 60), (45, 42), (45, 26), (52, 8), (58, 34), (66, 48), (66, 20), (80, 60), (84, 34), (80, 8)]
THEIRS = [(97, 34), (76, 10), (78, 28), (78, 42), (76, 58), (68, 32), (64, 40), (62, 26), (58, 56), (55, 36), (58, 12)]


def _paces(coach, we_win_it):
    """How fast our men want to go in the second after the ball in midfield changed sides, {player: mean speed}."""
    state, player, _ = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=37.66, goal_bottom=30.34)
    P = state["players"] = {f"{team}_{i}": {**man, "player_id": f"{team}_{i}", "team": team, "role": ROLES[i], "has_ball": False, "velocity": (0.0, 0.0), "position": (float(x), float(y))}
                            for team, them in (("team_a", OURS), ("team_b", THEIRS)) for i, (x, y) in enumerate(them)}
    state["substitutions"], pace = None, {}
    for i in range(1, 11):
        me, all_ = f"team_a_{i}", []
        scope = make_restricted_globals()
        exec(compile(compile_tactic("formation: 4-3-3\n" + coach), "<tactic>", "exec"), scope)  # noqa: S102
        for tick in range(1000, 1032):
            ours = (tick >= 1020) == we_win_it
            holder = "team_a_6" if ours else "team_b_6"
            for pid in ("team_a_6", "team_b_6"):
                P[pid]["has_ball"] = pid == holder
            state["ball"].update(position=P[holder]["position"], velocity=(0.0, 0.0), carrier_id=holder, possession=holder[:6], path=[], height=0.0)
            state.update(restart_kicker=None, restart=None, my_team="team_a", my_player_id=me, tick=tick, ticks_remaining=9000)
            action = scope["decide"](state, {**player, **P[me]}, [])
            if tick >= 1020:
                all_.append(getattr(action, "speed", 0.0))
        pace[me] = sum(all_) / len(all_)
    return pace


def test_most_look_first_when_the_ball_is_lost():
    """One ball in three comes back at once: the nearest go, the others stop and turn round at a walk."""
    pace = _paces("", False)
    assert sum(v < 0.32 for v in pace.values()) >= 7


@pytest.mark.parametrize("we_win_it, setting, least, most", [(False, "after_losing_the_ball: counter_press", 1.5, 9.0), (False, "after_losing_the_ball: regroup", 1.5, 9.0),
                                                             (True, "after_winning_the_ball: counter", 1.2, 9.0), (True, "after_winning_the_ball: keep_it", 0.0, 0.9)])
def test_the_coach_decides_how_long_they_look(we_win_it, setting, least, most):
    told, normal = (sum(_paces(coach, we_win_it).values()) for coach in (f"team: {{{setting}}}", ""))
    assert least * normal < told < most * normal


@pytest.mark.parametrize("away, least, most", [(9.0, 1.5, 3.6), (3.0, 0.0, 2.6)])
def test_the_man_who_closes_him_down_does_not_rush(away, least, most):
    """He comes at an even pace, slower the nearer he is: so he can stop and turn with him."""
    state, player, _ = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=37.66, goal_bottom=30.34)
    P = state["players"] = {f"{team}_{i}": {**man, "player_id": f"{team}_{i}", "team": team, "role": ROLES[i], "has_ball": False, "velocity": (0.0, 0.0), "position": (float(x), float(y))}
                            for team, them in (("team_a", OURS), ("team_b", THEIRS)) for i, (x, y) in enumerate(them)}
    P["team_a_1"]["position"], P["team_a_4"]["position"], P["team_a_5"]["position"] = (36.0, 58.0), (36.0, 10.0), (64.0 - away, 40.0)
    P["team_b_6"].update(has_ball=True, position=(64.0, 40.0))
    P["team_a_6"]["position"] = (50.0, 60.0)
    state["ball"].update(position=(63.6, 40.0), velocity=(0.0, 0.0), carrier_id="team_b_6", possession="team_b", path=[], height=0.0)
    scope, state["substitutions"] = make_restricted_globals(), None
    exec(compile(compile_tactic("formation: 4-3-3\n"), "<tactic>", "exec"), scope)  # noqa: S102
    for tick in range(2000, 2006):
        state.update(restart_kicker=None, restart=None, my_team="team_a", my_player_id="team_a_5", tick=tick, ticks_remaining=9000)
        action = scope["decide"](state, {**player, **P["team_a_5"]}, [])
    assert least < 8.2 * getattr(action, "speed", 0.0) < most
