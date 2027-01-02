"""What the coach demands without the ball can be seen on the pitch: how many press, how near they mark, how close the lines stay."""
import math

from tests.unit.tactic.test_division import THEIRS, Side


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
