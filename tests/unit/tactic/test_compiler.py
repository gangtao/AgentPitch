"""Descriptions become strategies: levels, conditions, own code and helpful errors (issue #293)."""
import math
import re
from pathlib import Path

import pytest
import yaml

from src.foundation.sandbox.python_sandbox import RestrictedPythonSandbox
from src.foundation.sandbox.status import ExecutionStatus
from src.tactic import TacticError, check_tactic, compile_tactic, read_tactic, write_tactic
from src.tactic.catalog import catalog, reference
from src.tactic.compiler import BASE
from src.tactic.presets import FORMATIONS, ROLES, STYLES
from src.tactic.settings import NUMBERS, PLAYER, TEAM
from tests.unit.tactic.wishes import wishes


def _plans(text: str) -> list[dict]:
    found = re.search(r"^PLANS = (\[.*?^\])$", compile_tactic(text), re.MULTILINE | re.DOTALL)
    return eval(found[1])  # noqa: S307 — numbers we have just written


def _player(text: str, place: str, formation: str = "4-3-3", plan: int = 0) -> dict:
    return _plans(f"formation: {formation}\n{text}")[plan]["players"][1 + list(FORMATIONS[formation]).index(place)]


def _usual(key: str):
    return NUMBERS[key][0]


def test_saying_nothing_is_the_base_tactic_with_the_usual_roles():
    source = compile_tactic("")
    start = source.index("# --- end of description ---")
    base = BASE.read_text(encoding="utf-8")
    assert source[start:] == base[base.index("# --- end of description ---"):]
    [plan] = _plans("")
    by_line = {numbers.pop("place"): numbers for numbers in plan["players"]}
    usual = {**{key: _usual(key) for key in NUMBERS}, "hub": {}, "to": {}, "target": None, "corner": None}
    assert by_line["GK"] == by_line["CB"] == usual
    assert by_line["ST"]["behind"] > usual["behind"], "a striker runs in behind without being told"


def test_the_usual_role_counts_less_than_anything_that_is_said():
    assert _player("", "LW") == _player("players: {LW: {role: inside_forward}}", "LW")
    assert _player("players: {LW: {role: wide_midfielder}}", "LW")["behind"] == _usual("behind")
    assert _player("team: {runs_in_behind: rarely}", "ST")["behind"] < _usual("behind"), "the team says no"
    more, less = (_player(f"players: {{ST: {{shooting: {x}}}}}", "ST")["shoot"] for x in ("more", "less"))
    assert more < _usual("shoot") < less, "his own setting replaces that of the role"


def test_the_base_tactic_on_disk_has_the_usual_numbers():
    """base.py can be read and played as it is."""
    text = BASE.read_text(encoding="utf-8")
    scope: dict = {}
    exec(text[:text.index("# --- end of description ---")], scope)
    assert scope["PLANS"] == [{"when": None, "players": [{**{key: _usual(key) for key in NUMBERS}, "hub": {}, "to": {}, "target": None, "corner": None}]}]


def test_each_level_counts_more_than_the_one_before():
    style = "style: high_press"
    assert _player(style, "DM")["press"] == 1.0
    assert _player(f"{style}\nteam: {{pressing: own_half}}", "DM")["press"] == 0.2
    role = f"{style}\nteam: {{pressing: own_half}}\nplayers: {{DM: {{role: ball_winner}}}}"
    assert _player(role, "DM")["press"] == pytest.approx(0.55)
    assert _player(role, "LCM")["press"] == 0.2
    own = role.replace("ball_winner", "ball_winner, pressing: less")
    assert _player(own, "DM")["press"] == 0.0
    assert _player(f"{own}\ntune: {{press: 0.5}}", "LCM")["press"] == 0.5


def test_the_order_in_the_file_does_not_matter():
    first = _player("team: {passing: much_more_direct, possession: keep_it, mentality: defensive}", "DM")
    assert first == _player("team: {mentality: defensive, possession: keep_it, passing: much_more_direct}", "DM")
    assert first["keep"] == 1.5


def test_a_group_counts_less_than_the_player_himself():
    text = "players: {midfielders: {shooting: less}, LCM: {shooting: more}}"
    assert _player(text, "LCM")["shoot"] < _usual("shoot") < _player(text, "DM")["shoot"]


def test_what_is_said_counts_more_than_mentality():
    text = "team: {mentality: very_attacking, defensive_line: much_deeper}"
    assert _player(text, "LCB")["line"] == 0.05
    assert _player(text, "LCB")["press"] > _usual("press")


def test_changes_hold_for_their_time_and_score():
    text = """formation: 4-3-3
team: {passing: shorter}
players: {ST: {role: poacher}}
changes:
  - when: {from_minute: 75, score: losing}
    team: {mentality: very_attacking}
    players: {ST: {shooting: less}}
"""
    first, late = _plans(text)
    assert (first["when"], late["when"]) == (None, (75, 999, -99, -1))
    st = 1 + list(FORMATIONS["4-3-3"]).index("ST")
    assert late["players"][st]["direct"] == first["players"][st]["direct"] == 0.25      # the rest stays
    assert late["players"][st]["shoot"] > first["players"][st]["shoot"]
    assert late["players"][st]["behind"] == 0.95 and late["players"][1]["commit"] > first["players"][1]["commit"]


def test_playmakers_and_favourite_receivers_become_places():
    dm = _player("playmakers: [DM, LCM]\nplayers: {DM: {look_for: [ST, LW]}}", "DM")
    order = ["GK", *FORMATIONS["4-3-3"]]
    assert dm["hub"] == {order.index("DM"): 1.0, order.index("LCM"): 0.5}
    assert set(dm["to"]) == {order.index("ST"), order.index("LW")}


def test_another_formation_without_the_ball_keeps_everybody_near_his_place():
    source = compile_tactic("formation: 4-3-3\nformation_without_ball: 4-5-1")
    slots = eval(re.search(r"^SLOTS = (.*)$", source, re.MULTILINE)[1])  # noqa: S307
    back = eval(re.search(r"^SLOTS_BACK = (.*)$", source, re.MULTILINE)[1])  # noqa: S307
    order = ["GK", *FORMATIONS["4-3-3"]]
    assert back[order.index("LW")][0] == back[order.index("RW")][0] == "WM"
    assert all((a[1] > 0) == (b[1] > 0) for a, b in zip(slots, back) if abs(a[1]) > 0.3)
    assert [s[0] for s in back[:5]] == [s[0] for s in slots[:5]]


@pytest.mark.parametrize("text, words", [
    ("formation: 4-3-4", ["formation", "did you mean '4-3-3'"]),
    ("team: {passing: shortr}", ["team → passing", "'shortr'", "'shorter'"]),
    ("team: {pasing: shorter}", ["unknown setting 'pasing'", "'passing'"]),
    ("teem: {}", ["unknown entry 'teem'", "'team'"]),
    ("players: {ST: {role: poacher}}", ["players → ST", "choose a `formation` first"]),
    ("formation: 4-3-3\nplayers: {AM: {role: poacher}}", ["unknown place 'AM'"]),
    ("formation: 4-3-3\nplayers: {LCB: {role: poacher}}", ["players → LCB", "'poacher' does not play here"]),
    ("formation: 4-3-3\nplayers: {DM: {mark: libero}}", ["shirt number"]),
    ("tune: {press: 3}", ["tune → press", "from 0.0 to 1.0"]),
    ("tune: {press: true}", ["tune → press"]),
    ("changes: [{team: {tempo: fast}}]", ["changes 1 → when", "from_minute"]),
    ("changes: [{when: {score: loosing}}]", ["did you mean 'losing'"]),
    ("code: |\n  def corner(g:\n    pass", ["code: line 1"]),
    ("code: |\n  def korner(g):\n    return None", ["none of the hooks"]),
    ("code: |\n  def decide(a, b, c):\n    return Hold()", ["decide() belongs to the base tactic"]),
    ("code: |\n  def derive(t):\n    return t\n  def corner(g):\n    return None", ["derive()"]),
    ("- a\n- b", ["a description starts with"]),
    ("a: [", ["not valid YAML"]),
])
def test_errors_say_where_and_what_to_do(text, words):
    problem = check_tactic(text)
    assert problem and all(word in problem for word in words), problem
    with pytest.raises(TacticError):
        compile_tactic(text)


def test_written_descriptions_mean_the_same():
    data = {"team": {"tempo": "fast"}, "players": {"ST": {}}, "code": "def corner(g):\n    return None\n", "name": "Red Lions",
            "formation": "4-4-2", "changes": [{"when": {"from_minute": 60}, "team": {"tempo": "slow"}}]}
    text = write_tactic(data)
    assert text.startswith("name: Red Lions\nformation: 4-4-2\nteam:\n  tempo: fast\n") and "code: |\n  def corner(g):" in text
    assert "ST" not in text and "- when: {from_minute: 60}\n  team:\n    tempo: slow" in text
    assert read_tactic(text) == {key: value for key, value in data.items() if key != "players"}


def test_every_option_style_role_and_formation_runs_in_the_sandbox():
    texts = [f"formation: {name}\nstyle: {style}" for name, style in zip(FORMATIONS, [*STYLES] * 2)]
    for table, head in ((TEAM, "team"), (PLAYER, "players")):
        for n in range(max(len(s.options) for s in table.values())):
            chosen = {s.id: list(s.options)[min(n, len(s.options) - 1)] for s in table.values()}
            texts.append(yaml.safe_dump({"formation": "4-2-3-1", head: chosen if head == "team" else {
                "midfielders": (field := {k: v for k, v in chosen.items() if PLAYER[k].group != "Goalkeeper"}), "forwards": field,
                "GK": {k: v for k, v in chosen.items() if k not in field}}}))
    for name, role in ROLES.items():
        places = FORMATIONS["3-4-2-1"] | FORMATIONS["4-4-2"] | FORMATIONS["4-3-3"] | {"GK": ("GK", 0)}
        place = next(p for p, (line, _) in places.items() if line in role["lines"])
        formation = next(f for f in FORMATIONS if place in (*FORMATIONS[f], "GK"))
        texts.append(f"formation: {formation}\nplayers: {{{place}: {{role: {name}}}}}")
    for text in texts:
        result = RestrictedPythonSandbox().compile("team_a_1", compile_tactic(text))
        assert result.status is ExecutionStatus.SUCCESS, (text, result.error_message)


def test_settings_are_complete():
    for table in (TEAM, PLAYER):
        for setting in table.values():
            assert setting.usual and setting.help and setting.label
            assert all(key.rstrip("+*") in NUMBERS or key == "corner" for effect in setting.options.values() for key in effect), setting.id
    assert {s["id"] for s in catalog()["team"]} == set(TEAM)


def test_every_setting_has_a_promise_that_is_measured():
    """tools/tactic_check.py plays matches to see that a setting does what it says."""
    from tools.tactic_check import PLAYER_PROMISES, TEAM_PROMISES
    assert {key.split("/")[0] for key in TEAM_PROMISES} == set(TEAM)
    assert {key.split("/")[0] for key in PLAYER_PROMISES} == set(PLAYER)
    for table, promises, at in ((TEAM, TEAM_PROMISES, 0), (PLAYER, PLAYER_PROMISES, 1)):
        for key, promise in promises.items():
            assert set(promise[at:at + 2]) <= set(table[key.split("/")[0]].options), key


def test_every_ability_has_a_promise_that_is_measured():
    """tools/ability_check.py plays matches to see that an ability shows."""
    from src.foundation.config_models import PlayerConfig
    from tools.ability_check import PROMISES
    others = {"player_id", "name", "role", "number", "penalty", "save", "look", "foot"}      # which foot is no more or less: test_physics_3d.py and test_dead_balls.py
    assert set(PROMISES) == set(PlayerConfig.model_fields) - others


def test_the_documentation_lists_the_settings():
    """docs/tactics.md is written from the code: `python tools/tactic_docs.py`."""
    assert reference() in Path("docs/tactics.md").read_text(encoding="utf-8")


def _slots(source: str, name: str) -> list:
    return eval(re.search(rf"^{name} = (.*)$", source, re.MULTILINE)[1])  # noqa: S307


def test_the_team_attacks_in_another_shape():
    """4-2-3-1 without the ball, 3-2-5 with it: the left-back steps into midfield, the others move up a place."""
    source = compile_tactic("""
formation: 4-2-3-1
formation_with_ball: 3-2-5
players:
  LB: {with_ball: LDM, note: "He is a midfielder with the ball"}
  RB: {with_ball: RCB}
  LDM: {with_ball: RDM}
  RDM: {with_ball: RAM}
""")
    order, shape = ["GK", *FORMATIONS["4-2-3-1"]], FORMATIONS["3-2-5"]
    slots = dict(zip(order, _slots(source, "SLOTS_WITH"), strict=True))
    for place, there in (("LB", "LDM"), ("RB", "RCB"), ("LDM", "RDM"), ("RDM", "RAM"), ("LCB", "LCB"), ("RCB", "CB"), ("AM", "LAM"), ("ST", "ST"), ("LW", "LW")):
        assert slots[place] == shape[there], place
    assert sorted(slots.values()) == sorted([("GK", 0.0), *shape.values()])
    assert _slots(source, "SLOTS_BACK") is None


@pytest.mark.parametrize("text, reason", [
    ("formation: 4-3-3\nplayers: {LB: {with_ball: LDM}}", "needs a `formation_with_ball` too"),
    ("formation: 4-3-3\nformation_with_ball: 3-2-5\nplayers: {LB: {with_ball: LB}}", "unknown place 'LB'"),
    ("formation: 4-3-3\nformation_with_ball: 3-2-5\nplayers: {LB: {with_ball: LDM}, DM: {with_ball: LDM}}", "LDM is taken already"),
    ("formation: 4-3-3\nformation_with_ball: 3-2-5\nplayers: {defenders: {with_ball: LDM}}", "belongs to one player"),
    ("formation_with_ball: 3-2-5", "needs a `formation` too"),
    ("formation: 4-3-3\nplayers: {ST: {sweeping: sweep}}", "is only for the goalkeeper"),
])
def test_shapes_that_do_not_work(text, reason):
    assert reason in check_tactic(text)


def _keeper_spot(ball_x: float, ours: bool, helped: bool = True) -> float:
    """Where the keeper runs to, in metres off his line, from the middle of his goal. `helped`: a defender is between ball and goal."""
    from src.orchestration.cli.generate_strategy import _smoke_situations
    state, player, _ = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=30.3, goal_bottom=37.7)
    owner = "team_a_5" if ours else "team_b_5"
    state["players"] = {f"{t}_{i}": {**man, "player_id": f"{t}_{i}", "team": t, "role": "GK" if i == 0 else "MID", "has_ball": False, "velocity": (0.0, 0.0),
                                     "position": (abs((0.0 if t == "team_a" else 105.0) - (1.0 if i == 0 else 30.0 + 3 * i)), 34.0 if i == 0 else 6.0 * i)}
                        for t in ("team_a", "team_b") for i in range(11)}
    state["players"][owner].update(position=(ball_x, 34.0), has_ball=True)
    if helped and not ours:
        state["players"]["team_a_3"]["position"] = (ball_x - 3.0, 34.0)
    state["ball"].update(position=(ball_x, 34.0), velocity=(0.0, 0.0), carrier_id=owner, possession=owner[:6], path=[], height=0.0)
    state.update(restart_kicker=None, my_team="team_a", my_player_id="team_a_0", tick=100, ticks_remaining=10700)
    sandbox = RestrictedPythonSandbox(timeout_ms=500.0)
    sandbox.compile("team_a_0", compile_tactic("formation: 4-3-3"))
    x = 1.0
    for _ in range(200):
        spot = (x, 34.0)
        state["players"]["team_a_0"]["position"] = spot
        action = sandbox.execute("team_a_0", state, {**player, **state["players"]["team_a_0"], "position": spot}, []).action
        if type(action).__name__ != "Move":
            break
        x += action.dx * 0.4
    return x


def test_the_keeper_stands_where_real_keepers_stand():
    """Tracking data: 15 m off his line with the ball at halfway in our feet, 10 m when they have it, 3 m near his box."""
    assert 11 < _keeper_spot(50.0, True) < 19
    assert 5 < _keeper_spot(50.0, False) < 13
    assert _keeper_spot(18.0, False) < 3.5
    assert 5 < _keeper_spot(18.0, False, helped=False) < 8, "who is through alone is met"


def test_the_keeper_asks_what_the_man_on_the_ball_can_do():
    """Near the goal line it can be the near post, from further out it is a cross: then he waits nearly in the middle."""
    def place(ball, inside=((8.0, 34.0),)):
        state, player, _ = _smoke_situation_with_ball(ball, inside)
        sandbox = RestrictedPythonSandbox(timeout_ms=500.0)
        sandbox.compile("team_a_0", compile_tactic("formation: 4-3-3"))
        me, spot = state["players"]["team_a_0"], (3.0, 34.0)
        for _ in range(60):
            me["position"] = spot
            action = sandbox.execute("team_a_0", state, {**player, **me}, []).action
            if type(action).__name__ == "Move":
                spot = (spot[0] + 0.4 * action.speed * action.dx, spot[1] + 0.4 * action.speed * action.dy)
        return spot[0], spot[1] - 34.0
    near_post, cross = place((3.0, 50.0)), place((15.0, 62.0))
    assert near_post[0] < 2.2 and near_post[1] > 1.8
    assert cross[1] < near_post[1] - 0.6 and 1.0 < cross[0] < 3.5
    assert place((3.0, 18.0))[1] < -1.8, "the other side as well"


def _smoke_situation_with_ball(ball, inside):
    """team_b_9 has it at `ball`, others of his side wait at the places `inside`; everybody else is far away."""
    from src.orchestration.cli.generate_strategy import _smoke_situations
    state, player, extra = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=30.3, goal_bottom=37.7)
    state["players"] = {f"{t}_{i}": {**man, "player_id": f"{t}_{i}", "team": t, "role": "GK" if i == 0 else "MID", "has_ball": False, "velocity": (0.0, 0.0),
                                     "position": (1.0 if t == "team_a" and i == 0 else 104.0 if i == 0 else 60.0, 34.0 if i == 0 else 6.0 * i)}
                        for t in ("team_a", "team_b") for i in range(11)}
    state["players"]["team_b_9"].update(position=ball, has_ball=True)
    for n, spot in enumerate(inside):
        state["players"][f"team_b_{n + 1}"]["position"] = spot
    state["ball"].update(position=ball, velocity=(0.0, 0.0), carrier_id="team_b_9", possession="team_b", path=[], height=0.0)
    state.update(restart_kicker=None, my_team="team_a", my_player_id="team_a_0", tick=100, ticks_remaining=10700)
    return state, player, extra


# ── restarts: the tactic decides who takes them and how they are defended (issue #288) ──


def _at_a_restart(kind: str, spot: tuple[float, float], ours: bool, text: str = "formation: 4-3-3", ticks: int = 1,
                  start: float | None = None):
    """What each of the eleven does while the ball waits at `spot`. We attack larger x."""
    from src.orchestration.cli.generate_strategy import _smoke_situations
    state, player, _ = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=37.7, goal_bottom=30.3)
    x = start if start is not None else spot[0] + (-15.0 if ours else -25.0)
    state["players"] = {f"{t}_{i}": {**man, "player_id": f"{t}_{i}", "team": t, "role": "GK" if i == 0 else "MID", "has_ball": False, "velocity": (0.0, 0.0),
                                     "position": ((1.0 if t == "team_a" else 104.0), 34.0) if i == 0 else (max(2.0, x if t == "team_a" else x + 8.0), 4.0 + 6.0 * i)}
                        for t in ("team_a", "team_b") for i in range(11)}
    state["ball"].update(position=spot, velocity=(0.0, 0.0), carrier_id=None, possession=None, path=[], height=0.0)
    team = "team_a" if ours else "team_b"
    source, out = compile_tactic(text), {}
    for i in range(11):
        pid = f"team_a_{i}"
        sandbox = RestrictedPythonSandbox(timeout_ms=500.0)
        sandbox.compile(pid, source)
        for tick in range(100, 100 + ticks):
            state.update(restart_kicker=f"{team}_5", restart={"type": kind, "team": team, "spot": spot, "taker": f"{team}_5"},
                         my_team="team_a", my_player_id=pid, tick=tick, ticks_remaining=10700)
            result = sandbox.execute(pid, state, {**player, **state["players"][pid]}, [])
            assert result.status.name == "SUCCESS", result.error_message
            out.setdefault(pid, []).append(result.action)
    return {pid: actions if ticks > 1 else actions[0] for pid, actions in out.items()}


def _askers(actions):
    return [pid for pid, action in actions.items() if type(action).__name__ == "Take"]


def test_one_man_asks_for_the_corner_and_the_free_kick():
    order = ["GK", *FORMATIONS["4-3-3"]]
    assert len(_askers(_at_a_restart("corner_kick", (105.0, 0.0), True))) == 1
    assert len(_askers(_at_a_restart("free_kick", (80.0, 30.0), True))) == 1
    assert _askers(_at_a_restart("free_kick", (40.0, 30.0), True)) == [], "far away the nearest just plays it"
    assert _askers(_at_a_restart("corner_kick", (0.0, 0.0), False)) == []
    text = "formation: 4-3-3\ntakers: {corners: LCM, free_kicks: [RB, LB], penalties: ST}"
    for kind, spot, place in (("corner_kick", (105.0, 0.0), "LCM"), ("free_kick", (80.0, 30.0), "RB"), ("penalty", (94.0, 34.0), "ST")):
        assert _askers(_at_a_restart(kind, spot, True, text)) == [f"team_a_{order.index(place)}"]


@pytest.mark.parametrize("spot, size", [((20.0, 34.0), 5), ((20.0, 60.0), 1), ((27.0, 36.0), 4), ((45.0, 34.0), 0)])
def test_the_team_builds_its_wall(spot, size):
    """Shoulder to shoulder, 9.4 m from the ball: whoever is in it walks to a place of his own."""
    moves = _at_a_restart("free_kick", spot, False)
    way = ((spot[0] ** 2 + (34.0 - spot[1]) ** 2) ** 0.5) if size else 1.0
    in_front = [(spot[0] - spot[0] / way * 9.4, spot[1] + (34.0 - spot[1]) / way * 9.4)]
    going = 0
    for i in range(1, 11):
        action, start = moves[f"team_a_{i}"], (max(2.0, spot[0] - 25.0), 4.0 + 6.0 * i)
        if type(action).__name__ != "Move":
            continue
        dx, dy = in_front[0][0] - start[0], in_front[0][1] - start[1]
        away = (dx * dx + dy * dy) ** 0.5
        off = abs(action.dx * dy - action.dy * dx)      # how far beside the wall this direction leads
        going += off < 3.5 and action.dx * dx + action.dy * dy > 0 and action.speed > 0.3
    assert going >= size if size else going == 0


def test_the_keeper_does_not_always_dive_the_same_way():
    actions = _at_a_restart("penalty", (11.0, 34.0), False, ticks=400)["team_a_0"]
    sides = [getattr(a, "dy", 0.0) for a in actions]
    assert 0.25 < sides.count(1.0) / 400 < 0.65 and 0.25 < sides.count(-1.0) / 400 < 0.65 and sides.count(0.0) > 0


def test_takers_need_places():
    assert "choose a `formation` first" in check_tactic("takers: {corners: LW}")
    assert "did you mean 'corners'" in check_tactic("formation: 4-3-3\ntakers: {corner: LW}")
    text = "formation: 4-3-3\ntakers: {corners: LW, penalties: [ST, LW]}\n"
    assert write_tactic(read_tactic(text)) == text


def test_everybody_gets_back_for_a_free_kick_near_the_goal():
    """Real teams have nine or ten men behind the ball, a man each, and one forward who stays out (issue #304)."""
    spot = (34.0, 20.0)
    actions = _at_a_restart("free_kick", spot, False, start=45.0)
    back = [pid for pid, a in actions.items() if type(a).__name__ == "Move" and a.dx < -0.5]
    assert len([pid for pid in back if pid != "team_a_0"]) >= 8
    order = ["GK", *FORMATIONS["4-3-3"]]
    fast = [pid for pid in back if actions[pid].speed > 0.8]
    assert len(fast) >= 8, "they do not stroll"
    assert all(f"team_a_{order.index(place)}" in back for place in ("LCB", "RCB", "LB", "RB"))


def _dribble(rushing: bool, dribbling: int, ticks: int = 60):
    """What a winger does with a defender 5 m in front of him, who comes in at full speed or stands."""
    from src.orchestration.cli.generate_strategy import _smoke_situations
    state, player, _ = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=37.7, goal_bottom=30.3)
    state["players"] = {f"{t}_{i}": {**man, "player_id": f"{t}_{i}", "team": t, "role": "GK" if i == 0 else "MID", "has_ball": False, "velocity": (0.0, 0.0),
                                     "position": (1.0 if t == "team_a" else 104.0, 34.0) if i == 0 else (30.0 if t == "team_a" else 95.0, 4.0 + 6.0 * i)}
                        for t in ("team_a", "team_b") for i in range(11)}
    me = "team_a_9"
    state["players"][me].update(position=(80.0, 10.0), velocity=(0.45, 0.0), has_ball=True, dribbling=dribbling, speed=16)
    state["players"]["team_b_4"].update(position=(84.8, 10.0), velocity=(-0.6, 0.0) if rushing else (0.0, 0.0))
    state["ball"].update(position=(80.0, 10.0), velocity=(0.45, 0.0), carrier_id=me, possession="team_a", path=[], height=0.0)
    source, out = compile_tactic("formation: 4-3-3\nteam: {dribbling: more}"), []
    for tick in range(100, 100 + ticks):
        sandbox = RestrictedPythonSandbox(timeout_ms=500.0)
        sandbox.compile(me, source)
        state.update(my_team="team_a", my_player_id=me, tick=tick, ticks_remaining=10700, restart_kicker=None, restart=None)
        result = sandbox.execute(me, state, {**player, **state["players"][me], "cooldown_remaining": 0}, [])
        assert result.status.name == "SUCCESS", result.error_message
        out.append(result.action)
    return [a for a in out if type(a).__name__ == "Move"]


def test_a_dribbler_stops_or_cuts_when_a_man_comes_in():
    """He does not run into him: he leaves the straight line or takes the pace off, the better the dribbler the more often."""
    def tricks(moves):
        return sum(abs(a.dy) > 0.5 or a.speed < 0.6 or a.dx < 0.0 for a in moves) / max(1, len(moves))
    good = _dribble(True, 19)
    assert len(good) > 10
    assert tricks(good) > 0.5


def test_nobody_shoots_from_his_own_half():
    """Told to shoot often, from distance and as a good finisher he still needs a chance."""
    from src.orchestration.cli.generate_strategy import _smoke_situations
    state, player, _ = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=37.7, goal_bottom=30.3)
    source = compile_tactic("formation: 4-3-3\nteam: {long_shots: often, shooting: shoot_early}\nplayers: {LB: {shooting: more}, LCM: {shooting: more}}")
    for me, x, y in (("team_a_1", 35.0, 5.0), ("team_a_1", 50.0, 5.0), ("team_a_5", 55.0, 45.0), ("team_a_5", 66.0, 34.0)):
        state["players"] = {f"{t}_{i}": {**man, "player_id": f"{t}_{i}", "team": t, "role": "GK" if i == 0 else "MID", "has_ball": False, "velocity": (0.0, 0.0),
                                         "position": (1.0 if t == "team_a" else 104.0, 34.0) if i == 0 else (30.0 if t == "team_a" else 80.0, 4.0 + 6.0 * i)}
                            for t in ("team_a", "team_b") for i in range(11)}
        state["players"][me].update(position=(x, y), has_ball=True, shooting=19)
        state["ball"].update(position=(x, y), velocity=(0.0, 0.0), carrier_id=me, possession="team_a", path=[], height=0.0)
        for tick in range(100, 130):
            sandbox = RestrictedPythonSandbox(timeout_ms=500.0)
            sandbox.compile(me, source)
            state.update(my_team="team_a", my_player_id=me, tick=tick, ticks_remaining=10700, restart_kicker=None, restart=None)
            result = sandbox.execute(me, state, {**player, **state["players"][me], "cooldown_remaining": 0}, [])
            assert result.status.name == "SUCCESS", result.error_message
            assert type(result.action).__name__ != "Shoot", (x, y)


def _shape_after_a_loss(right_back_x: float, who=(5, 6, 7), team="", centre_backs_x=33.0, ball_x=60.0) -> dict:
    """Where the midfield of a 4-3-3 goes 5 s after the ball was lost, with the right-back far forward or in his place."""
    from src.orchestration.cli.generate_strategy import _smoke_situations
    state, player, _ = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=37.7, goal_bottom=30.3)
    ours = [(5, 34), (centre_backs_x, 14), (centre_backs_x, 27), (centre_backs_x, 41), (right_back_x, 58), (44, 24), (42, 36), (44, 46), (50, 12), (55, 34), (52, 60)]      # GK, LB, LCB, RCB, RB, LCM, DM, RCM, ...
    theirs = [(100, 34), (75, 60), (78, 40), (78, 28), (75, 8), (62, 20), (60, 34), (64, 50), (45, 62), (36, 33), (45, 6)]
    roles = ["GK"] + ["DEF"] * 4 + ["MID"] * 3 + ["FWD"] * 3
    state["players"] = {f"{t}_{i}": {**man, "player_id": f"{t}_{i}", "team": t, "role": roles[i], "has_ball": False, "velocity": (0.0, 0.0),
                                     "position": tuple(map(float, xy))} for t, side in (("team_a", ours), ("team_b", theirs)) for i, xy in enumerate(side)}
    state["players"]["team_b_6"]["has_ball"] = True
    state["players"]["team_b_6"]["position"] = (ball_x, 34.0)
    state["ball"].update(position=(ball_x, 34.0), velocity=(0.0, 0.0), carrier_id="team_b_6", possession="team_b", path=[], height=0.0)
    out, source = {}, compile_tactic(f"formation: 4-3-3\nformation_without_ball: 4-3-3\n{team}")
    for i in who:
        sandbox, me = RestrictedPythonSandbox(timeout_ms=500.0), f"team_a_{i}"
        sandbox.compile(me, source)
        state.update(my_team="team_a", my_player_id=me, tick=200, ticks_remaining=10700, restart_kicker=None, restart=None, substitutions=None)
        result = sandbox.execute(me, state, {**player, **state["players"][me]}, [])
        assert result.status.name == "SUCCESS", result.error_message
        out[i] = result.action
    return out


def test_the_midfield_stands_in_for_a_full_back_who_is_far_forward():
    in_place, forward = _shape_after_a_loss(33.0), _shape_after_a_loss(85.0)
    stands_in = forward[7]
    assert type(stands_in).__name__ == "Move" and stands_in.dx < -0.3 and stands_in.dy > 0.3, "the nearest goes back and to the right"
    before = in_place[7]
    assert type(before).__name__ != "Move" or not (before.dx < -0.3 and before.dy > 0.3)
    assert type(forward[5]).__name__ != "Move" or not (forward[5].dx < -0.3 and forward[5].dy > 0.3), "only one of them goes"


def test_a_midfielder_in_front_of_the_ball_runs_back_behind_it():
    """The ball is 34 m from our goal and the midfield is still further up: they run, a jog comes too late (issue #438)."""
    for man, action in _shape_after_a_loss(24.0, (5, 7), centre_backs_x=22.0, ball_x=34.0).items():
        assert type(action).__name__ == "Move" and action.dx < -0.5 and action.speed > 0.62, (man, action)


@pytest.mark.parametrize("marking", ["zonal", "mixed", "man_to_man"])
def test_nobody_without_a_man_drops_far_behind_the_line(marking):
    """The three others stand 40 m from their goal: the right-back at 38 m has no reason to run back alone."""
    action = _shape_after_a_loss(38.0, (4,), f"team: {{marking: {marking}}}", centre_backs_x=40.0, ball_x=56.0)[4]
    assert type(action).__name__ != "Move" or action.dx * action.speed > -0.3


def test_the_number_ten_waits_between_the_lines():
    """Against a settled block he does not stand on the last line, where he is marked, but in front of it (issue #310)."""
    from src.orchestration.cli.generate_strategy import _smoke_situations
    state, player, _ = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=37.7, goal_bottom=30.3)
    ours = [(20, 34), (62, 6), (48, 26), (48, 42), (62, 62), (60, 28), (81, 36), (58, 40), (78, 8), (82, 33), (78, 60)]     # AM is 6, on the last line
    theirs = [(100, 34), (83, 50), (83, 39), (83, 28), (83, 18), (73, 52), (73, 40), (73, 28), (73, 16), (62, 38), (62, 30)]
    roles = ["GK"] + ["DEF"] * 4 + ["MID"] * 3 + ["FWD"] * 3
    state["players"] = {f"{t}_{i}": {**man, "player_id": f"{t}_{i}", "team": t, "role": roles[i], "has_ball": False, "velocity": (0.0, 0.0),
                                     "position": tuple(map(float, xy))} for t, side in (("team_a", ours), ("team_b", theirs)) for i, xy in enumerate(side)}
    state["players"]["team_a_7"]["has_ball"] = True
    state["ball"].update(position=(58.0, 40.0), velocity=(0.0, 0.0), carrier_id="team_a_7", possession="team_a", path=[], height=0.0)
    sandbox, x, y = RestrictedPythonSandbox(timeout_ms=500.0), 81.0, 36.0
    sandbox.compile("team_a_6", compile_tactic("formation: 4-2-3-1"))
    for tick in range(100, 300):
        state["players"]["team_a_6"]["position"] = (x, y)
        state.update(my_team="team_a", my_player_id="team_a_6", tick=tick, ticks_remaining=10700, restart_kicker=None, restart=None, substitutions=None)
        result = sandbox.execute("team_a_6", state, {**player, **state["players"]["team_a_6"]}, [])
        assert result.status.name == "SUCCESS", result.error_message
        if type(result.action).__name__ == "Move":
            x, y = x + 0.6 * result.action.dx * result.action.speed, y + 0.6 * result.action.dy * result.action.speed
    assert 74.0 < x < 82.0


def _one_man(me: int, ours: list, theirs: list, ball: tuple, carrier: str, formation: str = "4-3-3", ticks: int = 1, start: int = 100, more: str = "",
             score: tuple = (0, 0), moving: dict | None = None, **his) -> list:
    """What player `me` of team_a does. We attack larger x. `his`: what is special about him."""
    from src.orchestration.cli.generate_strategy import _smoke_situations
    state, player, _ = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=37.7, goal_bottom=30.3)
    roles = ["GK"] + ["DEF"] * 4 + ["MID"] * 3 + ["FWD"] * 3
    state["players"] = {f"{t}_{i}": {**man, "player_id": f"{t}_{i}", "team": t, "role": roles[i], "has_ball": f"{t}_{i}" == carrier, "velocity": (moving or {}).get(f"{t}_{i}", (0.0, 0.0)),
                                     "position": tuple(map(float, xy))} for t, side in (("team_a", ours), ("team_b", theirs)) for i, xy in enumerate(side)}
    state["ball"].update(position=ball, velocity=(0.0, 0.0), carrier_id=carrier, possession=carrier[:6], path=[], height=0.0)
    pid, sandbox, out = f"team_a_{me}", RestrictedPythonSandbox(timeout_ms=500.0), []
    sandbox.compile(pid, wishes(f"formation: {formation}\n{more}"))
    for tick in range(start, start + ticks):
        state.update(my_team="team_a", my_player_id=pid, tick=tick, ticks_remaining=10800 - tick, restart_kicker=None, restart=None, substitutions=None,
                     score={"team_a": score[0], "team_b": score[1]})
        result = sandbox.execute(pid, state, {**player, **state["players"][pid], **his}, [])
        assert result.status.name == "SUCCESS", result.error_message
        out.append(result.action)
    return out


def test_the_striker_stays_within_reach_of_a_deep_team():
    """The ball is 28 m from our goal, their last line 78: he comes back towards his team instead of waiting up there."""
    ours = [(6, 34), (30, 8), (22, 26), (22, 44), (30, 60), (42, 24), (34, 34), (42, 46), (56, 8), (76, 34), (56, 60)]
    theirs = [(100, 34), (78, 52), (78, 40), (78, 28), (78, 14), (52, 52), (50, 40), (50, 28), (52, 14), (40, 30), (40, 42)]
    moves = [a for a in _one_man(9, ours, theirs, (28.0, 26.0), "team_a_2", ticks=30) if type(a).__name__ == "Move"]
    assert len(moves) > 20 and sum(a.dx < 0 for a in moves) > 0.8 * len(moves)


def test_the_full_back_takes_the_throw_in_and_others_come():
    """In real matches four team-mates are within 9 to 22 m of the taker (issue #319)."""
    spot = (50.0, 0.5)
    moves = _at_a_restart("throw_in", spot, True)
    assert _askers(moves) == ["team_a_1"], "the left-back, on the side of the throw-in"
    towards = 0
    for i in range(2, 11):
        action, start = moves[f"team_a_{i}"], (35.0, 4.0 + 6.0 * i)
        if type(action).__name__ == "Move" and action.speed > 0.3:
            towards += (spot[0] - start[0]) * action.dx + (spot[1] - start[1]) * action.dy > 0
    assert towards >= 3


def _share(actions: list, way) -> float:
    """How often he moves the way `way(dx, dy)` asks for, faster than a walk."""
    return sum(type(a).__name__ == "Move" and a.speed > 0.35 and way(a.dx, a.dy) for a in actions) / len(actions)


# Settled play in the middle of the pitch: team_a (4-3-3) attacks to the right, everybody in his place.
OURS = [(10, 34), (48, 8), (36, 26), (36, 42), (48, 60), (60, 24), (46, 34), (58, 46), (70, 10), (75, 34), (70, 58)]
THEIRS = [(100, 34), (78, 54), (78, 40), (78, 28), (78, 14), (64, 50), (62, 38), (62, 26), (64, 12), (50, 28), (50, 42)]


def test_a_marked_man_comes_short_now_and_then():
    """With a marker at his back he comes towards the ball when a team-mate has just got it, so that somebody can be played: not every time."""
    ours, theirs = [*OURS[:5], (63, 24), *OURS[6:]], [*THEIRS[:7], (65.5, 24.5), *THEIRS[8:]]
    came = [_share(_one_man(5, ours, theirs, (46.0, 34.0), "team_a_6", ticks=12, start=start), lambda dx, dy: dx < -0.4) > 0.3 for start in range(100, 2500, 100)]
    assert 2 <= sum(came) <= 20


def test_somebody_keeps_their_last_line_busy():
    """The wingers have come back to the ball: the striker stays on the shoulder of the last defenders. Without him all four could step out."""
    ours = [*OURS[:8], (56, 14), (74, 34), (56, 54)]
    away = [_share(_one_man(9, ours, THEIRS, (46.0, 34.0), "team_a_6", ticks=30, start=start), lambda dx, dy: dx < -0.5) for start in range(100, 1300, 100)]
    assert sum(away) / len(away) < 0.15


def test_a_full_back_goes_past_his_winger_only_if_others_are_back():
    """The winger has the ball inside on the left. With both centre-backs and the holding man behind the ball the left-back goes past him;
    when they are all in front of it he is the one who stays."""
    ball, theirs = (64.0, 14.0), [(100, 34), (82, 54), (82, 40), (82, 28), (70, 16), (74, 50), (72, 38), (72, 26), (84, 10), (46, 28), (46, 42)]
    behind = [(10, 34), (58, 7), (44, 26), (44, 42), (56, 60), (68, 28), (54, 32), (66, 44), ball, (80, 34), (76, 58)]
    gone = [(10, 34), (58, 7), (76, 22), (76, 42), (74, 60), (68, 28), (72, 32), (72, 48), ball, (80, 34), (76, 58)]
    runs = [sum(_share(_one_man(1, ours, theirs, ball, "team_a_8", ticks=30, start=start, more="team: {full_backs: overlap}"), lambda dx, dy: dx > 0.6)
                for start in range(400, 1600, 100)) for ours in (behind, gone)]
    assert runs[0] > 3.0 and runs[1] < 0.5 * runs[0]


def _way(me: int, ours: list, theirs: list, ball: tuple, carrier: str, ticks: int = 40, more: str = "", start: int = 100) -> tuple:
    """How far he gets in `ticks` while everybody else stands: metres forward and to the right."""
    x = y = 0.0
    for start_ in (start, start + 300, start + 600):
        for a in _one_man(me, ours, theirs, ball, carrier, ticks=ticks, start=start_, more=more):
            if type(a).__name__ == "Move":
                x, y = x + a.dx * a.speed / 3, y + a.dy * a.speed / 3
    return x / 3, y / 3


def test_the_striker_comes_back_to_where_a_ball_won_can_find_him():
    """They have it at the halfway line. 30 m ahead of the ball he helps nobody; 5 m ahead he may stay about where he is."""
    ours = [(10, 34), (34, 12), (32, 26), (32, 42), (34, 56), (42, 24), (40, 34), (42, 46), (46, 12), (82, 34), (46, 58)]
    theirs = [(100, 34), (72, 54), (68, 40), (68, 28), (72, 14), (58, 50), (52, 34), (58, 20), (44, 60), (34, 33), (44, 8)]
    near = [*ours[:9], (57, 32), ours[10]]
    assert _way(9, ours, theirs, (52.0, 34.0), "team_b_6")[0] < -5.0
    assert abs(_way(9, near, theirs, (52.0, 34.0), "team_b_6")[0]) < 2.5


def test_the_side_goes_up_once_the_ball_is_sure():
    """The centre-back stays compact when it has just been won and somebody is on the man who has it, and goes up when it is theirs."""
    ours = [(10, 34), (42, 8), (30, 26), (30, 42), (42, 60), (54, 24), (48, 34), (54, 46), (66, 10), (70, 34), (66, 58)]
    calm = [(100, 34), (74, 54), (74, 40), (74, 28), (74, 14), (62, 50), (62, 38), (62, 26), (64, 12), (56, 30), (56, 42)]
    pressed = [*calm[:9], (49.2, 34.6), calm[10]]
    assert _way(2, ours, calm, (48.0, 34.0), "team_a_6", ticks=80)[0] > _way(2, ours, pressed, (48.0, 34.0), "team_a_6", ticks=80)[0] + 1.0


# A man of team_b runs at our goal (x = 0) past our midfielder 5, who is a step behind him.
def _stops_him(ball: tuple, behind: list, more: str = "", **about_me) -> int:
    """In how many of 40 such moments he pulls him back. `behind`: our men between the ball and the goal."""
    from src.orchestration.cli.generate_strategy import _smoke_situations
    state, player, _ = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=37.7, goal_bottom=30.3)
    rest = [(85.0, 8.0 + 6.0 * i) for i in range(9 - len(behind))]
    ours = [(4, 34), *behind, *rest]
    ours.insert(5, (ball[0] + 1.2, ball[1] + 0.4))
    theirs = [(100, 34), (90, 20), (90, 40), (90, 50), (88, 30), (ball[0], ball[1]), (ball[0] + 2, 50), (ball[0] + 3, 20), (80, 30), (82, 40), (84, 50)]
    roles = ["GK"] + ["DEF"] * 4 + ["MID"] * 3 + ["FWD"] * 3
    state["players"] = {f"{t}_{i}": {**man, "player_id": f"{t}_{i}", "team": t, "role": roles[i], "has_ball": f"{t}_{i}" == "team_b_5", "velocity": (-0.6, 0.0) if t == "team_b" else (-0.4, 0.0),
                                     "yellow_cards": 0, "position": tuple(map(float, xy))} for t, side in (("team_a", ours), ("team_b", theirs)) for i, xy in enumerate(side)}
    state["players"]["team_a_5"].update(offensive=12, discipline=12, **about_me)
    state["ball"].update(position=ball, velocity=(-0.6, 0.0), carrier_id="team_b_5", possession="team_b", path=[], height=0.0)
    source, pulled = compile_tactic(f"formation: 4-3-3\n{more}"), 0
    for start in range(200, 4200, 100):
        sandbox = RestrictedPythonSandbox(timeout_ms=500.0)
        sandbox.compile("team_a_5", source)
        for tick in range(start, start + 2):
            state.update(my_team="team_a", my_player_id="team_a_5", tick=tick, ticks_remaining=10800 - tick, restart_kicker=None, restart=None, substitutions=None)
            result = sandbox.execute("team_a_5", state, {**player, **state["players"]["team_a_5"], "cooldown_remaining": 0}, [])
            assert result.status.name == "SUCCESS", result.error_message
        pulled += type(result.action).__name__ == "Tackle" and result.action.force >= 1.0
    return pulled


def test_a_beaten_man_stops_a_break_in_midfield_but_not_everywhere():
    """With hardly anybody behind him he often pulls him back; with the others in place, near our goal or with a card he lets him go."""
    two, six = [(25, 28), (25, 40)], [(30, 10), (28, 22), (28, 34), (28, 46), (30, 58), (38, 34)]
    often = _stops_him((52.0, 34.0), two)
    assert 8 <= often <= 36
    assert _stops_him((52.0, 34.0), six) < 0.7 * often
    assert _stops_him((52.0, 34.0), two, yellow_cards=1) == 0
    assert _stops_him((14.0, 34.0), [(8, 28), (8, 40)]) == 0, "it would be a penalty"
    assert _stops_him((52.0, 34.0), two, more="team: {tackling: stay_on_feet}") < 0.8 * often


def test_nobody_runs_in_behind_while_the_ball_cannot_come():
    """The striker starts when the man on the ball has time to look up, not when a defender is on top of him."""
    ours, more = [*OURS[:9], (76, 30), OURS[10]], "players: {ST: {runs_in_behind: often}}"
    free, pressed = ([*THEIRS[:9], one, THEIRS[10]] for one in ((40.0, 20.0), (59.0, 45.2)))
    runs = [sum(_share(_one_man(9, ours, theirs, (58.0, 46.0), "team_a_7", ticks=20, start=start, more=more), lambda dx, dy: dx > 0.6 or abs(dy) > 0.9)
                for start in range(400, 1600, 100)) for theirs in (free, pressed)]
    assert runs[0] > 2.0 * runs[1] and runs[0] > 1.0


def test_two_men_attack_the_posts_when_the_ball_is_wide():
    """One runs to the near post, the other to the far one, when the man out there is about to cross."""
    ours = [(20, 34), (75, 12), (50, 26), (50, 42), (65, 58), (76, 40), (72, 30), (74, 26), (88, 8), (86, 31), (85, 48)]
    theirs = [(103, 34), (94, 38), (94, 30), (94, 44), (90, 9), (84, 38), (82, 30), (82, 46), (80, 14), (60, 30), (60, 42)]
    for me, post in ((9, 30.6), (10, 39.6)):
        last = _one_man(me, ours, theirs, (88.0, 8.0), "team_a_8", ticks=25)[-1]
        x, y = ours[me]
        assert type(last).__name__ == "Move" and last.dx > 0.5 and last.speed > 0.6
        assert last.dy * (post - y) > 0 or abs(post - y) < 1.0


def test_a_wide_man_does_not_run_to_the_corner_flag():
    """Level with the box, with team-mates in it and room to kick, he crosses."""
    ours = [(20, 34), (75, 12), (55, 26), (55, 42), (65, 58), (86, 40), (75, 30), (78, 44), (90, 9), (95, 32), (94, 44)]
    theirs = [(103, 34), (94, 38), (95, 30), (93, 46), (95, 13), (84, 38), (82, 30), (82, 46), (80, 14), (60, 30), (60, 42)]
    actions = _one_man(8, ours, theirs, (90.0, 9.0), "team_a_8", ticks=25, more="players: {LW: {role: winger}}")
    kicks = [a for a in actions if type(a).__name__ == "Pass"]
    assert kicks and any(a.target_pos[0] > 86 and abs(a.target_pos[1] - 34) < 16 for a in kicks)


def test_a_hurt_player_asks_for_his_change():
    """What a player is told about himself says nothing of an injury; he limped on for minutes until he was tired as well."""
    from src.orchestration.cli.generate_strategy import _smoke_situations
    state, player, _ = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    roles = ["GK"] + ["DEF"] * 4 + ["MID"] * 3 + ["FWD"] * 3
    state["players"] = {f"{t}_{i}": {**man, "player_id": f"{t}_{i}", "team": t, "role": roles[i], "has_ball": False, "velocity": (0.0, 0.0), "current_health": 90.0,
                                     "injury_severity": "none", "position": (10.0 + 8.0 * i, 34.0)} for t in ("team_a", "team_b") for i in range(11)}
    state["players"]["team_a_1"]["injury_severity"] = "minor"
    bench = {"left": 5, "used": 0, "windows": 3, "bench": [{**{k: v for k, v in man.items() if isinstance(v, (int, float))}, "id": "team_a_12", "role": "DEF"}]}
    source, me = compile_tactic("formation: 4-3-3"), "team_a_1"
    state.update(my_team="team_a", my_player_id=me, tick=3000, ticks_remaining=7800, restart_kicker="team_b_3", substitutions=bench,
                 restart={"type": "throw_in", "team": "team_b", "spot": (50.0, 0.0)})
    sandbox = RestrictedPythonSandbox(timeout_ms=500.0)
    sandbox.compile(me, source)
    told = {k: v for k, v in {**player, **state["players"][me]}.items() if k != "injury_severity"}
    result = sandbox.execute(me, state, told, [])
    assert result.status.name == "SUCCESS", result.error_message
    assert type(result.action).__name__ == "Substitute" and result.action.on == "team_a_12"


# Two sides in a settled attack of team_a from left to right; the last defenders stand at `line`.
def _sides(line: float, forward: float, ball=(60.0, 40.0)):
    ours = [(30, 34), (55, 8), (45, 26), (45, 42), (55, 60), (58, 24), (56, 34), ball, (line - 6, 10), (forward, 34), (line - 6, 58)]
    theirs = [(max(100.0, line + 1), 36), (line, 50), (line, 40), (line, 28), (line, 18), (line - 9, 52), (line - 9, 42), (line - 9, 30), (line - 9, 16), (52, 38), (52, 30)]
    return ours, theirs


@pytest.mark.parametrize("line, forward, way", [
    (80.0, 84.0, -1),       # 4 m offside
    (98.0, 102.0, -1),      # behind the keeper, as after a cross that was cleared
])
def test_a_forward_who_is_offside_comes_back_at_once(line, forward, way):
    for action in _one_man(9, *_sides(line, forward), (60.0, 40.0), "team_a_7", ticks=20):
        assert type(action).__name__ == "Move" and action.dx * way > 0 and action.speed > 0.4


def test_nobody_runs_in_behind_where_there_is_no_room():
    """The last defenders stand 6 m from their goal: he moves about in the box, and never beyond them."""
    text = "players: {ST: {runs_in_behind: often}}"
    for action in _one_man(9, *_sides(99.0, 98.0), (60.0, 40.0), "team_a_7", ticks=150, more=text):
        assert type(action).__name__ != "Move" or action.dx * action.speed < 0.45


def test_the_striker_waits_up_front_and_the_shadow_striker_drops_off():
    """4-2-3-1 with the ball, 4-4-2 without it: the number ten joins the striker, but it is the striker who stays near their last men."""
    ours = [(5, 34), (16, 14), (14, 28), (14, 40), (16, 54), (24, 26), (50, 36), (24, 42), (26, 12), (50, 30), (26, 56)]
    theirs = [(100, 34), (56, 58), (54, 40), (54, 28), (56, 10), (40, 20), (38, 50), (28, 34), (20, 10), (18, 36), (20, 58)]
    more = "formation_without_ball: 4-4-2"
    ten, striker = (_one_man(k, ours, theirs, (28.0, 34.0), "team_b_7", formation="4-2-3-1", more=more)[0] for k in (6, 9))
    ahead = [a.dx * a.speed if type(a).__name__ == "Move" else 0.0 for a in (ten, striker)]
    assert ahead[0] < 0 and ahead[0] < ahead[1] - 0.05


def _carrier_near_a_line(spot, velocity, dribbling=12):
    """The way a winger with the ball takes, one tick: (outwards, along) as shares of his top speed. We attack larger x."""
    from src.orchestration.cli.generate_strategy import _smoke_situations
    state, player, _ = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=37.7, goal_bottom=30.3)
    state["players"] = {f"{t}_{i}": {**man, "player_id": f"{t}_{i}", "team": t, "role": "GK" if i == 0 else "MID", "has_ball": False, "velocity": (0.0, 0.0),
                                     "position": ((1.0 if t == "team_a" else 104.0), 34.0) if i == 0 else (45.0, 4.0 + 6.0 * i)}
                        for t in ("team_a", "team_b") for i in range(11)}
    pid = "team_a_11" if "team_a_11" in state["players"] else "team_a_9"
    state["players"][pid].update(position=spot, velocity=velocity, has_ball=True, dribbling=dribbling)
    state["ball"].update(position=spot, velocity=velocity, carrier_id=pid, possession="team_a", path=[], height=0.0)
    state.update(restart_kicker=None, restart=None, my_team="team_a", my_player_id=pid, tick=300, ticks_remaining=10500)
    sandbox = RestrictedPythonSandbox(timeout_ms=500.0)
    sandbox.compile(pid, compile_tactic("formation: 4-3-3"))
    result = sandbox.execute(pid, state, {**player, **state["players"][pid]}, [])
    assert result.status.name == "SUCCESS", result.error_message
    return result.action


@pytest.mark.parametrize("spot, velocity, axis", [((103.0, 10.0), (0.75, 0.0), "dx"), ((70.0, 66.5), (0.3, 0.6), "dy")])
def test_a_man_running_at_a_line_does_not_take_the_ball_over_it(spot, velocity, axis):
    action = _carrier_near_a_line(spot, velocity)
    assert type(action).__name__ != "Move" or getattr(action, axis) <= 0.05


# ---- the man on the ball: he looks at what is in front of him, not only at the goal
ELEVEN = [(5, 34), (38, 8), (30, 26), (30, 42), (38, 60), (40, 34), (52, 20), (52, 48), (66, 8), (70, 34), (66, 60)]
BLOCK = [(100, 34), (78, 56), (78, 42), (78, 28), (78, 12), (68, 48), (68, 36), (68, 22), (62, 10), (58, 32), (62, 56)]      # all behind the ball


def _takes_it(me: int, spot: tuple, theirs: list, ours: list = ELEVEN, start: int = 100, **more) -> tuple[float, float]:
    """Where he takes the ball while he may not kick yet, many times: metres forward and to the side per metre he runs."""
    ours = [spot if i == me else xy for i, xy in enumerate(ours)]
    moves = [a for a in _one_man(me, ours, theirs, spot, f"team_a_{me}", ticks=150, start=start, cooldown_remaining=3, **more) if type(a).__name__ == "Move"]
    way = sum(a.speed for a in moves) + 1e-9
    return sum(a.dx * a.speed for a in moves) / way, sum(a.dy * a.speed for a in moves) / way


def test_a_free_man_with_room_brings_the_ball_forward():
    forward, _ = _takes_it(2, (32.0, 28.0), BLOCK)
    assert forward > 0.4


def test_he_does_not_run_into_the_man_in_front_of_him():
    """With a whole team behind the ball and a man 3 m away he turns to the side or back; nobody in his way, and he goes on."""
    met = [(63.0, 34.0) if xy == (58, 32) else xy for xy in BLOCK]
    against, _ = _takes_it(5, (60.0, 34.0), met)
    open_, _ = _takes_it(5, (60.0, 34.0), [(66 if i else 100, 10 + 0.5 * i) for i in range(11)])
    assert against < 0.2 < open_


def test_he_takes_the_ball_away_from_the_man_beside_him():
    for y, sign in ((37.0, -1.0), (31.0, 1.0)):
        _, aside = _takes_it(5, (50.0, 34.0), [(50.5, y) if xy == (58, 32) else xy for xy in BLOCK])
        assert aside * sign > 0.1, (y, aside)


def test_against_few_defenders_he_goes_at_the_goal():
    """Three of us against three: every second counts. Against ten the same man looks for another way."""
    few = [(100, 34), (72, 26), (72, 42), (74, 34), (48, 10), (46, 30), (44, 40), (45, 55), (40, 20), (42, 48), (38, 34)]
    ours = [*ELEVEN[:9], (62, 46), (62, 22)]
    many, _ = _takes_it(8, (56.0, 34.0), BLOCK, ours)
    break_, _ = _takes_it(8, (56.0, 34.0), few, ours)
    assert break_ > 0.5 and break_ > many + 0.3


def test_a_winger_alone_on_the_wing_waits_for_the_others():
    """Nobody is in the box yet: he does not run down to the goal line for its own sake."""
    theirs = [(103, 34), (92, 14), (90, 28), (91, 40), (88, 50), (78, 38), (77, 28), (76, 46), (70, 14), (62, 30), (62, 44)]
    alone, _ = _takes_it(8, (88.0, 8.0), theirs)
    company = [*ELEVEN[:6], (80, 26), (90, 32), (66, 8), (94, 36), (92, 44)]
    joined, _ = _takes_it(8, (88.0, 8.0), theirs, company)
    assert alone < 0.5 and joined > alone + 0.2


def test_the_score_near_the_end_changes_what_he_does():
    late = 10500
    ahead, _ = _takes_it(5, (60.0, 34.0), BLOCK, start=late, score=(1, 0))
    behind, _ = _takes_it(5, (60.0, 34.0), BLOCK, start=late, score=(0, 1))
    assert behind > ahead


def test_a_dribbler_goes_at_a_man_who_is_alone_not_at_two():
    others = [(104, 34), (84, 40), (84, 50), (82, 60), (70, 40), (70, 50), (66, 36), (64, 44), (60, 34)]
    ours = [(75.0, 12.0) if i == 8 else xy for i, xy in enumerate(ELEVEN)]

    def goes_at_him(theirs, dribbling):
        moves = [a for start in range(100, 9000, 700) for a in _one_man(8, ours, theirs, (75.0, 12.0), "team_a_8", ticks=8, start=start, cooldown_remaining=3, dribbling=dribbling)
                 if type(a).__name__ == "Move"]
        return sum(a.speed > 0.6 and a.dx > 0.6 for a in moves) / len(moves)
    one, two = goes_at_him([*others, (80, 13), (62, 56)], 15), goes_at_him([*others, (80, 13), (83, 16)], 15)
    clumsy = goes_at_him([*others, (80, 13), (62, 56)], 9)
    assert one > 0.5 and two < one - 0.3 and clumsy < 0.2


@pytest.mark.parametrize("setting, little, much, way", [
    ("players: {{LW: {{run_with_ball: {}}}}}", "outside", "inside", 1), ("team: {{passing: {}}}", "much_shorter", "much_more_direct", 0),
    ("team: {{possession: {}}}", "keep_it", "take_risks", 0)])
def test_the_coach_changes_where_he_takes_it(setting, little, much, way):
    """Inside or outside; to the side and out of trouble, or forward."""
    wing = [(103, 34), (77, 11), (88, 28), (88, 40), (84, 50), (76, 38), (75, 28), (74, 46), (66, 14), (62, 30), (62, 44)]
    where = (8, (75.0, 10.0), wing) if way else (5, (50.0, 34.0), BLOCK)
    less, more = (_takes_it(*where, more=setting.format(option))[way] for option in (little, much))
    assert more > less + 0.1


def _after_a_moment(me: int, spot: tuple, theirs: list, vx: float, ours: list | None = None, ticks: int = 26, **more) -> tuple[float, float]:
    """Where he is a few seconds later if he runs as he wants to and the others stay where they are."""
    from src.orchestration.cli.generate_strategy import _smoke_situations
    state, player, _ = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=37.7, goal_bottom=30.3)
    roles = ["GK"] + ["DEF"] * 4 + ["MID"] * 3 + ["FWD"] * 3
    ours = [spot if i == me else xy for i, xy in enumerate(ours or ELEVEN)]
    pid, sandbox, (x, y), (u, v) = f"team_a_{me}", RestrictedPythonSandbox(timeout_ms=500.0), spot, (vx, 0.0)
    sandbox.compile(pid, compile_tactic("formation: 4-3-3\n" + more.pop("text", "")))
    for tick in range(100, 100 + ticks):
        state["players"] = {f"{t}_{i}": {**man, "player_id": f"{t}_{i}", "team": t, "role": roles[i], "has_ball": f"{t}_{i}" == pid, "velocity": (0.0, 0.0),
                                         "position": tuple(map(float, xy))} for t, side in (("team_a", ours), ("team_b", theirs)) for i, xy in enumerate(side)}
        state["players"][pid].update(position=(x, y), velocity=(u, v))
        state["ball"].update(position=(x, y), velocity=(u, v), carrier_id=pid, possession="team_a", path=[], height=0.0)
        state.update(my_team="team_a", my_player_id=pid, tick=tick, ticks_remaining=10800 - tick, restart_kicker=None, restart=None, substitutions=None)
        result = sandbox.execute(pid, state, {**player, **state["players"][pid], "cooldown_remaining": 3, **more}, [])
        assert result.status.name == "SUCCESS", result.error_message
        action = result.action
        wx, wy = (action.dx * action.speed * 0.8, action.dy * action.speed * 0.8) if type(action).__name__ == "Move" else (0.0, 0.0)
        size = ((wx - u) ** 2 + (wy - v) ** 2) ** 0.5
        k = min(1.0, 0.06 / (size + 1e-9))
        u, v = u + (wx - u) * k, v + (wy - v) * k
        x, y = x + u, y + v
    return x, y


def test_a_winger_goes_past_a_man_who_stands_off():
    """The defender waits 5 m away: he runs at him and is past him, close by, not in a wide circle."""
    theirs = [(103, 34), (80, 12), (92, 30), (92, 40), (88, 50), (76, 38), (72, 30), (74, 46), (66, 22), (62, 30), (62, 44)]
    company = [*ELEVEN[:6], (80, 26), (90, 32), (66, 8), (90, 36), (89, 44)]
    past = 0
    for y in (10.0, 11.0, 12.0, 13.0, 14.0):
        x, _ = _after_a_moment(8, (75.0, y), theirs, 0.35, company, dribbling=18, speed=16, text="players: {LW: {dribbling: more}}")
        past += x > 81.0
    assert past >= 4


@pytest.mark.parametrize("possession", ["normal", "keep_it"])
def test_a_free_winger_crosses_when_they_are_there(possession):
    """Four of his side are in the box and nobody is near him: it gets no better by waiting, not even for a side that likes the ball."""
    ours = [(40, 34), (50, 58), (47, 26), (47, 42), (52, 10), (56, 34), (92, 27), (90, 44), (92, 6), (92, 34), (91, 40)]
    theirs = [(103, 34), (94, 28), (94, 34), (94, 41), (92, 16), (88, 26), (86, 36), (90, 46), (70, 34), (88, 20), (60, 20)]
    actions = _one_man(8, ours, theirs, (92.0, 6.0), "team_a_8", ticks=25, more=f"team: {{possession: {possession}}}\nplayers: {{LW: {{role: winger}}}}")
    crosses = [a for a in actions if type(a).__name__ == "Pass" and a.target_pos[0] > 88 and abs(a.target_pos[1] - 34) < 13]
    assert len(crosses) > 4


# ---- before the ball arrives he has looked
def _ball_comes(me: int, ours: list, theirs: list, start: tuple, ball: tuple, last: str, running: dict | None = None, ticks: int = 40, **his) -> list:
    """What `me` wants to do at once with a low ball that rolls to him from `ball` at 11 m/s, in many matches. `last` has played it."""
    from src.orchestration.cli.generate_strategy import _smoke_situations
    state, player, _ = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=37.7, goal_bottom=30.3)
    roles = ["GK"] + ["DEF"] * 4 + ["MID"] * 3 + ["FWD"] * 3
    pid, sandbox, wishes = f"team_a_{me}", RestrictedPythonSandbox(timeout_ms=500.0), []
    source, (x, y) = compile_tactic("formation: 4-3-3"), start
    way = math.dist(start, ball)
    ball = (x + (ball[0] - x) / way * 1.6, y + (ball[1] - y) / way * 1.6)       # the last moment before it is there
    way = 1.6
    for match in range(ticks):
        sandbox.compile(pid, source)
        for step in (0, 1):       # first the other man has the ball, then it is on its way
            where = ball if step else ours[int(last.split("_")[-1])]
            v = ((x - ball[0]) / way * 1.1, (y - ball[1]) / way * 1.1) if step else (0.0, 0.0)
            state["players"] = {f"{t}_{i}": {**man, "player_id": f"{t}_{i}", "team": t, "role": roles[i], "has_ball": not step and f"{t}_{i}" == last,
                                             "velocity": (running or {}).get(f"{t}_{i}", (0.0, 0.0)), "position": tuple(map(float, xy))}
                                for t, side in (("team_a", ours), ("team_b", theirs)) for i, xy in enumerate(side)}
            state["ball"].update(position=where, velocity=v, carrier_id=None if step else last, possession=None if step else "team_a", height=0.0,
                                 path=[(ball[0] + 2 * n * v[0], ball[1] + 2 * n * v[1], 0.0) for n in range(12)] if step else [])
            state.update(my_team="team_a", my_player_id=pid, tick=100 + 317 * match + step, ticks_remaining=10700 - 317 * match, restart_kicker=None, restart=None, substitutions=None)
            result = sandbox.execute(pid, state, {**player, **state["players"][pid], "cooldown_remaining": 0, "passing": 15, "vision": 15, "decisions": 15, **his}, [])
            assert result.status.name == "SUCCESS", result.error_message
        wishes.append(getattr(result.action, "touch", None))
    return wishes


def _plays_on(wishes: list) -> float:
    return sum(type(w).__name__ == "Pass" for w in wishes) / len(wishes)


TWO_LINES = [(5, 34), (38, 8), (30, 26), (30, 42), (38, 60), (50, 34), (56, 22), (54, 48), (72, 8), (70, 34), (70, 60)]
FAR_OFF = [(100, 34), (84, 56), (84, 42), (84, 28), (84, 12), (76, 48), (76, 36), (76, 22), (74, 10), (64, 40), (74, 58)]


def test_he_plays_it_on_when_somebody_comes_and_takes_it_when_nobody_does():
    ball, spot = (46.5, 30.0), (50.0, 34.0)
    free = _plays_on(_ball_comes(5, TWO_LINES, FAR_OFF, spot, ball, "team_a_2"))
    close = [(53.0, 35.0) if xy == (64, 40) else xy for xy in FAR_OFF]
    pressed = _plays_on(_ball_comes(5, TWO_LINES, close, spot, ball, "team_a_2", {"team_b_9": (-0.4, 0.0)}))
    assert pressed > 0.4 and pressed > free + 0.2


def test_who_does_not_look_controls_it_first():
    ball, spot = (46.5, 30.0), (50.0, 34.0)
    close = [(53.0, 35.0) if xy == (64, 40) else xy for xy in FAR_OFF]
    sees, blind = (_plays_on(_ball_comes(5, TWO_LINES, close, spot, ball, "team_a_2", {"team_b_9": (-0.4, 0.0)}, vision=n, decisions=n, passing=n)) for n in (17, 6))
    assert sees > blind + 0.2


def test_the_wall_pass_goes_back_to_the_man_who_runs():
    """He has played it to the striker, who has a man at his back, and runs past his own: the ball comes back into his way at once."""
    ours = [(62.0, 26.0) if i == 6 else (70.0, 30.0) if i == 9 else xy for i, xy in enumerate(TWO_LINES)]
    theirs = [(100, 34), (84, 56), (84, 42), (82, 20), (84, 8), (76, 48), (72, 30.5), (60, 24), (73, 9), (60, 44), (72, 58)]
    wishes = _ball_comes(9, ours, theirs, (70.0, 30.0), (66.5, 28.2), "team_a_6", {"team_a_6": (0.6, 0.05)})
    there = [w for w in wishes if type(w).__name__ == "Pass"]
    assert len(there) > 0.3 * len(wishes) and sum(w.target_pos[0] > 63.0 and 20.0 < w.target_pos[1] < 32.0 for w in there) > 0.5 * len(there)


def test_a_pass_is_judged_by_where_the_defender_will_be():
    """A defender beside the way of the ball: running into it he makes the pass worse than running out of it."""
    ours = [(5, 34), (38, 8), (30, 26), (30, 42), (38, 60), (50, 34), (52, 14), (62, 46), (30, 4), (40, 50), (34, 62)]
    theirs = [(100, 34), (84, 56), (84, 42), (84, 28), (84, 12), (80, 50), (80, 36), (80, 22), (80, 10), (56.5, 37.5), (78, 60)]
    tell = """code: |
  def on_ball(g):
      there = [x[5] for x in g['options']() if abs(x[2][0] - 62) < 3 and abs(x[2][1] - 46) < 3 and x[4] is None]
      return Clear(angle=100.0 * max(there + [0.0]), power=1)
"""

    def chance(vy):
        return sum(a.angle for a in _one_man(5, ours, theirs, (50.0, 34.0), "team_a_5", ticks=10, more=tell, moving={"team_b_9": (0.0, vy)})) / 1000.0
    into, still, out = chance(0.35), chance(0.0), chance(-0.35)
    assert into < still - 0.05 and into < out - 0.1


def test_the_switch_goes_to_the_free_man_not_to_the_marked_one():
    """The winger over there has a man beside him, the full-back outside him has nobody within 15 m."""
    ours = [(23, 32), (51, 2), (44, 16), (41, 42), (60, 66), (41, 26), (49, 23), (61, 25), (71, 2), (72, 22), (70.5, 52)]
    theirs = [(95, 32), (71, 50), (71, 30), (72, 21), (71, 6), (57, 15), (55, 24), (61, 23), (49, 3), (48, 20), (44, 17)]
    tell = """code: |
  def on_ball(g):
      free = max([x[1] for x in g['options']() if x[2][1] > 58.0] + [0.0])
      marked = max([x[1] for x in g['options']() if 44.0 < x[2][1] <= 58.0 and x[2][0] > 64.0] + [0.0])
      return Clear(angle=1000.0 * (free - marked), power=1)
"""
    better = [a.angle for start in range(100, 6000, 500) for a in _one_man(6, ours, theirs, (49.0, 23.0), "team_a_6", ticks=2, start=start, more=tell, vision=19)]
    assert min(better) >= 0.0 and sum(b > 5.0 for b in better) > 0.5 * len(better), better      # now and then he does not look over there at all


def test_he_keeps_a_man_off_who_only_stands_there_and_plays_it_when_he_comes():
    """The striker with his back to goal: with a man standing behind him he shields the ball, with one running at him he lays it off."""
    ours = [(5, 34), (55, 8), (45, 26), (45, 42), (55, 60), (52, 34), (62, 24), (62, 44), (74, 10), (78, 34), (74, 58)]

    def lays_it_off(there, velocity, **his):
        theirs = [(103, 34), (84, 54), (84, 24), there, (84, 12), (72, 50), (70, 28), (72, 18), (66, 8), (60, 34), (66, 58)]
        actions = [a for start in range(100, 9000, 700) for a in _one_man(9, ours, theirs, (78.0, 34.0), "team_a_9", ticks=20, start=start, moving={"team_b_3": velocity}, **his)[14:]]
        return sum(type(a).__name__ == "Pass" for a in actions) / len(actions)
    stands, runs = lays_it_off((80.2, 34.5), (0.0, 0.0), strength=13, dribbling=13), lays_it_off((80.2, 34.5), (-0.45, 0.0), strength=13, dribbling=13)
    weak = lays_it_off((80.2, 34.5), (0.0, 0.0), strength=7, dribbling=8)
    assert runs > stands + 0.1 and weak > stands


def test_a_winger_crosses_to_somebody_not_into_the_box():
    """High over them only if one of his own can be there; with nobody near the goal he keeps it or plays it back."""
    theirs = [(103, 34), (95, 27), (95, 34), (94, 41), (90, 14), (86, 30), (86, 38), (84, 46), (74, 34), (84, 18), (66, 30)]
    before = [(40, 34), (50, 58), (47, 26), (47, 42), (74, 8), (56, 34), (76, 24), (76, 40), (88, 6), (78, 33), (76, 56)]
    there = [(40, 34), (50, 58), (47, 26), (47, 42), (74, 8), (56, 34), (91, 28), (76, 40), (88, 6), (94, 33), (93, 41)]

    def high(ours):
        actions = [a for start in range(100, 9000, 700) for a in _one_man(8, ours, theirs, (88.0, 6.0), "team_a_8", ticks=24, start=start, more="players: {LW: {role: winger}}")[18:]]
        return sum(type(a).__name__ == "Pass" and (a.loft or 0) > 10 and a.target_pos[0] > 86 and abs(a.target_pos[1] - 34) < 15 for a in actions) / len(actions)
    assert high(there) > 0.2 and high(before) < 0.1


TELL = """code: |
  def on_ball(g):
      found = g['options']()
      far = [x for x in found if abs(x[2][1] - g['position'][1]) > 28.0]
      return Pass(target_pos=(1000.0 * (max([x[1] for x in found]) - found[0][1]), float(len(far) > 0)), power=1)
"""
PLAYED = [(23, 32), (51, 2), (44, 16), (41, 42), (60, 66), (41, 26), (49, 23), (61, 25), (71, 2), (72, 22), (70.5, 52)]
AGAINST = [(95, 32), (71, 50), (71, 30), (72, 21), (71, 6), (57, 15), (55, 24), (61, 23), (49, 3), (48, 20), (44, 17)]


def _head(**his) -> tuple[float, float]:
    """What his choice gives away against the best pass he sees, and how often he sees the far side."""
    told = [a.target_pos for start in range(100, 9000, 150) for a in _one_man(6, PLAYED, AGAINST, (49.0, 23.0), "team_a_6", start=start, more=TELL, **his)]
    return sum(t[0] for t in told) / len(told), sum(t[1] for t in told) / len(told)


def test_vision_finds_the_far_side():
    seen = [_head(vision=n)[1] for n in (9, 14, 19)]
    assert seen[0] < seen[1] - 0.1 < seen[2] - 0.2


def test_poor_decisions_are_worse_choices():
    given_away = [_head(decisions=n)[0] for n in (9, 14, 19)]
    assert given_away[0] > 1.5 * given_away[1] > 3.0 * given_away[2]


def test_a_calm_man_chooses_better_with_somebody_on_him():
    """The same moment, a man 1.5 m away: without nerves he finds the better pass, a nervous one often does not. Alone they are equal."""
    close = [(50.3, 24.0) if xy == (55, 24) else xy for xy in AGAINST]

    def gives_away(theirs, composure):
        told = [a.target_pos[0] for start in range(100, 9000, 150) for a in _one_man(6, PLAYED, theirs, (49.0, 23.0), "team_a_6", start=start, more=TELL, composure=composure)]
        return sum(told) / len(told)
    assert gives_away(close, 8) > 1.4 * gives_away(close, 18)
    alone = [(30.0, 60.0) if math.dist(xy, (49, 23)) < 7 else xy for xy in AGAINST]
    assert gives_away(alone, 8) < 1.2 * gives_away(alone, 18) + 1e-6


FRONT = [(5, 34), (55, 8), (45, 26), (45, 42), (55, 60), (52, 34), (62, 24), (62, 44), (74, 10), (90, 34), (74, 58)]
AWAY = [(80, 10), (66, 30), (66, 40), (64, 20), (62, 50), (58, 28), (58, 40), (60, 60), (56, 34)]


def _in_front_of_goal(man, seeds=range(100, 9000, 700), **his):
    """The striker 15 m from goal with one man at `man`: what he does in the first second, one list for each start."""
    theirs = [(103, 34), man, *AWAY]
    return [_one_man(9, FRONT, theirs, (90.0, 34.0), "team_a_9", ticks=14, start=start, **his) for start in seeds]


def test_a_finisher_makes_room_before_he_shoots():
    """A man right in the way: who has the calm and the feet takes it half a metre aside, others shoot into him."""
    def aside(**his):
        moves = [[a for a in tries if type(a).__name__ == "Move" and abs(a.dy) > 0.75] for tries in _in_front_of_goal((92.6, 34.0), shooting=16, **his)]
        return sum(len(m) > 2 for m in moves) / len(moves)
    good, poor = aside(composure=18, dribbling=17, decisions=17), aside(composure=7, dribbling=8, decisions=8)
    assert good > 0.4 and good > poor + 0.2


def test_with_the_way_open_he_shoots_at_once():
    first = [type(tries[0]).__name__ for tries in _in_front_of_goal((86.0, 30.0), shooting=16, composure=17, decisions=16)]
    assert first.count("Shoot") > 0.7 * len(first)


def _keeper(ball, carrier, theirs, ours=None, path=None, height=0.0, ticks=12, **his):
    """What our keeper does. We defend x = 0."""
    ours = ours or [(2.5, 34), (12, 20), (12, 30), (12, 38), (12, 48), (24, 34), (30, 24), (30, 44), (45, 12), (50, 34), (45, 56)]
    from src.orchestration.cli.generate_strategy import _smoke_situations
    state, player, _ = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=37.7, goal_bottom=30.3)
    roles = ["GK"] + ["DEF"] * 4 + ["MID"] * 3 + ["FWD"] * 3
    state["players"] = {f"{t}_{i}": {**man, "player_id": f"{t}_{i}", "team": t, "role": roles[i], "has_ball": f"{t}_{i}" == carrier, "velocity": (0.0, 0.0),
                                     "position": tuple(map(float, xy))} for t, side in (("team_a", ours), ("team_b", theirs)) for i, xy in enumerate(side)}
    state["ball"].update(position=ball, velocity=(0.0, 0.0), carrier_id=carrier, possession="team_b", path=path or [], height=height)
    sandbox, out = RestrictedPythonSandbox(timeout_ms=500.0), []
    sandbox.compile("team_a_0", compile_tactic("formation: 4-3-3"))
    for start in range(100, 6000, 500):
        for tick in range(start, start + ticks):
            state.update(my_team="team_a", my_player_id="team_a_0", tick=tick, ticks_remaining=10800 - tick, restart_kicker=None, restart=None, substitutions=None)
            result = sandbox.execute("team_a_0", state, {**player, **state["players"]["team_a_0"], "height_cm": 188, "jumping": 14, "save": 15, **his}, [])
            assert result.status.name == "SUCCESS", result.error_message
        out.append(result.action)
    return out


FAR_UP = [(100, 34), (70, 10), (70, 28), (70, 40), (70, 58), (50, 34), (45, 22), (45, 46), (40, 8), (28, 30), (40, 60)]


def _cross(spot, high_at):
    """A high ball from the wing that comes down at `spot`: at 2.5 m after `high_at` seconds."""
    return [(spot[0] + 1.0, spot[1] + 9.0 * (high_at - 0.2 * n), max(0.1, 2.5 + 4.5 * (high_at - 0.2 * n))) for n in range(10)]


def test_the_keeper_comes_for_a_cross_that_is_his_and_stays_for_one_that_is_not():
    def comes(theirs, path, **his):
        return sum(type(a).__name__ == "Move" and a.speed > 0.9 for a in _keeper(path[0][:2], None, theirs, path=path, height=path[0][2], **his)) / 12
    alone, crowd = [*FAR_UP], [(100, 34), (7, 33), (7, 35.5), (8, 34), (6, 36), *FAR_UP[5:]]
    path = _cross((5.5, 35.0), 1.2)
    assert comes(alone, path) == 1.0
    assert comes(crowd, _cross((9.0, 35.0), 1.0)) < 0.3


def test_he_goes_down_at_the_feet_of_a_man_who_lets_it_run():
    def rushes(away):
        theirs = [*FAR_UP[:9], (9.0 + away, 34.0), FAR_UP[10]]
        back = [(5.5, 34), (30, 20), (30, 30), (30, 38), (30, 48), (40, 34), (40, 24), (40, 44), (45, 12), (50, 34), (45, 56)]
        return sum(type(a).__name__ == "Move" and a.speed > 0.9 and a.dx > 0.5 for a in _keeper((9.0, 34.0), "team_b_9", theirs, ours=back))
    assert rushes(2.0) == 12 and rushes(0.4) == 0


def test_in_front_of_a_shot_he_stands_still():
    theirs = [*FAR_UP[:9], (18.0, 34.0), FAR_UP[10]]
    ours = [(7.0, 34.4), (12, 20), (12, 30), (12, 38), (12, 48), (24, 34), (30, 24), (30, 44), (45, 12), (50, 34), (45, 56)]
    assert all(type(a).__name__ == "Hold" for a in _keeper((17.5, 34.0), "team_b_9", theirs, ours=ours))
