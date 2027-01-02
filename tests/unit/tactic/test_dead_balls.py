"""Where both teams are when a corner, a throw-in near the box or a goal kick is played: every place needs a reason (docs/thinking.md)."""
import math

import pytest

from src.foundation.sandbox.namespace import make_restricted_globals
from src.orchestration.cli.generate_strategy import _smoke_situations
from src.tactic import compile_tactic

ROLES = ["GK"] + ["DEF"] * 4 + ["MID"] * 3 + ["FWD"] * 3
HEADERS = {2: 17, 3: 16, 9: 17, 6: 13}      # the centre-backs and the striker are the men for high balls


def _wait(kind, spot, ours="", theirs="", score=(0, 0), left=10000, seconds=None, up=(), played=None, stay=(56.0, 20.0), asks=None, strength=16, foot="right"):
    """Both teams walk to their places while the ball waits at `spot`. team_a takes it and attacks the goal at x = 105; `up` stay near the halfway
    line whatever they are told. Returns {player: place}, seen from the middle of that goal: metres out from the line, metres to the side of the ball.
    With a list as `played` the taker has the ball in the end; the place he plays it to, how high, how fast everybody runs then (m/s) and how it is curled are added there.
    Everybody who wants to take it is added to `asks`."""
    seconds = seconds or {"corner_kick": 8.0}.get(kind, 6.0)      # so long a taker waits for his men
    state, player, _ = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=37.66, goal_bottom=30.34)
    P = state["players"] = {}
    for team in ("team_a", "team_b"):
        for i, role in enumerate(ROLES):
            x = (3.0 if team == "team_a" else 103.0) if i == 0 else {"DEF": 72.0, "MID": 82.0, "FWD": 92.0}[role] if team == "team_a" else {"DEF": 90.0, "MID": 82.0, "FWD": 68.0}[role]
            x -= 45.0 if kind == "goal_kick" and i else max(0.0, 82.0 - spot[0]) if kind == "throw_in" and i else 0.0
            air = HEADERS.get(i, 9)
            P[f"{team}_{i}"] = {**man, "player_id": f"{team}_{i}", "team": team, "role": role, "has_ball": False, "velocity": (0.0, 0.0), "position": (x, 6.0 + 5.6 * i if i else 34.0),
                                "heading": air, "jumping": air, "height_cm": 172 + air, "speed": 10 + i % 5, "strength": strength, "foot": foot}
    for pid in up:
        P[pid]["position"] = (stay[0], stay[1] + 3.0 * (int(pid[-1]) - (6 if stay[0] < 50.0 else 0)))
    state["ball"].update(position=spot, velocity=(0.0, 0.0), carrier_id=None, possession=None, path=[], height=0.0)
    state["substitutions"] = None
    state["score"] = {"team_a": score[0], "team_b": score[1]}
    decide = {}
    for pid in P:
        scope = make_restricted_globals()
        exec(compile(compile_tactic("formation: 4-3-3\n" + (ours if pid.startswith("team_a") else theirs)), "<tactic>", "exec"), scope)  # noqa: S102
        decide[pid] = scope["decide"]
    taker = "team_a_0" if kind == "goal_kick" else "team_a_7"
    for tick in range(1000, 1000 + int(10 * seconds) + (0 if played is None else 30)):
        if tick >= 1000 + int(10 * seconds):
            state["ball"].update(carrier_id=taker, possession="team_a")
            P[taker].update(has_ball=True, position=spot)
        moves = {}
        for pid, one in P.items():
            state.update(restart_kicker=taker, restart={"type": kind, "team": "team_a", "spot": spot, "taker": taker}, my_team=pid[:6], my_player_id=pid, tick=tick, ticks_remaining=left)
            moves[pid] = decide[pid](state, {**player, **one}, [])
            if type(moves[pid]).__name__ == "Take" and tick < 1010:
                asked = pid
                if asks is not None:
                    asks.append(pid)
        if type(moves[taker]).__name__ == "Pass":
            played += [moves[taker].target_pos, moves[taker].loft, {pid: 10.0 * math.hypot(*one["velocity"]) for pid, one in P.items()}, moves[taker].curve]
            break
        taker = asked if kind == "corner_kick" else taker
        for pid, one in P.items():
            action, (x, y) = moves[pid], one["position"]
            if pid == taker:
                step = (spot[0] - x, spot[1] - y)
            elif type(action).__name__ != "Move" or pid in up:
                step = (0.0, 0.0)
            else:
                step = (action.dx, action.dy)
            long = math.hypot(*step)
            pace = min(0.8 * (1.0 if pid == taker else getattr(action, "speed", 0.0)), long if pid == taker else 9.0)
            one["velocity"] = (step[0] / long * pace, step[1] / long * pace) if long > 0.01 else (0.0, 0.0)
            one["position"] = (x + one["velocity"][0], y + one["velocity"][1])
    side = 1.0 if spot[1] > 34.0 else -1.0
    return {pid: (105.0 - one["position"][0], (one["position"][1] - 34.0) * side) for pid, one in P.items() if pid != taker}


def _team(places, team):
    return {pid: p for pid, p in places.items() if pid.startswith(team) and not pid.endswith("_0")}


def _in_box(p):
    return p[0] < 16.5 and abs(p[1]) < 20.2


def _in_goal_area(p):
    return p[0] < 6.5 and abs(p[1]) < 9.2


@pytest.mark.parametrize("corner", [(105.0, 0.0), (105.0, 68.0)])
def test_everybody_helps_at_a_corner_whatever_his_role_in_the_squad(corner):
    """Wingers are listed as forwards: they had no job and stood where they stand in open play."""
    places = _wait("corner_kick", corner)
    us = _team(places, "team_b")
    assert sum(map(_in_box, us.values())) >= 8 and max(p[0] for p in us.values()) < 24
    assert sum(map(_in_goal_area, us.values())) >= 3
    assert any(p[0] < 6 and 3 < p[1] < 8 for p in us.values()), "the near post"
    assert any(12 < p[0] < 21 and abs(p[1]) < 9 for p in us.values()), "the second ball"


def test_nobody_in_the_box_is_without_a_marker():
    places = _wait("corner_kick", (105.0, 0.0), theirs="team: {corner_defence: man_to_man}")
    us = _team(places, "team_b")
    for pid, p in _team(places, "team_a").items():
        if _in_box(p):
            assert min(math.dist(p, q) for q in us.values()) < 2.5, pid
    # The best header takes one of their best.
    tall = min(("team_a_2", "team_a_3", "team_a_9"), key=lambda pid: math.dist(places[pid], places["team_b_2"]))
    assert math.dist(places[tall], places["team_b_2"]) < 2.5


def test_a_good_header_stands_in_the_middle_of_the_goal_area():
    """Men who follow men are late: one has the ball in front of him, and the runners have to come through him."""
    places = _wait("corner_kick", (105.0, 0.0))
    assert [p for p in _team(places, "team_b").values() if 4.0 < p[0] < 7.0 and -2.5 < p[1] < 1.5]


def test_the_coach_chooses_between_men_and_zones():
    count = {how: sum(map(_in_goal_area, _team(_wait("corner_kick", (105.0, 0.0), theirs=f"team: {{corner_defence: {how}}}"), "team_b").values())) for how in ("man_to_man", "mixed", "zonal")}
    assert count["man_to_man"] < count["mixed"] < count["zonal"] and count["zonal"] >= 5, count


def test_somebody_stays_up_only_for_a_reason():
    def upfield(**situation):
        return sum(p[0] > 35 for p in _team(_wait("corner_kick", (105.0, 0.0), **situation), "team_b").values())

    assert upfield() == 0
    assert upfield(theirs="team: {after_winning_the_ball: counter}") == 1
    assert upfield(score=(1, 0), left=100) == 1, "a goal behind and no time left"
    assert upfield(theirs="team: {after_winning_the_ball: counter}", score=(0, 1), left=60) == 0, "a goal ahead at the end: all help"


def test_the_attackers_come_from_different_places_and_some_stay_at_home():
    us = _team(_wait("corner_kick", (105.0, 0.0)), "team_a")
    assert sum(p[0] < 20 and abs(p[1]) < 12 for p in us.values()) >= 5
    assert sum(p[0] < 4.5 and abs(p[1]) < 3.5 for p in us.values()) == 1, "one in front of the keeper"
    assert sum(p[0] > 24 for p in us.values()) == 2
    close = [(a, b) for a in us for b in us if a < b and math.dist(us[a], us[b]) < 1.0]
    assert not close, close


@pytest.mark.parametrize("target", ["near_post", "middle", "far_post"])
def test_a_corner_is_rehearsed(target):
    """Four wait in a bunch and burst apart when the taker gives the sign: when he strikes it they are on their way. It comes hard, not as a lob."""
    places = _wait("corner_kick", (105.0, 0.0), ours=f"team: {{corners: {target}}}")
    bunch = [p for p in _team(places, "team_a").values() if p[0] > 5.0 and _in_box(p)]
    assert len(bunch) == 4 and max(math.dist(a, b) for a in bunch for b in bunch) < 7.0, bunch
    played = []
    _wait("corner_kick", (105.0, 0.0), ours=f"team: {{corners: {target}}}", played=played)
    assert sum(pace > 4.5 for pid, pace in played[2].items() if pid.startswith("team_a")) >= 2, played[2]
    assert played[1] < 29.0


def test_man_to_man_their_best_header_has_one_in_front_of_him_as_well():
    def near(coach):
        places = _wait("corner_kick", (105.0, 0.0), theirs=f"team: {{corner_defence: {coach}}}")
        return sum(math.dist(places["team_a_2"], p) < 1.8 for p in _team(places, "team_b").values())

    assert near("man_to_man") >= 2


def test_one_man_more_at_home_than_they_leave_up():
    places = _wait("corner_kick", (105.0, 0.0), up=("team_b_8", "team_b_10"))
    us = _team(places, "team_a")
    assert sum(p[0] > 40 for p in us.values()) == 3
    for up in ("team_b_8", "team_b_10"):
        assert min(math.dist(places[up], p) for p in us.values()) < 5.0


@pytest.mark.parametrize("corner", [(105.0, 0.0), (105.0, 68.0)])
def test_the_coach_gets_his_short_corners(corner):
    """Somebody answers, and it is played short all the same: they have to stay 9 m from the ball, and we are two against one."""
    long, short = [], []
    _wait("corner_kick", corner, ours="team: {corners: penalty_spot}", played=long)
    _wait("corner_kick", corner, ours="team: {corners: short}", played=short)
    assert math.dist(short[0], corner) < 9.0 < 25.0 < math.dist(long[0], corner)


def test_a_short_corner_needs_a_man_and_an_answer():
    places = _wait("corner_kick", (105.0, 0.0), ours="team: {corners: short}")
    flag = (0.0, 34.0)
    near = [p for p in _team(places, "team_a").values() if math.dist(p, flag) < 11]
    assert len(near) == 1
    assert min(math.dist(near[0], p) for p in _team(places, "team_b").values()) < 6.5, "the Laws keep him 9 m from the ball"


def test_a_throw_in_near_the_box_is_half_a_corner():
    us = _team(_wait("throw_in", (93.0, 0.5)), "team_b")
    assert sum(p[0] < 14 and abs(p[1]) < 11 for p in us.values()) >= 3, "in front of the goal"
    assert sum(math.dist(p, (12.0, 33.5)) < 25 for p in us.values()) >= 3, "and at the line"


def test_a_long_goal_kick_is_not_awaited_in_front_of_the_own_goal():
    def ours(text):
        return sorted(105.0 - p[0] for p in _team(_wait("goal_kick", (5.5, 34.0), ours=text, seconds=5.0), "team_a").values())      # metres from the own goal

    long, short = ours("players: {goalkeeper: {distribution: long}}"), ours("")
    assert sum(long[:4]) / 4 > sum(short[:4]) / 4 + 5


def test_nobody_is_free_at_the_far_post():
    """With as many attackers in the box as the usual tactic sends, each of them has somebody near him."""
    places = _wait("corner_kick", (105.0, 0.0))
    ours, theirs = _team(places, "team_a").values(), _team(places, "team_b").values()
    free = [p for p in ours if p[0] < 14 and abs(p[1]) < 12 and min(math.dist(p, q) for q in theirs) > 3.5]
    assert not free


def test_a_short_goal_kick_has_a_broad_back_line_and_an_empty_area():
    """The ball is ours at x = 0. Two centre-backs beside the box, the full-backs near the lines; the others wait outside the area."""
    places = _wait("goal_kick", (5.5, 34.0), theirs="team: {pressing: own_half}", seconds=9.0)
    ours, theirs = _team(places, "team_a"), _team(places, "team_b")
    back = [ours[f"team_a_{n}"] for n in (1, 2, 3, 4)]
    assert max(p[1] for p in back) - min(p[1] for p in back) > 45 and min(p[0] for p in back) > 70
    assert not [p for p in theirs.values() if p[0] > 88.0 and abs(p[1]) < 20.0]


def test_a_goal_kick_goes_long_when_they_all_stay_up():
    """Four forwards and midfielders stay in front of the area: nobody short is free, so our men go up to where it comes down."""
    short = _team(_wait("goal_kick", (5.5, 34.0), seconds=6.0), "team_a")
    long = _team(_wait("goal_kick", (5.5, 34.0), seconds=6.0, up=("team_b_6", "team_b_7", "team_b_8", "team_b_9"), stay=(24.0, 20.0)), "team_a")
    line = lambda men: sorted(p[0] for p in men.values())[-2]  # noqa: E731
    assert line(long) < line(short) - 8.0


@pytest.mark.parametrize("where, near", [((40.0, 0.0), 11.0), ((75.0, 68.0), 11.0)])
def test_somebody_shows_for_every_throw_in(where, near):
    """All over the pitch: a man close by, one behind the ball, and the others are there as well, one more than ours."""
    places = _wait("throw_in", where, seconds=6.0)
    ball = (105.0 - where[0], 34.0)
    ours, theirs = _team(places, "team_a").values(), _team(places, "team_b").values()
    assert min(math.dist(p, ball) for p in ours) < near
    assert [p for p in ours if p[0] > ball[0] + 3.0 and math.dist(p, ball) < 20.0], "somebody behind the ball"
    assert sum(math.dist(p, ball) < 21.0 for p in theirs) >= sum(math.dist(p, ball) < 18.0 for p in ours)


def test_five_go_into_the_box_for_a_free_kick_from_the_side():
    places = _wait("free_kick", (75.0, 14.0), seconds=7.0)
    assert sum(p[0] < 20.0 and abs(p[1]) < 20.2 for p in _team(places, "team_a").values()) >= 5


def test_a_free_kick_goes_to_where_they_run_not_to_where_they_stand():
    """Between the last men and the keeper: they start level with the line when it is played and are there when it is."""
    played = []
    places = _wait("free_kick", (75.0, 60.0), seconds=8.0, played=played)
    out = 105.0 - played[0][0]
    waiting = [p for p in _team(places, "team_a").values() if p[0] < 20.0 and abs(p[1]) < 12.0]
    assert out < 11.0 < min(p[0] for p in waiting) and len(waiting) >= 4


def test_somebody_is_behind_the_last_man_at_their_throw_in():
    """Nobody is offside from a throw-in: the back line does not leave a man behind it."""
    places = _wait("throw_in", (58.0, 0.5), seconds=3.0)
    attack, defence = _team(places, "team_a").values(), sorted(_team(places, "team_b").values())
    waiting = [p for p in attack if math.dist(p, (58.0, 0.5)) < 30]
    assert waiting and min(p[0] for p in defence) < min(p[0] for p in waiting) + 1.0


@pytest.mark.parametrize("kind", ["throw_in", "free_kick"])
def test_somebody_shuts_the_touchline(kind):
    """The markers stand towards the goal, which near the line means inside: one man stands down the line, or it is open."""
    places = _wait(kind, (58.0, 1.0), seconds=5.0)
    assert [p for p in _team(places, "team_b").values() if 26.5 < p[1] and 27.0 < p[0] < 44.5], "from the ball towards the goal, near the line"


def test_a_penalty_is_awaited_along_the_edge_of_the_area():
    """Both sides by turns at the area and the arc, ready for the rebound; some stay behind. Nobody waits on the wing."""
    places = _wait("penalty", (94.0, 34.0), seconds=8.0)
    ours, theirs = _team(places, "team_a"), _team(places, "team_b")
    for men, least in ((ours, 5), (theirs, 6)):
        assert sum(17.0 <= p[0] < 25.0 and abs(p[1]) < 19.0 for p in men.values()) >= least
        assert min(p[0] for p in men.values()) >= 16.5 and max(p[0] for p in men.values()) > 35.0


@pytest.mark.parametrize("coach", ["", "team: {corner_defence: man_to_man}"])
def test_somebody_guards_the_far_post(coach):
    places = _wait("corner_kick", (105.0, 0.0), theirs=coach)
    assert [p for p in _team(places, "team_b").values() if p[0] < 9.0 and -9.0 < p[1] < -1.5]


def test_nobody_stands_in_front_of_a_keeper_with_the_ball():
    """He cannot be tackled. A forward who is next to him goes back to where he is needed, at a walk or a jog."""
    state, player, _ = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=37.66, goal_bottom=30.34)
    state["players"] = {f"{t}_{i}": {**man, "player_id": f"{t}_{i}", "team": t, "role": role, "has_ball": False, "velocity": (0.0, 0.0),
                                     "position": (3.0 if t == "team_a" else 97.0, 34.0) if i == 0 else (40.0 + 5 * i if t == "team_a" else 60.0, 6.0 * i)}
                        for t in ("team_a", "team_b") for i, role in enumerate(ROLES)}
    P = state["players"]
    P["team_a_9"]["position"], P["team_b_0"]["has_ball"] = (95.5, 34.0), True
    state["ball"].update(position=(97.0, 34.0), velocity=(0.0, 0.0), carrier_id="team_b_0", possession="team_b", path=[], height=0.0, in_hands=True)
    scope = make_restricted_globals()
    exec(compile(compile_tactic("formation: 4-3-3\nteam: {pressing: everywhere}"), "<tactic>", "exec"), scope)  # noqa: S102
    for tick in range(1000, 1030):
        state.update(my_team="team_a", my_player_id="team_a_9", tick=tick, ticks_remaining=9000, restart_kicker=None, restart=None, substitutions=None)
        move = scope["decide"](state, {**player, **P["team_a_9"]}, [])
        assert move.speed < 0.75
        x, y = P["team_a_9"]["position"]
        long = math.hypot(move.dx, move.dy) or 1.0
        P["team_a_9"]["velocity"] = (0.8 * move.speed * move.dx / long, 0.8 * move.speed * move.dy / long)
        P["team_a_9"]["position"] = (x + P["team_a_9"]["velocity"][0], y + P["team_a_9"]["velocity"][1])
    assert math.dist(P["team_a_9"]["position"], (97.0, 34.0)) > 9.0


def test_the_score_and_the_clock_decide_how_long_a_throw_in_takes():
    """Near the end the side that leads waits longer for a free man than the side that is behind."""
    def seconds(score):
        for tenth in range(2, 60, 3):
            played = []
            _wait("throw_in", (58.0, 0.5), seconds=2.0 + tenth / 10.0, score=score, left=400, played=played)
            if played:
                return tenth
        return 60
    assert seconds((0, 1)) <= seconds((1, 0))


def _receives(thrown, ours=None):
    """How often, of 24 moments, the man in midfield who has just been given the ball plays it forward and back. `thrown`: from a throw-in."""
    state, player, _ = _smoke_situations()[0]
    man = next(iter(state["players"].values()))
    state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=37.66, goal_bottom=30.34)
    ours = ours or [(8, 34), (54, 64), (36, 42), (36, 28), (56, 8), (58, 34), (52, 54), (62, 48), (70, 58), (72, 38), (68, 14)]      # enough of them are up with him: in open play he may go forward
    theirs = [(97, 34), (76, 16), (77, 30), (77, 42), (75, 56), (64, 26), (62, 40), (55, 56), (59, 16), (50, 36), (58, 61)]
    P = state["players"] = {f"{team}_{i}": {**man, "player_id": f"{team}_{i}", "team": team, "role": ROLES[i], "has_ball": False, "velocity": (0.0, 0.0), "position": (float(x), float(y))}
                            for team, them in (("team_a", ours), ("team_b", theirs)) for i, (x, y) in enumerate(them)}
    state["substitutions"] = None
    way = [0, 0]
    for n in range(24):
        scope = make_restricted_globals()
        exec(compile(compile_tactic("formation: 4-3-3\n"), "<tactic>", "exec"), scope)  # noqa: S102
        for tick in range(1000 + 90 * n, 1080 + 90 * n):
            waits = tick < 1006 + 90 * n
            holder = None if waits else "team_a_6"
            P["team_a_6"]["has_ball"] = not waits
            state["ball"].update(position=(50.0, 67.5) if waits else (52.0, 54.0), velocity=(0.0, 0.0), carrier_id=holder, possession=holder and "team_a", path=[], height=0.0)
            state.update(restart_kicker="team_a_1" if waits and thrown else None, restart={"type": "throw_in", "team": "team_a", "spot": (50.0, 67.5), "taker": "team_a_1"} if waits and thrown else None,
                         my_team="team_a", my_player_id="team_a_6", tick=tick, ticks_remaining=9000)
            action = scope["decide"](state, {**player, **P["team_a_6"]}, [])
            if not waits and type(action).__name__ == "Pass":
                way[action.target_pos[0] < 52.0] += 1
                break
    return way


def test_he_waits_for_his_men_against_a_side_that_stands_ready():
    """With them up beside him he plays it forward now and then; with most of them still behind him hardly ever (#438)."""
    few = [(8, 34), (38, 60), (36, 42), (36, 28), (40, 14), (44, 44), (52, 54), (62, 48), (46, 58), (72, 38), (45, 14)]
    assert _receives(False)[0] > 3 > _receives(False, few)[0]


def test_after_a_throw_in_the_way_out_is_back():
    """They all stand on this side and goal side of the ball: who gets it lays it off to somebody who sees the pitch."""
    forward, back = _receives(True)
    assert forward + back > 8
    assert forward < _receives(False)[0]


@pytest.mark.parametrize("spot, size", [((84.0, 40.0), 5), ((80.0, 30.0), 4)])
def test_the_wall_is_a_wall(spot, size):
    """Shoulder to shoulder in one line, 9.6 m from the ball, between it and the near half of the goal; no attacker within a metre of it (#447)."""
    places = _wait("free_kick", spot, seconds=7.0)
    side = 1.0 if spot[1] > 34.0 else -1.0
    ball = (105.0 - spot[0], (spot[1] - 34.0) * side)
    wall = [p for p in _team(places, "team_b").values() if 9.2 < math.dist(p, ball) < 10.2 and abs(math.atan2(p[1] - ball[1], ball[0] - p[0]) - math.atan2(1.8 - ball[1], ball[0])) < 0.2]
    assert len(wall) == size
    wall.sort(key=lambda p: p[1])
    gaps = [math.dist(a, b) for a, b in zip(wall, wall[1:])]
    assert all(0.4 < gap < 0.85 for gap in gaps), gaps
    assert math.dist(wall[0], wall[-1]) > 0.98 * sum(gaps), "a straight line"
    assert min(math.dist(a, b) for a in _team(places, "team_a").values() for b in wall) > 1.0


def test_a_free_kick_in_front_of_the_box_is_often_shot_and_one_from_far_off_is_not():
    shots = {}
    for far, spots in (("near", [(83.0 + 0.13 * k, 31.0 + 0.47 * k) for k in range(12)]), ("far", [(66.0 + 0.13 * k, 31.0 + 0.47 * k) for k in range(12)])):
        shots[far] = 0
        for spot in spots:
            played = []
            _wait("free_kick", spot, seconds=6.0, played=played)
            shots[far] += not played        # nothing passed: he has shot
    assert shots["near"] >= 6 > shots["far"] == 0


@pytest.mark.parametrize("spot", [(30.0, 0.5), (55.0, 67.5), (76.0, 0.5)])
def test_a_throw_in_is_rehearsed(spot):
    """He has the ball in his hands and they stand: now one comes, another leads his man away, and it goes to one who is on his way."""
    played = []
    places = _wait("throw_in", spot, played=played)
    side = 1.0 if spot[1] > 34.0 else -1.0
    to = (105.0 - played[0][0], (played[0][1] - 34.0) * side)
    assert sum(pace > 4.5 for pid, pace in played[2].items() if pid.startswith("team_a")) >= 1, played[2]
    nearest = min(_team(places, "team_a"), key=lambda pid: math.dist(places[pid], to))
    assert math.dist(places[nearest], to) < 9.0 and played[2][nearest] > 3.0


def test_only_who_can_throw_that_far_throws_it_into_the_box():
    def tall(strength):
        us = _team(_wait("throw_in", (90.0, 0.5), ours="team: {throw_ins: long}", seconds=9.0, strength=strength), "team_a")
        return sum(us[pid][0] < 14 and abs(us[pid][1]) < 12 for pid in ("team_a_2", "team_a_3", "team_a_9"))

    assert tall(17) == 3 and tall(10) < 2


@pytest.mark.parametrize("corner, foot, swings_in", [((105.0, 0.0), "right", True), ((105.0, 68.0), "right", False), ((105.0, 68.0), "left", True), ((105.0, 0.0), "both", True)])
def test_a_corner_swings_as_the_foot_has_it(corner, foot, swings_in):
    """Towards the goal it can turn a lot. Away from it only so much that it does not cross the line on its way, and they meet it further out."""
    played = []
    _wait("corner_kick", corner, ours="team: {corners: middle}", played=played, foot=foot)
    curve, (x, y) = played[3], played[0]
    along = 1.0 if corner[1] == 0.0 else -1.0
    assert (curve * along < 0) == swings_in, "kicked along +y, a turn towards +x is one to the left"
    assert abs(curve) > 0.7 if swings_in else 0.05 < abs(curve) < 0.7


def test_at_a_free_kick_they_are_on_their_way_when_it_is_struck():
    """They wait behind the last man and set out with the run-up. (The men of this test are at full speed at once, those of a match are still onside.)"""
    waits = _wait("free_kick", (72.0, 12.0))
    line = sorted(p[0] for pid, p in waits.items() if pid.startswith("team_b"))[1]
    assert sum(line < p[0] < line + 6.0 for p in _team(waits, "team_a").values()) >= 3
    played = []
    places = _wait("free_kick", (72.0, 12.0), played=played)
    runs = [pid for pid, pace in played[2].items() if pid.startswith("team_a") and pace > 4.0]
    assert len(runs) >= 3, played[2]
    assert all(places[pid][0] < waits[pid][0] for pid in runs)


def test_two_stand_over_a_free_kick_in_front_of_the_box():
    """The other one runs over the ball before it is struck."""
    places = _wait("free_kick", (80.0, 38.0), seconds=7.0)
    ball = (25.0, 4.0)
    assert [p for p in _team(places, "team_a").values() if math.dist(p, ball) < 4.0]
