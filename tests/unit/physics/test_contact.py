"""Issue #329 — players meet with mass, momentum and footing."""

import math

import pytest

from src.core.physics import contact
from src.core.physics.players import Body, advance, mass_for

DT, GAP = 0.1, 0.6


def _body(x, y=30.0, vx=0.0, vy=0.0, wanted=None, side="a", strength=10, height=180.0, legs=0.0):
    return Body(x, y, vx, vy, (vx, vy) if wanted is None else wanted, legs, mass_for(strength, height), strength, side)


def _meet(a, b, ticks=1):
    for _ in range(ticks):
        advance({"a": a, "b": b}, DT, GAP, 105.0, 68.0)


def test_equal_men_head_on_stop_each_other():
    a, b = _body(50.0, vx=6.0), _body(50.9, vx=-6.0, side="b")
    _meet(a, b)
    assert a.vx == pytest.approx(-b.vx) and abs(a.vx) < 1.0
    assert contact.shaken(a) == pytest.approx(contact.shaken(b)) and contact.shaken(a) > 1.0
    assert not a.was_hit and not b.was_hit, "neither ran into the other"


def test_the_heavier_and_stronger_man_goes_through():
    heavy, light = _body(50.0, vx=5.0, strength=18, height=192.0), _body(50.9, vx=-5.0, side="b", strength=6, height=170.0)
    _meet(heavy, light)
    assert heavy.vx > 0.5 and light.vx > 0.5
    assert contact.shaken(light) > 1.5 * contact.shaken(heavy)


def test_a_glancing_hit_turns_a_man_a_little_and_costs_little_speed():
    a, b = _body(50.0, vx=7.0), _body(50.5, 30.5, vx=5.0, side="b")
    _meet(a, b, 2)
    assert a.y < 30.0 and b.y > 30.5, "each is pushed off his line"
    assert 5.0 < a.vx < 7.0
    assert contact.shaken(a) < 1.0 and contact.shaken(b) < 1.0


def test_shoulder_to_shoulder_the_stronger_man_keeps_his_line():
    strong, weak = _body(50.0, 30.0, 6.0, 1.0, strength=18), _body(50.0, 30.7, 6.0, -1.0, side="b", strength=6)
    _meet(strong, weak)
    assert strong.vy > 0.0 and weak.vy > 0.0
    assert contact.shaken(weak) < 1.0, "nobody falls over from that"


def test_a_hit_from_behind_brings_a_running_man_out_of_step_sooner():
    push = 1.8
    assert contact.from_behind(6.0, 0.0, 1.0, 0.0) == 1.0
    assert contact.from_behind(6.0, 0.0, 0.0, 1.0) == contact.from_behind(6.0, 0.0, -1.0, 0.0) == 0.0
    assert push / contact.steadiness(10, 1.0) > push / contact.steadiness(10, 0.0)
    runner, chaser = _body(50.0, vx=4.0), _body(49.2, vx=9.0, side="b")
    _meet(runner, chaser)
    assert runner.was_hit and not chaser.was_hit and runner.behind > 0.9 and runner.met == "b"
    assert contact.shaken(runner) > contact.shaken(chaser)


def test_a_man_who_stands_firm_is_harder_to_move_than_one_who_runs():
    assert contact.inertia(75.0, 10, 0.0, 0.0) > contact.inertia(75.0, 10, 6.0, 0.0) > 75.0
    assert contact.inertia(75.0, 18, 0.0, 0.0) > contact.inertia(75.0, 8, 0.0, 0.0)


def _pushed_off(strength):
    """How far a man who stands on his spot is moved in a second by one who wants to go through him."""
    man = _body(50.0, wanted=(0.0, 0.0), strength=strength, legs=5.0)
    other = _body(49.3, vx=2.0, wanted=(6.0, 0.0), side="b", legs=5.0)
    _meet(man, other, 10)
    assert other.x < man.x, "he does not get through him"
    return man.x - 50.0


def test_a_man_between_the_defender_and_the_ball_holds_his_place():
    assert 0.0 <= _pushed_off(18) < _pushed_off(5) < 1.5


def test_who_goes_round_gets_past():
    man = _body(50.0, wanted=(0.0, 0.0), legs=5.0)
    other = _body(49.0, 30.0, 0.0, 5.0, wanted=(3.0, 5.0), side="b", legs=5.0)
    _meet(man, other, 5)
    other.wanted = (6.0, -4.0)
    _meet(man, other, 8)
    assert other.x > man.x and abs(man.x - 50.0) < 0.1


def test_team_mates_hardly_matter_to_each_other():
    a, b = _body(50.0, vx=6.0), _body(50.9, vx=-6.0)
    _meet(a, b)
    assert a.met is None and a.vx > 2.0
    assert b.x - a.x >= GAP - 1e-9


def test_a_man_on_the_ground_is_no_obstacle_and_slides_to_a_stop():
    a, b = _body(50.0, vx=5.0), _body(50.9, vx=2.0, wanted=(0.0, 0.0), side="b")
    b.down = True
    _meet(a, b, 5)
    assert a.vx == 5.0 and b.vx == pytest.approx(0.0, abs=1e-9)


def test_the_same_contact_ends_the_same_way():
    results = set()
    for _ in range(3):
        a, b = _body(50.0, 30.0, 5.0, 0.7), _body(50.8, 30.3, -3.0, 0.2, side="b", strength=14)
        _meet(a, b, 5)
        results.add((a.x, a.y, a.vx, a.vy, b.x, b.y, b.vx, b.vy))
    assert len(results) == 1


def test_only_pairs_that_can_meet_are_looked_at():
    bodies = {f"p{i:02d}": _body(4.0 * i, side=str(i % 2)) for i in range(22)}
    assert contact.near_pairs(bodies, GAP, DT) == []
    bodies["p01"].x = 1.5
    assert [(a, b) for a, _, b, _ in contact.near_pairs(bodies, GAP, DT)] == [("p00", "p01")]


def test_in_the_way():
    ball = (50.0, 30.0)
    assert contact.in_the_way((50.4, 30.0), (51.2, 30.0), ball) == pytest.approx(1.0)
    assert contact.in_the_way((50.4, 31.0), (51.2, 30.0), ball) == 0.0
    assert contact.in_the_way((52.0, 30.0), (51.2, 30.0), ball) == 0.0, "he is behind him"
    assert contact.hold_off(75, 10, 75, 10) == 1.0 and contact.hold_off(88, 17, 68, 8) > 1.2
    assert math.isclose(contact.hold_off(88, 17, 68, 8) * contact.hold_off(68, 8, 88, 17), 1.0)
