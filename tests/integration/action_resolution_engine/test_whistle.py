"""The referee looks before he whistles: until then play goes on."""
import math

import pytest

from src.foundation.action import Move, Shoot, Tackle
from tests.integration.action_resolution_engine.test_physics_3d import _place, build  # noqa: F401

SURE = dict(advantage_enabled=True, whistle_seconds=1.2, tackle_foul_base=1.0, beaten_foul_base=0.0, foul_yellow_share=0.0, foul_red_share=0.0)
SURROUNDED = dict(team_b_1=(72.0, 31.6), team_b_3=(72.0, 28.4))


def _fouled(build, spot=(70.0, 30.0), others=None, seed=7, **sim):  # noqa: F811
    """team_a attacks to the right; team_b_2 fouls team_a_4 at `spot` in tick 50."""
    gsm, are, sandbox = build(seed=seed, **{**SURE, **sim})
    _place(gsm, team_a_4=spot, team_b_2=(spot[0] - 1.0, spot[1]), **(others or {}))
    gsm.state.players["team_b_2"].update(offensive=20, temperament=1)
    gsm.transfer_possession(None, "team_a_4")
    gsm.update_ball_position(spot)
    sandbox.actions["team_b_2"] = Tackle("team_a_4", force=1.5)
    record = are.resolve_tick(50, [])
    assert record["team_b_2"]["result"] == "foul"
    del sandbox.actions["team_b_2"]
    return gsm, are, sandbox, record


def _decision(are, end=90):
    """The tick in which the referee decides, and what is recorded then."""
    for tick in range(51, end):
        system = are.resolve_tick(tick, []).get("system")
        if system:
            return tick, system
    raise AssertionError("he never decided")


def test_play_goes_on_until_he_whistles_and_he_goes_back_to_the_foul(build):  # noqa: F811
    waits = []
    for seed in range(12):
        gsm, are, _, record = _fouled(build, seed=seed, others=SURROUNDED)
        assert "system" not in record and record["team_b_2"]["whistle"] == "waits"
        tick, system = _decision(are)
        assert system["foul"] and system["restart_type"] == "free_kick_foul" and "advantage" not in system
        assert system["restart_spot"] == pytest.approx((70.0, 30.0), abs=0.8)
        assert (system["offender_id"], system["victim"], system["offence_tick"]) == ("team_b_2", "team_a_4", 50)
        waits.append(tick - 50)
    assert 8 <= min(waits) and max(waits) <= 20 and len(set(waits)) > 3, "not always after the same time"


def test_a_brutal_foul_is_whistled_sooner(build):  # noqa: F811
    def usual(**sim):
        return sum(_decision(_fouled(build, seed=seed, others=SURROUNDED, **sim)[1])[0] for seed in range(12))
    assert usual(foul_red_share=1.0) < usual() - 24


def test_a_foul_in_the_area_is_a_penalty(build):  # noqa: F811
    _, are, _, record = _fouled(build, spot=(92.0, 30.0), others=dict(team_b_1=(94.0, 31.6), team_b_3=(94.0, 28.4)))
    assert "system" not in record
    _, system = _decision(are)
    assert system["restart_type"] == "penalty_kick" and system["victim"] == "team_a_4"


def test_who_shoots_in_spite_of_the_foul_and_scores_has_scored(build):  # noqa: F811
    for seed in range(40):
        gsm, are, sandbox, record = _fouled(build, spot=(97.0, 30.0), seed=seed, whistle_seconds=4.0)
        if not record["team_b_2"]["kept_his_feet"]:
            continue
        gsm.state.players["team_a_4"]["last_action_tick"] = -99
        sandbox.actions["team_a_4"] = Shoot(angle=0.0, power=18)
        for tick in range(51, 75):
            record = are.resolve_tick(tick, [])
            system = record.get("system", {})
            if any(r.get("goal_scored") == "team_a" for r in record.values()):
                assert system.get("advantage") == "came" and "foul" not in system
                assert are._advantage is None
                return
    raise AssertionError("nobody scored")


def test_the_others_get_nothing_out_of_it(build):  # noqa: F811
    gsm, are, sandbox, _ = _fouled(build, whistle_seconds=4.0)
    if gsm.state.ball["carrier_id"]:
        gsm.transfer_possession(gsm.state.ball["carrier_id"], None)
    _place(gsm, team_b_3=(66.0, 34.0))
    gsm.update_ball_position((66.0, 34.0))
    gsm.transfer_possession(None, "team_b_3")
    gsm.state.players["team_b_3"]["last_action_tick"] = -99
    sandbox.actions["team_b_3"] = Shoot(angle=3.14, power=15)
    tick, system = _decision(are)
    assert tick == 58 and system["foul"] and system["restart_team"] == "team_a"


def test_advantage_is_given_when_he_has_looked(build):  # noqa: F811
    for seed in range(40):
        gsm, are, sandbox, record = _fouled(build, seed=seed, foul_yellow_share=1.0)
        if not record["team_b_2"]["kept_his_feet"]:
            continue
        _place(gsm, team_b_2=(60.0, 30.0))
        sandbox.actions["team_a_4"] = Move(1.0, 0.0, 0.7)
        tick, system = _decision(are)
        assert system["advantage"] == "played" and system["card_due"] == "yellow" and "restart_type" not in system
        assert gsm.state.players["team_b_2"].get("yellow_cards", 0) == 0
        gsm.transfer_possession("team_a_4", "team_b_3")
        called = are.resolve_tick(tick + 1, [])["system"]
        assert (called["advantage"], called["card_due"], called["card"]) == ("called_back", "yellow", None)
        return
    raise AssertionError("he always went down")


def test_he_walks_there_before_he_shows_the_card_and_nobody_plays_until_then(build):  # noqa: F811
    gsm, are, _, _ = _fouled(build, others=SURROUNDED, foul_yellow_share=1.0)
    whistle, system = _decision(are)
    assert system["card"] is None and gsm.state.players["team_b_2"].get("yellow_cards", 0) == 0
    for tick in range(whistle + 1, whistle + 60):
        cards = are.resolve_tick(tick, []).get("system", {}).get("cards")
        if cards:
            assert cards == [{"player": "team_b_2", "card": "yellow", "sent_off": False, "on": "team_a_4"}]
            assert 15 <= tick - whistle <= 25 and are.dead_ball() is not None
            return
    raise AssertionError("no card")


def test_who_was_brought_down_hard_lies_longer(build):  # noqa: F811
    def lies(**sim):
        for seed in range(30):
            gsm, are, _, record = _fouled(build, others=SURROUNDED, seed=seed, **sim)
            if not record["team_b_2"]["kept_his_feet"]:
                _decision(are)
                return are._down["team_a_4"] - 50
    assert lies() == 35 and lies(foul_yellow_share=1.0) == 65


def test_somebody_brings_the_ball_back_and_it_never_jumps(build):  # noqa: F811
    """After the whistle the ball rolls on; the nearest man fetches it and plays it to the taker."""
    for seed in range(6):
        gsm, are, sandbox, _ = _fouled(build, others=SURROUNDED, seed=seed)
        _place(gsm, team_a_2=(80.0, 44.0), team_a_3=(66.0, 26.0))
        if gsm.state.ball["carrier_id"]:
            gsm.transfer_possession(gsm.state.ball["carrier_id"], None)
        gsm.update_ball_velocity((0.9, 0.7))
        whistle, _ = _decision(are)
        before, brought = are.ball_out_of_play()[0], False
        near = math.dist(before, (70.0, 30.0)) < 2.5
        for tick in range(whistle + 1, 330):
            record = are.resolve_tick(tick, [])
            brought = brought or any(r.get("brings_the_ball") for r in record.values())
            dead = are.ball_out_of_play()
            now = dead[0] if dead else gsm.state.ball["position"]
            assert math.dist(before, now) < 2.2, (seed, tick, before, now)
            before = now
            if dead is None:
                break
        assert (brought or near) and gsm.state.ball["carrier_id"] is not None
        assert math.dist(before, (70.0, 30.0)) < 1.2


def test_a_second_push_while_he_still_looks_is_part_of_the_first(build):  # noqa: F811
    """It crashed: the man had not tackled, he had only run into somebody."""
    gsm, are, _, _ = _fouled(build, others=SURROUNDED, whistle_seconds=3.0, injuries_enabled=True)
    records = {}
    are._resolve_foul("team_b_1", "team_a_3", gsm.build_tick_snapshot(), 51, records)
    assert records == {} and are._advantage["offender"] == "team_b_2"
    are.resolve_tick(51, [])


def test_also_when_the_ball_goes_out_he_needs_his_moment(build):  # noqa: F811
    """He whistled a tenth of a second after the foul when the ball crossed the line."""
    gsm, are, _, _ = _fouled(build, spot=(70.0, 1.0), whistle_seconds=4.0)
    if gsm.state.ball["carrier_id"]:
        gsm.transfer_possession(gsm.state.ball["carrier_id"], None)
    gsm.update_ball_position((74.0, 0.3))
    gsm.update_ball_velocity((0.0, -1.0))
    for tick in range(51, 70):
        system = are.resolve_tick(tick, []).get("system", {})
        if system.get("foul"):
            assert tick == 58 and system["restart_type"] == "free_kick_foul"
            return
    raise AssertionError("no whistle")


def _until_the_penalty(are, start, end=330):
    for tick in range(start, end):
        record = are.resolve_tick(tick, [])
        if any(r.get("penalty_kick") for r in record.values()):
            return tick
    raise AssertionError("no penalty kick")


def _in_the_area(gsm):
    return {pid for pid, p in gsm.state.players.items() if p["position"][0] > 100.0 - 16.5 and abs(p["position"][1] - 30.0) < 20.0}


def _penalty_with(build, seed, at):  # noqa: F811
    """`at` ticks after the whistle for a penalty: (gsm, are, taker, somebody else of his side, the mark, the tick). He shoots as soon as he may."""
    gsm, are, sandbox, _ = _fouled(build, spot=(92.0, 30.0), seed=seed, others=dict(team_b_1=(94.0, 31.6), team_b_3=(94.0, 28.4)))
    whistle, _ = _decision(are)
    for tick in range(whistle + 1, whistle + at):
        are.resolve_tick(tick, [])
    taker = are._penalty["taker"]
    sandbox.actions[taker] = Shoot(angle=0.0, power=18)
    return gsm, are, taker, next(pid for pid in ("team_a_1", "team_a_2", "team_a_3") if pid != taker), are._penalty["mark"], whistle + at


@pytest.mark.parametrize("at", [62, 66, 70])
def test_nobody_runs_up_with_the_taker_of_a_penalty(build, at):  # noqa: F811
    """The ball had come to rest half a metre short of the mark. Another man was sent for it and stood beside the taker at the kick (#444)."""
    for seed in range(3):
        gsm, are, taker, mate, mark, tick = _penalty_with(build, seed, at)
        _place(gsm, **{taker: (mark[0] - 8.6, 30.0), mate: (mark[0] - 8.2, 34.5)})
        are.physics.new_dead_ball((mark[0] - 0.6, 30.0))
        are._ball_back = {"spot": mark, "tick": tick - at, "who": None, "comes": True}
        _until_the_penalty(are, tick)
        assert _in_the_area(gsm) <= {taker, "team_b_0"}, seed


def test_the_penalty_waits_for_whoever_is_still_in_the_area(build):  # noqa: F811
    gsm, are, taker, late, _, tick = _penalty_with(build, 7, 70)
    gsm.state.players[late]["position"] = (97.0, 45.0)
    _until_the_penalty(are, tick)
    assert _in_the_area(gsm) <= {taker, "team_b_0"}


def test_the_taker_does_not_run_past_a_ball_he_has_to_lay_again(build):  # noqa: F811
    """The ball lay 30 cm from the spot. In his run-up he touched it, waited for it to lie still, ran past it and was put back."""
    gsm, are, taker, _, mark, tick = _penalty_with(build, 2, 40)
    are.physics.new_dead_ball((mark[0] + 0.3, mark[1]))
    before = gsm.state.players[taker]["position"]
    _place(gsm, **{taker: (mark[0] - 5.0, mark[1])})
    before = gsm.state.players[taker]["position"]
    for tick in range(tick, tick + 200):
        record = are.resolve_tick(tick, [])
        now = gsm.state.players[taker]["position"]
        assert math.dist(before, now) < 1.05 and now[0] < mark[0] + 1.0, (tick, before, now)
        before = now
        if any(r.get("penalty_kick") for r in record.values()):
            return
    raise AssertionError("no penalty kick")
