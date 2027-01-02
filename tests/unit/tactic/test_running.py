"""A man who has decided where to go runs there: he does not answer every step of the others, and uses all his strength only when it is his turn."""
import math

from tests.unit.tactic.test_division import Side


def _runs(side: Side, ticks: int, moving=None, who=range(2, 11)) -> dict:
    """{player: his velocities in metres a second, tick by tick}."""
    out = {f"team_a_{i}": [] for i in who}
    for k in range(ticks):
        side.play(1, moving=moving(k) if moving else None)
        for pid in out:
            out[pid].append(tuple(10.0 * v for v in side.P[pid]["velocity"]))
    return out


def _away(side: Side, pid: str) -> float:
    return math.dist(side.P[pid]["position"], side.state["ball"]["position"])


def test_far_from_the_ball_nobody_starts_or_stops_at_full_strength():
    """Tracking data of real matches: there nine changes of speed in ten are below 2 m/s in a second."""
    side = Side()
    side.play(5)
    far = [pid for pid in side.scopes if _away(side, pid) > 24.0]
    runs = _runs(side, 60, lambda k: {"team_b_6": (0.25 * math.cos(k / 9.0), 0.3 * math.sin(k / 7.0))}, [int(pid.rsplit("_", 1)[1]) for pid in far])
    assert far
    pushes = [math.dist(a, b) * 10.0 for run in runs.values() for a, b in zip(run, run[1:])]
    assert sum(push > 3.0 for push in pushes) < 0.05 * len(pushes)


def test_he_does_not_follow_every_step_of_the_ball():
    """Their man turns to and fro with the ball every half a second. Our side moves with the ball, not with him."""
    side = Side()
    side.play(40)
    runs = _runs(side, 60, lambda k: {"team_b_6": (0.0, 0.35 if k // 5 % 2 else -0.35)})
    for pid, run in runs.items():
        if _away(side, pid) < 14.0:
            continue
        ways = [math.atan2(v[1], v[0]) for v in run if math.hypot(*v) > 1.0]
        turns = sum(abs(math.remainder(b - a, math.tau)) for a, b in zip(ways, ways[1:]))
        assert turns < 1.5 * math.pi, f"{pid} turns round and round"


def test_who_goes_to_the_man_with_the_ball_goes_at_once():
    """Nobody waits for his run to come to its end when it is his turn."""
    side = Side()
    side.play(40)
    side.give("team_b_9")
    nearest = min(side.scopes, key=lambda pid: _away(side, pid))
    before = _away(side, nearest)
    side.play(8)
    assert _away(side, nearest) < max(2.5, before - 1.5)
