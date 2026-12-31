"""Issues #169 and #170 — walls, free-kick takers and penalties that are really taken."""
import math

import pytest

from src.foundation.action import Hold, Move, Pass, Shoot, Take
from src.foundation.action_resolution_engine import set_pieces
from tests.integration.action_resolution_engine.test_physics_3d import _place, build  # noqa: F401


def _award(gsm, are, spot):
    """team_b fouls at `spot`; team_a attacks the goal at x = 100."""
    records = {}
    gsm.update_ball_position(spot)          # it lies there: nobody has to bring it back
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


def _seen(sandbox):
    """What the strategies are told about the restart, tick by tick."""
    told, execute = [], sandbox.execute
    sandbox.execute = lambda pid, state, me, history: (told.append(state["restart"]), execute(pid, state, me, history))[1]
    return told


def test_the_engine_builds_no_wall(build):  # noqa: F811
    """Whether and how a team defends a free kick is up to its strategy; it is told all it needs (#288)."""
    gsm, are, sandbox = build(seed=1)
    others = [pid for pid, p in gsm.state.players.items() if p["team"] == "team_b" and p["role"] != "GK"]
    _place(gsm, **{pid: (95.0, 5.0 + 10.0 * i) for i, pid in enumerate(others)})
    before = {pid: gsm.state.players[pid]["position"] for pid in others}
    kicker = _award(gsm, are, (78.0, 32.0))["kicker_id"]
    for pid in gsm.state.players:
        sandbox.actions[pid] = Hold()
    told = _seen(sandbox)
    for tick in range(1, 20):
        are.resolve_tick(tick, [])
    assert {pid: gsm.state.players[pid]["position"] for pid in others} == before
    assert told[0] == {"type": "free_kick", "team": "team_a", "spot": (78.0, 32.0), "taker": kicker}


def test_whoever_asks_takes_the_kick(build):  # noqa: F811
    gsm, are, sandbox = build(seed=1)
    _place(gsm, team_a_2=(60.0, 32.0), team_a_3=(76.0, 32.0), team_a_4=(70.0, 20.0), team_b_2=(95.0, 45.0))
    assert _award(gsm, are, (78.0, 32.0))["kicker_id"] == "team_a_3", "the nearest, as long as nobody asks"
    for pid in gsm.state.players:
        sandbox.actions[pid] = Hold()
    sandbox.actions.update(team_a_4=Take(), team_a_2=Take(), team_b_2=Take())
    told = _seen(sandbox)
    records = are.resolve_tick(1, [])
    assert [pid for pid, r in records.items() if r.get("restart_taker")] == ["team_a_4"], "of several the nearest"
    assert records["team_b_2"]["action"] == "Hold", "opponents have no say"
    are.resolve_tick(2, [])
    assert told[-1]["taker"] == "team_a_4"
    _place(gsm, team_a_2=(77.0, 32.0))
    assert not any(r.get("restart_taker") for r in are.resolve_tick(3, []).values()), "he keeps the ball while he asks"
    sandbox.actions["team_a_4"] = Pass(target_pos=(60.0, 32.0), power=10)
    sandbox.actions["team_a_2"] = Hold()
    _until_kick(are)
    assert gsm.state.players["team_a_4"]["position"] == pytest.approx((78.0, 32.0), abs=1.5)


def test_take_does_nothing_in_open_play(build):  # noqa: F811
    gsm, are, sandbox = build(seed=1)
    gsm.transfer_possession(None, "team_a_4")
    sandbox.actions["team_a_4"] = sandbox.actions["team_a_3"] = Take()
    records = are.resolve_tick(1, [])
    assert records["team_a_3"]["action"] == records["team_a_4"]["action"] == "Hold"
    assert gsm.state.ball["carrier_id"] == "team_a_4"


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
        for later in range(tick + 1, tick + 60):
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
    assert sum(ends.values()) >= 155, ends      # now and then the ball comes back off a post
    # 0.60 + 0.015 * 15 - 0.01 * 5 = 0.775
    assert 0.68 < ends["goal"] / 160 < 0.87
    assert ends["keeper"] > ends["off"] > 0


def test_a_better_keeper_saves_more(build):  # noqa: F811
    assert _penalties(build, 120, save=20, penalty=5)["goal"] < _penalties(build, 120, save=1, penalty=20)["goal"]


def test_another_man_can_take_the_penalty(build):  # noqa: F811
    gsm, are, sandbox = build(seed=3)
    gsm.state.players["team_a_4"].update(penalty=20)
    gsm.state.players["team_a_3"].update(penalty=1)
    _award(gsm, are, (90.0, 25.0))
    usual = are._penalty["chance"]
    sandbox.actions["team_a_3"] = Take()
    are.resolve_tick(1, [])
    assert are._penalty["taker"] == "team_a_3" and are._penalty["chance"] < usual
    sandbox.actions["team_a_3"] = Shoot(angle=10.0, power=18)
    assert _until_kick(are)[1]["penalty_kick"]


def _duel(build, angle, dive, seeds=150):
    """Share of goals when the taker aims at `angle` and the keeper dives."""
    goals = 0
    for seed in range(seeds):
        gsm, are, sandbox = build(seed=seed)
        taker = _award(gsm, are, (90.0, 25.0))["kicker_id"]
        sandbox.actions[taker] = Shoot(angle=angle, power=18)
        sandbox.actions["team_b_0"] = Move(0.0, float(dive), 1.0) if dive else Hold()
        tick, _ = _until_kick(are)
        for later in range(tick + 1, tick + 25):
            if any(r.get("goal_scored") for r in are.resolve_tick(later, []).values()):
                goals += 1
                break
    return goals / seeds


def test_both_choose_a_side(build):  # noqa: F811
    """Team A attacks towards larger x, so a positive angle goes to larger y."""
    caught, beaten = _duel(build, 12.0, 1), _duel(build, 12.0, -1)
    assert beaten - caught > 0.2
    assert _duel(build, -12.0, -1) < beaten - 0.2
    assert _duel(build, 0.0, 0) < _duel(build, 0.0, 1) - 0.2, "down the middle only beats a keeper who dives"


def test_guessing_does_not_change_the_average():
    for chance in (0.6, 0.76):
        guessed = [set_pieces.penalty_odds(chance, side, dive) for side in (1, -1) for dive in (1, -1)]
        assert sum(guessed) / 4 == pytest.approx(chance)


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
    assert are._dead_ball_wait("throw_in") == 15
    assert are._dead_ball_wait("goal_kick") == set_pieces.GOAL_KICK_TICKS > 40
    assert are._dead_ball_wait("corner_kick") == set_pieces.CORNER_TICKS > 40
    _, are, _ = build(ball_out_ticks=0)
    assert are._dead_ball_wait("corner_kick") == 0, "switched off"


def test_a_taker_who_was_chosen_late_runs_all_the_way(build):  # noqa: F811
    """He is not put on the ball because the time of the man before him has run out."""
    gsm, are, sandbox = build(seed=1)
    _place(gsm, team_a_2=(40.0, 32.0), team_a_3=(50.0, 32.0), team_b_2=(95.0, 45.0))
    _award(gsm, are, (78.0, 32.0))
    for pid in gsm.state.players:
        sandbox.actions[pid] = Hold()
    where = []
    for tick in range(1, 260):
        if tick == 60:
            sandbox.actions["team_a_2"] = Take()
        are.resolve_tick(tick, [])
        where.append(gsm.state.players["team_a_2"]["position"])
        if gsm.state.ball["carrier_id"] == "team_a_2":
            break
    assert gsm.state.ball["carrier_id"] == "team_a_2"
    assert max(math.dist(a, b) for a, b in zip(where, where[1:])) < 1.3


@pytest.mark.parametrize("spot, from_", [((78.0, 32.0), (70.0, 40.0)), ((78.0, 32.0), (78.0, 32.0))])
def test_the_taker_waits_behind_the_ball_and_runs_up_once(build, spot, from_):  # noqa: F811
    """He used to run through the ball and back until the time was over."""
    gsm, are, sandbox = build(seed=1)
    _place(gsm, team_a_3=from_)
    kicker = _award(gsm, are, spot)["kicker_id"]
    for pid in gsm.state.players:
        sandbox.actions[pid] = Hold()
    sandbox.actions[kicker] = Shoot(angle=0.0, power=20.0)
    ball, away = are._restart_walk["spot"], []
    for tick in range(1, 130):
        records = are.resolve_tick(tick, [])
        if any(r.get("action") == "Shoot" for r in records.values()):
            break
        away.append(math.dist(gsm.state.players[kicker]["position"], ball))
        assert are._restart_walk is None or tick < 30 or away[-1] < 0.6 or gsm.state.players[kicker]["position"][0] < ball[0], "not past the ball"
    waiting = away[-30:-12]
    assert max(waiting) - min(waiting) < 0.3 and 1.5 < waiting[0] < 3.5, away


def test_who_is_fouled_goes_down_and_a_team_mate_takes_the_kick(build):  # noqa: F811
    """He used to run on for some metres and come back to take it himself."""
    gsm, are, sandbox = build(seed=1, whistle_seconds=0.0)
    _place(gsm, team_a_2=(50.0, 30.0), team_a_3=(44.0, 34.0), team_b_2=(50.8, 30.0))
    gsm.state.players["team_a_2"]["velocity"] = (0.8, 0.0)
    gsm.transfer_possession(None, "team_a_2")
    for pid in gsm.state.players:
        sandbox.actions[pid] = Move(dx=1.0, dy=0.0, speed=1.0) if pid == "team_a_2" else Hold()
    snap, records = are.gsm.build_tick_snapshot(), {}
    are._resolve_foul("team_b_2", "team_a_2", snap, 0, records)
    assert records["system"]["kicker_id"] == "team_a_3"
    for tick in range(1, 12):
        are.resolve_tick(tick, [])
    assert math.dist(gsm.state.players["team_a_2"]["position"], (50.0, 30.0)) < 1.0


@pytest.mark.parametrize("wait, from_", [(10, (62.0, 30.0)), (10, (40.0, 20.0)), (75, (95.0, 60.0))])
def test_the_taker_does_not_run_past_the_ball(build, wait, from_):  # noqa: F811
    gsm, are, sandbox = build(seed=1)
    _place(gsm, team_a_3=from_)
    spot = (55.0, 30.0)
    gsm.update_ball_position(spot)
    are._begin_restart("team_a_3", spot, "team_a", 0, wait=wait)
    for pid in gsm.state.players:
        sandbox.actions[pid] = Hold()
    side, beyond = (1 if from_[0] < spot[0] else -1), []
    for tick in range(1, 150):
        are.resolve_tick(tick, [])
        beyond.append((gsm.state.players["team_a_3"]["position"][0] - spot[0]) * side)
        if are._restart_walk is None:
            break
    assert are._restart_walk is None and max(beyond) < (3.0 if wait > 20 and side < 0 else 0.6), beyond


@pytest.mark.parametrize("kind", ["free_kick", "penalty"])
@pytest.mark.parametrize("from_", [(52.5, 30.5), (30.0, 14.0), (22.0, 50.0), (75.0, 34.0)])
def test_whoever_comes_late_does_not_run_through_the_ball(build, from_, kind):  # noqa: F811
    """A taker still on his way when he may kick started his run-up at full speed, ran past the ball and came back."""
    gsm, are, sandbox = build(seed=1)
    _place(gsm, team_a_3=from_)
    spot = (55.0, 30.0)
    gsm.update_ball_position(spot)
    are._begin_restart("team_a_3", spot, "team_a", 0, wait=40)
    are._restart = {"type": kind}
    for pid in gsm.state.players:
        sandbox.actions[pid] = Hold()
    ahead = []
    for tick in range(1, 150):
        are.resolve_tick(tick, [])
        ahead.append(gsm.state.players["team_a_3"]["position"][0] - spot[0])
        if are._restart_walk is None:
            break
    assert are._restart_walk is None
    been_behind = next((n for n, x in enumerate(ahead) if x < 0.3), 0)
    assert max(ahead[been_behind:]) < 0.6, ahead


def test_the_men_can_line_up_along_the_area_at_a_penalty(build):  # noqa: F811
    """Nobody comes nearer, but along the edge everybody goes where he likes."""
    gsm, are, _ = build()
    _place(gsm, team_a_3=(82.6, 20.0), team_a_2=(82.6, 40.0))
    are._penalty = {"goal_x": 100.0, "mark": (89.0, 30.0), "taker": "team_a_4", "keeper": "team_b_0"}
    moves = are._penalty_moves(gsm.build_tick_snapshot(), {"team_a_3": Move(dx=0.0, dy=1.0, speed=0.5), "team_a_2": Move(dx=1.0, dy=0.0, speed=0.5)})
    assert "team_a_3" not in moves and isinstance(moves["team_a_2"][0], Hold)
