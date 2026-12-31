"""What a body can do: every part gets as far as its bones, and no further."""
import pytest

from src.core.physics import reach

MAN = 1.80


def test_a_head_does_not_leave_the_shoulders():
    """Forehead 74 cm above the hip, leaning 30 degrees: 37 cm, 10 cm of head and the radius of the ball."""
    farthest = max(reach.head(MAN, z / 100, 0.55) for z in range(130, 260))
    assert farthest == pytest.approx(0.58, abs=0.02)


def test_the_higher_he_jumps_the_nearer_the_ball_has_to_be():
    standing, jumping, top = (reach.head(MAN, z, 0.55) for z in (1.65, 2.1, 2.34))
    assert standing > jumping >= top > 0.2
    assert reach.head(MAN, 2.5, 0.55) == 0.0


def test_a_foot_gets_further_than_any_other_part():
    foot, thigh, chest, head = reach.foot(MAN, 0.11), reach.thigh(MAN, 0.8), reach.chest(MAN, 1.25), reach.head(MAN, 1.65, 0.5)
    assert 0.9 < foot < 1.1 and foot > head > chest and thigh < 0.6 and chest < 0.4


def test_no_height_is_out_of_reach_below_his_forehead():
    assert all(reach.body(MAN, z / 100, 0.5) > 0.25 for z in range(11, 230))


def test_who_is_taller_or_jumps_higher_gets_to_more():
    assert reach.head(1.95, 2.45, 0.5) > 0.0 == reach.head(1.72, 2.45, 0.5)
    assert reach.head(MAN, 2.4, 0.7) > 0.0 == reach.head(MAN, 2.4, 0.35)
    assert reach.foot(1.95, 0.11) > reach.foot(1.70, 0.11)


def test_hands_reach_higher_and_wider_than_a_head():
    assert reach.hands(1.90, 2.5, 0.5) > 0.7 and reach.hands(1.90, 1.2, 0.5) == pytest.approx(1.12, abs=0.05)
    assert reach.hands(1.90, 3.0, 0.5) == 0.0


def test_the_part_that_meets_the_ball():
    assert reach.part(MAN, 0.11, 0.5, 0.8) == "foot"
    assert reach.part(MAN, 0.9, 0.5, 0.4) == "thigh" and reach.part(MAN, 0.9, 0.5, 0.7) == "foot"
    assert reach.part(MAN, 1.25, 0.5, 0.2) == "chest"
    assert reach.part(MAN, 2.1, 0.5, 0.3) == "head" and reach.part(MAN, 2.1, 0.5, 0.7) is None


def test_a_dive_takes_time_and_has_an_end():
    """First the arms, then the push-off: nobody is at the post at once, and nobody gets further than his body carries him."""
    ways = [reach.save(1.88, 0.6, 0.6, t / 10, 0.7) for t in range(12)]
    assert ways == sorted(ways) and ways[0] < 0.5
    assert 0.9 < ways[1] < 1.1 and 1.5 < ways[3] < 1.8 and 2.8 < ways[7] == ways[11] < 3.1
    assert reach.save(1.88, 0.6, 0.6, 0.0, 0.7, 1.0) > 1.0                 # he has come out and made himself big
    assert reach.save(1.75, 0.6, 0.6, 0.7, 0.7) < ways[7]                  # a small one is not there
    assert reach.save(1.88, 2.4, 0.6, 0.5, 0.7) < ways[5]                  # nor is he as far aside under the bar
    assert reach.save(1.88, 3.4, 0.6, 0.7, 0.7) == 0.0
