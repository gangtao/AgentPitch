"""What a player wants to do with a ball that reaches him: `Move(..., touch=...)` (issue #288)."""
import math

import pytest

from src.foundation.action import Action, Clear, Hold, Move, Pass, Shoot
from tests.integration.action_resolution_engine.test_physics_3d import _loose_ball, _place, build  # noqa: F401

PLAYER = "team_a_4"      # attacks the goal at x = 100, y = 30


def _headed(build, touch, spot=(92.0, 30.0), seeds=40, rivals=()):
    """Headers of a ball that comes down on his head at `spot`: records and directions."""
    found = []
    for seed in range(seeds):
        gsm, are, sandbox = build(seed=seed)
        _place(gsm, **{PLAYER: spot, "team_a_3": (70.0, 50.0), **dict(rivals)})
        for pid in gsm.state.players:
            sandbox.actions[pid] = Hold()
        sandbox.actions[PLAYER] = Move(0.01, 0.0, 0.01, touch=touch)
        _loose_ball(gsm, are, (spot[0] - 0.6, spot[1]), (3.0, 0.0), height=1.95, vertical=0.0, by="team_a_3")
        record = are.resolve_tick(1, [])[PLAYER]
        if record.get("header"):
            vx, vy = gsm.state.ball["velocity"]
            found.append((record, math.degrees(math.atan2(vy, vx))))
    assert len(found) > seeds / 4
    return found


def _mean(found):
    return sum(angle for _, angle in found) / len(found)


def test_he_heads_at_the_side_he_chooses(build):  # noqa: F811
    left, right = _headed(build, Shoot(angle=-15.0, power=15)), _headed(build, Shoot(angle=15.0, power=15))
    assert {r["action"] for r, _ in left + right} == {"Shoot"}
    assert _mean(left) < -8.0 and _mean(right) > 8.0


def test_a_striker_can_lay_it_off_instead(build):  # noqa: F811
    found = _headed(build, Pass(target_pos=(90.0, 40.0), power=8))
    assert {r["action"] for r, _ in found} == {"Pass"}
    assert 80.0 < _mean(found) < 125.0
    assert all(r["landing_pos"] == (90.0, 40.0) for r, _ in found)
    assert {r["action"] for r, _ in _headed(build, None)} == {"Shoot"}, "by instinct he heads at goal"


@pytest.mark.parametrize("angle", [40.0, -40.0])
def test_a_defender_heads_it_where_he_wants(build, angle):  # noqa: F811
    found = _headed(build, Clear(angle=angle), spot=(10.0, 30.0))
    assert {r["action"] for r, _ in found} == {"Clear"}
    assert _mean(found) == pytest.approx(angle, abs=10.0)


def test_a_clearance_at_his_feet_goes_away_at_once(build):  # noqa: F811
    away = 0
    for seed in range(40):
        gsm, are, sandbox = build(seed=seed)
        _place(gsm, **{PLAYER: (12.0, 30.0)})
        for pid in gsm.state.players:
            sandbox.actions[pid] = Hold()
        sandbox.actions[PLAYER] = Move(0.01, 0.0, 0.01, touch=Clear(angle=30.0))
        _loose_ball(gsm, are, (13.2, 30.0), (-16.0, 0.0), by="team_b_4")
        for tick in range(1, 3):
            are.resolve_tick(tick, [])
        vx, vy = gsm.state.ball["velocity"]
        away += gsm.state.ball["carrier_id"] is None and vx > 0.5 and vy > 0.2
    assert away > 15


def _struck(build, touch, pass_=(0.0, 9.0), height=0.0, seeds=60, rating=14, spot=(90.0, 30.0)):  # noqa: F811
    """A low pass across the goal reaches him: what is left of `seeds` balls that he hit at once, as (record, degrees)."""
    found, controlled = [], 0
    for seed in range(seeds):
        gsm, are, sandbox = build(seed=seed)
        _place(gsm, **{PLAYER: spot, "team_a_3": (90.0, 12.0)})
        gsm.state.players[PLAYER].update(shooting=rating, passing=rating, skill=rating)
        for pid in gsm.state.players:
            sandbox.actions[pid] = Hold()
        sandbox.actions[PLAYER] = Move(1.0, 0.0, 0.01, touch=touch)
        _loose_ball(gsm, are, (spot[0], spot[1] - 0.8), pass_, height=height, by="team_a_3")
        record = are.resolve_tick(1, [])[PLAYER]
        controlled += gsm.state.ball["carrier_id"] == PLAYER
        if record.get("first_time"):
            vx, vy = gsm.state.ball["velocity"]
            found.append((record, math.degrees(math.atan2(vy, vx))))
    return found, controlled


def test_he_hits_a_low_ball_first_time(build):  # noqa: F811
    left, _ = _struck(build, Shoot(angle=-10.0, power=16, height=0.5))
    right, _ = _struck(build, Shoot(angle=10.0, power=16, height=0.5))
    assert len(left) > 40 and len(right) > 40
    assert {r["action"] for r, _ in left} == {"Shoot"} and all(r["xg"] > 0.1 and r["shot_distance"] > 9.0 for r, _ in left)
    assert _mean(left) < -6.0 and _mean(right) > 6.0


def test_without_the_wish_he_controls_it(build):  # noqa: F811
    found, controlled = _struck(build, None)
    assert not found and controlled > 40


# ---- passes and clearances without a touch before them
BACK = Pass(target_pos=(90.0, 14.0), power=12, loft=0.0)       # where it came from
SQUARE = Pass(target_pos=(74.0, 30.0), power=12, loft=0.0)
ONWARD = Pass(target_pos=(90.0, 46.0), power=12, loft=0.0)     # behind him


def test_he_passes_a_low_ball_first_time(build):  # noqa: F811
    for touch, angle in ((BACK, -90.0), (ONWARD, 90.0)):
        found, controlled = _struck(build, touch)
        assert len(found) > 40 and not controlled
        assert {r["action"] for r, _ in found} == {"Pass"} and all(r["result"] == "ok" and r["landing_pos"] for r, _ in found)
        assert _mean(found) == pytest.approx(angle, abs=8.0)


def _astray(found, target):
    return sum(math.dist(r["landing_pos"], target) for r, _ in found) / len(found)


def test_the_further_it_goes_on_behind_him_the_worse(build):  # noqa: F811
    back, square, onward = (_astray(_struck(build, touch, seeds=150)[0], touch.target_pos) for touch in (BACK, SQUARE, ONWARD))
    assert back < square < onward


def test_ability_pace_and_height_decide_how_well_he_passes_it(build):  # noqa: F811
    usual = _astray(_struck(build, SQUARE, seeds=150)[0], SQUARE.target_pos)
    assert 1.5 * _astray(_struck(build, SQUARE, seeds=150, rating=18)[0], SQUARE.target_pos) < usual < _astray(_struck(build, SQUARE, seeds=150, rating=9)[0], SQUARE.target_pos)
    hard, _ = _struck(build, SQUARE, seeds=150, pass_=(0.0, 18.0), height=0.6)
    assert _astray(hard, SQUARE.target_pos) > usual
    assert len(hard) < len(_struck(build, SQUARE, seeds=150)[0])


def test_a_first_time_pass_is_harder_than_one_after_control(build):  # noqa: F811
    landed = []
    for seed in range(150):
        gsm, are, sandbox = build(seed=seed)
        _place(gsm, **{PLAYER: (90.0, 30.0), "team_a_3": (90.0, 12.0)})
        gsm.state.players[PLAYER].update(passing=14, skill=14)
        gsm.transfer_possession(None, PLAYER)
        gsm.update_ball_position((90.0, 30.0))
        sandbox.actions[PLAYER] = BACK
        landed.append((are.resolve_tick(1, [])[PLAYER], 0.0))
    assert _astray(_struck(build, BACK, seeds=150)[0], BACK.target_pos) > 1.15 * _astray(landed, BACK.target_pos)


def test_a_ball_he_does_not_hit_cleanly_runs_on(build):  # noqa: F811
    found, controlled = _struck(build, SQUARE, pass_=(0.0, 22.0), height=0.9, rating=8, seeds=80)
    assert len(found) < 60 and controlled == 0


def test_a_clearance_first_time_goes_where_he_wants(build):  # noqa: F811
    found, _ = _struck(build, Clear(angle=0.0, power=18), spot=(20.0, 30.0))
    assert {r["action"] for r, _ in found} == {"Clear"} and _mean(found) == pytest.approx(0.0, abs=8.0)
    assert all(r["landing_pos"][0] > 40.0 for r, _ in found)


def test_offside_is_judged_when_he_plays_it_on(build):  # noqa: F811
    gsm, are, sandbox = build()
    _place(gsm, **{PLAYER: (80.0, 30.0), "team_a_3": (95.0, 40.0), "team_a_2": (70.0, 40.0)}, **{f"team_b_{i}": (85.0, 10.0 + 5.0 * i) for i in range(1, 5)})
    for pid in gsm.state.players:
        sandbox.actions[pid] = Hold()
    sandbox.actions[PLAYER] = Move(1.0, 0.0, 0.01, touch=Pass(target_pos=(95.0, 40.0), power=14))
    _loose_ball(gsm, are, (80.0, 29.2), (0.0, 6.0), by="team_a_2")
    record = next(r for r in (are.resolve_tick(tick, [])[PLAYER] for tick in range(1, 4)) if r.get("first_time"))
    assert record["receiver"] == "team_a_3" and are._offside_pids_at_pass == {"team_a_3"}


def test_the_keeper_may_not_pick_up_a_ball_played_back_to_him_first_time(build):  # noqa: F811
    gsm, are, sandbox = build()
    _place(gsm, **{PLAYER: (20.0, 30.0), "team_a_0": (3.0, 30.0)})
    for pid in gsm.state.players:
        sandbox.actions[pid] = Hold()
    sandbox.actions[PLAYER] = Move(1.0, 0.0, 0.01, touch=Pass(target_pos=(3.0, 30.0), power=10, loft=0.0))
    _loose_ball(gsm, are, (20.0, 29.2), (0.0, 6.0), by="team_b_3")
    for tick in range(1, 40):
        played = are.resolve_tick(tick, [])[PLAYER].get("first_time")
        if played:
            break
        _loose_ball(gsm, are, (20.0, 29.2), (0.0, 6.0), by="team_b_3")
    snap = gsm.build_tick_snapshot()
    assert played and not are._may_use_hands("team_a_0", snap)


@pytest.mark.parametrize("loft", [float("nan"), "high"])
def test_a_nonsense_loft_is_left_to_the_engine(build, loft):  # noqa: F811
    found, _ = _struck(build, Pass(target_pos=(74.0, 30.0), power=12, loft=loft))
    assert len(found) > 30


def _scatter(found):
    middle = _mean(found)
    return (sum((angle - middle) ** 2 for _, angle in found) / len(found)) ** 0.5


def test_ability_decides_how_well_he_hits_it(build):  # noqa: F811
    shot = Shoot(angle=0.0, power=16, height=0.5)
    good, poor = _struck(build, shot, rating=18)[0], _struck(build, shot, rating=8)[0]
    assert 1.5 * _scatter(good) < _scatter(poor)
    hard = dict(pass_=(0.0, 18.0), height=0.6)
    assert len(_struck(build, shot, rating=18, **hard)[0]) > len(_struck(build, shot, rating=8, **hard)[0])


def test_it_is_harder_than_a_ball_under_control(build):  # noqa: F811
    shot, angles = Shoot(angle=0.0, power=16, height=0.5), []
    for seed in range(60):
        gsm, are, sandbox = build(seed=seed)
        _place(gsm, **{PLAYER: (90.0, 30.0)})
        gsm.state.players[PLAYER].update(shooting=14, skill=14)
        gsm.transfer_possession(None, PLAYER)
        gsm.update_ball_position((90.0, 30.0))
        sandbox.actions[PLAYER] = shot
        are.resolve_tick(1, [])
        vx, vy = gsm.state.ball["velocity"]
        angles.append((None, math.degrees(math.atan2(vy, vx))))
    assert _scatter(_struck(build, shot)[0]) > 1.2 * _scatter(angles)


def test_a_hard_bouncing_ball_is_missed_more_often(build):  # noqa: F811
    shot = Shoot(angle=0.0, power=16)
    assert len(_struck(build, shot)[0]) > 1.3 * len(_struck(build, shot, pass_=(0.0, 21.0), height=0.8)[0])


def test_who_was_offside_does_not_get_to_shoot(build):  # noqa: F811
    gsm, are, sandbox = build()
    _place(gsm, **{PLAYER: (90.0, 30.0)})
    sandbox.actions[PLAYER] = Move(1.0, 0.0, 0.01, touch=Shoot(angle=0.0, power=16))
    _loose_ball(gsm, are, (90.0, 29.2), (0.0, 6.0), by="team_a_3")
    are._offside_pids_at_pass.add(PLAYER)
    records = are.resolve_tick(1, [])
    assert records["system"].get("offside") and not records[PLAYER].get("first_time")


@pytest.mark.parametrize("touch", ["Shoot", 5, Hold(), Pass(target_pos=None, power=3), Shoot(angle=float("nan"), power=3), Shoot(angle=0.0, power=None)])
def test_nonsense_is_ignored(build, touch):  # noqa: F811
    gsm, are, sandbox = build()
    sandbox.actions[PLAYER] = Move(1.0, 0.0, 0.5, touch=touch)
    assert are.resolve_tick(1, [])[PLAYER]["action"] == "Move" and are._touches == {}


def test_other_languages_say_it_too():
    move = Action.from_tagged({"type": "Move", "dx": 1, "dy": 0, "speed": 1, "touch": {"type": "Shoot", "angle": 5, "power": 12, "height": 0.4}})
    assert move == Move(1.0, 0.0, 1.0, touch=Shoot(angle=5.0, power=12, height=0.4))
    wall = Action.from_tagged({"type": "Move", "dx": 1, "dy": 0, "speed": 1, "touch": {"type": "Pass", "target_pos": [40, 20], "power": 9}})
    assert wall == Move(1.0, 0.0, 1.0, touch=Pass(target_pos=(40.0, 20.0), power=9))
    assert Action.from_tagged({"type": "Move", "dx": 1, "dy": 0, "speed": 1, "touch": None}).touch is None
    assert Action.from_tagged({"type": "Move", "dx": 1, "dy": 0, "speed": 1, "touch": {"type": "Move"}}).touch is None
