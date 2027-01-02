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
    side = lost("formation: 4-3-3\nteam: {pressing: their_half}")
    for _ in range(4):
        side.play(10, moving={"team_b_6": (-0.35, 0.0)})
        him, me = side.P["team_b_6"]["position"], side.P["team_a_9"]["position"]
        assert abs(me[1] - him[1]) < 1.5 and me[0] < him[0] + 2.0


UP = [(12, 34), (48, 14), (46, 27), (46, 41), (48, 54), (60, 24), (58, 36), (60, 46), (70, 18), (72, 34), (70, 50)]
BUILD = [(101, 34), (80, 60), (84, 44), (84, 24), (80, 8), (70, 42), (72, 34), (70, 26), (58, 60), (54, 34), (58, 8)]


def built_up(tactic, back):
    """They build from the back and we stand high. `back`: the ball goes from their midfielder back to the centre-back, otherwise he has had it all the time."""
    side = Side(ours=UP, theirs=BUILD, tactic=tactic, carrier=6 if back else 2)
    for scope in side.scopes.values():
        scope["MEM"][0], scope["MEM"][22] = False, 900
    side.play(12)
    if back:
        for one in side.P.values():
            one["has_ball"] = False
        way = [(72.0 + 1.2 * k, 34.0 + k, 0.1) for k in range(12)]
        for k in range(10):
            side.state["ball"].update(carrier_id=None, possession=None, position=way[k][:2], height=0.1, velocity=(1.2, 1.0), path=way[k::2])
            side.play(1)
        side.give("team_b_2")
    else:
        side.play(10)
    return side


def pack(side, man="team_b_2"):
    return sorted(math.dist(side.P[f"team_a_{i}"]["position"], side.P[man]["position"]) for i in range(1, 11))


def test_a_back_pass_is_the_moment_for_a_side_that_presses():
    """The ball is played back to their centre-back: now they go, three of them. As long as he has it in peace they wait, one near him."""
    hunts, waits = built_up("style: high_press", True), built_up("style: high_press", False)
    came = []
    for side in (hunts, waits):
        before = sum(pack(side)[:4])
        side.play(15)
        came.append(before - sum(pack(side)[:4]))
    assert sum(scope["HUNT"]["until"] > hunts.tick - 1 for scope in hunts.scopes.values()) > 8
    assert all(scope["HUNT"]["since"] < 0 for scope in waits.scopes.values())
    assert came[0] > 20 > came[1] + 4, "metres the nearest four have come nearer in a second and a half"


def test_a_deep_block_does_not_go_for_it():
    side = built_up("style: low_block_counter", True)
    side.play(15)
    assert all(scope["HUNT"]["since"] < 0 for scope in side.scopes.values())
    assert pack(side)[1] > 12


def test_played_through_they_give_it_up_together():
    """Their midfielder gets it behind our first men: nobody runs after it alone, all get back behind the ball."""
    side = built_up("style: high_press", True)
    side.play(10)
    side.P["team_b_7"]["position"] = (58.0, 26.0)
    side.give("team_b_7")
    side.play(3)
    assert sum(scope["HUNT"]["over"] > 0 and scope["HUNT"]["until"] <= side.tick for scope in side.scopes.values()) > 8
    ahead = [pid for pid in side.scopes if side.P[pid]["position"][0] > 62]
    before = {pid: side.P[pid]["position"][0] for pid in ahead}
    side.play(30)
    back = [before[pid] - side.P[pid]["position"][0] for pid in ahead]
    assert len(back) > 3 and sum(back) / len(back) > 3 and min(back) > -1


def at_the_goal_line(far=(30, 58), edge=(34, 40)):
    """Their winger has the ball next to our area, the full-back is on him."""
    ours = [(2, 33), (13, 11), (11, 25), (12, 34), (14, 43), (20, 20), (22, 30), (22, 42), (30, 14), (44, 34), (34, 46)]
    theirs = [(101, 34), (50, 58), (62, 42), (62, 26), (30, 8), edge, (38, 34), (32, 24), far, (12, 33), (10, 7)]
    side = Side(ours=ours, theirs=theirs, carrier=10)
    side.play(30)
    return side


def test_near_post_middle_far_post_and_edge_are_taken_before_the_cross():
    side = at_the_goal_line()
    men = [side.P[f"team_a_{i}"]["position"] for i in range(1, 11)]
    for spot, room in (((7, 31), 6), ((10, 35), 5), ((8, 41), 5), ((17.5, 33), 6)):
        assert min(math.dist(man, spot) for man in men) < room, spot
    assert side.P["team_a_4"]["position"][1] > 37, "the far full-back is at the far post, not in the middle with the others"
    assert min(man[0] for man in men) > 5.5, "nobody guards the goal line"


def test_who_waits_at_the_edge_of_the_area_has_somebody():
    """The ball can be cut back to him: one of the midfield has him, and the line stays where the cross comes."""
    side = at_the_goal_line(edge=(18, 35))
    assert min(math.dist(side.P[f"team_a_{i}"]["position"], (18, 35)) for i in (5, 6, 7)) < 3.5


def test_two_do_not_take_one_man_while_another_is_free():
    """The ball is out on the wing and many men are in front of our area: whom a colleague has, nobody else takes as well."""
    twice = 0
    for ours, theirs, carrier in (
            ([(4, 36), (18, 27), (19, 36), (19, 38), (23, 54), (23, 35), (18, 50), (32, 53), (24, 28), (49, 40), (39, 54)],
             [(84, 35), (28, 60), (50, 48), (49, 31), (48, 20), (32, 59), (24, 36), (40, 32), (17, 52), (20, 37), (18, 8)], 5),
            ([(4, 37), (26, 20), (20, 33), (26, 43), (32, 48), (31, 33), (30, 36), (31, 40), (30, 23), (47, 36), (38, 38)],
             [(81, 37), (33, 65), (41, 40), (51, 24), (39, 7), (24, 59), (37, 48), (55, 34), (20, 7), (31, 41), (25, 33)], 6)):
        side = Side(ours=ours, theirs=theirs, carrier=carrier)
        for _ in range(8):
            side.play(4)
            who = [(pid, scope["MEM"][31]) for pid, scope in side.scopes.items() if str(scope["MEM"][31]).startswith("team_b") and pid != scope["SHARE"]["first"]]
            plan = side.plans()[0]
            twice += sum(plan.get(pid) != man and man in plan.values() for pid, man in who)
    assert twice < 3


def test_a_full_back_who_was_out_comes_back_into_the_line():
    """He stands 11 m in front of the other three, the ball is calm in midfield: two and a half seconds later the line is a line again."""
    ours = [*OURS[:4], (35, 54), *OURS[5:]]
    side = Side(ours=ours)
    side.play(25)
    others = sum(side.P[f"team_a_{i}"]["position"][0] for i in (1, 2, 3)) / 3
    assert side.P["team_a_4"]["position"][0] - others < 4.5


def test_a_deep_block_lets_them_have_a_ball_lost_up_there():
    """A side that hunts stays at the man who won it, a side that defends deep does not."""
    near = {}
    for style in ("high_press", "low_block_counter"):
        side = lost(f"style: {style}")
        side.play(30, moving={"team_b_6": (-0.1, 0.0)})
        near[style] = pack(side, "team_b_6")
    assert near["high_press"][0] < 4 and near["low_block_counter"][0] > near["high_press"][0] + 2


def test_at_the_far_post_he_stands_at_his_man():
    """Their far winger comes in to the far post: one of ours is with him, between him and the goal."""
    side = at_the_goal_line(far=(9, 46))
    side.play(10)
    man = side.P["team_b_8"]["position"]
    ours = min((side.P[f"team_a_{i}"]["position"] for i in range(1, 11)), key=lambda p: math.dist(p, man))
    assert math.dist(ours, man) < 2.5
    assert math.dist(ours, (0, 34)) < math.dist(man, (0, 34))


def test_a_tight_marker_is_one_of_the_line_as_well():
    """Their striker has dropped far off, the ball is at the other side: the centre-back who marks tightly does not stand out there with him."""
    side = Side(theirs=[*THEIRS[:5], (52, 12), *THEIRS[6:9], (37, 40), THEIRS[10]], carrier=5, tactic="formation: 4-3-3\nplayers:\n  RCB: {marking: tight}")
    side.play(50)
    backs = [side.P[f"team_a_{i}"]["position"][0] for i in (1, 2, 3, 4)]
    assert max(backs) - min(backs) < 4.5
