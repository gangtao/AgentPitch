"""Issue #329 — what a hard hit, a body in the way and a good position do to play."""
import math

from src.foundation.action import Hold, Move, Tackle
from tests.integration.action_resolution_engine.test_physics_3d import _place, build  # noqa: F401


def _hit(build, seed=1, force=9.0, minus=0.9, strong=20, weak=1, **sim):
    """A strong man runs into the back of a weak one who jogs with the ball."""
    gsm, are, sandbox = build(seed=seed, **sim)
    _place(gsm, team_a_4=(50.0, 30.0), team_b_2=(50.0 - minus, 30.0))
    gsm.state.players["team_a_4"].update(strength=weak, velocity=(0.2, 0.0))
    gsm.state.players["team_b_2"].update(strength=strong, speed=20, offensive=10, velocity=(force / 10, 0.0))
    gsm.transfer_possession(None, "team_a_4")
    gsm.update_ball_position((50.0, 30.0))
    sandbox.actions["team_a_4"] = Move(dx=1.0, dy=0.0, speed=0.2)
    sandbox.actions["team_b_2"] = Move(dx=1.0, dy=0.0, speed=1.0)
    return gsm, are, sandbox


def test_who_is_knocked_down_loses_the_ball_and_lies_there_for_a_while(build):
    gsm, are, sandbox = _hit(build, fouls_enabled=False)
    record = are.resolve_tick(1, [])
    assert record["team_a_4"]["knocked"] == "down" and record["team_a_4"]["knocked_by"] == "team_b_2"
    assert gsm.state.ball["carrier_id"] != "team_a_4"
    sandbox.actions["team_b_2"] = Hold()
    sandbox.actions["team_a_4"] = Tackle("team_b_2")
    assert are.resolve_tick(2, [])["team_a_4"]["result"] == "on_the_ground"
    for tick in range(3, 14):
        are.resolve_tick(tick, [])
    assert are.physics.is_down("team_a_4")
    for tick in range(14, 20):
        are.resolve_tick(tick, [])
    assert not are.physics.is_down("team_a_4") and are.physics.balance("team_a_4") == 1.0


def test_a_run_into_a_mans_back_is_often_a_foul_and_shoulder_to_shoulder_is_not(build):
    behind = beside = 0
    for seed in range(100):
        gsm, are, _ = _hit(build, seed)
        gsm.state.players["team_b_2"]["position"] = (49.1, 30.0)
        behind += are.resolve_tick(1, [])["team_b_2"].get("push", False)
        gsm, are, sandbox = _hit(build, seed, strong=12, weak=12)
        gsm.state.players["team_a_4"]["velocity"] = (0.6, 0.0)
        gsm.state.players["team_b_2"].update(position=(50.0, 30.7), velocity=(0.6, -0.12))
        sandbox.actions["team_a_4"] = Move(dx=1.0, dy=0.0, speed=1.0)
        sandbox.actions["team_b_2"] = Move(dx=1.0, dy=-0.2, speed=1.0)
        beside += are.resolve_tick(1, [])["team_b_2"].get("push", False)
    assert behind > 25 and beside == 0


def test_a_stronger_body_shields_the_ball_better(build):
    gsm, are, _ = build()
    _place(gsm, team_a_4=(50.0, 30.0), team_b_2=(49.0, 30.0))
    gsm.transfer_possession(None, "team_a_4")
    gsm.update_ball_position((50.5, 30.0))
    snap = gsm.build_tick_snapshot()["players"]
    man, other = {**snap["team_a_4"], "velocity": (0.1, 0.0)}, snap["team_b_2"]
    worth = [are.physics.shielding({**man, "strength": s}, other) for s in (5, 12, 19)]
    assert 1.0 < worth[0] < worth[1] < worth[2]
    _place(gsm, team_b_2=(51.0, 30.0))
    assert are.physics.shielding(man, other) == 1.0         # in front of him the ball lies open


def _won(build, spot, seeds=300):
    """Balls won by a tackle from `spot` on a man who jogs with the ball at (50, 30)."""
    won = 0
    for seed in range(seeds):
        gsm, are, sandbox = build(seed=seed, fouls_enabled=False)
        _place(gsm, team_a_4=(50.0, 30.0), team_b_2=spot)
        gsm.state.players["team_a_4"]["velocity"] = (0.3, 0.0)
        gsm.transfer_possession(None, "team_a_4")
        gsm.update_ball_position((50.5, 30.0))
        sandbox.actions["team_a_4"] = Move(dx=1.0, dy=0.0, speed=0.35)
        sandbox.actions["team_b_2"] = Tackle("team_a_4")
        are.resolve_tick(50, [])
        won += gsm.state.ball["carrier_id"] != "team_a_4"
    return won / seeds


def test_a_defender_has_to_go_round_the_man(build):
    assert _won(build, (48.8, 30.0)) < 0.8 * _won(build, (51.2, 30.0))


def test_position_first_then_the_header(build):
    """Two equal men: the one who stands where the ball comes down wins most of the headers."""
    first = 0
    for seed in range(200):
        gsm, are, _ = build(seed=seed)
        _place(gsm, team_a_4=(50.0, 30.0), team_b_2=(50.7, 30.0))
        for pid in ("team_a_4", "team_b_2"):
            gsm.state.players[pid].update(strength=12, jumping=12, heading=15)
        gsm.update_ball_position((49.9, 30.0))
        gsm.update_ball_velocity((0.0, 0.0), height=2.2, vertical_velocity=-0.1)
        are._last_touching_team = "team_a" if seed % 2 else "team_b"
        for tick in range(20, 24):
            record = are.resolve_tick(tick, [])
            winner = next((p for p in ("team_a_4", "team_b_2") if record[p].get("header") or record[p].get("ball_pickup")), None)
            if winner:
                first += winner == "team_a_4"
                break
    assert first > 140


def test_the_same_seed_gives_the_same_hit(build):
    ends = set()
    for _ in range(2):
        gsm, are, _ = _hit(build, seed=5)
        for tick in range(1, 10):
            are.resolve_tick(tick, [])
        ends.add(tuple(gsm.state.players["team_a_4"]["position"]) + tuple(gsm.state.players["team_b_2"]["position"]))
    assert len(ends) == 1 and all(math.isfinite(v) for v in ends.pop())
