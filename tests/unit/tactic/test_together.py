"""Attacking is done with each other: one shows by his run what he wants, another understands it, and both know where the ball goes next (docs/thinking.md)."""
import math

from src.foundation.action import Pass
from src.foundation.sandbox.namespace import make_restricted_globals
from src.tactic import compile_tactic
from tests.unit.tactic.test_division import Side

# We attack the goal at x = 105. They stand in two lines; our number 7 has the ball in midfield.
OURS = [(4, 34), (58, 8), (44, 26), (44, 42), (58, 60), (56, 26), (48, 34), (60, 42), (74, 8), (76, 34), (74, 60)]
THEIRS = [(101, 34), (80, 54), (82, 40), (82, 28), (80, 14), (70, 54), (70, 24), (64.5, 42.5), (66, 12), (56, 30), (54, 48)]


class Attack(Side):
    def __init__(self, ours=OURS, theirs=THEIRS, carrier=7, tactic="formation: 4-3-3", **men):
        super().__init__(ours, theirs, 6, tactic)
        for one in self.P.values():
            one.update({"teamwork": 14, "anticipation": 14, "vision": 14, "decisions": 14, "off_ball": 14, "passing": 14, "sprint_energy": 100.0, **men})
        for scope in self.scopes.values():
            scope["MEM"][0], scope["MEM"][22], scope["MEM"][16] = True, self.tick - 200, -9999
        self.give(f"team_a_{carrier}")

    def give(self, carrier):
        super().give(carrier)
        self.state["ball"]["possession"] = carrier[:6]

    def asks(self, i):
        """What number `i` would do in this tick."""
        self.state.update(tick=self.tick, my_player_id=f"team_a_{i}")
        return self.scopes[f"team_a_{i}"]["decide"](self.state, {**self.player, **self.P[f"team_a_{i}"]}, [])

    def passes(self, i, to, ticks=12, **also):
        """The ball rolls from number `i` to number `to`, and everybody does what he wants."""
        for one in self.P.values():
            one["has_ball"] = False
        (x, y), (x2, y2) = self.P[f"team_a_{i}"]["position"], self.P[f"team_a_{to}"]["position"]
        step, path = ((x2 - x) / ticks, (y2 - y) / ticks), [(x + (x2 - x) * k / ticks, y + (y2 - y) * k / ticks, 0.1) for k in range(ticks + 1)]
        for k in range(ticks):
            self.state["ball"].update(carrier_id=None, possession=None, position=path[k][:2], height=0.1, velocity=step, path=path[k::2])
            self.play(1, **also)
        self.give(f"team_a_{to}")

    def at(self, i):
        return self.P[f"team_a_{i}"]["position"]


def _after_his_pass(their_man, tries=10, team="{}"):
    """Number 7 has the ball and `their_man` is the nearest of them. How fast does he run forward, in metres a second, in the two seconds after each of his passes?"""
    runs = []
    for n in range(tries):
        side = Attack(theirs=[*THEIRS[:7], their_man, *THEIRS[8:]], tactic=f"formation: 4-3-3\nteam: {team}")
        side.tick += 37 * n
        for scope in side.scopes.values():
            scope["MEM"][22] = side.tick - 200
        for _ in range(60):
            act = side.asks(7)
            side.tick += 1
            if isinstance(act, Pass):
                break
        else:
            continue
        to = min((i for i in range(1, 11) if i != 7), key=lambda i: math.dist(side.at(i), act.target_pos))
        side.passes(7, to, 9, frozen=(f"team_a_{to}",))
        fastest = 0.0
        for _ in range(10):
            side.play(1, frozen=(f"team_a_{to}",))
            fastest = max(fastest, 10.0 * side.P["team_a_7"]["velocity"][0])
        runs.append(fastest)
    return runs


def test_he_plays_the_wall_pass_round_a_man_and_does_not_run_after_every_pass():
    """Tracking data of two real matches: one pass in ten or fifteen is followed by a sprint, and more often with a man in front of him than without."""
    round_him, for_nothing = _after_his_pass((64.5, 42.5)), _after_his_pass((57.0, 44.5))
    assert sum(v > 5.0 for v in round_him) >= 0.4 * len(round_him) > 2
    assert len(for_nothing) > 4 and sum(v > 5.0 for v in for_nothing) <= 0.2 * len(for_nothing)


def test_a_side_of_short_quick_passes_plays_it_more_than_one_that_wants_the_ball_forward():
    short, long = (sum(v > 5.0 for v in _after_his_pass((64.5, 42.5), 14, team)) for team in ("{passing: shorter, tempo: fast}", "{passing: much_more_direct}"))
    assert short > long + 2


def _returns_it(sees, tries=12):
    """Number 4 has just got it from number 7, who runs past his man. How often does he play it into his run within a second?"""
    found = 0
    for n in range(tries):
        side = Attack(theirs=[*THEIRS[:7], (62.0, 46.0), *THEIRS[8:]], carrier=4, teamwork=sees, anticipation=sees)
        side.tick += 41 * n
        side.P["team_a_7"].update(position=(65.0, 46.5), velocity=(0.7, 0.1))
        scope = side.scopes["team_a_4"]
        scope["MEM"][9], scope["MEM"][10], scope["MEM"][12], scope["MEM"][22] = "team_a_4", "team_a_7", side.tick, side.tick - 200
        for _ in range(9):
            act = side.asks(4)
            if isinstance(act, Pass):
                found += act.target_pos[0] > 65.0 and math.dist(act.target_pos, side.at(7)) < 14.0
                break
            x, y = side.at(7)
            side.P["team_a_7"]["position"] = (x + 0.7, y + 0.1)
            side.tick += 1
    return found


def test_who_reads_the_game_gives_it_back_in_time():
    wise, dull = _returns_it(19), _returns_it(5)
    assert wise >= 6 and wise > dull + 3


def _third_man(carrier_marked=True):
    """Number 3 plays it up to our striker, who has a man at his back. How many of ours run past him before he has it, and for a second after?"""
    theirs = [*THEIRS[:2], (80.0, 34.5) if carrier_marked else (88.0, 40.0), *THEIRS[3:5], (62.0, 50.0), (66.0, 20.0), (58.0, 36.0), *THEIRS[8:]]
    side = Attack([*OURS[:5], (64, 27), OURS[6], (64, 42), OURS[8], (77, 34), OURS[10]], theirs, 3, teamwork=18, anticipation=18, off_ball=17)
    side.play(5, frozen=side.scopes)
    side.passes(3, 9, 16, frozen=("team_a_9",))
    side.play(8, frozen=("team_a_9",))
    return [i for i in (5, 6, 7) if side.scopes[f"team_a_{i}"]["MEM"][26] == "third man"], [round(10.0 * side.P[f"team_a_{i}"]["velocity"][0], 1) for i in (5, 6, 7)]


def test_a_third_man_comes_past_the_one_who_cannot_turn():
    who, pace = _third_man()
    assert len(who) == 1 and max(pace) > 5.0      # one, not three
    assert not _third_man(False)[0]      # who is alone turns himself


def _round_the_winger(follows, reads=18, tries=10):
    """Our left winger has the ball with a man in front of him, the full-back comes past him outside at full speed. `follows`: his man goes with the full-back.
    How often he plays him into the space behind, and how many metres inside he has gone by then."""
    plays, inside = 0, []
    for n in range(tries):
        side = Attack([OURS[0], (60, 5), *OURS[2:8], (70, 13), *OURS[9:]], [*THEIRS[:4], (74.5, 13), *THEIRS[5:8], (66, 22), *THEIRS[9:]], 8, teamwork=reads, vision=reads)
        side.tick += 53 * n
        scope = side.scopes["team_a_8"]
        scope["MEM"][9], scope["MEM"][10], scope["MEM"][12], scope["MEM"][22] = "team_a_8", "team_a_2", side.tick - 3, side.tick - 200
        for k in range(28):
            act, me = side.asks(8), side.P["team_a_8"]
            if isinstance(act, Pass):
                plays += act.target_pos[1] < 9.0 and act.target_pos[0] > side.at(8)[0] + 2.0      # past us, not to where he still has his man in front of him
                break
            long, step = math.hypot(getattr(act, "dx", 0.0), getattr(act, "dy", 0.0)) or 1.0, 0.75 * getattr(act, "speed", 0.0)
            me["velocity"] = (getattr(act, "dx", 0.0) / long * step, getattr(act, "dy", 0.0) / long * step)
            me["position"] = (me["position"][0] + me["velocity"][0], me["position"][1] + me["velocity"][1])
            side.state["ball"].update(position=me["position"], velocity=me["velocity"])
            side.P["team_a_1"].update(position=(60.75 + 0.75 * k, 5.0), velocity=(0.75, 0.0))
            # His man keeps between him and the goal, or runs along with the full-back.
            (x, y), (gx, gy) = side.P["team_b_4"]["position"], (side.at(1)[0] + 1.5, 6.5) if follows and k > 4 else (side.at(8)[0] + 2.8, side.at(8)[1] + 0.5)
            far = math.hypot(gx - x, gy - y) + 0.01
            step = ((gx - x) / far * min(far, 0.6), (gy - y) / far * min(far, 0.6))
            side.P["team_b_4"].update(position=(x + step[0], y + step[1]), velocity=step)
            side.tick += 1
        inside.append(side.at(8)[1] - 13.0)
    return plays, sum(inside) / len(inside)


def test_the_winger_comes_inside_and_plays_the_full_back_who_goes_round_him():
    stays, goes_with_him, sees_nothing = _round_the_winger(False), _round_the_winger(True), _round_the_winger(False, 5)
    assert stays[0] >= 7 and goes_with_him[0] <= stays[0] - 3 and sees_nothing[0] <= stays[0] - 3
    assert stays[1] > 3.0      # and that is where he has taken his man


def _to_the_goal_line():
    """Our left winger has the ball 20 m from the goal line, then goes down to it. Who is where before, and two seconds later?"""
    ours = [(4, 34), (70, 12), (55, 26), (55, 42), (68, 58), (74, 26), (66, 34), (75, 42), (86, 7), (88, 33), (84, 54)]
    theirs = [(101, 33), (90, 50), (91, 38), (91, 30), (88, 10), (82, 48), (82, 34), (82, 22), (70, 52), (62, 34), (70, 16)]
    side = Attack(ours, theirs, 8, off_ball=17, anticipation=16)
    side.play(30, frozen=("team_a_8",))
    before = [side.at(i) for i in range(11)]
    side.play(20, moving={"team_a_8": (0.5, 0.0), "team_b_4": (0.4, 0.0), "team_b_3": (0.25, 0.05), "team_b_2": (0.25, 0.0), "team_b_1": (0.25, -0.2)}, frozen=("team_a_8",))
    return before, [side.at(i) for i in range(11)]


def test_one_waits_at_the_edge_of_the_box_and_comes_for_the_ball_pulled_back():
    before, after = _to_the_goal_line()
    middle = [i for i in (5, 6, 7, 9, 10) if abs(before[i][1] - 34) < 10]
    late = [i for i in middle if 84 < before[i][0] < 88.5 and after[i][0] > 90]
    assert len(late) == 1, "he runs into the room the others have made, and only when it can be pulled back"
    assert [i for i in middle if i not in late and 82 < after[i][0] < 88.5], "and another stays for what comes out of the box"


def test_who_has_laid_it_off_looks_first_and_does_not_race_back_to_his_place():
    """Our striker has come short and played it back. His place is on the shoulder of their last man, 18 m further up; nothing calls him there now."""
    side = Attack([*OURS[:9], (63, 34), OURS[10]], [*THEIRS[:5], (72.0, 50.0), (72.0, 20.0), (67.0, 44.0), *THEIRS[8:]], 9, "formation: 4-3-3\nplayers: {ST: {role: target_man}}")
    side.scopes["team_a_9"]["PLAYED"][0] = side.tick
    fastest = 0.0
    side.passes(9, 6, 8)
    for _ in range(4):
        fastest = max(fastest, 10.0 * side.P["team_a_9"]["velocity"][0])
        side.play(1)
    assert 1.0 < fastest < 4.6


def _has_won_it(grass, tries=12):
    """Number 7 of a side that is told to counter has just won the ball. What does he do within a second and a half: play it, or how far does he carry it forward?"""
    ours = [(4, 34), (30, 12), (28, 27), (28, 41), (30, 56), (40, 22), (36, 34), (46, 36), (54, 12), (60, 34), (54, 58)]
    far = [(60, 50), (64, 42), (64, 26), (60, 10), (38, 50), (36, 30), (40, 14), (34, 56)]
    near = [(75, 12), (30, 22)] if grass else [(51, 33), (52, 39)]
    plays, metres = 0, 0.0
    for n in range(tries):
        side = Attack(ours, [(101, 34), *far, *near], 7, "formation: 4-3-3\nteam: {after_winning_the_ball: counter}")
        side.tick += 43 * n
        scope, me = side.scopes["team_a_7"], side.P["team_a_7"]
        scope["MEM"][0], scope["MEM"][9], scope["MEM"][12] = False, "team_b_9", side.tick - 40
        for _ in range(15):
            act = side.asks(7)
            if isinstance(act, Pass):
                plays += 1
                break
            long, step = math.hypot(getattr(act, "dx", 0.0), getattr(act, "dy", 0.0)) or 1.0, 0.7 * getattr(act, "speed", 0.0)
            me["velocity"] = (getattr(act, "dx", 0.0) / long * step, getattr(act, "dy", 0.0) / long * step)
            me["position"] = (me["position"][0] + me["velocity"][0], me["position"][1] + me["velocity"][1])
            side.state["ball"].update(position=me["position"], velocity=me["velocity"])
            side.tick += 1
        metres += side.at(7)[0] - 46.0
    return plays, metres / tries


def test_who_has_won_it_among_them_plays_it_out_and_with_grass_in_front_he_goes():
    among_them, grass = _has_won_it(False), _has_won_it(True)
    assert among_them[0] >= 10 and among_them[1] < 0.5
    assert grass[0] <= 2 and grass[1] > 3.0


def _far_wing(team, tries=12):
    """They have nearly all come over to our left, where number 5 has the ball. Our right winger is alone. How often is his next pass the one across, to him or the full-back behind him?"""
    ours = [(4, 34), (56, 7), (44, 20), (46, 38), (58, 52), (58, 20), (50, 30), (62, 34), (70, 8), (74, 30), (72, 62)]
    theirs = [(101, 34), (82, 42), (80, 30), (80, 20), (76, 8), (68, 36), (68, 25), (64, 14), (62, 26), (57, 31), (54, 14)]
    across = 0
    for n in range(tries):
        side = Attack(ours, theirs, 5, f"formation: 4-3-3\nteam: {team}", vision=17, passing=17)
        side.tick += 47 * n
        for scope in side.scopes.values():
            scope["MEM"][22] = side.tick - 200
        for _ in range(50):
            act = side.asks(5)
            side.tick += 1
            if isinstance(act, Pass):
                across += act.target_pos[1] > 46.0
                break
    return across


def test_a_wide_side_that_keeps_the_ball_switches_play_a_narrow_direct_one_does_not():
    patient, drawn, direct = (_far_wing(team) for team in ("{width: wide, passing: shorter, tempo: slow}", "{overload: left}", "{width: narrow, passing: more_direct}"))
    assert patient >= 3 and drawn >= 5 and direct <= 1


def _shape(team):
    """Where our midfield and the far winger stand, from our left to our right, after a while with the ball on the left."""
    side = Attack(tactic=f"formation: 4-3-3\nteam: {team}", carrier=5)
    side.play(60, frozen=("team_a_5",))
    return sum(side.at(i)[1] for i in (6, 7)) / 2, side.at(10)[1]


def test_told_to_draw_them_to_the_left_they_come_over_and_one_waits_far_out():
    (middle, far), (usual, _) = _shape("{overload: left}"), _shape("{}")
    assert middle < usual - 2.0 and far > 61.0


def _keeper_helps(distribution):
    """Two of them press our centre-backs, number 2 has the ball. Where is our keeper after two seconds, and how far is the nearest of them?"""
    ours = [(5, 34), (26, 8), (20, 24), (20, 44), (26, 60), (38, 22), (32, 34), (38, 46), (55, 10), (58, 34), (55, 58)]
    theirs = [(101, 34), (62, 56), (64, 42), (64, 26), (62, 12), (44, 46), (42, 34), (44, 22), (30, 56), (25, 27), (25, 42)]
    side, tactic = Attack(ours, theirs, 2), f"formation: 4-3-3\nplayers: {{GK: {{distribution: {distribution}}}}}"
    scope = side.scopes["team_a_0"] = make_restricted_globals()
    exec(compile(compile_tactic(tactic), "<tactic>", "exec"), scope)  # noqa: S102
    scope["MEM"][0], scope["MEM"][22], scope["MEM"][16] = True, side.tick - 200, -9999
    side.play(25, frozen=[f"team_a_{i}" for i in range(1, 11)])
    return side.at(0), min(math.dist(side.at(0), t) for t in theirs)


def test_a_keeper_who_plays_short_comes_out_and_is_the_free_man():
    (spot, room), (usual, _) = _keeper_helps("short"), _keeper_helps("normal")
    assert spot[0] > usual[0] + 5.0 and room > 10.0


def _under_the_long_ball(passing):
    """Number 3 has played it long to our striker, who goes up for it with a man. How many more of ours are within 11 m of where it comes down?"""
    side = Attack([*OURS[:5], (58, 24), OURS[6], (60, 44), (72, 12), (76, 34), (72, 58)], [*THEIRS[:2], (78, 33), *THEIRS[3:]], 3, f"formation: 4-3-3\nteam: {{passing: {passing}}}")
    for one in side.P.values():
        one["has_ball"] = False
    (x, y), n = side.at(3), 24
    path = [(x + (76 - x) * k / n, y + (34 - y) * k / n, 0.1 + 0.11 * k * (n - k)) for k in range(n + 1)]
    for k in range(n):
        side.state["ball"].update(carrier_id=None, possession=None, position=path[k][:2], height=path[k][2], velocity=((76 - x) / n, (34 - y) / n), path=path[k::2])
        side.play(1, frozen=("team_a_9",))
    return sum(math.dist(side.at(i), (76, 34)) < 11.0 for i in range(1, 11) if i != 9)


def test_a_direct_side_is_there_for_the_second_ball():
    assert _under_the_long_ball("much_more_direct") >= 2 > _under_the_long_ball("mixed")


def _from_the_back(passing, tries=12):
    """They stand ready in two lines and nobody comes to our centre-back who has the ball. How often is his next pass the long one, over 25 m forward?"""
    long = 0
    for n in range(tries):
        side = Attack([(6, 34), (44, 7), (33, 24), (33, 44), (44, 61), (46, 24), (42, 34), (46, 44), (62, 10), (66, 34), (62, 58)],
                      [(101, 34), (72, 54), (73, 41), (73, 27), (72, 14), (62, 52), (61, 40), (61, 28), (62, 16), (52, 30), (52, 40)], 2, f"formation: 4-3-3\nteam: {{passing: {passing}}}")
        side.tick += 61 * n
        for scope in side.scopes.values():
            scope["MEM"][22] = side.tick - 150
        for _ in range(60):
            act = side.asks(2)
            side.tick += 1
            if isinstance(act, Pass):
                long += act.target_pos[0] > 33 + 25
                break
    return long


def test_a_direct_side_does_not_pass_it_about_at_the_back_because_nobody_comes():
    direct, mixed, short = (_from_the_back(p) for p in ("much_more_direct", "mixed", "shorter"))
    assert direct >= 10 and mixed < direct - 2 and short <= 1
