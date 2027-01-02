"""A side that defends as one: one goes, one covers, the others close the space; and whoever is near a lost ball holds it up."""
import math

from tests.unit.tactic.test_division import OURS, THEIRS, Side


def y_of(side, *numbers):
    return [side.P[f"team_a_{i}"]["position"][1] for i in numbers]


def test_one_goes_one_covers_and_all_know_who():
    """Their midfielder gets it on our left, in front of our midfield: a midfielder covers, and the line stays a line."""
    side = Side(theirs=[*THEIRS[:6], (42, 16), (52, 24), (38, 61), (30, 34), (60, 6)], carrier=5)
    side.play(20)
    side.give("team_b_6")
    side.play(25)
    plans = side.plans()
    assert all(plan == plans[0] for plan in plans)
    assert list(plans[0].values()).count("cover") == 1
    cover = side.P[next(q for q, job in plans[0].items() if job == "cover")]["position"]
    assert cover[0] < 42 and math.dist(cover, (42, 16)) < 12
    assert abs(side.P["team_a_1"]["position"][0] - side.P["team_a_2"]["position"][0]) < 3


def test_the_full_back_does_not_leave_the_line_when_a_midfielder_can_go():
    """Two of ours near the man on the ball, a midfielder and the full-back, whose own man waits behind him at the touchline."""
    ours = [*OURS[:5], (31, 24), (33, 34), (34, 44), (62, 14), *OURS[9:]]
    side = Side(ours=ours, theirs=[*THEIRS[:6], (30, 17.5), (52, 24), (38, 61), (30, 34), (26, 10)])
    side.play(15)
    man, ball = side.P["team_b_10"]["position"], side.P["team_b_6"]["position"]
    assert math.dist(side.P["team_a_5"]["position"], ball) < 3.5
    assert math.dist(side.P["team_a_1"]["position"], man) < 6.5 and math.dist(side.P["team_a_1"]["position"], ball) > 4


def test_the_line_closes_up_behind_the_man_who_has_gone_out():
    """Our midfield is up the pitch, so a centre-back goes to their striker: the others are a line of three behind him, without a hole."""
    ours = [OURS[0], (24, 16), (23, 29), (23, 40), (24, 52), (48, 30), (44, 40), (46, 48), (60, 18), (60, 34), (60, 50)]
    side = Side(ours=ours, theirs=[*THEIRS[:8], (44, 61), (33, 30), (44, 7)], carrier=5)
    side.play(20)
    side.give("team_b_9")
    side.play(30)
    assert side.P["team_a_2"]["position"][0] > 28, "he has gone to him"
    assert min(abs(y - 30) for y in y_of(side, 1, 3, 4)) < 6, "somebody is in the place he has left"


def lost(tactic="formation: 4-3-3"):
    """The ball has just been lost in their half, most of our men are up there."""
    ours = [(8, 34), (52, 10), (44, 28), (44, 42), (52, 58), (60, 24), (56, 34), (60, 44), (82, 14), (80, 34), (82, 54)]
    theirs = [(101, 34), (88, 58), (90, 40), (90, 26), (88, 10), (82, 48), (84, 34), (82, 20), (70, 62), (60, 34), (70, 6)]
    side = Side(ours=ours, theirs=theirs, tactic=tactic)
    for scope in side.scopes.values():
        scope["MEM"][0] = True
    side.P["team_a_9"]["position"] = (80.0, 34.0)
    side.give("team_b_6")
    return side


def test_who_is_near_the_lost_ball_holds_it_up():
    """The man who won it runs: our nearest stays in his way for the first seconds, he does not let him past and run after him."""
    side = lost()
    for _ in range(4):
        side.play(10, moving={"team_b_6": (-0.35, 0.0)})
        him, me = side.P["team_b_6"]["position"], side.P["team_a_9"]["position"]
        assert abs(me[1] - him[1]) < 1.5 and me[0] < him[0] + 2.0
