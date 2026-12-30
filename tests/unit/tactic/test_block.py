"""The side without the ball is one block, wherever the ball is: measured in fixed situations, so that it says the same every time."""
import math
from statistics import median

import pytest

from src.foundation.sandbox.namespace import make_restricted_globals
from src.orchestration.cli.generate_strategy import _smoke_situations
from src.tactic import compile_tactic

ROLES = ["GK"] + ["DEF"] * 4 + ["MID"] * 3 + ["FWD"] * 3
BALLS = [(x, y) for x in (45.0, 55.0, 65.0) for y in (8.0, 34.0, 60.0)]      # metres from the goal of the side that defends
THEIRS = {1: (-14.0, 26.0), 2: (-20.0, 9.0), 3: (-20.0, -9.0), 4: (-14.0, -26.0), 5: (-5.0, 12.0), 6: (-9.0, 0.0), 7: (-5.0, -12.0),
          8: (14.0, 24.0), 9: (17.0, 0.0), 10: (14.0, -24.0)}      # a side in possession, seen from the ball: how much nearer to the goal, how far aside


def block(tactic, seconds=10, idle=()):
    """For every place of the ball: how long the side without it is, and how deep its back four, after some seconds of the
    same picture. `idle` men wait up front."""
    lengths, depths = [], []
    for bx, by in BALLS:
        state, player, _ = _smoke_situations()[0]
        man = next(iter(state["players"].values()))
        state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=30.34, goal_bottom=37.66)
        P = state["players"] = {}
        for i, role in enumerate(ROLES):
            P[f"team_a_{i}"] = {**man, "player_id": f"team_a_{i}", "team": "team_a", "role": role, "has_ball": False, "velocity": (0.0, 0.0),
                                "position": (3.0, 34.0) if i == 0 else ({"DEF": 28.0, "MID": 42.0, "FWD": bx + (22.0 if i in idle else 12.0)}[role], 6.0 * i)}
            x, aside = THEIRS.get(i, (0.0, 0.0))
            P[f"team_b_{i}"] = {**P[f"team_a_{i}"], "player_id": f"team_b_{i}", "team": "team_b",
                                "position": (102.0, 34.0) if i == 0 else (bx, by) if i == 6 else (bx - x, max(3.0, min(65.0, 34.0 + 0.4 * (by - 34.0) + aside)))}
        P["team_b_6"]["has_ball"] = True
        state["ball"].update(position=(bx, by), velocity=(0.0, 0.0), carrier_id="team_b_6", possession="team_b", path=[], height=0.0)
        state.update(restart_kicker=None, restart=None, substitutions=None, my_team="team_a", ticks_remaining=9000)
        decide = {}
        for i in set(range(1, 11)) - set(idle):
            scope = make_restricted_globals()
            exec(compile(compile_tactic(tactic), "<tactic>", "exec"), scope)  # noqa: S102
            decide[f"team_a_{i}"] = scope["decide"]
        for tick in range(1000, 1000 + 10 * seconds):
            state["tick"] = tick
            moves = {}
            for pid in decide:
                state["my_player_id"] = pid
                moves[pid] = decide[pid](state, {**player, **P[pid]}, [])
            for pid, move in moves.items():
                step = (move.dx, move.dy) if type(move).__name__ == "Move" else (0.0, 0.0)
                far = math.hypot(*step)
                pace = 0.75 * getattr(move, "speed", 0.0)
                P[pid]["velocity"] = (step[0] / far * pace, step[1] / far * pace) if far > 0.01 else (0.0, 0.0)
                P[pid]["position"] = (P[pid]["position"][0] + P[pid]["velocity"][0], P[pid]["position"][1] + P[pid]["velocity"][1])
        x = sorted(P[f"team_a_{i}"]["position"][0] for i in range(1, 11))
        lengths.append(x[-1] - x[0])
        depths.append(x[3] - x[0])
    return lengths, depths


@pytest.mark.parametrize("formation", ["4-3-3", "4-4-2", "3-5-2"])
def test_the_team_defends_as_a_block(formation):
    """From the last man to the first a real side is 26 m long (tracking data, median), and hardly ever longer than 40."""
    lengths, depths = block(f"formation: {formation}")
    assert median(lengths) < 33.0 and max(lengths) < 42.0
    assert median(depths) < 5.0, "the back line is a line"


def test_a_stretched_side_is_found_out():
    """The measure itself: a side whose forwards take no part in defending does not pass."""
    lengths, _ = block("formation: 4-3-3", idle=(8, 9, 10))
    assert median(lengths) > 36.0
