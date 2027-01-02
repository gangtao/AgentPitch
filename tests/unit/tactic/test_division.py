"""Without the ball everybody works out the same division of work, the line keeps calm, and the man in front goes to a man who runs at us."""
import functools
import math

import pytest

from src.foundation.sandbox.namespace import make_restricted_globals
from src.foundation.sandbox.python_sandbox import RestrictedPythonSandbox
from src.foundation.sandbox.status import ExecutionStatus
from src.orchestration.cli.generate_strategy import _smoke_situations
from src.tactic import compile_tactic

ROLES = ["GK"] + ["DEF"] * 4 + ["MID"] * 3 + ["FWD"] * 3
OURS = [(4, 34), (24, 16), (22, 28), (22, 40), (24, 52), (34, 24), (32, 34), (34, 44), (44, 18), (48, 34), (44, 50)]      # we defend the goal at x = 0
THEIRS = [(101, 34), (60, 58), (66, 42), (66, 26), (60, 10), (52, 44), (46, 34), (52, 24), (36, 58), (30, 34), (36, 10)]


@functools.lru_cache(maxsize=None)
def _tactic(text):
    """The code of a description. It runs here without the sandbox, which is slow: so first ask the sandbox whether it takes it."""
    code = compile_tactic(text)
    taken = RestrictedPythonSandbox().compile("team_a_1", code)
    assert taken.status is ExecutionStatus.SUCCESS, taken.error_message
    return compile(code, "<tactic>", "exec")


class Side:
    """Our eleven, each with his own copy of the tactic, against men who stand or move as the test says."""

    def __init__(self, ours=OURS, theirs=THEIRS, carrier=6, tactic="formation: 4-3-3"):
        self.state, self.player, _ = _smoke_situations()[0]
        man = next(iter(self.state["players"].values()))
        self.state["field"].update(width=105.0, height=68.0, team_a_goal_x=0.0, team_b_goal_x=105.0, goal_top=30.34, goal_bottom=37.66)
        self.P = self.state["players"] = {
            f"{team}_{i}": {**man, "player_id": f"{team}_{i}", "team": team, "role": role, "has_ball": False, "velocity": (0.0, 0.0), "position": tuple(map(float, spots[i]))}
            for team, spots in (("team_a", ours), ("team_b", theirs)) for i, role in enumerate(ROLES)}
        self.state.update(restart_kicker=None, restart=None, substitutions=None, my_team="team_a", ticks_remaining=9000)
        self.state["ball"].update(path=[], height=0.0, velocity=(0.0, 0.0))
        self.tick, self.scopes = 1000, {}
        for i in range(1, 11):
            scope = self.scopes[f"team_a_{i}"] = make_restricted_globals()
            exec(_tactic(tactic), scope)  # noqa: S102
        self.give(f"team_b_{carrier}")

    def give(self, carrier):
        """The ball is at the feet of `carrier`."""
        for pid, one in self.P.items():
            one["has_ball"] = pid == carrier
        self.state["ball"].update(carrier_id=carrier, possession="team_b", position=self.P[carrier]["position"], velocity=(0.0, 0.0), path=[])

    def play(self, ticks, moving=None, frozen=()):
        """`moving`: {opponent: metres per tick}. `frozen` men of ours stay where they are."""
        for _ in range(ticks):
            for pid, step in (moving or {}).items():
                one = self.P[pid]
                one["velocity"], one["position"] = step, (one["position"][0] + step[0], one["position"][1] + step[1])
                if one["has_ball"]:
                    self.state["ball"].update(position=one["position"], velocity=step)
            self.state["tick"], moves = self.tick, {}
            for pid, scope in self.scopes.items():
                self.state["my_player_id"] = pid
                moves[pid] = scope["decide"](self.state, {**self.player, **self.P[pid]}, [])
            for pid, move in moves.items():
                one, long = self.P[pid], math.hypot(getattr(move, "dx", 0.0), getattr(move, "dy", 0.0))
                pace = 0.8 * getattr(move, "speed", 0.0) / long if long > 0.01 and pid not in frozen and hasattr(move, "dx") else 0.0
                one["velocity"] = (getattr(move, "dx", 0.0) * pace, getattr(move, "dy", 0.0) * pace)
                one["position"] = (one["position"][0] + one["velocity"][0], one["position"][1] + one["velocity"][1])
            self.tick += 1

    def plans(self):
        return [scope["SHARE"]["who"] for scope in self.scopes.values()]

    def line(self):
        """How high the back four stand, in metres from their goal."""
        return sum(self.P[f"team_a_{i}"]["position"][0] for i in (1, 2, 3, 4)) / 4


def test_everybody_works_out_the_same_and_no_man_has_two_owners():
    side = Side()
    for _ in range(4):
        side.play(7)
        plans = side.plans()
        assert all(plan == plans[0] for plan in plans)
        taken = [whom for whom in plans[0].values() if whom != "cover"]
        assert len(taken) == len(set(taken))
    assert "team_b_9" in taken, "their striker is somebody's"


def test_two_attackers_two_defenders_each_has_one():
    """Two of them stand between our centre-backs, everybody else is far away."""
    theirs = [*THEIRS[:8], (70, 60), (21, 38), (21, 30)]
    side = Side(theirs=theirs)
    side.play(12)
    owner = {whom: who for who, whom in side.plans()[0].items()}
    assert {owner["team_b_9"], owner["team_b_10"]} == {"team_a_2", "team_a_3"}


def test_the_plan_holds_when_one_goes_to_the_ball():
    """The ball comes to a man next to a centre-back. He goes to it, and he still knows what the others know: his own man has a new owner."""
    side = Side(theirs=[*THEIRS[:8], (30, 58), (27, 41), (24, 30)])
    side.play(12)
    side.give("team_b_9")
    side.play(12)
    plans = side.plans()
    assert all(plan == plans[0] for plan in plans)
    assert "team_b_10" in plans[0].values() and "team_b_9" not in plans[0].values()


def test_a_pass_across_midfield_hardly_moves_the_line():
    side = Side(carrier=5)
    side.play(80)
    before, seen = side.line(), []
    for turn in range(6):
        side.give("team_b_5" if turn % 2 else "team_b_7")      # 20 m apart, as far from our goal
        side.play(10)
        seen.append(side.line())
    assert max(abs(x - before) for x in seen) < 2.5


def test_a_ball_over_the_top_does():
    """Played behind them: they turn and run, all four."""
    side = Side()
    side.play(60)
    before = side.line()
    for one in side.P.values():
        one["has_ball"] = False
    way = [(46.0 - 2.0 * k, 34.0 + 0.3 * k, max(0.0, 6.0 - 0.1 * (k - 8) ** 2)) for k in range(18)]
    for k in range(12):      # until it is behind them
        side.state["ball"].update(carrier_id=None, possession=None, position=way[k][:2], height=way[k][2], velocity=(-2.0, 0.3), path=way[k:])
        side.play(1)
    assert before - side.line() > 3.0


@pytest.mark.parametrize("coach, higher", [("much_deeper", False), ("deeper", False), ("much_higher", True)])
def test_the_coach_still_decides_how_high_they_stand(coach, higher):
    usual, told = Side(), Side(tactic=f"formation: 4-3-3\nteam: {{defensive_line: {coach}}}")
    usual.play(80), told.play(80)
    assert (told.line() - usual.line() > 1.5) if higher else (usual.line() - told.line() > 1.5)


@pytest.mark.parametrize("ball, off_it", [(38, (8, 16)), (46, (13, 21)), (60, (20, 31))])
def test_the_line_keeps_its_distance_to_the_ball(ball, off_it):
    """The further away the man on the ball is, the more room he needs behind them, and they leave it to their keeper and themselves."""
    side = Side(theirs=[*THEIRS[:6], (ball, 34), *THEIRS[7:]])
    side.play(90)
    assert off_it[0] < ball - side.line() < off_it[1]


def test_the_midfield_goes_down_with_the_line():
    deep, high = (Side(tactic=f"formation: 4-3-3\nteam: {{defensive_line: {how}}}") for how in ("much_deeper", "much_higher"))
    for side in (deep, high):
        side.play(90, frozen=("team_a_9",))
    middle = [sum(side.P[f"team_a_{i}"]["position"][0] for i in (5, 6, 7)) / 3 for side in (deep, high)]
    assert middle[1] - middle[0] > 2.0
    assert middle[0] - deep.line() < 17.0


def attack(ball=9, tactic="formation: 4-3-3", moved=None):
    """Our side with the ball in their half against a back four on its line. `moved`: {number of ours: where he is}."""
    ours = [(20, 34), (62, 12), (50, 27), (50, 41), (62, 56), (56, 36), (66, 26), (66, 42), (74, 10), (77, 34), (74, 58)]
    theirs = [(101, 34), (80, 52), (80, 40), (80, 28), (80, 16), (70, 44), (69, 34), (70, 24), (58, 50), (56, 30), (58, 18)]
    for n, spot in (moved or {}).items():
        ours[n] = spot
    side = Side(ours=ours, theirs=theirs, tactic=tactic)
    side.give(f"team_a_{ball}")
    side.state["ball"]["possession"] = "team_a"
    return side


def posts(side):
    """What each of them thinks who has which post, without the man on the ball and the ones he does not speak for."""
    return [scope["FRONT"]["who"] for pid, scope in side.scopes.items() if not side.P[pid]["has_ball"]]


def test_everybody_knows_who_keeps_their_last_line_busy():
    side = attack(ball=6)
    side.play(12)
    seen = posts(side)
    assert all(who == seen[0] for who in seen)
    assert seen[0]["team_a_9"] == "middle" and seen[0]["team_a_8"] == seen[0]["team_a_10"] == "end"


def test_somebody_is_there_when_the_striker_has_come_off():
    """The striker has the ball in midfield: another man takes the middle of their line."""
    side = attack(ball=9, moved={9: (62, 34), 7: (70, 40)})
    side.play(12)
    who = posts(side)[0]
    assert "middle" in who.values() and "team_a_9" not in who


def test_two_centre_backs_and_a_midfielder_stay_behind_the_ball():
    side = attack(ball=6)
    side.play(12)
    assert not {"team_a_2", "team_a_3", "team_a_5"} & set(posts(side)[0])


def test_a_midfielder_gets_behind_the_ball_at_a_run():
    side = Side(ours=[*OURS[:5], (62, 24), (60, 34), (62, 44), *OURS[8:]])
    side.play(25, frozen=("team_a_9",))
    assert sum(side.P[f"team_a_{i}"]["position"][0] for i in (5, 6, 7)) / 3 < 53.5


def test_who_is_in_front_goes_to_the_man_who_runs_at_us():
    """A colleague runs after him, nearer to the ball than the last defender. That stops nobody: the last defender meets him, not head over
    heels, but he is in the way and between him and the goal."""
    ours = [(4, 34), (52, 10), (26, 32), (60, 42), (52, 60), (46, 34), (60, 30), (60, 40), (70, 18), (72, 34), (70, 50)]
    theirs = [(101, 34), (75, 58), (80, 42), (80, 26), (75, 10), (70, 44), (40, 34), (70, 24), (72, 60), (74, 38), (72, 8)]
    side = Side(ours, theirs)
    side.P["team_a_5"]["position"] = (42.5, 34.0)
    gaps = []
    for _ in range(6):
        side.play(5, moving={"team_b_6": (-0.5, 0.0)}, frozen=("team_a_5",))
        gaps.append(math.dist(side.P["team_a_2"]["position"], side.P["team_b_6"]["position"]))
    assert gaps[-1] < 5.5 and gaps[-1] < gaps[0]
    assert side.P["team_a_2"]["position"][0] < side.P["team_b_6"]["position"][0]


def test_one_against_two_he_stands_in_the_pass():
    """Nobody can win the ball there. He goes back slowly in front of them, nearer to the second man than he would alone, and gains time."""
    ours = [(4, 34), (62, 10), (30, 34), (70, 42), (62, 60), (66, 26), (70, 34), (70, 44), (80, 18), (82, 34), (80, 50)]
    theirs = [(101, 34), (75, 58), (80, 42), (80, 26), (75, 10), (70, 44), (44, 30), (70, 24), (82, 60), (43, 44), (82, 8)]
    alone, two = Side(ours, [*theirs[:9], (90, 44), theirs[10]]), Side(ours, theirs)
    for side in (alone, two):
        side.play(24, moving={"team_b_6": (-0.45, 0.0), "team_b_9": (-0.45, 0.0)})
    a, b = (side.P["team_a_2"]["position"] for side in (alone, two))
    ball = two.P["team_b_6"]["position"]
    assert b[1] > a[1] + 0.5, "towards the second man"
    assert 3.0 < math.dist(b, ball) < 11.0 and b[0] < ball[0]


def test_two_whose_ways_cross_swap_places():
    """After an attack the full-backs are on the wrong sides: each takes the place that is nearer."""
    usual = Side()
    usual.play(5)
    assert all(scope["SWAP"]["shape"] is None for scope in usual.scopes.values()), "in order: nobody swaps"
    ours = list(OURS)
    ours[1], ours[4] = (40, 54), (40, 14)
    side = Side(ours=ours)
    side.play(50)
    shapes = [scope["SWAP"]["shape"] for scope in side.scopes.values()]
    assert shapes[0] is not None and all(shape == shapes[0] for shape in shapes)
    assert side.P["team_a_1"]["position"][1] > side.P["team_a_4"]["position"][1] + 15, "nobody has run across the pitch"


def test_who_is_near_closes_the_last_metres():
    """From 5 m he is within 4 m a second later when the man comes, and nearer when he has turned his back."""
    def gap(step):
        ours = [(4, 34), (30, 12), (39, 33), (30, 44), (30, 56), (52, 24), (52, 34), (52, 44), (60, 18), (62, 34), (60, 50)]
        side = Side(ours, [*THEIRS[:6], (44, 34), *THEIRS[7:]])
        side.play(14, moving={"team_b_6": (step, 0.0)})
        return min(math.dist(side.P[f"team_a_{i}"]["position"], side.P["team_b_6"]["position"]) for i in range(1, 11))
    comes, turned = gap(-0.3), gap(0.2)
    assert comes < 4.2 and turned < 3.2


def test_they_go_up_together_when_he_turns_back():
    side = Side()
    side.play(60)
    before = [side.P[f"team_a_{i}"]["position"][0] for i in (1, 2, 3, 4)]
    side.play(20, moving={"team_b_6": (0.35, 0.0)})
    after = [side.P[f"team_a_{i}"]["position"][0] for i in (1, 2, 3, 4)]
    assert sum(after) / 4 - sum(before) / 4 > 1.2
    assert max(after) - min(after) < 6.5


def test_he_goes_up_to_a_man_who_turns_his_back_wherever_it_is():
    """Far up the pitch, where a side that stands deep does not press: the man next to him goes all the same."""
    ours = [(4, 34), (40, 12), (42, 28), (42, 40), (40, 56), (60, 24), (61, 34), (60, 44), (66, 14), (80, 14), (66, 54)]
    theirs = [(101, 34), (84, 58), (88, 42), (88, 26), (84, 10), (76, 44), (66.5, 34), (76, 24), (56, 60), (50, 34), (56, 8)]
    side = Side(ours, theirs, tactic="formation: 4-3-3\nteam: {pressing: own_half}")
    side.play(12, moving={"team_b_6": (0.2, 0.0)})
    assert math.dist(side.P["team_a_6"]["position"], side.P["team_b_6"]["position"]) < 3.5


BEST = """formation: 4-3-3
code: |
  def on_ball(g):
      found = g['options']()
      return Pass(target_pos=(found[0][2][0], found[0][2][1]), power=9) if found else None
"""
BACK = [(101, 34), (76, 54), (74, 40), (74, 28), (76, 14), (66, 48), (63, 36), (64, 24), (57, 44), (46, 30), (57, 24)]


def _after_a_win(wait, theirs=BACK):
    """Number 6 has won the ball in midfield `wait` ticks ago. How far forward is the pass he likes best? In many matches."""
    ours, seen = [(8, 34), (34, 12), (32, 27), (32, 41), (34, 56), (44, 28), (50, 34), (45, 45), (62, 12), (68, 34), (62, 56)], []
    side = Side(ours=ours, theirs=theirs, carrier=7, tactic=BEST)
    for start in range(1000, 13000, 600):
        side.tick = start
        side.give("team_b_7")
        side.play(3, frozen=tuple(side.scopes))
        side.give("team_a_6")
        side.state["ball"]["possession"] = "team_a"
        for tick in range(start + 3, start + 4 + wait):
            side.state.update(tick=tick, my_player_id="team_a_6")
            action = side.scopes["team_a_6"]["decide"](side.state, {**side.player, **side.P["team_a_6"]}, [])
        seen.append(action.target_pos[0] - 50.0)
    return seen


def test_with_all_of_them_back_he_secures_the_ball_he_has_won():
    """Nine of them are behind the ball: at first he looks beside and behind him, when it is safe forward as well."""
    first, later = _after_a_win(8), _after_a_win(85)
    assert sum(x > 5 for x in first) < 0.35 * len(first), first
    assert sum(first) / len(first) < sum(later) / len(later) - 1.0, (first, later)


def test_who_reads_the_game_is_in_his_way_sooner():
    """Issue #457. A man runs at goal past a centre-back who stands 8 m to the side: a good reader moves over at once, a poor one waits."""
    def beside(anticipation):
        ours = [(4, 34), (52, 10), (30, 26), (60, 42), (52, 60), (60, 34), (60, 30), (60, 40), (70, 18), (72, 34), (70, 50)]
        theirs = [(101, 34), (75, 58), (80, 42), (80, 26), (75, 10), (70, 44), (46, 34), (70, 24), (72, 60), (74, 38), (72, 8)]
        side = Side(ours, theirs)
        side.P["team_a_2"].update(anticipation=anticipation)
        way = []
        for _ in range(5):
            side.play(4, moving={"team_b_6": (-0.55, 0.0)})
            way.append(abs(side.P["team_a_2"]["position"][1] - 34.0))
        assert side.P["team_a_2"]["position"][0] < side.P["team_b_6"]["position"][0] - 3.0
        return way
    good, poor = beside(18), beside(4)
    assert good[-1] < 2.5 and sum(good) < sum(poor) - 1.0


def _pass_goes_by(anticipation: int, beside: float) -> float:
    """Their pass rolls across the pitch past our midfielder, who stands still `beside` metres from its way. How near to the ball does he get?"""
    nearest = []
    for start in range(200, 2600, 200):
        ours = [(4, 34), (30, 10), (28, 26), (28, 42), (30, 60), (46, 24), (50.0 - beside, 34), (46, 50), (70, 18), (72, 34), (70, 50)]
        theirs = [(101, 34), (75, 58), (80, 42), (80, 26), (75, 10), (50, 52), (60, 34), (50, 12), (72, 60), (74, 38), (72, 8)]
        side = Side(ours, theirs)
        side.tick = start
        side.P["team_a_6"].update(anticipation=anticipation)
        side.state["ball"].update(carrier_id="team_b_5", possession="team_b", position=(50.0, 50.0), path=[])
        side.P["team_b_5"]["has_ball"] = True
        side.play(3, frozen=("team_a_6",))
        side.P["team_b_5"]["has_ball"] = False
        way = [(50.0, 50.0 - 1.35 * k, 0.1) for k in range(29)]       # a tick apart; `path` has every second one
        gap = 99.0
        for k in range(22):
            side.state["ball"].update(carrier_id=None, possession=None, position=way[k][:2], height=0.1, velocity=(0.0, -1.35), path=way[k::2])
            side.play(1)
            gap = min(gap, math.dist(side.P["team_a_6"]["position"], way[k][:2]))
        nearest.append(gap)
    return sum(nearest) / len(nearest)


def test_a_pass_that_comes_by_is_met():
    """Issue #455. It passes him 8 m away, more than a second after it was struck: he sets out at once and is there. Who reads the game badly
    sees it too late now and then; and nobody runs after one that he cannot reach."""
    assert _pass_goes_by(18, 8.0) < 0.5
    assert _pass_goes_by(3, 8.0) > _pass_goes_by(18, 8.0) + 0.3
    assert _pass_goes_by(18, 13.0) > 6.0


def test_who_goes_for_a_pass_runs_one_way():
    """A pass rolls across in front of our man. He works out once where he meets it, and does not start for another place ten times a second."""
    side = Side([(4, 34), (30, 10), (28, 26), (28, 42), (30, 60), (46, 24), (40, 34), (46, 50), (70, 18), (72, 34), (70, 50)],
                [(101, 34), (75, 58), (80, 42), (80, 26), (75, 10), (70, 52), (70, 34), (70, 12), (72, 60), (74, 38), (72, 8)])
    for scope in side.scopes.values():
        scope["MEM"][0] = True
    way = [(50.0, 54.0 - 1.1 * k, 0.1) for k in range(40)]
    turns, before = [], None
    for k in range(18):
        side.state["ball"].update(carrier_id=None, possession=None, position=way[k][:2], height=0.1, velocity=(0.0, -1.1), path=way[k::2])
        side.play(1)
        v = side.P["team_a_6"]["velocity"]
        if before is not None and math.hypot(*v) > 0.1 and math.hypot(*before) > 0.1:
            turns.append(abs(math.remainder(math.atan2(v[1], v[0]) - math.atan2(before[1], before[0]), math.tau)))
        before = v
    assert math.dist(side.P["team_a_6"]["position"], way[18][:2]) < 12.0, "he has gone for it"
    assert len(turns) > 10 and sum(turn > 0.1 for turn in turns) < 3, [round(turn, 2) for turn in turns]


def test_a_man_who_gets_it_with_his_back_to_goal_has_somebody_at_his_back():
    """Their midfielder plays it forward to their striker, who faces him. The centre-back is there with the ball, not three metres off; but
    behind him, between him and the goal."""
    ours = [(4, 34), (26, 12), (27, 31), (26, 44), (26, 58), (46, 24), (48, 36), (46, 48), (64, 18), (70, 34), (64, 50)]
    theirs = [(101, 34), (75, 58), (80, 42), (80, 26), (75, 10), (56, 48), (58, 34), (56, 14), (36, 62), (34, 33), (36, 6)]
    side = Side(ours, theirs)
    side.P["team_a_2"].update(anticipation=17)
    side.play(10, frozen=("team_a_2",))
    for one in side.P.values():
        one["has_ball"] = False
    way = [(56.0 - 1.4 * k, 33.5, 0.1) for k in range(30)]
    for k in range(16):       # it reaches him after 16 ticks
        side.state["ball"].update(carrier_id=None, possession=None, position=way[k][:2], height=0.1, velocity=(-1.4, 0.0), path=way[k::2])
        side.play(1)
    near = min((side.P[pid] for pid in ("team_a_2", "team_a_3")), key=lambda one: math.dist(one["position"], side.P["team_b_9"]["position"]))
    assert math.dist(near["position"], (34.0, 33.0)) < 2.0
    assert near["position"][0] < 34.0


def test_the_line_steps_up_when_the_ball_is_played_back():
    """In real matches it has come up 2 m two seconds after such a pass has left the foot, and 4 m after four."""
    side = Side()
    side.play(60)
    before = side.line()
    for one in side.P.values():
        one["has_ball"] = False
    for k in range(10):
        ball = (46.0 + 1.5 * k, 34.0)
        side.state["ball"].update(carrier_id=None, possession=None, position=ball, height=0.1, velocity=(1.5, 0.0), path=[(46.0 + 1.5 * n, 34.0, 0.1) for n in range(k, 12, 2)])
        side.play(1)
    side.P["team_b_2"]["position"] = (62.0, 34.0)
    side.give("team_b_2")
    side.play(10)
    assert side.line() - before > 2.0
