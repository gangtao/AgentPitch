"""Whole matches are looked through: the recorded ball never does what no ball does."""
import json
import math
from pathlib import Path

import pytest

from src.foundation.config_models import MatchConfig, MatchParams, OutputConfig
from src.match_recording import read_ticks
from src.orchestration.tick_engine import TickEngine
from tests.integration.action_resolution_engine.test_realism_issue_30 import _team

quickjs = pytest.importorskip("quickjs")
KICKS = ("Pass", "Shoot", "Clear")
MOTION = "".join(Path(f"src/api/http_server/static/{name}3d.js").read_text(encoding="utf-8") for name in ("clips", "motion"))


@pytest.fixture(scope="module", params=[5, 11])
def ticks(request, tmp_path_factory):
    folder = tmp_path_factory.mktemp("match")
    config = MatchConfig(
        match=MatchParams(seed=request.param, tick_rate=10, duration_minutes=8, field_width=105.0, field_height=68.0, match_id="ball"),
        output=OutputConfig(log_dir=str(folder)), team_a=_team("team_a"), team_b=_team("team_b"))
    code = Path("tests/fixtures/simple_strategy.py").read_text(encoding="utf-8")
    TickEngine().run_match(config, team_codes={"team_a": code, "team_b": code})
    return list(read_ticks(next(folder.iterdir())))


def _restarts(ticks):
    """Places in the list at which another ball may come into play."""
    new_ball, waits = set(), False
    for n, tick in enumerate(ticks):
        for action in tick["actions"]:
            details = action["details"]
            if details.get("restart_type") or details.get("goal_scored"):
                waits = True
            elif action["action"] in KICKS and action["result"] == "ok" and waits:
                waits = False
                new_ball |= {n, n + 1}
        if waits:
            new_ball.add(n)
    return new_ball


def _in_play(ticks):
    """Three ticks in a row without a restart, a goal or a new half: there the ball is one and the same."""
    new_ball = _restarts(ticks)
    for n in range(2, len(ticks)):
        if ticks[n]["tick"] - ticks[n - 2]["tick"] == 2 and not {n - 2, n - 1, n} & new_ball:
            yield ticks[n - 2], ticks[n - 1], ticks[n]


def test_it_does_not_jump_when_somebody_takes_it(ticks):
    seen = 0
    for a, b, c in _in_play(ticks):
        if not c["ball_possession"]:
            continue
        before, now = math.dist(a["ball_position"], b["ball_position"]), math.dist(b["ball_position"], c["ball_position"])
        # He reaches a metre, and takes it along for the rest of the tick.
        assert now < before + 1.75, c["tick"]
        falls, fell = b["ball_height"] - c["ball_height"], a["ball_height"] - b["ball_height"]
        assert falls < max(fell, 0.0) + 0.5, c["tick"]
        seen += 1
    assert seen > 500


def test_it_is_not_faster_without_a_kick(ticks):
    for a, b, c in _in_play(ticks):
        if any(x["action"] in (*KICKS, "Tackle") or set(x["details"]) & {"shot_deflection", "goalkeeper_save", "dribble_result", "header", "goal_frame"}
               for t in (b, c) for x in t["actions"]):
            continue
        if not (a["ball_possession"] or b["ball_possession"] or c["ball_possession"]):
            before, now = math.dist(a["ball_position"], b["ball_position"]), math.dist(b["ball_position"], c["ball_position"])
            assert now < before + 0.35, c["tick"]


def test_at_somebodys_feet_it_is_a_ball_like_any_other(ticks):
    """It is in front of him and not inside him, and his touches change its way only so much."""
    gaps, touched = [], 0
    for a, b, c in _in_play(ticks):
        side = b["ball_possession"]
        if not side or not a["ball_possession"] == side == c["ball_possession"]:
            continue
        if any(set(x["details"]) & {"ball_pickup", "in_hands", "goalkeeper_save", "knocked", "dribble_result"} or x["action"] in (*KICKS, "Tackle")
               for t in (a, b, c) for x in t["actions"]):
            continue
        man = min((math.dist(p, b["ball_position"]), pid) for pid, p in b["player_positions"].items() if pid.startswith(side))
        if man[1].endswith("_0") or man[0] == 0.0:
            continue                    # in a keeper's hands, or on the spot of a restart
        first = [b["ball_position"][k] - a["ball_position"][k] for k in (0, 1)]
        then = [c["ball_position"][k] - b["ball_position"][k] for k in (0, 1)]
        assert math.dist(first, then) < 0.87, c["tick"]
        gaps.append(man[0])
        touched += math.dist(first, then) > 0.05
    gaps.sort()
    assert len(gaps) > 150 and touched > 30
    assert 0.3 < gaps[len(gaps) // 2] < 0.9 and 1.0 < gaps[int(0.97 * len(gaps))] and gaps[int(0.99 * len(gaps))] < 3.5      # he pushes it on and runs after it


def test_nobody_plays_a_ball_he_does_not_reach(ticks):
    """Whoever changes its way is at the ball in that tick: with his foot, less far with his chest, least with his head."""
    seen = 0
    for a, b in zip(ticks, ticks[1:]):
        if b["tick"] - a["tick"] != 1:
            continue
        for action in b["actions"]:
            details, pid = action["details"], action["player_id"]
            touched = details.get("ball_pickup") == "success" or details.get("header") or details.get("first_time")
            if not touched or pid not in a["player_positions"] or pid.endswith("_0"):
                continue
            near = min(math.dist(*[[before[k] + part / 20 * (after[k] - before[k]) for k in (0, 1)]
                                   for before, after in ((a["player_positions"][pid], b["player_positions"][pid]),
                                                         (a["ball_position"], b["ball_position"]))]) for part in range(21))
            high = details.get("contact_height") or 0.0
            # The ball is recorded where it is after the touch: with a ball that is pushed on up to 30 cm are lost with that.
            assert near < (0.95 if high > 1.4 else 1.3), (b["tick"], pid, high)
            seen += 1
    assert seen > 40


def test_nobody_sees_it_fly_faster_than_a_shot(ticks):
    """The same for the drawn ball, six pictures to a tick."""
    part = [{k: t[k] for k in ("tick", "ball_position", "ball_height", "ball_possession", "player_positions", "actions")} for t in ticks[:900]]
    context = quickjs.Context()
    context.eval("var window = {};" + MOTION + ";var motion = window.Motion3D.create({tallOf: () => 1.8});")
    steps = json.loads(context.eval(f"""(() => {{ const T = {json.dumps(part)}, out = [];
      for (let i = 0; i < T.length - 1; i++) for (let f = 0; f < 6; f++) {{
        const t = T[i], u = T[i + 1], w = f / 6, far = Math.hypot(u.ball_position[0] - t.ball_position[0], u.ball_position[1] - t.ball_position[1]) > 6;
        const mix = (a, b) => far ? a : a + (b - a) * w; let carrier = null, best = 0.25;
        if (t.ball_possession) for (const [id, p] of Object.entries(t.player_positions)) {{
          const d = (p[0] - t.ball_position[0]) ** 2 + (p[1] - t.ball_position[1]) ** 2; if (id.startsWith(t.ball_possession) && d < best) {{ best = d; carrier = id; }} }}
        out.push(motion.frame(T, i, w, [mix(t.ball_position[0], u.ball_position[0]), mix(t.ball_position[1], u.ball_position[1]), mix(t.ball_height || 0, u.ball_height || 0)], carrier).ball);
      }} return JSON.stringify(out); }})()"""))
    new_ball = _restarts(ticks)
    ways = [(math.dist(a[:2], b[:2]) * 60, n // 6) for n, (a, b) in enumerate(zip(steps, steps[1:]))]
    assert not [(way, tick) for way, tick in ways if way > 34.0 and not {tick, tick + 1} & new_ball]


@pytest.fixture(scope="module")
def short(tmp_path_factory):
    folder = tmp_path_factory.mktemp("short")
    config = MatchConfig(
        match=MatchParams(seed=7, tick_rate=10, duration_minutes=2, field_width=105.0, field_height=68.0, match_id="ball"),
        output=OutputConfig(log_dir=str(folder)), team_a=_team("team_a"), team_b=_team("team_b"))
    code = Path("tests/fixtures/simple_strategy.py").read_text(encoding="utf-8")
    TickEngine().run_match(config, team_codes={"team_a": code, "team_b": code})
    return list(read_ticks(next(folder.iterdir())))


def test_the_drawn_ball_is_the_recorded_one(short):
    """The viewer invents nothing: six pictures to a tick over a whole match, the ball is where the recording has it, and
    changes its way only in a moment in which the recorded one does."""
    keys = ("tick", "ball_position", "ball_height", "ball_possession", "player_positions", "actions")
    context = quickjs.Context()
    context.eval("var window = {};" + MOTION + ";var motion = window.Motion3D.create({tallOf: () => 1.8});")
    seen = json.loads(context.eval(f"""(() => {{ const T = {json.dumps([{k: t[k] for k in keys} for t in short])}, out = [];
      for (let i = 0; i < T.length - 1; i++) for (let f = 0; f < 6; f++) {{
        const t = T[i], u = T[i + 1], w = f / 6, far = Math.hypot(u.ball_position[0] - t.ball_position[0], u.ball_position[1] - t.ball_position[1]) > 6;
        const mix = (a, b) => far ? a : a + (b - a) * w, at = [0, 1].map((k) => mix(t.ball_position[k], u.ball_position[k])).concat(mix(t.ball_height || 0, u.ball_height || 0));
        const p = motion.frame(T, i, w, at, null); out.push([...p.ball, ...at, p.held || far ? 1 : 0]);
      }} return JSON.stringify(out); }})()"""))
    places = [t["ball_position"] for t in short]

    def turns(n):
        """How much the recorded ball changes its velocity around tick `n`, in metres a second."""
        def speeds(k):
            return [10 * (places[k + 1][c] - places[k][c]) for c in (0, 1)]
        # A touch between two ticks shows in the recording as two halves of one change, one in each of them.
        return max(math.dist(speeds(k), speeds(k - far)) for k in range(max(2, n - 1), min(len(places) - 1, n + 4)) for far in (1, 2))
    held = [n for n, f in enumerate(seen) if f[6]]
    near_hands = {n + k for n in held for k in range(-1, 4)}
    checked = 0
    for n, (a, b, c) in enumerate(zip(seen, seen[1:], seen[2:])):
        if near_hands & {n, n + 1, n + 2}:
            continue
        checked += 1
        # Between two ticks it flies in an arc, and may bounce: then it is lower than half way between the two heights.
        # And where somebody touched it between two ticks it goes there first and then on, not straight from the one to the other.
        met = any(d.get("ball_pickup") or d.get("goalkeeper_save") or d.get("shot_deflection") or "contact_height" in d or a_.get("action") == "Tackle" for a_ in short[min(len(short) - 1, (n + 1) // 6 + 1)]["actions"] for d in [a_["details"]])
        assert math.dist(b[:2], b[3:5]) < (0.8 if met else 0.1) and -0.8 < b[2] - b[5] < 0.4 and b[2] > -0.01, f"tick {(n + 1) / 6:.1f}: away from the recorded ball"
        change = 60 * math.hypot(c[0] - 2 * b[0] + a[0], c[1] - 2 * b[1] + a[1])
        assert change < 2.0 or turns((n + 1) // 6) > (0.4 if met else 0.6) * change, f"tick {(n + 1) / 6:.1f}: {change:.1f} m/s out of nothing"
    assert checked > 0.7 * len(seen)


def test_whoever_plays_the_ball_touches_it(short):
    """A header is a head at the ball and a shot is a foot at the ball: in the picture as well, at every contact of a match."""
    keys = ("tick", "ball_position", "ball_height", "ball_possession", "player_positions", "actions")
    met = []
    for i, t in enumerate(short[25:-2], 25):
        for a in t["actions"]:
            d = a["details"]
            plays = a.get("action") in ("Pass", "Shoot", "Clear") and a.get("result") == "ok"
            took_in = any(x["details"].get("restart_type") == "throw_in" for u in short[max(0, i - 80):i] for x in u["actions"])
            part = d.get("part") or ("head" if d.get("header") else "foot" if plays else None)
            if part in ("foot", "head", "chest", "thigh") and (plays or d.get("ball_pickup") == "success" or d.get("shot_deflection")):
                met.append([i, a["player_id"], "hand" if plays and took_in and (t.get("ball_height") or 0) > 1.9 and not d.get("header") else part])
    context = quickjs.Context()
    context.eval("var window = {};" + MOTION + ";var motion = window.Motion3D.create({tallOf: () => 1.8});")
    gaps = json.loads(context.eval(f"""(() => {{ const T = {json.dumps([{k: t[k] for k in keys} for t in short])}, met = {json.dumps(met)}, out = met.map(() => 9), S = window.Motion3D, N = new Float32Array(S.BONES.length * 12);
      const at = (b, v) => {{ const k = S.BONES.indexOf(b) * 12; return [0, 1, 2].map((r) => N[k + r * 4] * v[0] + N[k + r * 4 + 1] * v[1] + N[k + r * 4 + 2] * v[2] + N[k + r * 4 + 3]); }};
      const RODS = {{ foot: [["foot", -0.05, 0.05, "foot", 0.08, 0.045, 0.045], ["toe", 0.08, 0.045, "toe", 0.16, 0.035, 0.035], ["shin", 0, 0.42, "shin", 0, 0.1, 0.048]], thigh: [["thigh", 0, 0.88, "thigh", 0, 0.54, 0.075], ["shin", 0, 0.5, "shin", 0, 0.42, 0.055]], hand: [["hand", 0.02, 0.86, "hand", 0.02, 0.76, 0.045]] }};
      const gap = (part, b) => {{ let least = 9;
        const rod = (p, q, r) => {{ const d = q.map((v, k) => v - p[k]), u = Math.max(0, Math.min(1, d.reduce((s, v, k) => s + v * (b[k] - p[k]), 0) / d.reduce((s, v) => s + v * v, 0))); least = Math.min(least, Math.hypot(...b.map((v, k) => v - p[k] - u * d[k])) - r - 0.11); }};
        if (part === "head") rod(at("head", [0.01, 0, 1.7]), at("head", [0, 0, 1.63]), 0.1);
        else if (part === "chest") rod(at("pelvis", [0.01, 0, 0.95]), at("chest", [0.01, 0, 1.38]), 0.13);
        else for (const [s, y] of [["L", -1], ["R", 1]]) for (const [n, a, z, m, c, w, r] of RODS[part]) rod(at(n + s, [a, y * (part === "hand" ? 0.185 : 0.095), z]), at(m + s, [c, y * (part === "hand" ? 0.185 : 0.095), w]), r);
        return least; }};
      for (let i = 0; i < T.length - 1; i++) for (let f = 0; f < 6; f++) {{
        const t = T[i], u = T[i + 1], w = f / 6, far = Math.hypot(u.ball_position[0] - t.ball_position[0], u.ball_position[1] - t.ball_position[1]) > 6, mix = (a, b) => far ? a : a + (b - a) * w;
        const p = motion.frame(T, i, w, [0, 1].map((k) => mix(t.ball_position[k], u.ball_position[k])).concat(mix(t.ball_height || 0, u.ball_height || 0)), null);
        met.forEach(([k, pid, part], n) => {{ const m = p.players[pid]; if (!m || i + w < k - 1.001 || i + w > k + 0.001) return;
          S.skeleton({{ x: m.x, y: m.y, tall: m.tall, pose: m.pose }}, N); out[n] = Math.min(out[n], gap(part, [p.ball[0], p.ball[1], p.ball[2] + 0.11])); }});
      }} return JSON.stringify(out); }})()"""))
    assert len(gaps) > 20
    worst = max(zip(gaps, met))
    assert worst[0] < 0.15, f"metres between the {worst[1][2]} of {worst[1][1]} and the ball in tick {short[worst[1][0]]['tick']}"
    assert sorted(gaps)[int(0.9 * len(gaps))] < 0.05
