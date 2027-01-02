"""The 3D view turns a recording into poses (issue: players that move like players)."""
import json
import math
import re
from pathlib import Path

import pytest

quickjs = pytest.importorskip("quickjs")
SOURCE = "".join(Path(f"src/api/http_server/static/{name}3d.js").read_text(encoding="utf-8") for name in ("clips", "motion"))


def _tick(n, x, actions=(), ball=(50.0, 30.0)):
    return {"tick": n, "ball_position": list(ball), "ball_possession": None, "actions": list(actions),
            "player_positions": {"team_a_9": [x, 30.0], "team_b_4": [x + 1.0, 30.0], "team_b_0": [98.0, 30.0]}}


def _act(pid, action, **details):
    return {"player_id": pid, "team": pid[:6], "action": action, "result": "ok", "details": details}


def _frames(ticks, at, ball=(50.0, 30.0, 0.0), carrier=None):
    """The picture at each moment in `at`, played in order."""
    context = quickjs.Context()
    context.eval("var window = {};" + SOURCE + ";var motion = window.Motion3D.create({tallOf: () => 1.8});")
    return json.loads(context.eval(
        f"""(() => {{ const ticks = {json.dumps(ticks)};
            return JSON.stringify({json.dumps(at)}.map((t) =>
              motion.frame(ticks, Math.floor(t), t % 1, {json.dumps(ball)}, {json.dumps(carrier)}))); }})()"""))


def _spread(frame):
    legs = frame["players"]["team_a_9"]["pose"]["legs"]
    return abs(legs[0]["thigh"] - legs[1]["thigh"])


def test_legs_move_with_the_distance_covered():
    standing = [_tick(n, 40.0) for n in range(40)]
    running = [_tick(n, 40.0 + 0.6 * n) for n in range(40)]
    moments = [t / 2 for t in range(20, 60)]
    still = [_spread(frame) for frame in _frames(standing, moments)]
    assert max(still) - min(still) < 0.05
    assert max(map(_spread, _frames(running, moments))) > 1.0


def test_a_recording_that_grows_changes_nothing_in_what_is_going_on():
    """A match that is being played: with every second that came, each pass, header and dive began anew."""
    ticks = [_tick(n, 40.0 + 0.3 * n if n < 900 else 310.0 - 0.3 * (n - 900)) for n in range(1800)]
    for n in range(20, 1780, 45):
        ticks[n]["actions"] = [_act("team_a_9", "Clear", header=True, contact_height=2.2) if n % 2 else _act("team_a_9", "Pass", landing_pos=[60.0, 20.0])]
    context = quickjs.Context()
    context.eval("var window = {};" + SOURCE + ";var motions = [1, 2].map(() => window.Motion3D.create({tallOf: () => 1.8}));")
    worst = context.eval(f"""(() => {{
      const all = {json.dumps(ticks)}, growing = all.slice(0, 300); let worst = 0;
      const away = (a, b) => {{ for (const k in b) {{ if (typeof b[k] === 'number') worst = Math.max(worst, Math.abs(a[k] - b[k])); else if (b[k] && typeof b[k] === 'object') away(a[k] || {{}}, b[k]); }} }};
      for (let i = 0; i < 1000; i++) {{
        if (i % 10 === 0) growing.push(...all.slice(growing.length, growing.length + 14));
        const a = motions[0].frame(growing, i, 0, [50, 30, 0], null), b = motions[1].frame(all, i, 0, [50, 30, 0], null);
        if (i % 3 === 0) away(a.players.team_a_9, b.players.team_a_9);
      }}
      return worst; }})()""")
    assert worst < 0.05


def test_a_header_leaves_the_ground_and_the_opponent_goes_up_too():
    ticks = [_tick(n, 40.0) for n in range(30)]
    ticks[15]["actions"] = [_act("team_a_9", "Clear", header=True, contact_height=2.4)]
    before, contact = _frames(ticks, [8, 15])
    assert before["players"]["team_a_9"]["pose"]["lift"] == 0
    assert contact["players"]["team_a_9"]["pose"]["lift"] > 0.5
    assert 0 < contact["players"]["team_b_4"]["pose"]["lift"] < contact["players"]["team_a_9"]["pose"]["lift"]


def test_the_ball_is_in_the_hands_for_a_throw_in_and_not_for_a_pass():
    ticks = [_tick(n, 40.0) for n in range(40)]
    ticks[10]["actions"] = [_act("system", "Hold", restart_type="throw_in", kicker_id="team_a_9")]
    for n in (20, 35):
        ticks[n]["actions"] = [_act("team_a_9", "Pass", landing_pos=[60.0, 20.0])]
    throw, ordinary = _frames(ticks, [18, 33])
    assert throw["ball"][2] > 1.9
    assert ordinary["ball"][2] == 0


def test_a_goal_raises_arms_on_one_side_only():
    ticks = [_tick(n, 40.0) for n in range(40)]
    ticks[10]["actions"] = [_act("team_b_0", "Move", goalkeeper_save="failed", goal_scored="team_a", scored_by="team_a_9")]
    players = _frames(ticks, [24])[0]["players"]
    assert players["team_a_9"]["pose"]["arms"][0]["out"] > 1.5
    assert players["team_b_4"]["pose"]["arms"][0]["out"] < 1.0


def _shot(side, high, outcome="success", keeper=98.0):
    """A shot at the goal at x = 105 from 20 m, struck in tick 20, that passes the keeper `side` metres from him in tick 28."""
    ticks = [_tick(n, 78.0, ball=(78.0, 30.0)) for n in range(110)]
    for n in range(20, 110):
        there = min(n, 28 if outcome == "success" else 31) - 20
        ticks[n].update(ball_position=[78.0 + there * 2.5, 30.0 + side * there / 8], ball_height=high * there / 8)
    ticks[20]["actions"] = [_act("team_a_9", "Shoot")]
    end = ticks[29 if outcome == "success" else 31]
    end["actions"] = [_act("team_b_0", "Hold", goalkeeper_save=outcome, **({"in_hands": True} if outcome == "success" else {}))]
    if outcome == "success":
        for n in range(29, 110):
            ticks[n].update(ball_position=[98.0, 30.0], ball_height=0.0, ball_possession="team_b")
        ticks[80]["actions"] = [_act("team_b_0", "Pass", landing_pos=[60.0, 20.0])]
    return ticks


def _keeper(frame):
    return frame["players"]["team_b_0"]["pose"]


@pytest.mark.parametrize("outcome", ["success", "failed"])
def test_the_keeper_dives_when_the_ball_is_there_not_when_it_has_gone_in(outcome):
    before, there, down = (_keeper(f).get("tipSide", 0) for f in _frames(_shot(2.0, 1.0, outcome), [22, 28, 33], ball=(98.0, 32.0, 1.0)))
    assert abs(before) < 0.05
    assert 0.8 < abs(there) < 1.3 and abs(down) > 1.4
    assert there * _keeper(_frames(_shot(-2.0, 1.0, outcome), [22, 28], ball=(98.0, 28.0, 1.0))[1])["tipSide"] < 0, "to the side the ball is on"


def test_a_ball_straight_at_him_needs_no_dive():
    chest, over = (_keeper(_frames(_shot(0.0, high), [28.5], ball=(98.0, 30.0, high))[0]) for high in (1.0, 2.6))
    assert not chest.get("tipSide") and not over.get("tipSide")
    assert over["lift"] > 0.2 > chest["lift"]
    assert over["arms"][0]["up"] > 2 > chest["arms"][0]["up"]


def test_he_keeps_the_ball_in_his_hands_until_he_plays_it():
    caught, held, late, gone = _frames(_shot(2.0, 1.0), [28.5, 50, 76, 88], ball=(98.0, 30.0, 0.0))
    assert caught["ball"][1] > 31.3, "where he caught it"
    assert 1.0 < held["ball"][2] < 1.3 and 1.0 < late["ball"][2] < 1.3
    assert gone["ball"][2] == 0


def test_the_keeper_is_set_when_a_shot_can_come():
    near, far = (_keeper(_frames([_tick(n, 40.0, ball=(x, 30.0)) for n in range(60)], list(range(20, 50)), ball=(x, 30.0, 0.0))[-1]) for x in (82.0, 40.0))
    assert near["hip"] < far["hip"] - 0.08 and near["lean"] > far["lean"] + 0.2


def test_who_closes_a_man_down_keeps_his_eyes_on_the_ball():
    """Backwards at a jog: he faces the man with the ball, not the way he goes."""
    def back(owner):
        ticks = [_tick(n, 60.0 - 0.28 * n, ball=(57.0 - 0.28 * n, 30.0)) for n in range(60)]
        for t in ticks:
            t["ball_possession"] = owner
        frames = [_frames(ticks, [n], ball=(57.0 - 0.28 * n, 30.0, 0.0))[0] for n in (40,)]
        return frames[0]["players"]["team_b_4"]["pose"]["heading"]
    assert abs(abs(back("team_a")) - 3.14) < 0.4


def test_nobody_turns_round_in_an_instant():
    ticks = [_tick(n, 40.0 + 0.5 * min(n, 20) - 0.5 * max(0, n - 20)) for n in range(40)]
    headings = [f["players"]["team_a_9"]["pose"]["heading"] for f in _frames(ticks, [t / 4 for t in range(40, 140)])]
    assert max(abs(b - a) for a, b in zip(headings, headings[1:])) < 0.3


def test_a_man_who_stands_on_the_ball_does_not_spin():
    ticks = [_tick(n, 40.0) for n in range(40)]
    balls = [(40.0 + 0.3 * (-1) ** n, 30.0 + 0.3 * (-1) ** (n // 2), 0.0) for n in range(20, 36)]
    context = quickjs.Context()
    context.eval("var window = {};" + SOURCE + ";var motion = window.Motion3D.create({tallOf: () => 1.8});")
    turned = json.loads(context.eval(
        f"""(() => {{ const ticks = {json.dumps(ticks)}, balls = {json.dumps(balls)};
            return JSON.stringify(balls.map((b, i) => motion.frame(ticks, 20 + i, 0, b, "team_a_9").players.team_a_9.pose.heading)); }})()"""))
    assert max(turned) - min(turned) < 0.1


def test_raised_arms_bend_inwards():
    ticks = [_tick(n, 40.0) for n in range(40)]
    ticks[12]["actions"] = [_act("team_b_0", "Move", goalkeeper_save="failed", goal_scored="team_a", scored_by="team_a_9")]
    for arm in _frames(ticks, [26])[0]["players"]["team_a_9"]["pose"]["arms"]:
        assert arm["fore"] > arm["out"] + 0.14


def _pair(gap, details=None, run=0.0, n=30):
    """team_a_9 has the ball, team_b_4 is `gap` behind him; both go to the right."""
    ticks = [{**_tick(i, 40.0), "player_positions": {"team_a_9": [40.0 + run * i, 30.0], "team_b_4": [40.0 + run * i - gap, 30.0]}}
             for i in range(n)]
    if details:
        ticks[15]["actions"] = [_act("team_a_9", "Move", **details)]
    context = quickjs.Context()
    context.eval("var window = {};" + SOURCE + ";var motion = window.Motion3D.create({tallOf: () => 1.8});")
    return json.loads(context.eval(
        f"""(() => {{ const ticks = {json.dumps(ticks)}, out = [];
            for (let t = 4; t < {n - 2}; t += 0.5) {{ const i = Math.floor(t), p = ticks[i].player_positions.team_a_9;
              out.push(motion.frame(ticks, i, t % 1, [p[0] + {run} * (t % 1), p[1], 0], "team_a_9").players); }}
            return JSON.stringify(out); }})()"""))


def test_who_shields_the_ball_leans_back_and_holds_the_other_off():
    """Issue #329: worked out from the positions, nothing about it is recorded."""
    alone, close = _pair(3.0, run=0.2)[-1], _pair(0.6, run=0.2)[-1]
    assert close["team_a_9"]["pose"]["lean"] < alone["team_a_9"]["pose"]["lean"] - 0.1, "back into the man behind him"
    arms = [max(a["out"] for a in f["team_a_9"]["pose"]["arms"]) for f in (alone, close)]
    assert arms[1] > arms[0] + 0.1


def test_a_hit_is_seen():
    def tip(details):
        return [abs(f["team_a_9"]["pose"].get("tipAhead", 0.0)) for f in _pair(0.6, details, run=0.3)]
    assert max(tip(None)) == 0.0
    stumble, fall = tip({"knocked": "stumble", "knocked_by": "team_b_4"}), tip({"knocked": "down", "knocked_by": "team_b_4"})
    assert 0.2 < max(stumble) < 0.6 and max(fall) > 1.2
    assert stumble[-1] < 0.05, "he catches himself"


FIGURE = "".join(Path(f"src/api/http_server/static/{name}.js").read_text(encoding="utf-8") for name in ("body3d", "scene3d"))


@pytest.mark.parametrize("speed", [1.4, 3.0, 5.0, 8.0])
def test_a_foot_on_the_ground_stays_where_it_is(speed):
    """Feet that slide over the grass look like a figure pushed along, not like a man who runs."""
    context = quickjs.Context()
    context.eval("var window = {};" + SOURCE + FIGURE)
    slides, lowest, airborne = json.loads(context.eval("""(() => {
        const speed = %f, steps = 240, out = new Float32Array(window.Scene3D.BONES.length * 12), toe = window.Scene3D.BONES.indexOf("toeL");
        const slides = []; let lowest = 1, airborne = 0, last = null;
        for (let i = 0; i <= steps; i++) {
          const x = window.Motion3D.stride(speed) * i / steps, body = window.Motion3D.gait(i / steps, speed, 0, 0);
          window.Scene3D.skeleton({ x, y: 0, tall: 1.8, pose: Object.assign({ heading: 0, lift: 0 }, body) }, out);
          const at = [0, 2].map((r) => out[toe * 12 + r * 4] * 0.12 + out[toe * 12 + r * 4 + 1] * -0.095 + out[toe * 12 + r * 4 + 2] * 0.01 + out[toe * 12 + r * 4 + 3]);
          lowest = Math.min(lowest, at[1]);
          if (at[1] > 0.05) airborne++;
          if (last && at[1] < 0.02 && last[1] < 0.02) slides.push(Math.abs(at[0] - last[0]) * steps / window.Motion3D.stride(speed) * speed);
          last = at;
        }
        return JSON.stringify([slides.sort((a, b) => a - b), lowest, airborne / steps]); })()""" % speed))
    assert slides[len(slides) // 2] < 0.1 * speed, "metres per second over the grass"
    assert lowest > -0.03 and airborne > 0.2


def test_the_body_is_one_closed_figure_of_a_man():
    context = quickjs.Context()
    context.eval("var window = {};" + SOURCE + FIGURE)
    size, top, bones, bad = json.loads(context.eval("""(() => {
        const m = window.Scene3D.bodyMesh(), z = Array.from(m.pos).filter((v, i) => i %% 3 === 2);
        const bad = Array.from(m.pos).concat(Array.from(m.normal), Array.from(m.weight)).filter((v) => !Number.isFinite(v)).length;
        return JSON.stringify([m.pos.length / 3, Math.max(...z), Math.max(...m.bone), bad]); })()""".replace("%%", "%")))
    assert bad == 0 and size < 65536, "indices have 16 bits"
    assert 1.78 < top < 1.84 and bones == 26, "18 bones and the nine joints between them"


def _turn(carrier):
    """He runs right at 5 m/s, stops within half a second and goes back the way he came."""
    x, speed, ticks = 40.0, 0.5, []
    for n in range(60):
        speed = 0.5 if n < 20 else max(-0.4, speed - 0.09)
        x += speed
        ticks.append(_tick(n, x, ball=(x + 0.3, 30.0)))
        ticks[-1]["ball_possession"] = "team_a"
        del ticks[-1]["player_positions"]["team_b_4"]
    return _frames(ticks, [n / 2 for n in range(20, 100)], ball=(x, 30.0, 0.0), carrier=carrier)


def test_a_sharp_turn_is_made_on_a_planted_foot():
    poses = [f["players"]["team_a_9"]["pose"] for f in _turn(None)]
    turning = poses[24:36]
    assert max(p["hip"] for p in turning[2:10]) < poses[0]["hip"] - 0.02, "he stays down until he is round"
    assert max(p["arms"][0]["out"] for p in turning) > 0.65, "and balances with his arms"
    assert max(abs(p["legs"][0]["knee"] - p["legs"][1]["knee"]) for p in turning) > 0.75, "one leg long, the other bent"


def test_the_ball_goes_round_before_the_man():
    turned = [(f["ball"][0] - f["players"]["team_a_9"]["x"], abs(f["players"]["team_a_9"]["pose"]["heading"])) for f in _turn("team_a_9")]
    moment = next(k for k, (ahead, _) in enumerate(turned) if ahead < 0)
    assert turned[moment][1] < 1.6, "the ball is already on the other side while he still faces the old way"
    assert turned[-1][1] > 2.8


def _tackle(gap):
    """team_b_4 stands at x = 50 and takes the ball from team_a_9, who comes from the left; it is `gap` metres from him."""
    ticks = []
    for n in range(50):
        t = _tick(n, 0.0, ball=(50.0 - gap, 30.0))
        t["player_positions"].update({"team_a_9": [50.0 - gap - 0.4, 30.0], "team_b_4": [50.0, 30.0]})
        t["ball_possession"] = "team_a" if n < 30 else "team_b"
        if n >= 30:
            t["ball_position"] = [50.0, 30.0]
        ticks.append(t)
    ticks[30]["actions"] = [{**_act("team_b_4", "Tackle"), "result": "controlled"}]
    return ticks


@pytest.mark.parametrize("gap", [0.7, 1.4])
def test_a_tackle_reaches_the_ball(gap):
    ticks = _tackle(gap)
    seen = _played(ticks, 10, 30.1, f"() => [{50.0 - gap}, 30, 0]", f"""(f, bone) => [Math.min(...["L", "R"].map((s) => {{
        const at = bone("team_b_4", "toe" + s, [0.12, s === "L" ? -0.095 : 0.095, 0.05]); return Math.hypot(at[0] - {50.0 - gap}, at[1] - 30, at[2] - 0.11); }})),
        Math.hypot(f.players.team_b_4.x - f.players.team_a_9.x, f.players.team_b_4.y - f.players.team_a_9.y)]""")
    foot, others = seen[-1]
    assert foot < 0.25, "metres from the toes to the middle of the ball, which has a radius of 0.11"
    assert others > 0.55, "he does not walk through him"


def test_the_ball_rolls_from_one_foot_to_the_other():
    """In an older recording, which has it in the middle of the man who has it."""
    ticks = _tackle(1.4)
    for n, t in enumerate(ticks):
        t["ball_position"] = t["player_positions"]["team_a_9" if n < 30 else "team_b_4"]
    context = quickjs.Context()
    context.eval("var window = {};" + SOURCE + ";var motion = window.Motion3D.create({tallOf: () => 1.8});")
    where = json.loads(context.eval("""(() => { const ticks = %s, out = [];
        for (let t = 20; t < 40; t += 0.25) out.push(motion.frame(ticks, Math.floor(t), t %% 1, [...ticks[Math.floor(t)].ball_position, 0], t < 30 ? "team_a_9" : "team_b_4").ball[0]);
        return JSON.stringify(out); })()""" % json.dumps(ticks)))
    assert max(abs(b - a) for a, b in zip(where, where[1:])) < 0.45


@pytest.mark.parametrize("side", [1, -1])
def test_a_dribbler_swerves_and_takes_the_ball_past_on_the_other_side(side):
    ticks = []
    for n in range(50):
        x = 40.0 + 0.45 * n
        t = _tick(n, x, ball=(x, 30.0))              # an older recording: how the ball goes past him is made up here
        t["player_positions"]["team_b_4"] = [54.6, 30.0 + 0.7 * side]
        t["ball_possession"] = "team_a"
        ticks.append(t)
    ticks[30]["actions"] = [_act("team_a_9", "Move", dribble_result="success", dribble_target="team_b_4")]
    before, past = (_frames(ticks, [m - 3 + k / 4 for k in range(13)], ball=(ticks[int(m)]["ball_position"][0], 30.0, 0.0), carrier="team_a_9")[-1] for m in (26.6, 30.5))
    assert before["players"]["team_a_9"]["pose"]["sway"] * side > 0.1, "towards the man first"
    assert past["players"]["team_a_9"]["pose"]["sway"] * side < -0.1
    assert (past["ball"][1] - 30.0) * side < -0.2


def _played(ticks, start, end, ball, look, carrier=None, step=0.25):
    """`look(frame, bone)` at every quarter of a tick, or every `step`; `bone(pid, name, point)` is where a point of the figure is drawn."""
    context = quickjs.Context()
    context.eval("var window = {};" + SOURCE + FIGURE + ";var motion = window.Motion3D.create({tallOf: () => 1.8});")
    return json.loads(context.eval("""(() => {
        const ticks = %s, out = new Float32Array(window.Scene3D.BONES.length * 12), result = [], ball = %s, look = %s;
        for (let t = %f; t < %f; t += %f) {
          const i = Math.floor(t), f = motion.frame(ticks, i, t %% 1, ball(t), %s);
          result.push(look(f, (pid, name, point) => {
            const p = f.players[pid], k = window.Scene3D.BONES.indexOf(name) * 12;
            window.Scene3D.skeleton({ x: p.x, y: p.y, tall: 1.8, pose: p.pose }, out);
            return [0, 1, 2].map((r) => out[k + r * 4] * point[0] + out[k + r * 4 + 1] * point[1] + out[k + r * 4 + 2] * point[2] + out[k + r * 4 + 3]);
          }));
        }
        return JSON.stringify(result); })()""" % (json.dumps(ticks), ball, look, start, end, step, json.dumps(carrier))))


def test_his_feet_stay_put_while_he_slows_down_and_turns():
    """A real run is never even: the steps are worked out again for the place where the foot came down."""
    x, speed, ticks = 40.0, 0.35, []
    for n in range(80):
        speed = 0.35 if n < 30 else max(0.1, speed - 0.02)
        x += speed
        ticks.append(_tick(n, x, ball=(50.0, 30.0 + 0.4 * (n - 40))))
        del ticks[-1]["player_positions"]["team_b_4"]
    feet = _played(ticks, 10, 70, "(t) => [50, 30 + 0.4 * (t - 40), 0]",
                   '(f, bone) => ["L", "R"].map((s) => bone("team_a_9", "toe" + s, [0.12, s === "L" ? -0.095 : 0.095, 0.01]))')
    slides = sorted(((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5 * 40
                    for one, two in zip(feet, feet[1:]) for a, b in zip(one, two) if a[2] < 0.02 and b[2] < 0.02)
    assert slides[len(slides) // 2] < 0.15, "metres per second over the grass"


def test_two_bodies_are_not_drawn_in_each_other():
    ticks = [{**_tick(n, 40.0), "player_positions": {"team_a_9": [40.0, 30.0], "team_b_4": [40.1, 30.05]}} for n in range(40)]
    apart = _played(ticks, 10, 30, "() => [45, 30, 0]", "(f) => Math.hypot(f.players.team_a_9.x - f.players.team_b_4.x, f.players.team_a_9.y - f.players.team_b_4.y)")
    assert min(apart[8:]) > 0.22, "chest to back"


@pytest.mark.parametrize("landing", [[48.0, 30.0], [80.0, 36.0]])
def test_the_boot_is_at_the_ball_when_it_is_kicked(landing):
    ticks = [_tick(n, 40.0, ball=(40.35, 30.0)) for n in range(40)]
    ticks[20]["actions"] = [_act("team_a_9", "Pass", landing_pos=landing)]
    boots = _played(ticks, 10, 20.2, "() => [40.35, 30, 0]", """(f, bone) => ["L", "R"].map((s) => Math.min(...[[0.02, 0.05], [0.10, 0.05]].map(([x, z], n) => {
        const at = bone("team_a_9", n ? "toe" + s : "foot" + s, [x, s === "L" ? -0.095 : 0.095, z]);
        return Math.hypot(at[0] - f.ball[0], at[1] - f.ball[1], at[2] - f.ball[2] - 0.11); })))""")
    kicks = 0 if boots[-1][0] < boots[-1][1] else 1
    assert boots[-1][kicks] < 0.22, "metres from the middle of the ball, which has a radius of 0.11"
    assert max(b[kicks] for b in boots[-12:]) > 0.55, "after a backswing"


FALLEN = """(f, bone) => { const p = f.players.team_a_9.pose, low = Math.min(...["head", "chest", "pelvis", "shinL", "shinR", "footL", "footR", "toeL", "toeR", "handL", "handR"].map((b) =>
    bone("team_a_9", b, { head: [0, 0, 1.7], chest: [0, 0, 1.38], pelvis: [0, 0, 0.93], shinL: [0, -0.095, 0.52], shinR: [0, 0.095, 0.52], footL: [0, -0.095, 0.03],
                          footR: [0, 0.095, 0.03], toeL: [0.16, -0.095, 0.03], toeR: [0.16, 0.095, 0.03], handL: [0, -0.185, 0.83], handR: [0, 0.185, 0.83] }[b])[2]));
    return [bone("team_a_9", "pelvis", [0, 0, 0.96])[2], bone("team_a_9", "head", [0, 0, 1.7])[2], low]; }"""


@pytest.mark.parametrize("push", [-1.0, 1.0])
def test_who_is_brought_down_lies_on_the_grass_and_gets_up_again(push):
    """From behind he falls on his hands, from the front on his seat."""
    ticks = [_tick(n, 40.0, ball=(60.0, 30.0)) for n in range(130)]
    for t in ticks:
        t["player_positions"]["team_b_4"] = [40.0 + push, 30.0]
    ticks[20]["actions"] = [{**_act("team_b_4", "Tackle", fouled_player="team_a_9"), "result": "foul"}]
    body = _played(ticks, 10, 100, "() => [60, 30, 0]", FALLEN)
    assert min(b[0] for b in body) < 0.25, "his hips are down"
    assert min(b[2] for b in body) > -0.03 and max(b[2] for b in body[60:]) < 0.16, "neither in the ground nor above it"
    assert body[-1][0] > 0.85 and body[-1][1] > 1.55, "he stands"
    steps = [abs(b[1] - a[1]) for a, b in zip(body, body[1:])]
    assert max(steps) < 0.25, "no jump from one picture to the next"


def test_a_sliding_tackle_is_made_on_the_hip():
    ticks = []
    for n in range(80):
        x = 40.0 + 0.5 * min(n, 30)
        t = _tick(n, x, ball=(56.6, 30.0))
        t["player_positions"]["team_b_4"] = [57.0, 30.4]
        ticks.append(t)
    ticks[30]["actions"] = [{**_act("team_a_9", "Tackle"), "result": "failed"}]
    body = _played(ticks, 15, 60, "() => [56.6, 30, 0]", FALLEN)
    foot = _played(ticks, 15, 30.2, "() => [56.6, 30, 0]", """(f, bone) => Math.min(...["L", "R"].map((s) => {
        const at = bone("team_a_9", "toe" + s, [0.12, s === "L" ? -0.095 : 0.095, 0.05]); return Math.hypot(at[0] - 56.6, at[1] - 30, at[2] - 0.11); }))""")
    assert min(b[0] for b in body) < 0.3 and body[-1][0] > 0.8
    assert foot[-1] < 0.4, "metres from his boot to the ball"


def test_the_scorer_runs_off_and_his_team_mates_come_to_him():
    ticks = [_tick(n, 90.0, ball=(106.0, 34.0)) for n in range(60)]
    for n, t in enumerate(ticks):
        t["player_positions"].update({"team_a_0": [5.0, 34.0], "team_a_7": [84.0, 36.0], "team_b_4": [92.0, 33.0]})
        if n > 41:
            t["player_positions"] = {pid: [50.0 + 2 * k, 34.0] for k, pid in enumerate(t["player_positions"])}
    ticks[10]["actions"] = [_act("team_b_0", "Move", goalkeeper_save="failed", goal_scored="team_a", scored_by="team_a_9")]
    frames = _frames(ticks, [t / 2 for t in range(10, 98)], ball=(106.0, 34.0, 0.0))
    end, after = frames[-20]["players"], frames[-1]["players"]
    assert abs(end["team_a_9"]["y"] - 30.0) + abs(end["team_a_9"]["x"] - 90.0) > 6
    assert ((end["team_a_9"]["x"] - end["team_a_7"]["x"]) ** 2 + (end["team_a_9"]["y"] - end["team_a_7"]["y"]) ** 2) ** 0.5 < 6, "7 m away he was at first"
    assert end["team_b_4"]["x"] < 91.0, "the others go back"
    assert abs(after["team_a_9"]["x"] - ticks[-1]["player_positions"]["team_a_9"][0]) < 0.6, "at the kick-off everybody is in his place"


def test_the_foot_is_at_the_ball_when_a_dribbler_touches_it():
    ticks = []
    for n in range(60):
        t = _tick(n, 40.0 + 0.45 * n, ball=(40.0 + 0.45 * n, 30.0))
        t["ball_possession"] = "team_a"
        t["player_positions"]["team_b_4"] = [10.0, 10.0]
        ticks.append(t)
    gaps = _played(ticks, 10, 50, "(t) => [40 + 0.45 * t, 30, 0]", """(f, bone) => Math.min(...["L", "R"].map((s) => {
        const at = bone("team_a_9", "toe" + s, [0.12, s === "L" ? -0.095 : 0.095, 0.05]); return Math.hypot(at[0] - f.ball[0], at[1] - f.ball[1]); }))""", carrier="team_a_9")
    assert min(gaps) < 0.2 and max(gaps) > 0.5, "he touches it, it runs ahead, he catches it up"


def test_every_man_is_himself_and_stays_so():
    context = quickjs.Context()
    context.eval("var window = {};" + SOURCE)
    men = json.loads(context.eval("""JSON.stringify([0, 1].map(() => Array.from({ length: 22 }, (_, i) => window.Motion3D.man("Red Lion " + i, i ? "MID" : "GK", 0))))"""))
    assert men[0] == men[1]
    for key in ("tall", "heavy", "step", "arms", "phase"):
        assert len({m[key] for m in men[0]}) == 22, key
    assert len({(m["skin"], m["hair"], m["long"], m["beard"]) for m in men[0]}) > 15
    assert all(1.7 < m["tall"] < 1.95 and 0.9 <= m["step"] <= 1.1 for m in men[0])


def test_nothing_shakes_when_a_man_changes_his_pace():
    """The recording has ten places a second: what is worked out from them must not come in ten steps a second."""
    x, ticks = 40.0, []
    for n in range(80):
        x += 0.35 + 0.15 * ((n // 7) % 3)
        ticks.append(_tick(n, x, ball=(90.0, 30.0)))
        del ticks[-1]["player_positions"]["team_b_4"]
    head = _played(ticks, 10, 70, "() => [90, 30, 0]", '(f, bone) => bone("team_a_9", "head", [0, 0, 1.7])')
    change = sorted(abs(a[0] - 2 * b[0] + c[0]) * 1600 for a, b, c in zip(head, head[1:], head[2:]))
    assert change[-1] < 45, "m/s2"


def test_no_knee_snaps_when_a_leg_is_at_its_full_length():
    """Sixty pictures a second: at the push-off the planted foot is as far behind him as his leg is long."""
    ticks = [_tick(n, 40.0 + 0.5 * n, ball=(90.0, 30.0)) for n in range(80)]
    for t in ticks:
        del t["player_positions"]["team_b_4"]
    frames = _frames(ticks, [10 + k / 6 for k in range(360)], ball=(90.0, 30.0, 0.0))
    thigh = [f["players"]["team_a_9"]["pose"]["legs"][0]["thigh"] for f in frames]
    assert max(abs(a - 2 * b + c) * 3600 for a, b, c in zip(thigh, thigh[1:], thigh[2:])) < 600, "rad/s2"


def test_a_swinging_foot_does_not_skim_the_grass():
    """He runs and cuts to and fro: whatever touches the grass stands on it, and the other foot is clear of it."""
    ticks = []
    for n in range(100):
        t = _tick(n, 30.5 + 0.5 * n, ball=(90.0, 30.0))
        t["player_positions"] = {"team_a_9": [30.5 + 0.5 * n, 30.0 + 0.6 * abs(n % 16 - 8)], "team_b_0": [98.0, 30.0]}
        ticks.append(t)
    feet = _played(ticks, 11, 90, "() => [90, 30, 0]",
                   '(f, bone) => ["L", "R"].map((s) => bone("team_a_9", "toe" + s, [0.02, s === "L" ? -0.095 : 0.095, 0.01]))')
    slides = sorted(((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5 * 40
                    for one, two in zip(feet, feet[1:]) for a, b in zip(one, two) if a[2] < 0.03 and b[2] < 0.03)
    assert slides[int(0.9 * len(slides))] < 1.5, "metres per second over the grass, the worst tenth"


def test_the_forehead_meets_the_ball():
    ticks = [_tick(n, 40.0, ball=(40.0 + 0.9 * (22 - n) + 0.5, 30.2)) for n in range(40)]
    for t in ticks:
        t["ball_height"] = 2.2
    ticks[22]["actions"] = [_act("team_a_9", "Clear", header=True, contact_height=2.2)]
    gaps = _played(ticks, 10, 22.2, "(t) => [40.5 + 0.9 * (22 - t), 30.2, 2.2]", """(f, bone) => {
        const at = bone("team_a_9", "head", [0.09, 0, 1.72]); return Math.hypot(at[0] - f.ball[0], at[1] - f.ball[1], at[2] - f.ball[2] - 0.11); }""")
    assert gaps[-1] < 0.18, "metres from his forehead to the middle of the ball, which has a radius of 0.11"


def _speeds(track, ball):
    """How fast team_a_9 is drawn to walk along these places."""
    ticks = [{**_tick(n, x, ball=ball), "player_positions": {"team_a_9": [x, 30.0], "team_b_0": [98.0, 30.0]}} for n, x in enumerate(track)]
    return [f["players"]["team_a_9"]["pose"]["speed"] for f in _frames(ticks, [20 + k / 2 for k in range(80)], ball=(*ball, 0.0))]


def test_a_man_on_his_way_does_not_stop_and_start_again():
    track, x = [], 40.0
    for n in range(90):
        x += 0.0 if n % 14 in (5, 6, 7) else 0.15
        track.append(x)
    assert min(_speeds(track, (90.0, 30.0))) > 0.5, "far from the ball he walks on"
    assert min(_speeds(track, (47.0, 31.0))) < 0.3, "near it he is seen to do what was recorded"


def test_who_runs_close_behind_another_leaves_room_for_the_legs():
    ends = _pair(0.6, run=0.45)[-1]
    front, behind = ends["team_a_9"], ends["team_b_4"]
    assert front["x"] - behind["x"] > 0.68, "metres, 0.6 in the recording"
    slow = _pair(0.6, run=0.1)[-1]
    assert slow["team_a_9"]["x"] - slow["team_b_4"]["x"] < 0.64, "walking he may stand close"


def test_a_runner_jumps_over_a_man_on_the_ground():
    ticks = [_tick(n, 40.0, ball=(60.0, 30.0)) for n in range(70)]
    for n, t in enumerate(ticks):
        t["player_positions"].update({"team_b_4": [41.0, 30.0], "team_b_5": [40.0 + 0.5 * (n - 32), 30.0], "team_b_6": [40.0 + 0.5 * (n - 32), 34.0]})
    ticks[20]["actions"] = [{**_act("team_b_4", "Tackle", fouled_player="team_a_9"), "result": "foul"}]
    lifts = _played(ticks, 22, 50, "() => [60, 30, 0]", '(f) => ["team_b_5", "team_b_6"].map((id) => f.players[id].pose.lift)')
    assert max(a for a, _ in lifts) > 0.2 and max(b for _, b in lifts) < 0.12
    assert lifts[-1][0] < 0.12, "and he is down again"


def test_team_mates_far_from_the_scorer_run_up_together_and_the_keeper_stays_where_he_is():
    ticks = [_tick(n, 90.0, ball=(106.0, 34.0)) for n in range(60)]
    for n, t in enumerate(ticks):
        t["player_positions"].update({"team_a_0": [5.0, 34.0], "team_a_2": [45.0, 28.0], "team_a_3": [47.0, 38.0], "team_b_4": [92.0, 33.0]})
        if n > 41:
            t["player_positions"] = {pid: [50.0 + 2 * k, 34.0] for k, pid in enumerate(t["player_positions"])}
    ticks[10]["actions"] = [_act("team_b_0", "Move", goalkeeper_save="failed", goal_scored="team_a", scored_by="team_a_9")]
    end = _frames(ticks, [t / 2 for t in range(10, 78)], ball=(106.0, 34.0, 0.0))[-1]["players"]
    one, two, keeper = end["team_a_2"], end["team_a_3"], end["team_a_0"]
    assert abs(one["x"] - two["x"]) < 1.5 and 0.7 < abs(one["y"] - two["y"]) < 2.0, "side by side"
    assert one["x"] > 52.0
    assert abs(keeper["x"] - 5.0) < 3.5 and min(a["out"] for a in keeper["pose"]["arms"]) > 2.0


def test_a_team_file_can_say_how_he_looks():
    context = quickjs.Context()
    context.eval("var window = {};" + SOURCE)

    def look(value):
        return json.loads(context.eval(f'JSON.stringify(window.Motion3D.man("Nova", "FWD", 1.8, {value}))'))
    chance, given = look("undefined"), look('{skin: 6, hair: "red", beard: false, build: "slim"}')
    assert look("{}") == chance, "without anything he stays as he is"
    assert (given["skin"], given["hair"], given["beard"]) == ("#5c3b28", "#7a4227", 0)
    assert look('{build: "slim"}')["heavy"] < look('{build: "normal"}')["heavy"] < look('{build: "strong"}')["heavy"]
    assert look('{beard: true}')["beard"] > 0.5 and look('{hair: "none"}')["long"] != chance["long"]
    assert {k: v for k, v in given.items() if k in ("step", "phase", "tall")} == {k: chance[k] for k in ("step", "phase", "tall")}, "he moves as before"


@pytest.mark.parametrize("pace, turned", [(0.28, False), (0.6, True)])
def test_a_defender_drops_side_on_and_turns_his_hips_when_it_gets_too_fast(pace, turned):
    ticks = []
    for n in range(60):
        x = 40.0 + pace * n
        ticks.append({**_tick(n, x, ball=(x + 0.3, 20.0)), "ball_possession": "team_a",
                      "player_positions": {"team_a_0": [5.0, 34.0], "team_b_0": [100.0, 34.0], "team_a_9": [x, 20.0], "team_b_4": [x + 3.0, 20.6]}})
    turns = _played(ticks, 25, 50, f"(t) => [40.3 + {pace} * t, 20, 0]", """(f) => { const p = f.players.team_b_4, ball = Math.atan2(f.ball[1] - p.y, f.ball[0] - p.x);
        const off = (a) => Math.abs(Math.atan2(Math.sin(a - ball), Math.cos(a - ball))); return [off(p.pose.heading), off(p.pose.heading + p.pose.twist + p.pose.look), p.pose.hip]; }""", carrier="team_a_9")
    hips, eyes, height = (sorted(v)[len(turns) // 2] for v in zip(*turns))
    if turned:
        assert hips > 1.9, "he runs"
        assert eyes < hips - 0.9, "and looks over his shoulder"
    else:
        assert 0.4 < hips < 1.2 and eyes < 0.5, "neither square to the ball nor with his back to it"
        assert height < 0.84, "with bent knees"


@pytest.mark.parametrize("front, lies", [(True, False), (False, True)])
def test_he_slides_from_behind_and_stays_on_his_feet_in_front(front, lies):
    ticks = []
    for n in range(60):
        x, me = 40.0 + 0.3 * n, 46.0 + (0.45 * (20 - n) + 1.7 if front else 0.45 * (n - 20) - 1.7)
        man = me if n <= 20 else 46.0 + (1.7 if front else -1.7)
        ticks.append({**_tick(n, x, ball=(x + 0.3, 30.0)), "ball_possession": "team_a", "player_positions": {"team_a_9": [x, 30.0], "team_b_4": [man, 30.4]}})
    ticks[20]["actions"] = [_act("team_b_4", "Tackle")]
    low = _played(ticks, 10, 30, "(t) => [40.3 + 0.3 * t, 30, 0]", "(f) => f.players.team_b_4.pose.low || 0", carrier="team_a_9")
    assert (max(low) > 0.5) == lies


def test_a_blocked_ball_is_met_before_it_bounces_away():
    ticks = [{**_tick(n, 40.0, ball=(47.0 - 0.6 * min(n, 19) + 1.2 * max(0, n - 19), 30.2)), "player_positions": {"team_b_4": [35.0, 30.0]}} for n in range(40)]
    ticks[20]["actions"] = [{**_act("team_b_4", "Tackle"), "result": "blocked"}]
    gaps = _played(ticks, 10, 22, "(t) => [47 - 0.6 * Math.min(t, 19) + 1.2 * Math.max(0, t - 19), 30.2, 0]", """(f, bone) => Math.min(...["L", "R"].map((s) => {
        const at = bone("team_b_4", "toe" + s, [0.12, s === "L" ? -0.095 : 0.095, 0.05]); return Math.hypot(at[0] - f.ball[0], at[1] - f.ball[1]); }))""")
    assert min(gaps[34:39]) < 0.25, "metres from the toes to the middle of the ball"


def _knees(frames):
    """How much both knees move from one picture to the next, a tenth of a second later."""
    return [max(abs(b[k] - a[k]) for k in (0, 1)) for a, b in zip(frames, frames[4:])]


def test_a_header_is_a_jump_and_not_a_pose():
    ticks = [_tick(n, 40.0, ball=(40.2, 30.0)) for n in range(40)]
    for t in ticks:
        del t["player_positions"]["team_b_4"]
    ticks[20]["actions"] = [_act("team_a_9", "Clear", header=True, contact_height=2.2)]
    seen = _played(ticks, 8, 32, "() => [40.2, 30, 2.1]", "(f) => { const p = f.players.team_a_9.pose; return [p.legs[0].knee, p.legs[1].knee, p.lift, p.hip]; }")
    top = max(range(len(seen)), key=lambda n: seen[n][2])
    air = [n for n, s in enumerate(seen) if s[2] > 0.03]
    assert seen[top][2] > 0.3 and abs(top - 48) < 4, "highest when he meets the ball"
    before, after = seen[max(0, air[0] - 10):air[0] + 1], seen[air[-1]:air[-1] + 12]
    assert min(s[3] for s in before) < 0.86 and min(s[3] for s in after) < 0.86, "he gets down for it, and gives way when he lands"
    assert min(max(_knees(seen[n:n + 9])) for n in range(air[0], air[-1] - 8)) > 0.08, "the legs never stand still in the air"


def test_men_look_round_and_seldom_raise_a_hand():
    ticks = [{**_tick(n, 40.0), "ball_position": [50.0, 30.0], "ball_possession": "team_a",
              "player_positions": {"team_a_9": [50.0, 30.0], **{f"team_a_{k}": [30.0 + 0.02 * n, 8.0 * k] for k in range(1, 8)}, "team_b_4": [52.0, 30.0]}} for n in range(1210)]
    seen = _played(ticks, 5, 1200, "() => [50.3, 30, 0]", """(f) => [1, 2, 3, 4, 5, 6, 7].map((k) => { const p = f.players["team_a_" + k], ball = Math.atan2(30 - p.y, 50.3 - p.x), eyes = p.pose.heading + p.pose.twist + p.pose.look;
        return [Math.abs(Math.atan2(Math.sin(eyes - ball), Math.cos(eyes - ball))) > 0.9, Math.max(...p.pose.arms.map((a) => a.up)) > 1.6]; })""", carrier="team_a_9")
    away = [sum(1 for a, b in zip(seen, seen[1:]) if b[k][0] and not a[k][0]) / 2 for k in range(7)]
    assert all(5 < n < 20 for n in away), "times a minute"
    hands = sum(s[k][1] for s in seen for k in range(7)) / len(seen) / 7
    assert 0 < hands < 0.06, "share of the time"


def test_a_ball_along_the_ground_is_rolled_out_from_low_down():
    ticks = _shot(0.0, 1.0)
    ticks[80]["actions"] = [_act("team_b_0", "Pass", landing_pos=[80.0, 24.0])]
    frames = _frames(ticks, [60 + n / 4 for n in range(81)], ball=(98.0, 30.0, 0.0))
    assert frames[0]["ball"][2] > 1.0, "at his chest"
    assert max(f["ball"][2] for f in frames) < 1.5 and frames[79]["ball"][2] < 0.6, "never over his shoulder"
    assert min(_keeper(f)["hip"] for f in frames[70:]) < 0.78, "he gets down for it"


def test_the_keeper_hops_and_lands_low_as_the_shot_is_struck():
    ticks = _shot(2.0, 1.0)
    frames = [_keeper(f) for f in _frames(ticks, [10 + n / 4 for n in range(45)], ball=(78.0, 30.0, 0.0))]
    lift = [f["lift"] for f in frames]
    assert 0.03 < max(lift[24:40]) < 0.15 and max(lift[:20]) < 0.02
    assert frames[42]["hip"] < frames[10]["hip"] - 0.03


def test_the_ball_at_his_feet_is_not_drawn_beyond_a_line_it_has_not_crossed():
    ticks = [_tick(n, 80.0 + 0.6 * n, ball=(80.0 + 0.6 * n, 30.0)) for n in range(34)]
    context = quickjs.Context()
    context.eval("var window = {};" + SOURCE + ";var motion = window.Motion3D.create({tallOf: () => 1.8, fieldOf: () => [100, 60]});")
    ahead = json.loads(context.eval("""(() => { const ticks = %s, out = [];
        for (let n = 5; n < 34; n += 0.25) { const i = Math.floor(n); out.push(motion.frame(ticks, i, n - i, [ticks[i].ball_position[0] + 0.6 * (n - i), 30, 0], "team_a_9").ball[0]); }
        return JSON.stringify(out); })()""" % json.dumps(ticks)))
    assert 100.0 < max(ahead) <= 100.1 and ahead[40] > ticks[15]["ball_position"][0] + 0.3


def _kick(metres, height=0.0, speed=1.2, action="Pass", aim=0.0, y=30.0, **details):
    """team_a_9 stands with the ball at his feet and plays it `metres` away in tick 20; the ball then goes `speed` metres a tick."""
    ticks = [_tick(n, 40.0, ball=(40.35, y)) for n in range(40)]
    way = math.radians(aim)
    for n, t in enumerate(ticks):
        t["player_positions"] = {"team_a_9": [40.0, y]}
        gone = max(0, n - 20)
        t["ball_position"] = [40.35 + speed * gone * math.cos(way), y + speed * gone * math.sin(way)]
        t["ball_height"] = height * math.sin(min(math.pi, gone / 12 * math.pi))
        t["ball_possession"] = "team_a" if n < 20 else None
    ticks[20]["actions"] = [_act("team_a_9", action, landing_pos=[40.0 + metres * math.cos(way), y + metres * math.sin(way)], **details)]
    look = "(f) => { const p = f.players.team_a_9.pose; return { legs: p.legs.map((l) => ({ thigh: l.thigh, open: Math.abs(l.open || 0) })), lean: p.lean, nod: p.nod, arm: Math.max(...p.arms.map((a) => a.out)), look: p.look, tip: p.tipAhead || 0 }; }"
    return _played(ticks, 5, 28, "(t) => { const g = Math.max(0, t - 20); return [40.35 + %f * g * %f, %f + %f * g * %f, 0]; }" % (speed, math.cos(way), y, speed, math.sin(way)), look)


def test_the_way_he_strikes_it_shows_what_kind_of_ball_it_is():
    short, hard, lofted = _kick(10.0), _kick(26.0, speed=2.2, action="Shoot"), _kick(35.0, height=6.0, speed=1.8, loft=35)
    at, after = 60, slice(62, 74)          # quarter ticks from tick 5 on: the ball is struck in tick 20
    swing = [max(leg["thigh"] for f in kick[after] for leg in f["legs"]) for kick in (short, hard, lofted)]
    assert swing[0] < 0.8 < 0.95 < swing[1], "a pass stops short, a shot swings through"
    assert max(leg["open"] for leg in short[at]["legs"]) > 0.9 > 0.4 > max(leg["open"] for leg in hard[at]["legs"]), "inside of the foot, laces"
    assert lofted[at]["lean"] < -0.1 < 0.05 < hard[at]["lean"], "leaning back to get it up, over the ball to keep it down"


def test_one_sees_a_pass_coming():
    """He looks up to where it goes, then down at the ball, and his arm goes out, all before he plays it."""
    frames = _kick(20.0, aim=60.0)
    looks, later = [abs(f["look"]) for f in frames[30:46]], frames[56]
    assert max(looks) > 0.4 and min(f["nod"] for f in frames[30:46]) < 0.15 < 0.35 < later["nod"]
    assert later["arm"] > frames[20]["arm"] + 0.3


@pytest.mark.parametrize("height, thigh, lean", [(0.0, (0.1, 0.9), None), (0.8, (1.1, 1.6), None), (1.3, (0.0, 0.7), -0.15)])
def test_a_first_touch_with_the_part_of_the_body_the_ball_comes_to(height, thigh, lean):
    ticks = [{**_tick(n, 40.0), "ball_position": [40.4 + 1.1 * (20 - n) if n < 20 else 40.0, 30.0], "ball_height": height if n < 20 else 0.0, "ball_possession": None if n < 20 else "team_a",
              "player_positions": {"team_a_9": [40.0, 30.0]}} for n in range(40)]
    seen = _played(ticks, 10, 24, f"(t) => [40.4 + 1.1 * Math.max(0, 20 - t), 30, t < 20 ? {height} : 0]", "(f) => { const p = f.players.team_a_9.pose; return [Math.max(p.legs[0].thigh, p.legs[1].thigh), p.lean]; }")
    assert thigh[0] < max(s[0] for s in seen[36:44]) < thigh[1]
    assert lean is None or min(s[1] for s in seen[34:42]) < lean, "the chest gives way"


@pytest.mark.parametrize("restart, spot, who, way", [("free_kick_foul", [50.0, 30.0], "official_0", (1, 0, 0)), ("free_kick_offside", [50.0, 30.0], "official_0", (0, 0, 1)),
                                                     ("corner_kick", [105.0, 0.0], "official_1", (1, None, -1)), ("throw_in", [60.0, 0.5], "official_1", (1, 0, 1))])
def test_the_officials_show_how_play_goes_on(restart, spot, who, way):
    ticks = [{**_tick(n, 40.0), "player_positions": {"team_a_0": [5.0, 34.0], "team_b_0": [100.0, 34.0], "official_0": [60.0, 40.0], "official_1": [70.0, -0.9], "official_2": [40.0, 68.9]}} for n in range(60)]
    ticks[20]["actions"] = [_act("system", "Hold", restart_type=restart, restart_spot=spot, restart_team="team_a", offside=restart == "free_kick_offside", foul=restart == "free_kick_foul")]
    arm = _played(ticks, 10, 32, "() => [50, 30, 0]", f"""(f, bone) => {{ const p = [bone("{who}", "armR", [0, 0.185, 1.45]), bone("{who}", "handR", [0, 0.185, 0.80]), bone("{who}", "armL", [0, -0.185, 1.45]), bone("{who}", "handL", [0, -0.185, 0.80])];
        return [0, 2].map((k) => p[k + 1].map((v, n) => v - p[k][n])); }}""")[-1]
    best = max(arm, key=lambda v: sum(a * b for a, b in zip(v, way) if b))
    for part, sign in zip(best, way):
        if sign:
            assert part * sign > 0.3


def test_shoulder_to_shoulder_they_do_not_lean_into_each_other():
    ticks = [{**_tick(n, 40.0), "ball_position": [40.4 + 0.1 * n, 30.1], "ball_possession": "team_a",
              "player_positions": {"team_a_9": [40.0 + 0.1 * n, 30.0], "team_b_4": [40.0 + 0.1 * n, 30.62]}} for n in range(50)]
    gaps = _played(ticks, 10, 45, "(t) => [40.4 + 0.1 * t, 30.1, 0]", """(f, bone) => { const [a, b] = ["team_a_9", "team_b_4"].map((id) => bone(id, "chest", [0, 0, 1.38])); return Math.hypot(a[0] - b[0], a[1] - b[1]); }""", carrier="team_a_9")
    assert min(gaps[20:]) > 0.40, "metres between the middles of their chests"


def test_who_asks_for_the_throw_in_throws_it():
    """The restart names one taker, another one comes and asks for the ball: his throw is no kick."""
    ticks = [{**_tick(n, 40.0), "ball_position": [40.0, 30.0]} for n in range(40)]
    ticks[10]["actions"] = [_act("system", "Hold", restart_type="throw_in", kicker_id="team_a_8")]
    ticks[14]["actions"] = [_act("team_a_9", "Hold", restart_taker=True)]
    ticks[28]["actions"] = [_act("team_a_9", "Pass", landing_pos=[50.0, 25.0])]
    before = _frames(ticks, [20, 24, 27.5], ball=(40.0, 30.0, 0.0))[-1]
    assert before["ball"][2] > 1.8, "over his head"


def test_the_ball_goes_past_a_beaten_keeper_and_not_through_him():
    ticks = _shot(1.0, 0.9, "failed")
    for t in ticks[31:]:
        t["ball_position"] = [105.5, t["ball_position"][1]]
    ticks[31]["actions"][0]["details"].update(goal_scored="team_a", scored_by="team_a_9")
    gaps = _played(ticks, 15, 31, "(t) => { const u = Math.max(0, t - 20); return [78 + 2.5 * u, 30 + u / 8, 0.9 * u / 8]; }", """(f, bone) => {
        const a = bone("team_b_0", "pelvis", [0, 0, 0.95]), b = bone("team_b_0", "chest", [0, 0, 1.4]), p = [f.ball[0], f.ball[1], f.ball[2] + 0.11], e = b.map((v, k) => v - a[k]);
        const u = Math.max(0, Math.min(1, p.reduce((s, v, k) => s + (v - a[k]) * e[k], 0) / e.reduce((s, v) => s + v * v, 0))); return Math.hypot(...p.map((v, k) => v - a[k] - u * e[k])); }""")
    assert min(gaps) > 0.24, "metres from the middle of the ball to the middle of his trunk"


def test_to_get_it_up_he_leans_back_with_his_whole_body():
    lofted, flat = _kick(35.0, height=6.0, speed=1.8, loft=35), _kick(26.0, speed=2.2, action="Shoot")
    assert lofted[60]["tip"] < -0.12 and abs(flat[60]["tip"]) < 0.02


def test_the_referee_shows_advantage_with_both_arms_and_the_fouled_man_may_stay_on_his_feet():
    ticks = [{**_tick(n, 40.0), "player_positions": {"team_a_9": [40.0, 30.0], "team_b_4": [39.0, 30.0], "official_0": [50.0, 38.0]}} for n in range(60)]
    ticks[20]["actions"] = [{**_act("team_b_4", "Tackle", fouled_player="team_a_9", advantage="played", kept_his_feet=True), "result": "foul"}]
    seen = _played(ticks, 10, 40, "() => [41, 30, 0]", "(f) => [Math.min(...f.players.official_0.pose.arms.map((a) => a.up)), f.players.team_a_9.pose.low || 0]")
    assert max(s[0] for s in seen) > 1.2 and max(s[1] for s in seen) < 0.5


def _jerk(track):
    """The largest change of speed, in m/s², of a point given at every quarter of a tick."""
    return max(math.dist([2 * v for v in b], [u + w for u, w in zip(a, c)]) * 1600 for a, b, c in zip(track, track[1:], track[2:]))


@pytest.mark.parametrize("high", [2.2, 2.5])
def test_a_jump_has_one_path_from_the_crouch_to_the_landing(high):
    """He leaves the ground as fast as the jump needs and flies straight on: his hips are never thrown."""
    ticks = [_tick(n, 40.0 + 0.4 * n, ball=(40.0 + 0.4 * 22 + 0.3, 30.2)) for n in range(45)]
    for t in ticks:
        t["player_positions"] = {"team_a_9": t["player_positions"]["team_a_9"]}
        t["ball_height"] = high
    ticks[22]["actions"] = [_act("team_a_9", "Clear", header=True, contact_height=high)]
    hips = _played(ticks, 8, 40, "() => [49.1, 30.2, %f]" % high, "(f, bone) => bone('team_a_9', 'pelvis', [0, 0, 0.96])")
    assert _jerk(hips) < 60
    # In the air his way over the grass is straight and even.
    air = hips[52:61]
    assert max(math.hypot(a[0] - 2 * b[0] + c[0], a[1] - 2 * b[1] + c[1]) for a, b, c in zip(air, air[1:], air[2:])) < 0.02


def test_winning_the_ball_and_playing_it_at_once_is_one_swing():
    """What the recording writes down as two things within a moment is one movement of the leg."""
    ticks = [_tick(n, 40.0, ball=(40.6, 30.1)) for n in range(40)]
    for n, t in enumerate(ticks):
        t["player_positions"] = {"team_a_9": [40.0, 30.0], "team_b_4": [41.4, 30.0]}
        t["ball_position"] = [40.6 + 1.2 * max(0, n - 20), 30.1]
        t["ball_possession"] = "team_b" if n < 19 else "team_a"
    ticks[19]["actions"] = [{**_act("team_a_9", "Tackle"), "result": "controlled"}]
    ticks[20]["actions"] = [_act("team_a_9", "Pass", landing_pos=[55.0, 30.0])]
    legs = _played(ticks, 10, 28, "(t) => [40.6 + 1.2 * Math.max(0, t - 20), 30.1, 0]", "(f) => f.players.team_a_9.pose.legs.map((l) => l.thigh)")
    # The leg goes back and then through the ball, it does not lunge first; a thigh that kicks reaches some 400 rad/s².
    assert min(f[1] for f in legs[28:38]) < 0.35 and max(f[1] for f in legs[36:42]) > 0.7
    assert max(_jerk([[f[leg]] for f in legs]) for leg in (0, 1)) < 420


def _alone(speeds):
    """team_a_9 alone, `speeds` in metres a tick along the pitch; the ball lies far away."""
    x, ticks = 40.0, []
    for n, speed in enumerate(speeds):
        x += speed
        ticks.append(_tick(n, x, ball=(95.0, 34.0)))
        ticks[-1]["player_positions"] = {"team_a_9": [x, 30.0]}
        ticks[-1]["ball_possession"] = None
    return ticks


FAR = "() => [95, 34, 0]"
BODY = """(f, bone) => { const p = f.players.team_a_9, feet = ['footL', 'footR'].map((b, i) => bone('team_a_9', b, [0, i ? 0.095 : -0.095, 0.08]));
    const hip = bone('team_a_9', 'pelvis', [0, 0, 0.96]), head = bone('team_a_9', 'head', [0, 0, 1.7]);
    return { hip: hip[2], foot: (feet[0][2] < feet[1][2] ? feet[0] : feet[1])[0] - hip[0], leans: head[0] - hip[0], heading: p.pose.heading }; }"""


def _mean(frames, key):
    return sum(f[key] for f in frames) / len(frames)


def test_he_brakes_with_his_feet_in_front_of_him_and_his_hips_down():
    even, stop = [0.7] * 60, [0.7 - 0.065 * max(0, min(10.7, n - 29)) for n in range(60)]
    runs, brakes = (_played(_alone(v), 20, 38, FAR, BODY)[44:64] for v in (even, stop))
    assert _mean(brakes, "foot") > 0.2, "the lower foot is in front of his hips"
    assert 0.03 < _mean(runs, "hip") - _mean(brakes, "hip") < 0.08, "down, but not in a squat"
    assert min(f["leans"] for f in brakes) > -0.1, "the trunk stays up"


def test_the_trunk_leads_when_he_sets_off():
    frames = _played(_alone([min(0.8, 0.055 * max(0, n - 29)) for n in range(60)]), 20, 40, FAR, BODY)
    assert frames[40]["leans"] > 0.15, "before the feet have gone anywhere"
    assert _mean(frames[40:60], "leans") > 0.25 and _mean(frames[40:60], "foot") < -0.17, "the foot that pushes stays behind"


STEPS = """(f, bone) => { const p = f.players.team_a_9.pose;
    return { on: [...p.on], heel: Math.max(bone('team_a_9', 'footL', [0, -0.095, 0.08])[2], bone('team_a_9', 'footR', [0, 0.095, 0.08])[2]), x: bone('team_a_9', 'pelvis', [0, 0, 0.96])[0] }; }"""


def _landings(frames):
    return [n for n, (a, b) in enumerate(zip(frames, frames[1:])) if any(now and not was for was, now in zip(a["on"], b["on"]))]


@pytest.mark.parametrize("speed, steps, heel", [(3.5, (2.5, 3.1), 0.36), (6.0, (3.1, 3.8), 0.55), (8.0, (3.8, 4.7), 0.65)])
def test_running_looks_as_fast_as_it_is(speed, steps, heel):
    """Footballers take about 2.8 steps a second at 3.5 m/s, 3.3 at 6 and more than 4 at a sprint, with the heel well up behind them."""
    frames = _played(_alone([speed / 10] * 60), 20, 50, FAR, STEPS, step=1 / 6)
    down = _landings(frames)
    assert steps[0] < 60 * (len(down) - 1) / (down[-1] - down[0]) < steps[1]
    assert max(f["heel"] for f in frames) > heel, "metres over the grass"


def test_the_first_steps_are_short_and_quick():
    frames = _played(_alone([min(0.8, 0.05 * max(0, n - 29)) for n in range(70)]), 29, 60, FAR, STEPS, step=1 / 6)
    first = _landings(frames)[1:4]
    places = [frames[n]["x"] for n in first]
    assert all(b - a < 1.3 for a, b in zip(places, places[1:])), "metres from step to step"
    assert (first[-1] - first[0]) / 2 < 16, "pictures, at 60 a second"


def test_who_goes_back_the_way_he_came_turns_while_he_still_brakes():
    speeds = [max(-0.5, 0.55 - 0.06 * max(0, n - 29)) for n in range(70)]
    frames = _played(_alone(speeds), 20, 50, FAR, BODY)
    stands = 4 * (39 - 20) + 2          # about here he has stopped
    assert abs(frames[stands]["heading"] - frames[0]["heading"]) > 0.9, "side-on by then"
    assert abs(abs(frames[-1]["heading"] - frames[0]["heading"]) - math.pi) < 0.45, "and round soon after"


def test_eleven_men_who_jog_side_by_side_do_not_look_like_one():
    """How a man carries his arms and takes his steps is his own, and stays so."""
    men, ticks = [f"team_a_{k}" for k in range(1, 11)], []
    for n in range(80):
        ticks.append(_tick(n, 0.0, ball=(95.0, 34.0)))
        ticks[-1]["player_positions"] = {pid: [20.0 + 0.34 * n, 10.0 + 4 * k] for k, pid in enumerate(men)}
        ticks[-1]["ball_possession"] = None
    look = "(f) => Object.values(f.players).map((p) => p.pose.arms.map((a) => [a.elbow, a.out]))"
    frames = _played(ticks, 10, 70, FAR, look)
    mean = lambda part, k, j: sum(f[k][i][j] for f in part for i in (0, 1)) / len(part) / 2
    for j, least in ((0, 0.35), (1, 0.12)):
        early, late = ([mean(part, k, j) for k in range(10)] for part in (frames[:120], frames[120:]))
        assert max(early) - min(early) > least
        assert all(abs(a - b) < 0.35 * least for a, b in zip(early, late)), "not by chance from one moment to the next"


def test_who_has_run_hard_is_out_of_breath():
    """The same walk after half a minute of sprints, and after half a minute of walking."""
    def walk(sprints):
        x, ticks = 10.0, []
        for n in range(360):
            x += 0.12 if n >= 300 or not sprints else 0.75 if n % 60 < 45 else 0.2
            ticks.append(_tick(n, x % 200, ball=(95.0, 34.0)))
            ticks[-1]["player_positions"] = {"team_a_9": [x, 30.0]}
            ticks[-1]["ball_possession"] = None
        return _played(ticks, 330, 350, FAR, "(f) => { const p = f.players.team_a_9.pose; return { lean: p.lean, nod: p.nod }; }")
    fresh, tired = walk(False), walk(True)
    assert _mean(tired, "lean") > _mean(fresh, "lean") + 0.05 and _mean(tired, "nod") > _mean(fresh, "nod") + 0.03


def test_no_function_is_too_long_for_the_browser_to_compile():
    """V8 never makes fast code of a function above 60 KB of bytecode: that is some 45,000 characters here."""
    source = re.sub(r"//.*", "", SOURCE)
    long = {m[1]: len(m[0]) for m in re.finditer(r"^    function (\w+)\(.*?^    }$", source, re.S | re.M)}
    assert "pose" in long and max(long.values()) < 38000, max(long, key=long.get)


@pytest.mark.parametrize("speed", [1.4, 3.0, 5.0, 7.5])
def test_a_foot_lands_as_a_foot_does_and_not_between_two_pictures(speed):
    """At 60 pictures a second. The thighs of trained sprinters change their speed by 150 to 190 rad/s² at most."""
    legs = _played(_alone([speed / 10] * 60), 20, 50, FAR, "(f) => f.players.team_a_9.pose.legs.map((l) => [l.thigh, l.thigh - l.knee])", step=1 / 6)
    for part, most in ((0, 340), (1, 620)):
        for leg in (0, 1):
            track = [f[leg][part] for f in legs]
            assert max(abs(a - 2 * b + c) for a, b, c in zip(track, track[1:], track[2:])) * 3600 < most


def test_a_push_does_not_let_the_legs_jump():
    """Who is tipped over by another holds no foot any more, but what was held goes out softly."""
    ticks = _alone([0.3] * 60)
    ticks[30]["player_positions"]["team_b_4"] = [ticks[30]["player_positions"]["team_a_9"][0] + 0.6, 30.3]
    ticks[30]["actions"] = [_act("team_a_9", "Move", knocked="stumble", knocked_by="team_b_4")]
    legs = _played(ticks, 20, 45, FAR, "(f) => f.players.team_a_9.pose.legs.map((l) => l.thigh)", step=1 / 6)
    assert max(abs(a[k] - 2 * b[k] + c[k]) for a, b, c in zip(legs, legs[1:], legs[2:]) for k in (0, 1)) * 3600 < 700


def test_a_header_by_a_man_who_has_only_just_come_on():
    ticks = _alone([0.2] * 50)
    for t in ticks[:22] + ticks[26:]:
        t["player_positions"] = {"team_b_4": [60.0, 30.0]}
    ticks[24]["actions"] = [_act("team_a_9", "Clear", header=True, contact_height=2.3)]
    there = _played(ticks, 10, 40, FAR, "(f) => { const p = f.players.team_a_9; return p ? [p.x, p.pose.lift] : null; }")
    assert any(there) and all(math.isfinite(v) for place in there if place for v in place)


def test_he_stops_with_several_short_steps():
    """From 7.5 m/s in a little over a second: four or five steps, not the three he would take at a run."""
    speeds = [0.75 - 0.065 * max(0, min(11.54, n - 29)) for n in range(60)]
    on = _played(_alone(speeds), 25, 42, FAR, "(f) => f.players.team_a_9.pose.on", step=1 / 6)
    lands = [n for n, (a, b) in enumerate(zip(on, on[1:])) for k in (0, 1) if b[k] and not a[k] and n >= 27]
    assert 4 <= len(lands) <= 6


def test_a_first_time_pass_is_a_short_stab():
    """`first_time` in the recording: hardly any backswing, and the body stays open. Any other value changes nothing."""
    def played(**details):
        ticks = _alone([0.25] * 45)
        x = ticks[24]["player_positions"]["team_a_9"][0] + 0.4
        for n, t in enumerate(ticks):
            t["ball_position"] = [x + 0.8 * max(0, 24 - n), 30.0 + 0.9 * max(0, n - 24)]
        ticks[24]["actions"] = [_act("team_a_9", "Pass", landing_pos=[x, 42.0], **details)]
        ball = "(t) => [%f + 0.8 * Math.max(0, 24 - t), 30 + 0.9 * Math.max(0, t - 24), 0]" % x
        return _played(ticks, 12, 32, ball, "(f) => { const p = f.players.team_a_9.pose; return [p.heading, ...p.legs.map((l) => l.thigh - l.knee)]; }")
    usual, first = played(), played(first_time=True, contact_height=0.0)
    assert played(first_time=False) == usual
    # The shin goes back less before the ball is there, and he turns less towards where he plays it.
    back = [min(min(f[1:]) for f in kick[36:46]) for kick in (usual, first)]
    assert back[1] > back[0] + 0.1
    assert abs(first[48][0]) < abs(usual[48][0]) + 0.05


def test_a_few_tired_men_rest_their_hands_on_their_knees():
    """When the ball lies dead far away: never more than two of a team, and they are up again for the restart."""
    men, ticks = [f"team_a_{k}" for k in range(1, 9)], []
    for n in range(400):
        run = min(n, 300) % 50 * 0.78
        x = 20.0 + (run if min(n, 300) // 50 % 2 == 0 else 39.0 - run)
        ticks.append(_tick(n, 0.0, ball=(104.0, 67.0) if n >= 296 else (90.0 + 0.05 * n, 60.0)))
        ticks[-1]["player_positions"] = {pid: [x + k, 6.0 + 4 * k] for k, pid in enumerate(men)}
        ticks[-1]["ball_possession"] = "team_b" if n < 296 else None
    frames = _played(ticks, 280, 390, "() => [104, 67, 0]", "(f) => Object.values(f.players).map((p) => p.pose.lean)", step=0.5)
    bent = [sum(lean > 0.7 for lean in f) for f in frames]
    assert 1 <= max(bent) <= 2 and bent[0] == 0 and bent[-1] == 0


def test_nobody_crosses_his_legs_when_he_turns_back():
    """In whatever step he begins to brake: he turns to the side on which the foot in the air is the outer one."""
    look = """(f, bone) => { const h = f.players.team_a_9.pose.heading, c = Math.cos(h), s = Math.sin(h),
        [l, r] = ["footL", "footR"].map((b, i) => bone("team_a_9", b, [0, i ? 0.095 : -0.095, 0.08])), x = r[0] - l[0], y = r[1] - l[1];
        return [x * c + y * s, y * c - x * s, Math.max(l[2], r[2])]; }"""
    crossed = 0
    for start in range(26, 32):
        speeds = [max(-0.5, 0.55 - 0.06 * max(0, n - start)) for n in range(70)]
        feet = _played(_alone(speeds), 20, start + 15, FAR, look, step=1 / 6)
        crossed += sum(abs(ahead) < 0.35 and beside < -0.05 and high < 0.2 for ahead, beside, high in feet)
    assert crossed <= 3, "pictures in which both feet are low, side by side and on the wrong sides"


def test_the_keeper_brings_the_ball_for_a_goal_kick_and_runs_up():
    """The recording leaves the ball where it went out until he kicks it, and has him standing on the spot."""
    ticks = []
    for n in range(90):
        t = _tick(n, 0.0, ball=(-3.0, 27.0) if n < 59 else (5.5, 34.0) if n <= 60 else (5.5 + 1.5 * (n - 60), 34.0))
        t["player_positions"] = {"team_a_0": [min(5.5, 1.0 + 0.15 * n), 34.0], "team_b_4": [60.0, 30.0]}
        t["ball_possession"] = None
        ticks.append(t)
    ticks[60]["actions"] = [_act("team_a_0", "Pass", landing_pos=[45.0, 34.0])]
    ball = "(t) => t < 59 ? [-3, 27, 0] : [5.5 + 1.5 * Math.max(0, t - 60), 34, 0]"
    seen = _played(ticks, 20, 64, ball, "(f) => [...f.ball, f.players.team_a_0.x, f.players.team_a_0.y]")
    held, laid, stands = seen[4 * (30 - 20)], seen[4 * (48 - 20)], seen[4 * (52 - 20)]
    assert held[2] > 0.7 and math.dist(held[:2], held[3:]) < 0.6, "in his hands on the way"
    assert laid[2] < 0.02 and math.dist(laid[:2], (5.5, 34.0)) < 0.05
    assert 1.6 < math.dist(stands[3:], (5.5, 34.0)) < 2.6, "a few steps behind the ball"
    assert math.dist(seen[4 * (60 - 20)][3:], (5.5, 34.0)) < 0.5


def test_a_low_ball_is_stopped_in_front_of_the_keeper():
    """It is recorded at the place where he stands: drawn there it would go through his legs."""
    ticks = []
    for n in range(50):
        t = _tick(n, 0.0, ball=(3.0 + 0.9 * max(0, 25 - n), 34.0))
        t["player_positions"] = {"team_a_0": [3.0, 34.0], "team_b_4": [30.0, 34.0]}
        ticks.append(t)
    ticks[25]["actions"] = [_act("team_a_0", "Hold", in_hands=True)]
    look = "(f, bone) => [f.ball[0] - f.players.team_a_0.x, Math.min(...['handL', 'handR'].map((b, i) => { const h = bone('team_a_0', b, [0.02, i ? 0.185 : -0.185, 0.82]); return Math.hypot(h[0] - f.ball[0], h[1] - f.ball[1], h[2] - f.ball[2] - 0.11); }))]"
    seen = _played(ticks, 10, 40, "(t) => [3 + 0.9 * Math.max(0, 25 - t), 34, 0]", look, step=1 / 6)
    after = seen[6 * 15 + 2:]
    assert min(ahead for ahead, _ in after) > 0.2
    assert max(hand for _, hand in after[6:]) < 0.3, "and his hands are at it"


def test_a_ball_at_chest_height_is_taken_there_and_drops():
    """In the recording it is his at once and falls through him."""
    ticks = []
    for n in range(50):
        t = _tick(n, 0.0, ball=(40.05 + 0.7 * max(0, 22 - n), 30.0))
        t["player_positions"] = {"team_a_9": [40.0, 30.0], "team_b_4": [60.0, 30.0]}
        t["ball_height"] = max(0.0, 1.3 + 0.25 * (22 - n)) if n < 22 else max(0.0, 1.3 - 0.05 * (n - 22) ** 2)
        t["ball_possession"] = "team_a" if n >= 22 else "team_b"
        ticks.append(t)
    ticks[22]["actions"] = [_act("team_a_9", "Move", first_touch=True)]
    ball = "(t) => [40.05 + 0.7 * Math.max(0, 22 - t), 30, t < 22 ? 1.3 + 0.25 * (22 - t) : Math.max(0, 1.3 - 0.05 * (t - 22) ** 2)]"
    look = "(f, bone) => { const c = bone('team_a_9', 'chest', [0, 0, 1.3]); return [f.ball[0] - c[0], f.ball[2]]; }"
    seen = _played(ticks, 12, 34, ball, look, carrier="team_a_9", step=1 / 6)
    before, after = seen[6 * 8:6 * 10], seen[6 * 10:]
    assert all(b[1] <= a[1] + 0.02 for a, b in zip(before, before[1:])), "it comes down to him without a detour to his feet"
    assert min(ahead for ahead, high in after if high > 0.9) > 0.12, "in front of his chest, not in it"
    assert after[-1][1] < 0.05


def test_a_slide_goes_on_over_the_grass():
    def hips(speed):
        ticks = [_tick(n, 0.0, ball=(47.4, 30.0)) for n in range(60)]
        for n, t in enumerate(ticks):
            t["player_positions"] = {"team_a_9": [46.0 - speed / 10 * max(0, 25 - n), 30.0], "team_b_4": [47.7 + 0.05 * n, 30.3]}
        ticks[25]["actions"] = [{**_act("team_a_9", "Tackle"), "result": "ok"}]
        return _played(ticks, 24, 34, "() => [47.4, 30, 0]", "(f) => f.players.team_a_9.x")
    fast = hips(6.0)
    assert fast[-4] - fast[4] > 0.9


def test_who_loses_the_ball_at_a_run_stumbles():
    def tips(result):
        ticks = [_tick(n, 0.0, ball=(40.4 + 0.45 * min(n, 25), 30.0)) for n in range(60)]
        for n, t in enumerate(ticks):
            t["player_positions"] = {"team_a_9": [40.0 + 0.45 * min(n, 25), 30.0], "team_b_4": [52.6, 30.4]}
            t["ball_possession"] = "team_a" if n < 25 else "team_b"
        ticks[25]["actions"] = [{**_act("team_b_4", "Tackle"), "result": result}]
        return max(abs(v) for v in _played(ticks, 20, 40, "(t) => [40.4 + 0.45 * Math.min(t, 25), 30, 0]", "(f) => f.players.team_a_9.pose.tipAhead || 0"))
    assert tips("controlled") > 0.1 and tips("failed") == 0


def test_men_in_a_duel_do_not_jump_as_one():
    tops = set()
    for tick in range(20, 26):
        ticks = [_tick(n, 40.0, ball=(40.2, 30.0)) for n in range(45)]
        for t in ticks:
            t["player_positions"] = {"team_a_9": [40.0, 30.0], "team_b_4": [40.9, 30.0]}
        ticks[tick]["actions"] = [_act("team_a_9", "Clear", header=True, contact_height=2.4)]
        lifts = _played(ticks, 8, 40, "() => [40.2, 30, 2.3]", "(f) => [f.players.team_a_9.pose.lift, f.players.team_b_4.pose.lift]")
        first, second = (max(range(len(lifts)), key=lambda n: lifts[n][k]) for k in (0, 1))
        assert max(f[1] for f in lifts) < max(f[0] for f in lifts)
        tops.add(second - first)
    assert len(tops) > 2


def test_a_man_tackled_and_pushed_at_once_is_still_drawn():
    """Two reasons to stumble in the same moment: the second one had no direction, and everybody vanished."""
    ticks = [_tick(n, 0.0, ball=(40.4 + 0.45 * min(n, 25), 30.0)) for n in range(60)]
    for n, t in enumerate(ticks):
        t["player_positions"] = {"team_a_9": [40.0 + 0.45 * min(n, 25), 30.0], "team_b_4": [52.6, 30.4]}
    ticks[25]["actions"] = [{**_act("team_b_4", "Tackle"), "result": "ok"}]
    ticks[26]["actions"] = [_act("team_a_9", "Move", knocked="stumble", knocked_by="team_b_4")]
    seen = _played(ticks, 15, 45, "(t) => [40.4 + 0.45 * Math.min(t, 25), 30, 0]", "(f) => [...f.ball, f.players.team_a_9.x, f.players.team_a_9.pose.arms[0].up]")
    assert all(v is not None for f in seen for v in f)


def _dribble(speed, every=4, beside=0.15, n=70):
    """A real ball: he runs at `speed` metres a second and plays it on every few ticks, it rolls in between."""
    ticks, ball, pace = [], 40.45, speed
    for k in range(n):
        x = 40.0 + speed / 10 * k
        if k % every == 0:
            pace = speed + (0.35 + 0.05 * speed - (ball - x)) / (every / 10) + 0.4
        ticks.append(_tick(k, 0.0, ball=(ball, 30.0 + beside)))
        ticks[-1]["player_positions"] = {"team_a_9": [x, 30.0], "team_b_4": [90.0, 30.0]}
        ticks[-1]["ball_possession"] = "team_a"
        ball += pace / 10
        pace -= 0.08
    return ticks


BOOTS = """(f, bone) => ["L", "R"].map((s, i) => { const y = i ? 0.095 : -0.095; return Math.min(...[0, 0.05, 0.1, 0.15].map((x) => { const at = bone("team_a_9", x < 0.1 ? "foot" + s : "toe" + s, [x, y, 0.05]);
    return Math.hypot(at[0] - f.ball[0], at[1] - f.ball[1], at[2] - f.ball[2] - 0.11); })); })"""


@pytest.mark.parametrize("speed", [1.5, 3.5, 6.0])
def test_a_real_ball_is_drawn_where_it_is_and_his_foot_comes_to_it(speed):
    ticks = _dribble(speed)
    ball = "(t) => { const T = %s, i = Math.floor(t), u = t - i; return [T[i] + (T[i + 1] - T[i]) * u, 30.15, 0]; }" % json.dumps([t["ball_position"][0] for t in ticks])
    seen = _played(ticks, 4, 60, ball, "(f, bone) => [...f.ball, ...(%s)(f, bone)]" % BOOTS, step=1 / 6)
    for n, (x, y, z, left, right) in enumerate(seen):
        t = 4 + n / 6
        i = int(t + 1e-9)
        there = ticks[i]["ball_position"][0] + (ticks[i + 1]["ball_position"][0] - ticks[i]["ball_position"][0]) * (t - i)
        assert abs(x - there) < 1e-4 and y == 30.15 and z == 0
    touches = [min(min(f[3:]) for f in seen[n - 1:n + 2]) for n in range(6 * 12, len(seen) - 1, 6 * 4)]
    assert max(touches) < 0.30, "metres from the middle of the ball, which has a radius of 0.11, to the middle of the boot"


def test_which_recordings_have_a_real_ball():
    ticks = _dribble(3.0)
    old = [{**t, "ball_position": t["player_positions"]["team_a_9"]} for t in ticks]
    context = quickjs.Context()
    context.eval("var window = {};" + SOURCE + ";var motion = window.Motion3D.create({tallOf: () => 1.8});")
    assert [context.eval(f"motion.real({json.dumps(part)})") for part in (ticks, old, ticks[:3], [{**t, "ball_possession": None} for t in ticks])] == [True, False, True, False]


def test_a_real_ball_bounces_off_the_grass():
    """Between two ticks it comes down to the ground and up again, and does not turn round in the air."""
    height, up, ticks = 1.0, 0.0, _alone([0.0] * 30)
    for t in ticks:
        t["ball_position"], t["ball_height"] = [70.0, 30.0], round(height, 4)
        for _ in range(100):
            up -= 9.8 / 1000
            height += up / 1000
            if height < 0:
                height, up = -height, -0.8 * up
    for n, t in enumerate(ticks):
        t["player_positions"]["team_b_4"], t["ball_possession"] = [70.5, 30.0], "team_b" if n > 26 else None
    drawn = _played(ticks, 2, 14, "(t) => [70, 30, 9]", "(f) => f.ball[2]", step=1 / 12)
    assert min(drawn) < 0.06 and max(drawn) < 1.0
    # It turns round on the ground, and only there.
    turns = [b for a, b, c in zip(drawn, drawn[1:], drawn[2:]) if b < a and b < c]
    assert turns and max(turns) < 0.12


def test_the_thrower_has_the_ball_in_his_hands_until_he_throws():
    """He is given possession a moment before: that is no touch with the foot, and his arms stay up."""
    ticks = _alone([0.0] * 60)
    for n, t in enumerate(ticks):
        t["player_positions"] = {"team_a_9": [60.0, 0.0], "team_b_4": [66.0, 8.0]}
        t["ball_position"] = [61.0, -1.0] if n < 36 else [60.0, 0.0] if n <= 40 else [60.0 + 0.6 * (n - 40), 0.9 * (n - 40)]
        t["ball_height"] = max(0.0, 2.0 + 0.1 * (n - 40) - 0.05 * (n - 40) ** 2) if n >= 40 else 0.0
        t["ball_possession"] = "team_a" if 36 <= n <= 40 else None
    ticks[12]["actions"] = [_act("system", "Hold", restart_type="throw_in", kicker_id="team_a_9", restart_spot=[60.0, 0.0], restart_team="team_a")]
    ticks[40]["actions"] = [_act("team_a_9", "Pass", landing_pos=[66.0, 9.0])]
    rest = [{**t, "tick": 60 + n, "actions": []} for n, t in enumerate(_dribble(3.0, n=30))]
    hands = _played(ticks + rest, 30, 39.9, "() => [60, 0, 0]", "(f, bone) => Math.max(...['handL', 'handR'].map((b, i) => { const h = bone('team_a_9', b, [0.02, i ? 0.185 : -0.185, 0.82]); return Math.hypot(h[0] - f.ball[0], h[1] - f.ball[1], h[2] - f.ball[2] - 0.11); }))")
    assert max(hands[4 * 6:]) < 0.35


def test_who_waits_over_a_placed_ball_stands_behind_it_and_runs_up():
    ticks = _alone([0.0] * 80)
    for n, t in enumerate(ticks):
        t["player_positions"] = {"team_a_9": [min(50.0, 44.0 + 0.3 * n), 30.0], "team_b_4": [80.0, 30.0]}
        t["ball_position"] = [50.0 + 2.0 * max(0, n - 60), 30.0]
        t["ball_possession"] = "team_a" if 20 <= n <= 60 else None
    ticks[60]["actions"] = [_act("team_a_9", "Pass", landing_pos=[78.0, 30.0])]
    # Elsewhere in the match he has the ball in front of him: that tells what kind of recording it is.
    rest = [{**t, "tick": 80 + n, "actions": []} for n, t in enumerate(_dribble(3.0, n=90))]
    ball = "(t) => [50 + 2 * Math.max(0, t - 60), 30, 0]"
    seen = _played(ticks + rest, 24, 62, ball, "(f) => [f.players.team_a_9.x, f.players.team_a_9.y, f.ball[0]]")
    at = lambda t: math.dist(seen[4 * (t - 24)][:2], (50.0, 30.0))
    assert 0.3 < at(34) < 0.55 and at(50) > 1.5 and at(60) < 0.6
    assert seen[4 * (34 - 24)][2] == 50.0


@pytest.mark.parametrize("jump", [0, 61])
def test_a_ball_above_his_shoulders_is_taken_down_with_the_head(jump):
    """The engine tells how high he took it. The numbers of the ticks jump at half-time: that changes nothing."""
    ticks = _alone([0.0] * 50)
    for n, t in enumerate(ticks):
        after = n - 30
        t["player_positions"] = {"team_a_9": [60.0, 30.0], "team_b_4": [90.0, 30.0]}
        t["ball_position"] = [60.2 - 1.1 * min(0, after) if after < 0 else 60.2 + 0.04 * min(after, 8), 30.1]
        t["ball_height"] = 2.05 - 0.35 * after - 0.05 * after ** 2 if after < 0 else max(0.0, 2.05 - 0.05 * after - 0.05 * after ** 2)
        t["ball_possession"] = "team_a" if after >= 0 else None
        t["tick"] = n + (jump if n >= 5 else 0)
    ticks[30]["actions"] = [_act("team_a_9", "Move", ball_pickup="success", contact_height=2.05)]
    rest = [{**t, "tick": 50 + jump + n, "actions": []} for n, t in enumerate(_dribble(3.0, n=90))]
    ball = "(t) => { const T = %s, i = Math.floor(t), u = t - i; return [0, 1, 2].map((k) => T[i][k] + (T[i + 1][k] - T[i][k]) * u); }" % json.dumps([[*t["ball_position"], t["ball_height"]] for t in ticks])
    seen = _played(ticks + rest, 20, 40, ball, """(f, bone) => { const brow = bone('team_a_9', 'head', [0.09, 0, 1.69]), b = f.ball;
        return [Math.hypot(brow[0] - b[0], brow[1] - b[1], brow[2] - b[2] - 0.11), f.players.team_a_9.pose.lift]; }""", step=1 / 6)
    assert min(gap for gap, _ in seen[57:66]) < 0.24, "metres from his forehead to the middle of the ball, which has a radius of 0.11"
    assert 0.1 < max(lift for _, lift in seen) < 0.6


def test_men_with_nothing_to_do_do_not_stand_alike():
    """Hands on the hips, folded arms, hanging: every man has his own ways, keeps them a while, and none near the ball."""
    arms = "(f) => Object.values(f.players).map((p) => p.pose.arms.flatMap((a) => [a.up, a.elbow, a.out || 0, a.inward || 0]))"
    apart = lambda a, b: max(abs(x - y) for x, y in zip(a, b))
    def seen(ball):
        ticks = _alone([0.0] * 400)
        for t in ticks:
            t["player_positions"], t["ball_position"] = {f"team_a_{n}": [20.0 + 5 * n, 20.0] for n in range(1, 11)}, list(ball)
        return _played(ticks, 100, 390, f"() => [{ball[0]}, {ball[1]}, 0]", arms, step=5)
    men = list(zip(*seen((95.0, 60.0))))
    alike = sum(apart(a[20], b[20]) < 0.15 for n, a in enumerate(men) for b in men[:n])
    assert alike <= 20, "pairs of 45"
    assert sum(max(apart(way[0], w) for w in way) > 0.5 for way in men) >= 5, "nobody stands the same way for half a minute"


def test_the_ball_for_a_throw_in_comes_from_a_ball_boy():
    """In the recording it is out by the boards in one tick and at his feet in the next. The old one stays where it is."""
    ticks = _alone([0.0] * 60)
    for n, t in enumerate(ticks):
        t["player_positions"] = {"team_a_9": [60.0, 0.5], "team_b_4": [66.0, 8.0]}
        t["ball_position"] = [64.0, -3.5] if n < 20 else [60.0, 0.5] if n <= 45 else [60.0 + 0.6 * (n - 45), 0.5 + 0.9 * (n - 45)]
        t["ball_height"] = max(0.0, 2.0 + 0.1 * (n - 45) - 0.05 * (n - 45) ** 2) if n >= 45 else 0.0
        t["ball_possession"] = "team_a" if 20 <= n <= 45 else None
    ticks[5]["actions"] = [_act("system", "Hold", restart_type="throw_in", kicker_id="team_a_9", restart_spot=[60.0, 0.5], restart_team="team_a")]
    ticks[45]["actions"] = [_act("team_a_9", "Pass", landing_pos=[66.0, 9.0])]
    rest = [{**t, "tick": 60 + n, "actions": []} for n, t in enumerate(_dribble(3.0, n=90))]
    ball = "(t) => { const T = %s; return T[Math.round(t)]; }" % json.dumps([[*t["ball_position"], t["ball_height"]] for t in ticks])
    seen = _played(ticks + rest, 6, 45.4, ball, """(f, bone) => [f.ball, f.spare || null, f.players.team_a_9.pose.heading, ["footL", "footR"].map((b, i) => bone("team_a_9", b, [0, i ? 0.095 : -0.095, 0.0])[2])]""", step=1 / 6)
    first = next(n for n, f in enumerate(seen) if f[1])
    assert seen[first][0][1] < -3.0, "from in front of the boards"
    assert max(math.dist(a[0], b[0]) for a, b in zip(seen[first:], seen[first + 1:])) < 0.35, "metres in a sixtieth of a second"
    assert all(f[1] == [64.0, -3.5, 0.0] for f in seen[first:])
    held = [f for n, f in enumerate(seen) if 6 + n / 6 > 24 and 6 + n / 6 < 45]
    assert min(f[0][2] for f in held) > 0.8, "in his hands and not on the grass"
    assert max(f[0][2] for f in held) > 1.9 and max(min(f[3]) for f in held) < 0.05, "over his head, and he stays on the ground"


def test_the_ball_boys_sit_where_the_ball_comes_from():
    motion, scene = SOURCE, FIGURE
    assert "7 + 13 * n" in motion and "5.2 * Math.max(0.6, Math.min(1, long / 90)) - 1)" in motion
    assert "let a = 7, n = which + 40; a <= Math.max(7, side.long - 1); a += 13" in scene and "const m = 5.2 * Math.max(0.6, k);" in scene and "k = Math.min(1, W / 90)" in scene


@pytest.mark.parametrize("speed", [3.5, 7.0])
def test_the_foot_that_played_the_ball_stands_where_it_lands(speed):
    """It is not drawn back over the grass, nor under it, to where it would be without the ball."""
    ticks = _dribble(speed, every=5)
    ball = "(t) => { const T = %s, i = Math.floor(t), u = t - i; return [T[i] + (T[i + 1] - T[i]) * u, 30.15, 0]; }" % json.dumps([t["ball_position"][0] for t in ticks])
    seen = _played(ticks, 10, 60, ball, """(f, bone) => ["L", "R"].map((s, i) => [["foot", -0.05], ["toe", 0.11]].map(([b, x]) => bone("team_a_9", b + s, [x, i ? 0.095 : -0.095, 0.004])))""", step=1 / 6)
    slides, low = [], 0.0
    for one, two in zip(seen, seen[1:]):
        for a, b in zip(one, two):
            k = 0 if b[0][2] < b[1][2] else 1
            low = min(low, b[k][2])
            if a[k][2] < 0.02 and b[k][2] < 0.02:
                slides.append(math.dist(a[k][:2], b[k][:2]) * 60)
    slides.sort()
    assert low > -0.04, "metres under the grass"
    assert slides[int(0.8 * len(slides))] < 0.9, "metres a second"


def test_who_walks_at_another_ones_shoulder_has_a_hand_on_him():
    ticks = _dribble(1.0, n=70)
    for t in ticks:
        x = t["player_positions"]["team_a_9"][0]
        t["player_positions"]["team_b_4"] = [x - 0.5, 29.65]
    ball = "(t) => { const T = %s, i = Math.floor(t), u = t - i; return [T[i] + (T[i + 1] - T[i]) * u, 30.15, 0]; }" % json.dumps([t["ball_position"][0] for t in ticks])
    gaps = _played(ticks, 30, 60, ball, """(f, bone) => { const o = bone("team_a_9", "chest", [0, 0, 1.15]);
        return Math.min(...["L", "R"].map((s, i) => { const h = bone("team_b_4", "hand" + s, [0.02, i ? 0.185 : -0.185, 0.82]); return Math.hypot(h[0] - o[0], h[1] - o[1], h[2] - o[2]); })); }""")
    gaps.sort()
    assert gaps[len(gaps) // 2] < 0.30, "metres from his hand to the middle of the other one's trunk"


def test_after_the_whistle_the_ball_is_passed_back_with_the_foot():
    ticks = _alone([0.0] * 60)
    for n, t in enumerate(ticks):
        t["player_positions"] = {"team_a_9": [60.0, 30.0], "team_b_4": [80.0, 30.0]}
        t["ball_position"] = [60.45 + 0.7 * max(0, n - 30), 30.1]
    ticks[30]["actions"] = [_act("team_a_9", "Move", brings_the_ball=True, part="foot")]
    rest = [{**t, "tick": 60 + n, "actions": []} for n, t in enumerate(_dribble(3.0, n=90))]
    ball = "(t) => [60.45 + 0.7 * Math.max(0, t - 30), 30.1, 0]"
    seen = _played(ticks + rest, 15, 30.1, ball, "(f, bone) => Math.min(...(%s)(f, bone))" % BOOTS, step=1 / 6)
    assert seen[-1] < 0.2 and seen[30] > 0.25, "metres from the boot to the middle of the ball"


def test_the_offender_faces_the_referee_and_the_card_waits_until_he_has_got_there():
    ticks = _alone([0.0] * 90)
    for n, t in enumerate(ticks):
        t["player_positions"] = {"team_a_9": [60.0, 30.0], "team_b_4": [61.0, 40.0], "official_0": [80.0 - min(16.0, 0.4 * max(0, n - 10)), 30.0]}
        t["ball_possession"] = None
    ticks[10]["actions"] = [_act("system", "Hold", foul=True, offender_id="team_a_9", victim="team_b_4", restart_type="free_kick_foul", restart_team="team_b", restart_spot=[61.0, 40.0])]
    ticks[30]["actions"] = [_act("system", "Hold", cards=[{"player": "team_a_9", "card": "yellow", "sent_off": False, "on": "team_b_4"}])]
    seen = _played(ticks, 5, 80, FAR, "(f) => [f.players.official_0.pose.card || 0, f.players.team_a_9.pose.heading, Math.max(...f.players.team_a_9.pose.arms.map((a) => a.out))]")
    shown = [5 + n / 4 for n, f in enumerate(seen) if f[0]]
    assert shown and shown[0] > 44, "he comes to a stop in tick 50"
    assert max(f[2] for f in seen[60:]) > 0.4, "arms wide"
    assert abs(math.remainder(seen[4 * 50][1], 2 * math.pi)) < 0.5


def test_a_long_dive_starts_earlier_than_a_short_one():
    def starts(aside):
        ticks = [_tick(n, 60.0, ball=(80.0 + 1.8 * n, 34.0 + aside * n / 11)) for n in range(12)]
        for n in range(12, 60):
            ticks.append(_tick(n, 60.0, ball=(99.0, 34.0 + aside)))
        for t in ticks:
            t["player_positions"] = {"team_a_9": [80.0, 34.0], "team_b_0": [99.3, 34.0]}
            t["ball_possession"] = None if t["tick"] < 11 else "team_b"
        ticks[0]["actions"] = [_act("team_a_9", "Shoot")]
        ticks[11]["actions"] = [_act("team_b_0", "Move", goalkeeper_save="success", in_hands=True)]
        rest = [{**t, "tick": 60 + n, "actions": []} for n, t in enumerate(_dribble(3.0, n=120))]
        ball = "(t) => { const n = Math.min(t, 11); return [80 + 1.8 * n, 34 + %f * n / 11, 0]; }" % aside
        seen = _played(ticks + rest, 1, 14, ball, "(f) => Math.abs(f.players.team_b_0.pose.tipSide || 0)", step=1 / 6)
        return next(1 + n / 6 for n, tip in enumerate(seen) if tip > 0.1)
    assert starts(2.6) < starts(1.4) - 0.5


def test_what_the_viewer_stages_at_a_substitution_is_acted():
    """One claps on his way off, one waits with small hops, the fourth official holds up his board and faces the pitch."""
    ticks = _alone([0.0] * 80)
    for t in ticks:
        t["player_positions"] = {"team_a_9~team_a_9": [50.0, 10.0], "team_a_9": [52.0, -0.7], "official_3": [50.0, -1.2]}
    ticks[10]["actions"] = [_act("system", "Hold", stage=[
        {"pid": "team_a_9~team_a_9", "kind": "clap", "tick": 15, "to": 14}, {"pid": "team_a_9", "kind": "warm", "tick": 15, "to": 26},
        {"pid": "official_3", "kind": "board", "tick": 15, "to": 50, "way": math.pi / 2}])]
    seen = _played(ticks, 5, 60, FAR, "(f) => { const [a, b, c] = ['team_a_9~team_a_9', 'team_a_9', 'official_3'].map((p) => f.players[p].pose); return [Math.min(...a.arms.map((x) => x.up)), b.lift, c.board || 0, c.heading, a.arms[0].out]; }")
    then = [f for n, f in enumerate(seen) if 16 < 5 + n / 4 < 24]
    assert min(f[0] for f in then) > 2.0 and max(f[4] for f in then) - min(f[4] for f in then) > 0.2, "over his head, and they meet"
    assert max(f[1] for f in then) > 0.08 and min(f[1] for f in then) < 0.03
    assert seen[4 * 25][2] > 0.9 and abs(math.remainder(seen[4 * 25][3] - math.pi / 2, 2 * math.pi)) < 0.4
    assert seen[-1][2] < 0.95 or seen[0][2] == 0


def _passes_the_post(out):
    """A shot from 20 m that crosses the goal line in tick 28, `out` metres beside the right-hand post; the keeper stands in the middle."""
    ticks = [{**_tick(n, 85.0), "player_positions": {"team_a_9": [85.0, 34.0], "team_b_4": [80.0, 20.0], "team_b_0": [102.0, 34.0]}} for n in range(60)]
    for n in range(60):
        there = max(0, min(8, n - 20)) / 8
        ticks[n].update(ball_position=[85.0 + 20.0 * there, 34.0 + (3.66 + out) * there], ball_height=0.5 * there)
    ticks[20]["actions"] = [_act("team_a_9", "Shoot")]
    ticks[28]["actions"] = [_act("system", "Hold", out_of_bounds=True, position=[105.0, 37.66 + out], restart_type="goal_kick")]
    return [frame["players"]["team_b_0"]["pose"] for frame in _frames(ticks, [27, 29])]


def test_the_keeper_also_goes_for_a_shot_that_just_misses():
    """He cannot know that it goes wide (#439). For one that is far off he stays on his feet."""
    assert max(pose["low"] for pose in _passes_the_post(0.4)) > 0.8
    assert max(pose["low"] for pose in _passes_the_post(6.0)) < 0.2


def test_who_stops_does_not_turn_his_back_on_where_he_was_going():
    """Some clips of a stop end in a half turn: they are for those who go back."""
    stop = [0.7 - 0.065 * max(0, min(10.7, n - 29)) for n in range(60)]
    poses = _played(_alone(stop), 25, 45, FAR, "(f) => { const p = f.players.team_a_9.pose; return [p.clip, p.heading]; }")
    assert any("decel" in clip for clip, _ in poses), "one of the recorded stops is played"
    assert max(abs(heading) for _, heading in poses) < 0.5


def test_he_covers_in_a_clip_what_the_recording_has_him_cover():
    """At a run with sharp turns to and fro: the foot that stands does so although no clip is quite as fast."""
    ticks = []
    for n in range(100):
        t = _tick(n, 30.5 + 0.5 * n, ball=(90.0, 30.0))
        t["player_positions"] = {"team_a_9": [30.5 + 0.5 * n, 30.0 + 0.3 * abs(n % 24 - 12)]}
        ticks.append(t)
    feet = _played(ticks, 11, 90, "() => [90, 30, 0]", """(f, bone) => { const p = f.players.team_a_9.pose;
        return ["L", "R"].map((s, i) => [p.on[i], ...bone("team_a_9", "toe" + s, [0.02, s === "L" ? -0.095 : 0.095, 0.01])]); }""")
    slides = sorted(math.dist(a[1:3], b[1:3]) * 40 for one, two in zip(feet, feet[1:]) for a, b in zip(one, two) if a[0] and b[0] and a[3] < 0.03 and b[3] < 0.03)
    assert len(slides) > 30 and slides[int(0.9 * len(slides))] < 1.5


def _struck(way, before, action="Shoot"):
    """A man shoots in tick 60 from where the ball lies or rolls: `way(n)` is where he is, `before(n)` where the ball is until then."""
    ticks = _alone([0.0] * 80)
    for n, t in enumerate(ticks):
        t["player_positions"] = {"team_a_9": [way(n), 30.0], "team_b_4": [95.0, 30.0]}
        t["ball_position"] = [before(min(n, 60)) + 2.2 * max(0, min(n, 71) - 60), 30.0]
        t["ball_possession"] = "team_a" if 20 <= n <= 60 else None
    ticks[60]["actions"] = [_act("team_a_9", action)]
    rest = [{**t, "tick": 80 + n, "actions": []} for n, t in enumerate(_dribble(3.0, n=90))]
    ball = "(t) => { const T = %s; const i = Math.min(T.length - 2, Math.floor(t)); return [T[i] + (T[i + 1] - T[i]) * (t - i), 30, 0]; }" % json.dumps([t["ball_position"][0] for t in ticks])
    return _played(ticks + rest, 24, 72, ball, """(f, bone) => { const p = f.players.team_a_9.pose;
        return { on: p.on, ball: f.ball, feet: ["L", "R"].map((s, i) => bone("team_a_9", "foot" + s, [0.1, i ? 0.095 : -0.095, 0.01])) }; }""")


@pytest.mark.parametrize("runs", [True, False])
def test_at_a_shot_he_stands_beside_the_ball_and_the_leg_swings_up(runs):
    """With the ball at his feet at 4 m/s, and at a free kick."""
    seen = _struck(*((lambda n: 79.6 + 0.4 * (n - 60), lambda n: 80.0 + 0.4 * (n - 60)) if runs else (lambda n: min(80.0, 74.0 + 0.3 * n), lambda n: 80.0)))
    hit = 4 * (60 - 24)
    kicks = max((0, 1), key=lambda i: max(f["feet"][i][2] for f in seen[hit:hit + 20]))
    stands = [f["feet"][1 - kicks] for f in seen]
    assert max(f["feet"][kicks][2] for f in seen[hit:hit + 20]) > 0.75, "as high as his hips or higher"
    assert abs(stands[hit][0] - 80.0) < 0.35 and 0.2 < abs(stands[hit][1] - 30.0) < 0.5
    assert seen[hit]["on"][1 - kicks] and stands[hit][2] < 0.04
    assert math.dist(stands[hit - 3][:2], stands[hit + 3][:2]) < 0.05, "and that foot stays where it is"


def _with_the_ball(action=None, goes=0.0, **details):
    """A ball rolls to a man who runs towards it at 4 m/s; he takes it in tick 40, and plays it `goes` radians off his way in tick 46 if `action` says so."""
    ticks, far = _dribble(3.0, n=90), 200
    for n in range(80):
        t = _tick(far + n, 40.0 + 0.4 * n)
        ahead = 40.0 + 0.4 * n + 0.5
        ball = [ahead + 0.9 * max(0, 40 - n), 30.0] if n <= 46 else [58.9 + 1.5 * (n - 46) * math.cos(goes), 30.0 + 1.5 * (n - 46) * math.sin(goes)] if action else [ahead, 30.0]
        t.update(player_positions={"team_a_9": [40.0 + 0.4 * n, 30.0]}, ball_position=ball, ball_height=0.0, ball_possession="team_a" if 40 <= n and (n < 46 or not action) else None)
        ticks.append(t)
    if action:
        ticks[90 + 46]["actions"] = [_act("team_a_9", action, landing_pos=[58.9 + 15 * math.cos(goes), 30.0 + 15 * math.sin(goes)], **details)]
    ball = "(t) => { const T = %s; const i = Math.min(T.length - 2, Math.floor(t)), u = t - i; return [T[i][0] + (T[i + 1][0] - T[i][0]) * u, T[i][1] + (T[i + 1][1] - T[i][1]) * u, 0]; }" % json.dumps([t["ball_position"] for t in ticks])
    return _played(ticks, 90 + 25, 90 + 56, ball, """(f, bone) => { const p = f.players.team_a_9;
        const gap = (s, y) => { const c = [f.ball[0], f.ball[1], f.ball[2] + 0.11], a = bone("team_a_9", "foot" + s, [-0.05, y, 0.05]), b = bone("team_a_9", "toe" + s, [0.16, y, 0.035]), d = b.map((v, k) => v - a[k]);
          const u = Math.max(0, Math.min(1, d.reduce((m, v, k) => m + v * (c[k] - a[k]), 0) / d.reduce((m, v) => m + v * v, 0))); return Math.hypot(...a.map((v, k) => v + u * d[k] - c[k])) - 0.15; };
        return { clip: p.pose.clip, at: [p.x, p.y], gap: Math.min(gap("L", -0.095), gap("R", 0.095)) }; }""")


@pytest.mark.parametrize("goes", [0.3, -1.4])
def test_a_pass_on_the_run_is_recorded_movement_with_the_boot_at_the_ball(goes):
    seen = _with_the_ball("Pass", goes)
    hit = 4 * (46 - 25)
    assert seen[hit]["clip"].startswith("pass/"), seen[hit]["clip"]
    assert abs(seen[hit]["gap"]) < 0.06


def test_he_takes_a_ball_on_the_run_with_recorded_movement():
    seen = _with_the_ball()
    take = 4 * (40 - 25)
    assert seen[take - 1]["clip"].startswith("trap/"), seen[take - 1]["clip"]
    assert min(abs(f["gap"]) for f in seen[take - 4:take + 2]) < 0.06


def test_nobody_is_put_to_the_ball_from_one_picture_to_the_next():
    """What his leg is too short for he makes up for with a step, and a step takes time."""
    seen = [f["at"] for f in _with_the_ball("Pass", 2.4)]
    sudden = [math.hypot(*(40 * (c[k] - 2 * b[k] + a[k]) for k in (0, 1))) for a, b, c in zip(seen, seen[1:], seen[2:])]
    assert max(sudden) < 3.0, "metres a second from one picture to the next"


def _walkers(speed, ball, owner, n=400, lines=range(1, 11)):
    ticks = _alone([0.0] * n)
    for k, t in enumerate(ticks):
        t["player_positions"] = {f"team_a_{i}": [25.0 + speed / 10 * k, 4.0 * i] for i in lines}
        t["ball_position"], t["ball_possession"] = list(ball), owner
    return ticks


def test_who_walks_turns_to_the_ball_now_and_then_and_not_all_at_once():
    look = """(f) => Object.values(f.players).map((p) => Math.abs(p.pose.heading))"""
    seen = _played(_walkers(1.3, (50.0, 66.0), "team_a"), 60, 380, "() => [50, 66, 0]", look, step=2)
    turned = [[h > 0.7 for h in f] for f in seen]
    share = sum(map(sum, turned)) / len(turned) / 10
    assert 0.25 < share < 0.85
    assert sum(1 for f in turned if sum(f) in (0, 10)) < 0.1 * len(turned), "not in step with each other"


def test_the_nearer_the_ball_the_more_a_defender_is_on_his_guard():
    def hips(away):
        ticks = _alone([0.0] * 90)
        for t in ticks:
            t["player_positions"] = {"team_a_0": [5.0, 34.0], "team_a_9": [40.0, 34.0], "team_b_9": [40.5 + away, 34.0]}
            t["ball_position"], t["ball_possession"] = [40.0 + away, 34.0], "team_b"
        return _mean(_played(ticks, 50, 80, f"() => [{40 + away}, 34, 0]", "(f) => ({ hip: f.players.team_a_9.pose.hip })"), "hip")
    near, middle, far = hips(4.0), hips(17.0), hips(45.0)
    assert near < middle - 0.02 and middle < far - 0.02


def test_nobody_who_stands_has_both_arms_alike():
    look = "(f) => Object.values(f.players).map((p) => p.pose.arms.map((a) => [a.up, a.elbow, a.out]))"
    men = _played(_walkers(0.0, (95.0, 60.0), None), 100, 101, "() => [95, 60, 0]", look)[0]
    assert sum(max(abs(a - b) for a, b in zip(*arms)) > 0.05 for arms in men) >= 7
