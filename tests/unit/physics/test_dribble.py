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


def _touches(style, run, seconds=6.0):
    """He runs straight on. How often he touches the ball, and how far in front of him it is at most."""
    place, height, man, feet = (0.5, 0.0), 0.0, (0.0, 0.0), dribble.Feet("a", *run)
    n, far = 0, 0.0
    for _ in range(round(seconds / DT)):
        n += dribble.touch(place, height, feet, man, run, to=run, how=style)
        place, height = dribble.roll(place, height, feet, DT)
        man = (man[0] + run[0] * DT, man[1] + run[1] * DT)
        far = max(far, math.dist(place, man))
    return n, far


def test_long_touches_into_open_grass_and_short_ones_in_a_crowd():
    free, crowd = dribble.style(8.0, 16, 30.0, (20.0, 0.0)), dribble.style(3.0, 16, 2.0, (1.0, 0.5))
    assert free.stride > 2.5 * crowd.stride and crowd.share < 0.85
    (few, far), (many, near) = _touches(free, (8.0, 0.0)), _touches(crowd, (3.0, 0.0))
    assert few < 0.7 * many and near < 0.7 and far < 1.2
    clumsy = dribble.style(3.0, 6, 2.0, (1.0, 0.5))
    assert crowd.stride < clumsy.stride and crowd.share < clumsy.share, "who has the technique keeps it closer"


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
