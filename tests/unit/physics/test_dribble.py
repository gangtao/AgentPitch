"""The ball at a man's feet is a real ball: it rolls, and only a touch changes its way."""
import math

import pytest

from src.core.physics import dribble

DT = 0.1


def _run(place, speed_of_ball, man, run, ticks=20, height=0.0):
    """He takes the ball at `place` and runs on. The places of ball and man after every tick."""
    feet, way = dribble.Feet("a", *speed_of_ball), []
    for n in range(ticks):
        dribble.touch(place, height, feet, man, run, first=n == 0)
        place, height = dribble.roll(place, height, feet, DT)
        man = (man[0] + run[0] * DT, man[1] + run[1] * DT)
        way.append((place, man, height))
    return way


@pytest.mark.parametrize("ball, comes", [((0.0, -0.6), (0.0, 13.0)), ((-0.7, 0.1), (13.0, 0.0)), ((0.6, 0.3), (-9.0, 4.0)), ((0.0, 0.9), (2.0, -14.0))])
def test_a_pass_is_taken_along_without_turning_round(ball, comes):
    way = _run(ball, comes, (0.0, 0.0), (6.0, 0.0))
    speeds = [math.dist(a[0], b[0]) / DT for a, b in zip(way, way[1:])]
    assert max(speeds) < 6.0 + dribble.STRETCHED + 0.1           # no touch shoots it forward
    assert max(abs(b - a) for a, b in zip(speeds[4:], speeds[5:])) < 2.0
    # After a second it is in front of him, and it was never out of his reach.
    (x, y), man, _ = way[10]
    assert 0.3 < x - man[0] < 1.3 and abs(y) < 0.4
    assert all(math.dist(place, man) < 1.3 for place, man, _ in way)


def test_a_ball_from_behind_goes_round_him_not_through_him():
    way = _run((-0.8, 0.05), (10.0, 0.0), (0.0, 0.0), (5.0, 0.0))
    assert min(math.dist(place, man) for place, man, _ in way) > 0.2


def test_between_two_touches_it_only_rolls():
    feet = dribble.Feet("a", 5.0, 0.0, since=0.0)
    place, _ = dribble.roll((0.0, 0.0), 0.0, feet, DT)
    assert 0.49 < place[0] < 0.5 and feet.vx < 5.0
    assert not dribble.touch(place, 0.0, feet, (0.0, 0.0), (5.0, 0.0))        # a moment after his last touch


def test_who_stands_lets_it_rest():
    way = _run((0.5, 0.2), (-8.0, -3.0), (0.0, 0.0), (0.0, 0.0), ticks=30)
    assert math.dist(way[-1][0], way[-5][0]) < 0.03
    assert 0.15 < math.dist(way[-1][0], way[-1][1]) < 0.7


def test_a_high_ball_drops_to_his_feet():
    heights = [h for _, _, h in _run((0.2, 0.0), (6.0, 0.0), (0.0, 0.0), (3.0, 0.0), ticks=8, height=1.3)]
    assert heights == sorted(heights, reverse=True) and heights[0] > 0.8 and heights[-1] == 0.0


def test_out_of_his_reach_he_cannot_play_it():
    feet = dribble.Feet("a", 7.0, 0.0)
    assert not dribble.touch((1.4, 0.0), 0.0, feet, (0.0, 0.0), (5.0, 0.0))


def _carried(style, pace, seconds=9.0):
    """He runs straight on and does as the rules tell him. At every tick: how far the ball is, how fast both are, and whether he touched it."""
    place, man, run, feet = (0.5, 0.0), (0.0, 0.0), (pace, 0.0), dribble.Feet("a", pace, 0.0, has=3.0)
    seen = []
    for _ in range(round(seconds / DT)):
        wants = dribble.after_it(place, feet, man, run, (pace, 0.0))
        change = [max(-0.6, min(0.6, wants[k] - run[k])) for k in (0, 1)]
        run = (run[0] + change[0], run[1] + change[1])
        touched = dribble.touch(place, 0.0, feet, man, run, to=(pace, 0.0), how=style)
        place, _ = dribble.roll(place, 0.0, feet, DT)
        man = (man[0] + run[0] * DT, man[1] + run[1] * DT)
        seen.append((math.dist(place, man), math.hypot(*run), math.hypot(feet.vx, feet.vy), touched, place[1] - man[1]))
    return seen


def test_long_touches_into_open_grass_and_short_ones_in_a_crowd():
    sprint, jog = _carried(dribble.style(8.0, 14, 30.0, (20.0, 0.0)), 8.0), _carried(dribble.style(4.5, 14, 30.0, (20.0, 0.0)), 4.5)
    crowd = _carried(dribble.style(3.5, 14, 2.0, (1.5, 1.0)), 3.5)
    many, some, few = (sum(s[3] for s in seen) for seen in (crowd, jog, sprint))
    assert few < some < 0.5 * many
    assert 2.0 < max(s[0] for s in sprint) < 6.0 and 0.9 < max(s[0] for s in jog) < 2.0 and max(s[0] for s in crowd) < 0.85


def test_with_nobody_in_front_of_him_he_knocks_it_far_ahead():
    knocks = _carried(dribble.style(8.0, 14, 25.0, (25.0, 0.0)), 8.0, 12.0)
    when = [n for n, s in enumerate(knocks) if s[3]]
    assert 3.0 < max(s[0] for s in knocks) < 6.0 and 2.0 < (when[-1] - when[1]) * DT / (len(when) - 2) < 3.5
    assert max(s[0] for s in _carried(dribble.style(8.0, 14, 8.0, (8.0, 0.0)), 8.0, 12.0)) < 2.8


@pytest.mark.parametrize("pace", [1.6, 4.5, 8.0])
def test_he_runs_steadily_and_the_ball_leaves_him_and_is_caught_up_with(pace):
    seen = _carried(dribble.style(pace, 14, 30.0, (20.0, 0.0)), pace)[5:]
    men, balls = [s[1] for s in seen], [s[2] for s in seen]
    assert max(men) - min(men) < 0.15 * pace
    assert max(balls) > 1.3 * pace and min(balls) < 0.9 * pace


def test_who_has_the_technique_keeps_it_closer_at_the_same_speed():
    good, poor = (_carried(dribble.style(6.0, skill, 14.0, (14.0, 0.0)), 6.0) for skill in (18, 6))
    assert sum(s[3] for s in good) > sum(s[3] for s in poor) and max(s[0] for s in good) < max(s[0] for s in poor)


def test_in_a_crowd_it_goes_from_one_foot_to_the_other():
    sides = [s[4] > 0.0 for s in _carried(dribble.style(3.5, 14, 2.0, None), 3.5)]
    assert sum(a != b for a, b in zip(sides, sides[1:])) > 8


def test_he_cannot_turn_a_ball_he_has_pushed_away():
    feet = dribble.Feet("a", 8.0, 0.0, since=0.5, stride=1.5)
    assert not dribble.touch((2.0, 0.0), 0.0, feet, (0.0, 0.0), (6.0, 0.0), to=(0.0, 6.0))
    assert dribble.after_it((2.0, 0.0), feet, (0.0, 0.0), (6.0, 0.0), (0.0, 6.0))[0] > 3.0       # he has to go where it goes


def test_a_pushed_ball_slides_first_and_then_it_rolls():
    feet = dribble.Feet("a", 9.0, 0.0, skid=1.5)
    speeds = []
    for _ in range(10):
        dribble.roll((0.0, 0.0), 0.0, feet, DT)
        speeds.append(feet.vx)
    first, last = speeds[0] - speeds[1], speeds[-2] - speeds[-1]
    assert first > 2.0 * last > 0.0


def test_who_stands_with_a_man_on_him_does_not_let_it_lie():
    place, feet, moved = (-0.4, 0.0), dribble.Feet("a", 0.0, 0.0), 0
    for _ in range(40):
        moved += dribble.touch(place, 0.0, feet, (0.0, 0.0), (0.0, 0.0), how=dribble.style(0.0, 16, 9.0, (1.2, 0.0)))
        place, _ = dribble.roll(place, 0.0, feet, DT)
        assert place[0] < -0.1 and 0.15 < math.hypot(*place) < 0.8            # never on the other man's side
    assert moved > 3


@pytest.mark.parametrize("side", [1.0, -1.0])
def test_it_is_on_the_foot_away_from_the_man_beside_him(side):
    place, man, feet = (0.5, 0.0), (0.0, 0.0), dribble.Feet("a", 4.0, 0.0)
    for _ in range(12):
        dribble.touch(place, 0.0, feet, man, (4.0, 0.0), how=dribble.style(4.0, 17, 9.0, (0.3, side)))
        place, _ = dribble.roll(place, 0.0, feet, DT)
        man = (man[0] + 0.4, 0.0)
    assert -0.45 < side * place[1] < -0.12


def test_who_stands_turns_the_ball_away_from_a_man_and_not_through_his_own_legs():
    place, feet, way = (0.4, 0.0), dribble.Feet("a", 0.0, 0.0), []
    for _ in range(25):
        dribble.touch(place, 0.0, feet, (0.0, 0.0), (0.0, 0.0), how=dribble.style(0.0, 16, 9.0, (1.2, 0.0)))
        place, _ = dribble.roll(place, 0.0, feet, DT)
        way.append(math.hypot(*place))
    assert place[0] < -0.1 and min(way) > 0.15 and max(way) < 0.9


def test_at_a_cut_the_ball_goes_first():
    """He runs and wants to go to his left: the ball turns before he does."""
    feet = dribble.Feet("a", 5.0, 0.0)
    assert dribble.touch((0.6, 0.0), 0.0, feet, (0.0, 0.0), (5.0, 0.0), to=(0.0, 5.0))
    assert feet.vy > 1.0


def test_he_stays_with_the_ball_he_has_pushed():
    feet = dribble.Feet("a", 8.0, 0.0, since=0.0, stride=1.0)
    stops = dribble.after_it((1.0, 0.0), feet, (0.0, 0.0), (6.0, 0.0), (0.0, 0.0))
    assert stops[0] > 5.0                       # he cannot stop before he has it again
    feet = dribble.Feet("a", 1.0, 0.0, since=0.4)
    assert dribble.after_it((0.4, 0.0), feet, (0.0, 0.0), (1.0, 0.0), (0.0, 0.0)) == (0.0, 0.0)


def test_towards_a_line_he_plays_it_so_that_he_can_still_turn():
    def keep_in(spot):
        return min(9.0, spot[0]), spot[1]
    feet = dribble.Feet("a", 7.0, 0.0)
    dribble.touch((6.8, 0.0), 0.0, feet, (6.0, 0.0), (7.0, 0.0), to=(5.0, 4.0), keep_in=keep_in)
    place, _ = dribble.roll((6.8, 0.0), 0.0, feet, 0.4)
    assert place[0] < 9.0
