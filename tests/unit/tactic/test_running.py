"""A man who has decided where to go runs there: he does not answer every step of the others, and uses all his strength only when it is his turn."""
import math
import random

from src.core.physics import players
from src.core.physics.ball import BallState, Surface, step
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


def _plays_to_him(side: Side, rng) -> float | None:
    """A pass is played to our midfielder, who is running somewhere, with the real flight of the ball and the real inertia of a man.
    How fast does he run (m/s) when he gets to it? None: it goes past him."""
    me, scope = side.P["team_a_7"], side.scopes["team_a_7"]
    me["position"] = (rng.uniform(45, 75), rng.uniform(20, 48))
    side.tick += 50
    far, way, pace, heading = rng.uniform(10, 24), rng.uniform(0, math.tau), rng.uniform(0, 6), rng.uniform(0, math.tau)
    man = players.Body(*me["position"], pace * math.cos(heading), pace * math.sin(heading), (0.0, 0.0), 0.0, 75.0)
    start, late = (man.x + far * math.cos(way), man.y + far * math.sin(way)), far / 15.0
    aim = (man.x + man.vx * late + rng.gauss(0, 1.2), man.y + man.vy * late + rng.gauss(0, 1.2))
    long = math.dist(start, aim)
    ball = BallState(*start, 0.11, (8 + 0.45 * long) * (aim[0] - start[0]) / long, (8 + 0.45 * long) * (aim[1] - start[1]) / long, 0.0, 0.0, 0.0, 0.0)
    scope["MEM"][0], scope["AIR"][0], most = True, side.tick - 1, players.top_speed(me["speed"])
    for _ in range(35):
        ahead, path = BallState(*(getattr(ball, name) for name in ("x", "y", "z", "vx", "vy", "vz", "wx", "wy", "wz"))), []
        for _ in range(16):
            path.append((ahead.x, ahead.y, ahead.z))
            for _ in range(10):
                step(ahead, 0.02, Surface())
        side.state["ball"].update(carrier_id=None, possession=None, position=(ball.x, ball.y), height=ball.z, velocity=(ball.vx / 10, ball.vy / 10), path=path)
        side.state.update(tick=side.tick, my_player_id="team_a_7")
        me.update(position=(man.x, man.y), velocity=(man.vx / 10, man.vy / 10))
        act = scope["decide"](side.state, {**side.player, **me}, [])
        share = min(1.0, getattr(act, "speed", 0.0)) * most / (math.hypot(getattr(act, "dx", 0.0), getattr(act, "dy", 0.0)) or 1.0)
        man.wanted = (getattr(act, "dx", 0.0) * share, getattr(act, "dy", 0.0) * share)
        man.acceleration = players.acceleration_for(me["speed"]) * min(1.0, 0.35 + 0.65 * math.hypot(*man.wanted) / 5.5)
        for _ in range(5):
            players.advance({"me": man}, 0.02, 0.0, 105.0, 68.0)
            step(ball, 0.02, Surface())
            if math.dist((man.x, man.y), (ball.x, ball.y)) < 0.9:
                return math.hypot(man.vx, man.vy)
        side.tick += 1
    return None


def test_he_is_there_before_the_ball():
    """Who runs across the way of a pass at full tilt has one chance, who is there first has many. Nobody else is near him."""
    side = Side([(4, 34), (20, 5), (20, 15), (20, 55), (20, 64), (25, 5), (25, 64), (60, 34), (20, 25), (20, 45), (20, 35)], [(101, 34)] + [(100, 2 + 6 * i) for i in range(10)])
    rng = random.Random(3)
    got = [_plays_to_him(side, rng) for _ in range(40)]
    speeds = [speed for speed in got if speed is not None]
    assert len(speeds) >= 37
    assert sum(speeds) / len(speeds) < 4.5
