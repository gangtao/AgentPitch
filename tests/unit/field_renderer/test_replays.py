"""Goals and big chances are shown again from another place (static/broadcast.js, pitch3d.js, app.js)."""
import json
import math
import re
from pathlib import Path

import pytest

STATIC, VIEWER = Path("src/api/http_server/static"), Path("tools/match-viewer.html")
APP = (STATIC / "app.js").read_text(encoding="utf-8")


def _run(expression, *parts):
    quickjs = pytest.importorskip("quickjs")
    context = quickjs.Context()
    context.eval("var window = globalThis;" + "\n".join(parts))
    return json.loads(context.eval(f"JSON.stringify({expression})"))


def _script(name):
    return (STATIC / name).read_text(encoding="utf-8")


def _match(events, last=400, jumps=()):
    """The ball moves half a metre in every tick towards the goal on the right; at `jumps` it is put somewhere else."""
    ticks, x = [], 30.0
    for n in range(last):
        x = 40.0 if n in jumps else min(106.0, x + 0.5)
        ticks.append({"tick": n, "ball_position": [x, 30], "actions": events.get(n, [])})
    return ticks


def _act(action="Hold", **details):
    return {"player_id": "team_a_9", "team": "team_a", "action": action, "result": "ok", "details": details}


SHOT, GOAL, SAVE, POST = [_act("Shoot", xg=0.2)], [_act(goal_scored="team_a")], [_act(goalkeeper_save="success")], [_act(goal_frame="post")]
PARRY, CORNER = [_act(goalkeeper_save="blocked")], [_act(out_of_bounds=True, restart_type="corner_kick")]


def _replays(ticks):
    return _run(f"Broadcast.replaysOf({json.dumps(ticks)}, 105)", _script("broadcast.js"))


def test_a_goal_is_shown_after_the_celebration_with_what_led_to_it():
    (goal,) = _replays(_match({100: SHOT, 108: GOAL}, jumps=[139]))
    assert (goal["kind"], goal["tick"], goal["shot"], goal["show"], goal["side"]) == ("goal", 108, 100, 138, 1), "before the ball is back in the middle"
    assert 30 <= goal["to"] - goal["from"] <= 60 and goal["from"] < 100 and goal["to"] > 108


def test_a_replay_does_not_begin_before_the_restart():
    assert _replays(_match({100: SHOT, 108: GOAL}, jumps=[90]))[0]["from"] == 90
    assert _replays(_match({100: SHOT, 108: GOAL}, jumps=[98])) == [], "nothing to see before the shot"


def test_a_chance_waits_until_play_has_stopped():
    assert [r["show"] for r in _replays(_match({100: SHOT, 106: SAVE}))] == [120], "the goalkeeper has the ball"
    assert [r["show"] for r in _replays(_match({100: SHOT, 106: PARRY, 116: CORNER}))] == [130]
    assert [r["kind"] for r in _replays(_match({100: SHOT, 106: POST, 116: CORNER}))] == ["frame"]
    assert _replays(_match({100: SHOT, 106: PARRY})) == [], "play goes on"
    assert _replays(_match({100: [_act("Shoot", xg=0.02)], 106: SAVE})) == [], "from far away"


def test_it_is_not_too_much():
    found = _replays(_match({100: SHOT, 106: SAVE, 200: SHOT, 206: SAVE}))
    assert [r["tick"] for r in found] == [106]
    found = _replays(_match({100: SHOT, 106: SAVE, 150: SHOT, 158: GOAL}))
    assert [r["kind"] for r in found] == ["goal"], "the goal that follows says it all"


def test_it_gets_slow_for_the_shot():
    pace = [_run(f"Broadcast.replayPace({{shot: 100}}, {t})", _script("broadcast.js")) for t in (80, 94, 100, 110)]
    assert pace == sorted(pace, reverse=True) and pace[0] <= 1 and 0.3 <= pace[-1] < 0.5


# ── The camera ───────────────────────────────────────────────────────

STAGE = """var tr = (k) => k;
    const any = new Proxy(function () {}, { get: (_, k) => k === Symbol.toPrimitive ? () => 1 : any, apply: () => any, set: () => true });
    window.Scene3D = { create: () => any };"""


@pytest.mark.parametrize("size", [(960, 600), (1500, 800), (600, 700)])
@pytest.mark.parametrize("side", [0, 1])
@pytest.mark.parametrize("tick, where", [(100, (12, 30)), (101, (9, 40)), (101, (24, 20))])
def test_the_other_camera_sees_the_shot_and_the_goal(size, side, tick, where):
    w, h = size
    goal, x = 105 * side, (105 - where[0] if side else where[0])
    seen = _run(f"""(() => {{ const view = Pitch3D.create(), field = {{ width: 105, height: 68, goalWidth: 7.32, crossbar: 2.44 }};
        const at = [{x}, {where[1]}], angle = Pitch3D.angleOf({{ side: {side}, tick: {tick}, at }}, field), out = [];
        const show = (bx, by, time) => view.render(any, {w}, {h}, {{ field, players: [], trail: [], dt: 1 / 60, ball: {{ x: bx, y: by, z: 0.3 }}, time }});
        show(52, 34, 0);
        const usual = view.project(52, 34, 0);
        view.film(angle);
        for (let i = 0; i <= 40; i++) {{
          const k = Math.min(1, i / 20), bx = at[0] + ({goal} - at[0]) * k, by = at[1] + (35 - at[1]) * k;
          show(bx, by, 1 + i / 40);
          out.push(view.project(bx, by, 0.3));
        }}
        const posts = [30.4, 37.6].map((y) => view.project({goal}, y, 0));
        view.film(null); show(52, 34, 0);
        return {{ out, posts, eye: angle.eye, usual, after: view.project(52, 34, 0) }}; }})()""", STAGE, _script("pitch3d.js"))
    assert all(p and 0 < p[0] < w and 0 < p[1] < h for p in seen["out"]), "the ball is always in the picture"
    assert any(p and 0 < p[0] < w and 0 < p[1] < h for p in seen["posts"])
    assert seen["eye"][0] < -4 or seen["eye"][0] > 109 or seen["eye"][1] > 72, "outside the pitch, where the stand is left out"
    assert all(math.isclose(a, b, abs_tol=0.01) for a, b in zip(seen["usual"], seen["after"])), "then as before"


def test_the_camera_at_the_touchline_moves_away_from_a_man_in_front_of_it():
    seen = _run("""(() => { const field = { width: 105, height: 68 }, replay = { side: 1, tick: 101, at: [94, 30] }, free = Pitch3D.angleOf(replay, field).eye;
        const man = [free[0] + 0.12 * (94 - free[0]), free[1] + 0.12 * (30 - free[1])]; return { free, moved: Pitch3D.angleOf(replay, field, [man]).eye, far: Pitch3D.angleOf(replay, field, [[60, 10]]).eye }; })()""", STAGE, _script("pitch3d.js"))
    assert seen["far"] == seen["free"] and abs(seen["moved"][0] - seen["free"][0]) >= 3 and seen["moved"][1] == seen["free"][1]


# ── When ─────────────────────────────────────────────────────────────


def _function(name):
    return re.search(rf"^function {name}\(.*?^}}$", APP, flags=re.S | re.M).group(0)


def _due(calls, **state):
    state = {"on": True, "is3D": True, "speed": 1, "level": "all", **state}
    setup = f"""let _replays = [{{ kind: "save", tick: 50, show: 60 }}, {{ kind: "goal", tick: 100, show: 130 }}], _replayed = null;
        const _replaysOn = {json.dumps(state['on'])}, _view3D = {json.dumps(state['is3D'])}, playSpeed = {state['speed']}, _level = "{state['level']}", _pitch3D = {{ works: true }};"""
    return _run(f"[{', '.join(calls)}]", setup, _function("_replayDue"), "const due = (at, next) => { const r = _replayDue(at, next); if (r) _replayed = r; return r && r.kind; };")


def test_a_replay_comes_once_when_its_moment_is_reached():
    assert _due(["due(59, 60)", "due(60, 61)", "due(60, 61)", "due(61, 62)", "due(130, 131)"]) == [None, "save", None, None, "goal"]
    assert _due(["due(60, 61)", "due(40, 41)", "due(60, 61)"]) == ["save", None, "save"], "who goes back sees it again"


def test_parts_of_a_match_have_their_replays_before_the_next_part():
    """"Goals" and "key moments" end a part before the kick-off, so the tick itself is not played."""
    assert _due(["due(128, 700)"], level="goals") == ["goal"]
    assert _due(["due(60, 61)", "due(70, 700)"], level="goals") == [None, None]
    assert _due(["due(55, 90)"], level="key") == ["save"]


@pytest.mark.parametrize("state", [{"on": False}, {"is3D": False}, {"speed": 4}])
def test_no_replays_when_they_are_not_wanted(state):
    assert _due(["due(60, 61)", "due(130, 131)"], **state) == [None, None]


def test_a_match_that_is_still_played_has_none():
    assert "const again = _following ? null : _replayDue(" in APP


@pytest.mark.parametrize("source", [STATIC / "app.js", VIEWER])
def test_the_switch_is_remembered_in_both_viewers(source):
    js = source.read_text(encoding="utf-8")
    assert '"agentpitch.replays"' in js and "replaySwitch.hidden = !is3D" in js
    # Seeking, by whatever way, and any key or click end it.
    assert re.search(r"function seekToTick\(realTick\) \{\s+_endReplay\(\);", js)


def test_a_long_jump_back_finds_the_pitch_again():
    """From the end to the beginning of a match the camera looked at nothing: 0 times infinity is no number."""
    seen = _run("""(() => { const view = Pitch3D.create(), field = { width: 105, height: 68, goalWidth: 7.32, crossbar: 2.44 };
        const show = (x, time) => view.render(any, 960, 600, { field, players: [], trail: [], dt: 1 / 60, ball: { x, y: 34, z: 0 }, time });
        show(60, 1079); show(52, 0); show(52, 0.1); return view.project(52, 34, 0); })()""", STAGE, _script("pitch3d.js"))
    assert seen and 0 < seen[0] < 960 and 0 < seen[1] < 600
