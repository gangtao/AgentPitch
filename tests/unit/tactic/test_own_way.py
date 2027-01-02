"""What only some sides do: the pivot who drops between the centre-backs, the full-back who goes inside his winger, the long throw-in."""
import math

import pytest

from tests.unit.tactic.test_dead_balls import _team, _wait
from tests.unit.tactic.test_division import Side

# We attack the goal at x = 105 from our own half. Places of the 4-2-3-1: GK, LB, LCB, RCB, RB, LDM, AM, RDM, LW, ST, RW; our left is y = 0.
OURS = [(5, 34), (38, 8), (26, 26), (26, 42), (38, 60), (38, 28), (54, 34), (38, 40), (62, 10), (66, 34), (62, 58)]
PRESSING = [(101, 34), (74, 10), (76, 26), (76, 42), (74, 58), (60, 24), (62, 34), (60, 44), (42, 18), (34, 30), (34, 38)]
WAITING = [*PRESSING[:8], (56, 16), (54, 30), (54, 48)]


def _ours(side: Side, man: int) -> None:
    """The ball is at the feet of our man."""
    side.give(f"team_a_{man}")
    side.state["ball"]["possession"] = "team_a"


def _build_up(theirs, role):
    side = Side(ours=OURS, theirs=theirs, tactic=f"formation: 4-2-3-1\nplayers: {{LDM: {{role: {role}}}, RDM: {{role: box_to_box}}}}")
    _ours(side, 3)
    side.play(50, frozen=("team_a_3",))
    return {n: side.P[f"team_a_{n}"]["position"] for n in range(1, 11)}


def test_the_half_back_drops_between_the_centre_backs_when_two_press_them():
    men = _build_up(PRESSING, "half_back")
    (x, y), left, right = men[5], men[2], men[3]
    assert left[1] + 5 < y < right[1] - 5, "he is between them"
    assert x < max(left[0], right[0]) + 3, "and level with them"
    usual = _build_up(PRESSING, "anchor")
    assert usual[5][0] > x + 5
    assert left[1] < usual[2][1] - 4, "the centre-back makes room for him"


def test_nobody_presses_so_he_stays_in_midfield():
    men = _build_up(WAITING, "half_back")
    assert men[5][0] > max(men[2][0], men[3][0]) + 5


def _goes_past(role):
    """The winger has the ball near the line, one man in front of him: where does the full-back run? Metres inside the winger, the furthest up he got."""
    ours = [(20, 34), (56, 8), (48, 26), (48, 42), (54, 58), (56, 30), (70, 32), (56, 40), (70, 6), (82, 34), (76, 56)]
    theirs = [(101, 34), (77, 7), (86, 30), (86, 40), (84, 54), (74, 28), (72, 38), (72, 46), (66, 18), (60, 34), (64, 48)]
    side = Side(ours=ours, theirs=theirs, tactic=f"formation: 4-2-3-1\nteam: {{full_backs: overlap}}\nplayers: {{LB: {{role: {role}}}}}")
    side.P["team_a_1"].update(off_ball=20, anticipation=20)
    _ours(side, 8)
    path = []
    for _ in range(45):
        side.play(1, frozen=("team_a_8",))
        path.append(side.P["team_a_1"]["position"])
    x, y = max(path)
    return y - 6, x


def test_an_underlapping_full_back_goes_inside_his_winger():
    inside, height = _goes_past("underlapping_full_back")
    outside, _ = _goes_past("attacking_full_back")
    assert inside > outside + 4
    assert height > 70, "and past him"


@pytest.mark.parametrize("spot", [(92.0, 0.5), (84.0, 67.5)])
def test_a_long_throw_finds_the_tall_ones_in_the_box(spot):
    long, usual = (_team(_wait("throw_in", spot, ours=text, seconds=9.0), "team_a") for text in ("team: {throw_ins: long}", ""))
    box = [pid for pid, p in long.items() if p[0] < 14 and abs(p[1]) < 12]
    assert {"team_a_2", "team_a_3", "team_a_9"} <= set(box), "both centre-backs and the striker"
    assert len(box) > sum(p[0] < 14 and abs(p[1]) < 12 for p in usual.values())
    assert sum(p[0] > 35 for p in long.values()) >= 2, "two stay back"


def test_he_throws_it_to_the_man_at_the_near_post():
    thrown = []
    _wait("throw_in", (92.0, 0.5), ours="team: {throw_ins: long}", seconds=9.0, played=thrown)
    (x, y), *_ = thrown
    assert 105 - x < 14 and 20 < math.dist((x, y), (92.0, 0.5)) < 31


def test_the_coach_names_who_throws():
    asks = []
    _wait("throw_in", (88.0, 0.5), ours="team: {throw_ins: long}\ntakers: {throw_ins: DM}", seconds=1.0, asks=asks)
    assert asks and set(asks) == {"team_a_6"}


def test_ahead_near_the_end_they_defend_with_five():
    """A change can bring another shape: a midfielder goes back between the centre-backs."""
    text = "formation: 4-2-3-1\nformation_without_ball: 4-4-2\nchanges:\n  - when: {from_minute: 75, score: winning}\n    formation_without_ball: 5-4-1\n    players: {LDM: {without_ball: CB}}"
    theirs = [(101, 34), (60, 58), (66, 42), (66, 26), (60, 10), (52, 44), (46, 34), (52, 24), (36, 58), (34, 34), (36, 10)]
    ours = [(4, 34), (24, 16), (22, 28), (22, 40), (24, 52), (34, 30), (44, 34), (34, 40), (44, 14), (48, 34), (44, 54)]
    back = {}
    for ahead in (False, True):
        side = Side(ours=ours, theirs=theirs, carrier=6, tactic=text)
        side.state.update(score={"team_a": int(ahead), "team_b": 0}, ticks_remaining=150)
        side.play(60)
        men = {n: side.P[f"team_a_{n}"]["position"] for n in range(1, 11)}
        line = sorted(p[0] for p in men.values())[1]
        back[ahead] = men[5][0] - line
    assert back[True] < 3.5 < back[False]
