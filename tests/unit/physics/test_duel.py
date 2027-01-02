"""Who gets to the ball counts, not how close the two men are."""
import math

import pytest

from src.core.physics import dribble, duel

MAN = (50.0, 30.0)


def test_the_body_is_in_the_way_from_behind_and_not_from_the_front():
    ball = (50.5, 30.0)
    front, side, behind = (duel.cover(MAN, ball, spot) for spot in ((51.2, 30.0), (50.0, 31.2), (48.8, 30.0)))
    assert front == 0.0 and side == pytest.approx(0.5) and behind == 1.0


def test_round_a_man_it_is_further_and_round_a_strong_one_further_still():
    ball, behind = (50.5, 30.0), (49.2, 30.0)
    assert duel.way(MAN, ball, (51.8, 30.0)) == pytest.approx(math.dist((51.8, 30.0), ball))
    assert duel.way(MAN, ball, behind) > math.dist(behind, ball) + 0.5
    assert duel.way(MAN, ball, behind, 1.4) > duel.way(MAN, ball, behind, 0.8)


def test_the_moment_is_just_after_the_touch():
    just_pushed, soon, at_his_foot = (duel.guard(0.8, since, 0.4, dribble.REACH) for since in (0.0, 0.2, 0.4))
    assert just_pushed < soon < at_his_foot == 1.0
    assert duel.guard(0.4, 0.0, 0.4, dribble.REACH) == 1.0            # close to his foot it is safe at any time
    assert duel.guard(1.5, 0.4, 0.4, dribble.REACH) == 0.0            # run away from him: anybody's
    assert duel.hold(1.0, just_pushed) < duel.hold(1.0, at_his_foot)
    assert duel.hold(0.5, 1.0) < duel.hold(1.4, 1.0)                  # at the end of his reach he only pokes at it


def test_a_ball_pushed_far_away_is_there_to_be_won():
    near, far, gone = (duel.alone(d, dribble.REACH) for d in (0.8, 1.6, 3.5))
    assert near == 1.0 > far > gone > 0.0
