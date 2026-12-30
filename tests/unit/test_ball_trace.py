"""The recorded ball keeps its way when somebody takes it."""
import math

from src.core.physics.trace import BallTrace


def _run(path, man, after=10):
    """A free ball along `path` (x, y, height per tick), then `man` has it at his feet."""
    trace, seen = BallTrace(), []
    for x, y, z in path:
        seen.append(trace.follow((x, y), z, None))
    for _ in range(after):
        seen.append(trace.follow(man, 0.0, "team_a_0"))
    return [(x, y, z) for (x, y), z in seen]


def test_a_shot_into_the_keepers_hands_is_stopped_where_he_reaches_it():
    shot = [(7.24, 35.87, 2.74), (5.97, 34.91, 2.72), (4.72, 33.97, 2.61)]
    seen = _run(shot, (3.3, 34.48))
    met = seen[3]
    assert met[0] < 4.72 and met[1] < 33.97         # it went on, it did not turn back
    assert met[2] > 2.3
    heights = [z for *_, z in seen[3:]]
    assert heights == sorted(heights, reverse=True) and max(a - b for a, b in zip(heights, heights[1:])) < 1.0
    assert math.dist(seen[-1][:2], (3.3, 34.48)) < 0.05


def test_a_ball_poked_away_rolls_to_the_other_man():
    trace = BallTrace()
    trace.follow((10.0, 10.0), 0.0, "team_a_8")
    trace.follow((10.4, 10.0), 0.0, "team_a_8")
    steps = [trace.follow((12.4, 10.0), 0.0, "team_b_5")[0] for _ in range(8)]
    ways = [math.dist(a, b) for a, b in zip([(10.4, 10.0), *steps], steps)]
    assert max(ways) < 1.3 and steps[-1][0] > 12.3


def test_a_ball_that_nobody_touches_is_left_alone():
    trace = BallTrace()
    for n in range(20):
        assert trace.follow((n * 1.0, 5.0), 1.0, None) == ((n * 1.0, 5.0), 1.0)


def test_another_ball_for_a_restart_is_not_dragged_across_the_pitch():
    trace = BallTrace()
    trace.follow((50.0, 30.0), 0.0, None)
    assert trace.follow((5.0, 30.0), 0.0, "team_b_0") == ((5.0, 30.0), 0.0)
