"""What the coach demands can be seen on the pitch: each test puts the same situation to two sides that have been told different things."""
import math

import pytest

from src.foundation.action import Pass, Shoot
from tests.unit.tactic.test_division import THEIRS, Side, attack


def _third(pressers: str) -> float:
    """The ball is on its way to their midfielder on the left: how far is our third man from him when it arrives?"""
    side = Side(theirs=THEIRS[:7] + [(42, 20)] + THEIRS[8:], tactic=f"formation: 4-3-3\nteam: {{pressers: {pressers}}}")
    side.play(20)
    for one in side.P.values():
        one["has_ball"] = False
    way = [(46.0 - 0.25 * k, 34.0 - 0.9 * k, 0.1) for k in range(16)]
    for k in range(15):
        side.state["ball"].update(carrier_id=None, possession=None, position=way[k][:2], height=0.1, velocity=(-0.25, -0.9), path=way[k::2])
        side.play(1)
    return sorted(math.dist(side.P[f"team_a_{i}"]["position"], (42.0, 20.0)) for i in range(1, 11))[2]


def test_the_third_presser_goes_while_the_pass_is_on_its_way():
    assert _third("three") < _third("one") - 1.5


def _follows(marking: str) -> float:
    """Their winger runs inside for three seconds: how far is the full-back who had him from him then?"""
    side = Side(tactic=f"formation: 4-3-3\nteam: {{marking: {marking}}}")
    side.P["team_a_4"].update(positioning=20)       # wide awake: nobody forgets his man by chance here
    side.play(30)
    side.play(30, moving={"team_b_8": (-0.1, -0.4)})
    return math.dist(side.P["team_a_4"]["position"], side.P["team_b_8"]["position"])


def test_man_to_man_he_goes_with_his_man():
    assert _follows("man_to_man") < min(4.5, _follows("zonal") - 1.5)


def _length(lines: str) -> float:
    """Their striker has the ball in front of our midfield: how long is our side?"""
    side = Side(carrier=9, tactic=f"formation: 4-3-3\nteam: {{between_the_lines: {lines}}}")
    side.play(80)
    heights = [side.P[f"team_a_{i}"]["position"][0] for i in range(1, 11)]
    return max(heights) - min(heights)


def test_close_together_the_forwards_come_back_to_the_others():
    close, usual, apart = (_length(x) for x in ("close", "normal", "apart"))
    assert close < usual - 2.0 and close < apart - 4.0


def test_told_to_stay_close_the_midfield_stands_in_front_of_the_back_line():
    """The ball is on their left: between our back line and our midfield there is room only for the side that is told to stand apart."""
    def gap(lines):
        side = Side(carrier=5, tactic=f"formation: 4-3-3\nteam: {{between_the_lines: {lines}}}")
        side.play(80)
        ours = [side.P[f"team_a_{i}"]["position"] for i in range(11)]
        midfield = sorted(ours[5:9], key=lambda p: math.dist(p, side.P["team_b_5"]["position"]))[1:]       # four without the ball; one of them goes to it, whatever he is told
        return sum(p[0] for p in midfield) / 3 - sum(p[0] for p in ours[1:5]) / 4
    assert gap("close") < gap("apart") - 3.0


def _lost(told: str, ticks: int) -> Side:
    """Our midfielder loses the ball up there. So many ticks later."""
    side = attack(ball=7, tactic=f"formation: 4-3-3\nteam: {{after_losing_the_ball: {told}}}")
    side.play(12)
    x, y = side.P["team_a_7"]["position"]
    side.P["team_b_5"]["position"] = (x + 1.2, y)
    side.give("team_b_5")
    side.play(ticks)
    return side


def test_the_ball_is_lost_and_four_hunt_it():
    """At once: a second and a half later they are there. Usually one holds him up, and another is on his way."""
    def near(side):
        return sum(math.dist(side.P[f"team_a_{i}"]["position"], side.P["team_b_5"]["position"]) < 7.0 for i in range(1, 11))
    assert near(_lost("counter_press", 15)) >= 4 > 2 >= near(_lost("normal", 15))


def test_the_ball_is_lost_and_everybody_gets_back():
    def height(side):
        return sum(side.P[f"team_a_{i}"]["position"][0] for i in range(1, 11)) / 10
    assert height(_lost("regroup", 25)) < height(_lost("normal", 25)) - 1.5


def _plays(side: Side, pid: str, ticks: int) -> tuple | None:
    """Where he passes the ball to (None: he shoots), and from where; he takes it with him until then."""
    passed, decide = [], side.scopes[pid]["decide"]

    def watched(state, player, history):
        act = decide(state, player, history)
        if isinstance(act, (Pass, Shoot)):
            passed.append((getattr(act, "target_pos", None), player["position"]))
        return act
    side.scopes[pid]["decide"] = watched
    for _ in range(ticks):
        side.play(1)
        side.state["ball"].update(position=side.P[pid]["position"], velocity=side.P[pid]["velocity"])
        if passed:
            return passed[0]
    return None


@pytest.mark.parametrize("told, outside", [("often", True), ("rarely", False)])
def test_the_winger_goes_to_the_line_or_turns_inside(told, outside):
    side = attack(ball=8, moved={8: (80, 8), 1: (68, 10)}, tactic=f"formation: 4-3-3\nteam: {{crossing: {told}}}")
    _plays(side, "team_a_8", 35)
    assert (side.P["team_a_8"]["position"][1] < 9.0) is outside


def test_an_early_cross_comes_from_further_out():
    def from_where(told):
        return _plays(attack(ball=10, tactic=f"formation: 4-3-3\nteam: {{crossing: {told}}}"), "team_a_10", 50)[1][0]
    assert from_where("early") < from_where("often") - 5.0


def test_they_are_in_the_box_before_the_cross_comes():
    def box(told):
        side = attack(ball=10, moved={10: (73, 62), 4: (62, 58)}, tactic=f"formation: 4-3-3\nteam: {{crossing: {told}}}")
        for i in (1, 2, 3, 4):
            side.P[f"team_b_{i}"]["position"] = (94.0, side.P[f"team_b_{i}"]["position"][1])
        side.play(40, frozen=("team_a_10",))
        return sum(side.P[f"team_a_{i}"]["position"][0] > 80.0 and abs(side.P[f"team_a_{i}"]["position"][1] - 34.0) < 12.0 for i in range(1, 10))
    assert box("often") >= 3 > box("normal")


def test_who_roams_goes_where_the_ball_is():
    """The ball is on the right wing, then on the left: who is told to stay keeps his strip, who roams turns up on both sides."""
    def strip(told):
        across = []
        for winger, spot in ((10, (74, 58)), (8, (74, 10))):
            side = attack(ball=winger, moved={winger: spot}, tactic=f"formation: 4-3-3\nplayers: {{RCM: {{position: {told}}}}}")
            side.play(80)
            across.append(side.P["team_a_7"]["position"][1])
        return across[0] - across[1]
    assert strip("stay") < 6.0 < 18.0 < strip("roam")


def test_how_many_go_with_the_attack():
    def behind(told):
        side = attack(ball=7, moved={7: (66, 42)}, tactic=f"formation: 4-3-3\nteam: {{men_forward: {told}}}")
        side.play(80)
        ball = side.P["team_a_7"]["position"][0]
        return [i for i in range(1, 11) if side.P[f"team_a_{i}"]["position"][0] < ball - 5.0], side.P["team_a_1"]["position"][0]
    (few, back), (many, up) = behind("few"), behind("many")
    assert len(few) >= 5 and {1, 2, 3, 4, 6} <= set(few)      # the back four and the holding midfielder
    assert len(many) <= 3 and up > back + 15.0


def test_the_pass_behind_their_line():
    """The striker is on their shoulder and there is a gap: how often is he played there, from a few places?"""
    def behind(told):
        found = 0
        for x, y in ((58, 34), (64, 26), (64, 34), (64, 42)):
            side = attack(ball=6, moved={6: (x, y), 9: (78.5, 31)}, tactic=f"formation: 4-3-3\nteam: {{through_balls: {told}}}")
            for i, across in zip((1, 2, 3, 4), (54, 44, 26, 14), strict=True):
                side.P[f"team_b_{i}"]["position"] = (80.0, across)
            played = _plays(side, "team_a_6", 25)
            found += played is not None and played[0] is not None and played[0][0] > 80.5
        return found
    assert behind("often") > behind("rarely")


def test_shots_from_distance():
    """He has the ball in front of their box and somebody to play it to: how often does he try it himself, from a few places?"""
    def shots(told):
        found = 0
        for spot in ((80, 28), (82, 40), (79, 34), (81, 33)):
            side = attack(ball=7, moved={7: spot, 9: (88, 30)}, tactic=f"formation: 4-3-3\nteam: {{long_shots: {told}}}")
            for i in range(1, 8):
                side.P[f"team_b_{i}"]["position"] = (90.0 if i < 5 else 76.0, side.P[f"team_b_{i}"]["position"][1])
            played = _plays(side, "team_a_7", 25)
            found += played is not None and played[0] is None
        return found
    assert shots("often") >= shots("rarely") + 2


def test_a_striker_who_is_told_to_press_goes_to_their_centre_back():
    def away(told):
        side = Side(carrier=2, tactic=f"formation: 4-3-3\nplayers: {{ST: {{pressing: {told}}}}}")
        side.play(60)
        return math.dist(side.P["team_a_9"]["position"], side.P["team_b_2"]["position"])
    assert away("more") < 4.0 < 8.0 < away("less")       # he shows him the way to the touchline: near, not on top of him
