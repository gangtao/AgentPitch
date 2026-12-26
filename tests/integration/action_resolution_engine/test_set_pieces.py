"""Issues #169 and #170 — walls, free-kick takers and penalties that are really taken."""
import math

from src.foundation.action import Hold, Pass
from src.foundation.action_resolution_engine import set_pieces
from tests.integration.action_resolution_engine.test_physics_3d import _place, build  # noqa: F401


def _award(gsm, are, spot):
    """team_b fouls at `spot`; team_a attacks the goal at x = 100."""
    records = {}
    award = are._resolve_penalty_kick if spot[0] > 84 else are._apply_foul_free_kick
    award("team_b", "team_a", spot, "team_b_3", are.gsm.build_tick_snapshot(), 0, records)
    return records["system"]


def _until_kick(are, ticks=130):
    """Play until the ball is in play; returns the tick and the kicker's record."""
    for tick in range(1, ticks):
        for record in are.resolve_tick(tick, []).values():
            if record.get("action") in ("Shoot", "Pass") and record.get("result") == "ok":
                return tick, record
    raise AssertionError("never taken")


def test_a_wall_stands_between_the_ball_and_the_goal(build):  # noqa: F811
    gsm, are, sandbox = build(seed=1)
    others = [pid for pid, p in gsm.state.players.items() if p["team"] == "team_b" and p["role"] != "GK"]
    _place(gsm, **{pid: (88.0, 15.0 + 6.0 * i) for i, pid in enumerate(others)})
    system = _award(gsm, are, (78.0, 32.0))
    kicker = system["kicker_id"]
    sandbox.actions[kicker] = Pass(target_pos=(60.0, 32.0), power=10)
    wall = dict(are._wall)
    tick, _ = _until_kick(are)
    assert tick >= set_pieces.SET_PIECE_TICKS
    assert len(wall) == min(5, len(others))
    for pid in wall:
        x, y = gsm.state.players[pid]["position"]
        assert 9.0 < math.dist((x, y), (78.0, 32.0)) < 11.0
        assert x > 86.0
    are.resolve_tick(tick + 1, [])
    assert not are._wall, "the wall is free to move once the kick is taken"


def test_the_best_striker_of_the_ball_takes_it(build):  # noqa: F811
    gsm, are, _ = build(seed=1)
    _place(gsm, team_a_3=(77.0, 32.0), team_a_4=(70.0, 20.0))
    for key in ("shooting", "passing", "skill"):
        gsm.state.players["team_a_4"][key] = 20
        gsm.state.players["team_a_3"][key] = 8
    assert _award(gsm, are, (78.0, 32.0))["kicker_id"] == "team_a_4"
    gsm, are, _ = build(seed=1)
    _place(gsm, team_a_3=(41.0, 32.0), team_a_4=(48.0, 20.0))
    gsm.state.players["team_a_4"].update(shooting=20, passing=20, skill=20)
    assert _award(gsm, are, (40.0, 32.0))["kicker_id"] == "team_a_3", "far from goal the nearest player takes it"
    assert not are._wall


def test_wall_gets_smaller_with_distance_and_angle():
    assert set_pieces.wall_size(20, 0) == 5
    assert set_pieces.wall_size(20, 18) == 3
    assert set_pieces.wall_size(27, 0) == 4
    assert set_pieces.wall_size(33, 30) == 1
    assert set_pieces.wall_size(40, 0) == 0


def test_a_penalty_is_taken_by_the_best_with_everyone_else_outside(build):  # noqa: F811
    gsm, are, _ = build(seed=3)
    gsm.state.players["team_a_4"].update(penalty=20)
    system = _award(gsm, are, (90.0, 25.0))
    assert system["kicker_id"] == "team_a_4" and "penalty_outcome" not in system
    assert gsm.state.score == {"team_a": 0, "team_b": 0}
    tick, record = _until_kick(are)
    assert tick >= set_pieces.PENALTY_TICKS
    assert record["penalty_kick"] and record["action"] == "Shoot" and record["xg"] == set_pieces.PENALTY_XG
    for pid, p in gsm.state.players.items():
        if pid != "team_a_4" and p["role"] != "GK":
            assert p["position"][0] < 100 - 16.5, pid


def _penalties(build, seeds, **ratings):
    ends = {"goal": 0, "keeper": 0, "off": 0}
    for seed in range(seeds):
        gsm, are, _ = build(seed=seed)
        gsm.state.players["team_a_4"].update(penalty=ratings.get("penalty", 15))
        gsm.state.players["team_b_0"].update(save=ratings.get("save", 15))
        _award(gsm, are, (90.0, 25.0))
        tick, _ = _until_kick(are)
        for later in range(tick + 1, tick + 25):
            records = are.resolve_tick(later, [])
            details = [r for r in records.values()]
            if any(r.get("goal_scored") for r in details):
                assert any(r.get("penalty") for r in details)
                ends["goal"] += 1
            elif any(r.get("goalkeeper_save") in ("success", "blocked") for r in details):
                ends["keeper"] += 1
            elif any(r.get("restart_type") for r in details):
                ends["off"] += 1
            else:
                continue
            break
    return ends


def test_penalties_end_as_the_ratings_say(build):  # noqa: F811
    ends = _penalties(build, 160)
    assert sum(ends.values()) == 160, ends
    # 0.60 + 0.015 * 15 - 0.01 * 5 = 0.775
    assert 0.68 < ends["goal"] / 160 < 0.87
    assert ends["keeper"] > ends["off"] > 0


def test_a_better_keeper_saves_more(build):  # noqa: F811
    assert _penalties(build, 120, save=20, penalty=5)["goal"] < _penalties(build, 120, save=1, penalty=20)["goal"]


def test_without_3d_physics_penalties_are_still_decided_at_once(build):  # noqa: F811
    gsm, are, _ = build(seed=3, physics_3d_enabled=False)
    assert _award(gsm, are, (90.0, 25.0))["penalty_outcome"] in ("goal", "saved")


def test_strategies_cannot_delay_a_penalty(build):  # noqa: F811
    gsm, are, sandbox = build(seed=5)
    sandbox.actions[_award(gsm, are, (90.0, 25.0))["kicker_id"]] = Hold()
    assert _until_kick(are)[1]["penalty_kick"]


def test_a_penalty_is_pending_until_it_is_decided(build):  # noqa: F811
    for seed in range(12):         # goals, saves and misses
        gsm, are, _ = build(seed=seed)
        assert are.penalty_pending is False
        _award(gsm, are, (90.0, 25.0))
        assert are.penalty_pending is True
        tick, _ = _until_kick(are)
        assert are.penalty_pending is True, "the ball is in flight"
        for later in range(tick + 1, tick + 40):
            are.resolve_tick(later, [])
            if not are.penalty_pending:
                break
        assert are.penalty_pending is False
        assert later < tick + 15


def test_a_corner_takes_longer_than_a_throw_in(build):
    from src.foundation.action_resolution_engine import set_pieces
    _, are, _ = build()
    assert are._dead_ball_wait("throw_in") == are._dead_ball_wait("goal_kick") == 15
    assert are._dead_ball_wait("corner_kick") == set_pieces.CORNER_TICKS > 40
    _, are, _ = build(ball_out_ticks=0)
    assert are._dead_ball_wait("corner_kick") == 0, "switched off"
