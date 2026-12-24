"""Issue #137 — what happens to a shot on its way to the goal."""
from __future__ import annotations

from src.foundation.action import Shoot
from src.foundation.action_resolution_engine.physics3d import Physics3D
from tests.integration.action_resolution_engine.test_physics_3d import _kick, _place, build  # noqa: F401


def _shots(build, seeds, **spots):  # noqa: F811
    """Hard, low shots from 20 m; returns the matches and their records."""
    for seed in range(seeds):
        gsm, are, sandbox = build(seed=seed, substitutions_enabled=False)
        _place(gsm, team_a_4=(80.0, 30.0), team_b_0=(60.0, 5.0), **spots)
        for key in ("shooting", "skill"):
            gsm.state.players["team_a_4"][key] = 20
        yield _kick(gsm, are, sandbox, "team_a_4", Shoot(0.0, 16, height=0.3), ticks=60)[1]


def _seen(records, key):
    return [r[pid][key] for r in records for pid in r if r[pid].get(key)]


def test_a_team_mate_lets_the_shot_pass(build):  # noqa: F811
    goals = sum(bool(_seen(records, "goal_scored")) for records in _shots(build, 12, team_a_3=(86.0, 30.0)))
    assert goals == 12


def test_a_defender_blocks_shots_but_hardly_ever_traps_them(build):  # noqa: F811
    blocked = trapped = corners = 0
    for records in _shots(build, 60, team_b_2=(84.0, 30.0)):
        first = next((pid for r in records for pid in r if r[pid].get("ball_pickup") == "success"), None)
        if _seen(records, "shot_deflection"):
            blocked += 1
            corners += "corner_kick" in _seen(records, "restart_type")
        elif first == "team_b_2":
            trapped += 1
    assert blocked > 10
    assert trapped < blocked / 3
    assert corners >= blocked * 0.15


def test_pace_surprises_the_keeper_less_from_far_away():
    near, middle, far = (Physics3D.surprise(t) for t in (0.1, 0.45, 0.9))
    assert near == 1.0
    assert far < middle < 0.5
