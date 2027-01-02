"""The keeper looks where the next kick comes from: he is there before it is made, throws himself at what is loose, and comes only for a ball he gets."""
import math

from src.foundation.sandbox.namespace import make_restricted_globals
from src.orchestration.cli.generate_strategy import _smoke_situations
from src.tactic import compile_tactic

GOAL = (0.0, 34.0)


def _keeper(at, them, path, us=(), ticks=1):
    """Our keeper stands at `at`, the ball flies along `path` (a place every fifth of a second), `them` and `us` stand there. Where is he after so many ticks?"""
    state, player, _ = _smoke_situations()[0]
    man = {**next(iter(state["players"].values())), "has_ball": False, "velocity": (0.0, 0.0)}
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=37.66, goal_bottom=30.34)
    men = [("team_a", "GK", at)] + [("team_a", "DEF", p) for p in us] + [("team_b", "GK", (101.0, 34.0))] + [("team_b", "FWD", p) for p in them]
    P = state["players"] = {}
    for team, role, place in men:
        pid = f"{team}_{sum(q.startswith(team) for q in P)}"
        P[pid] = {**man, "player_id": pid, "team": team, "role": role, "position": tuple(map(float, place)), "decisions": 14, "save": 14, "height_cm": 190, "jumping": 13}
    state.update(restart_kicker=None, restart=None, substitutions=None, my_team="team_a", my_player_id="team_a_0", ticks_remaining=9000)
    scope = make_restricted_globals()
    exec(compile(compile_tactic("formation: 4-3-3"), "<tactic>", "exec"), scope)  # noqa: S102
    one = P["team_a_0"]
    for n in range(ticks):
        now = path[min(len(path) - 1, n // 2):]
        after = now[1] if len(now) > 1 else now[0]
        state["ball"].update(position=now[0][:2], height=now[0][2], velocity=((after[0] - now[0][0]) / 2.0, (after[1] - now[0][1]) / 2.0), path=now, carrier_id=None, possession=None)
        state["tick"] = 1000 + n
        move = scope["decide"](state, {**player, **one}, [])
        pace = 0.7 * getattr(move, "speed", 0.0)
        one["velocity"] = (getattr(move, "dx", 0.0) * pace, getattr(move, "dy", 0.0) * pace)
        one["position"] = (one["position"][0] + one["velocity"][0], one["position"][1] + one["velocity"][1])
    return one["position"]


def test_he_throws_himself_at_a_loose_ball():
    """A rebound lies three and a half metres in front of him, their man is two metres from it: he waits for no shot."""
    ball = (4.8, 35.0, 0.1)
    there = _keeper((1.4, 34.0), [(7.0, 35.6)], [ball] * 8, ticks=5)
    assert math.dist(there, ball[:2]) < 1.9


def test_he_goes_with_the_cross_and_stands_when_it_is_headed():
    """It flies from the left over the goal to a man beyond the far post: when he heads it the keeper is on that side already, and stands."""
    path = [(12.0, 8.0 + 4.0 * k, 1.0 + 1.25 * k - 0.15 * k * k) for k in range(9)]      # down to 2.2 m at y = 40
    there = _keeper((1.6, 32.5), [(12.0, 40.3)], path, us=[(10.8, 39.5), (11.0, 41.0)], ticks=15)
    assert there[1] > 34.6 and there[0] < 4.5
    assert math.dist(there, _keeper((1.6, 32.5), [(12.0, 40.3)], path, us=[(10.8, 39.5), (11.0, 41.0)], ticks=16)) < 0.15


def _comes(them):
    path = [(5.0, 14.0 + 3.0 * k, 1.0 + 1.5 * k - 0.16 * k * k) for k in range(10)]        # 2.7 m high in front of the goal after 1.6 s
    return _keeper((1.5, 33.5), them, path, ticks=12)[0] > 3.0


def test_he_comes_for_a_high_ball_only_when_it_is_his():
    assert _comes([(12.0, 38.0)]), "nobody near"
    assert not _comes([(12.0, 38.0), (2.2, 34.2), (2.4, 35.0), (3.0, 34.6)]), "three of them stand in his way"


def test_he_is_the_free_man_when_they_build_up():
    """Our centre-back has the ball beside the box: the keeper comes out and shows himself beside or behind him, well away from their striker."""
    state, player, _ = _smoke_situations()[0]
    man = {**next(iter(state["players"].values())), "has_ball": False, "velocity": (0.0, 0.0)}
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=37.66, goal_bottom=30.34)
    ours = [(2.0, 34.0), (18.0, 8.0), (15.0, 20.0), (15.0, 48.0), (20.0, 60.0), (28.0, 34.0), (40.0, 22.0), (40.0, 46.0), (52.0, 10.0), (55.0, 34.0), (52.0, 58.0)]
    theirs = [(101.0, 34.0), (60.0, 58.0), (62.0, 42.0), (62.0, 26.0), (60.0, 10.0), (46.0, 44.0), (40.0, 34.0), (46.0, 24.0), (30.0, 14.0), (23.0, 25.0), (30.0, 52.0)]
    roles = ["GK"] + ["DEF"] * 4 + ["MID"] * 3 + ["FWD"] * 3
    P = state["players"] = {f"{t}_{i}": {**man, "player_id": f"{t}_{i}", "team": t, "role": roles[i], "position": xy} for t, side in (("team_a", ours), ("team_b", theirs)) for i, xy in enumerate(side)}
    P["team_a_2"]["has_ball"] = True
    state["ball"].update(position=(15.5, 20.0), height=0.0, velocity=(0.0, 0.0), path=[], carrier_id="team_a_2", possession="team_a")
    state.update(restart_kicker=None, restart=None, substitutions=None, my_team="team_a", my_player_id="team_a_0", ticks_remaining=9000)
    scope = make_restricted_globals()
    exec(compile(compile_tactic("formation: 4-3-3"), "<tactic>", "exec"), scope)  # noqa: S102
    one = P["team_a_0"]
    for tick in range(1000, 1060):
        state["tick"] = tick
        move = scope["decide"](state, {**player, **one}, [])
        one["position"] = (one["position"][0] + 0.7 * getattr(move, "speed", 0.0) * getattr(move, "dx", 0.0), one["position"][1] + 0.7 * getattr(move, "speed", 0.0) * getattr(move, "dy", 0.0))
    assert one["position"][0] > 7.0 and 8.0 < math.dist(one["position"], (15.5, 20.0)) < 22.0
    assert min(math.dist(one["position"], p) for p in theirs) > 8.0


def test_no_helper_of_the_base_tactic_has_the_name_of_another():
    """Two branches once brought a helper of the same name: the later one took the place of the other, and nobody could play a pass."""
    import ast
    from collections import Counter
    from src.tactic.compiler import BASE
    for scope in ast.walk(ast.parse(BASE.read_text())):
        if isinstance(scope, (ast.Module, ast.FunctionDef)):
            names = Counter(part.name for part in scope.body if isinstance(part, ast.FunctionDef))
            assert not [name for name, times in names.items() if times > 1]
