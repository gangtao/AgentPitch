"""Issue #458: how far a man follows the coach, and whether he plays for the others."""
from src.tactic import base
from tests.unit.tactic.test_compiler import _one_man

TOLD = {"dribble": 0.5, "shoot": 0.014, "forward": 0.0, "press": 0.9, "line": 0.9}


def _man(**rating):
    return {"number": 7, "dribbling": 17, "shooting": 13, "offensive": 12, "flair": 12, "off_ball": 13, "positioning": 13, "discipline": 14, "teamwork": 13, **rating}


def _takes(**rating):
    return base.takes_it(dict(TOLD), _man(**rating))


def test_a_disciplined_man_does_what_he_is_told():
    for discipline in (14, 20):
        assert {k: v for k, v in _takes(discipline=discipline).items()} == TOLD


def test_without_discipline_his_own_way_counts():
    """A good dribbler who is told to keep it simple takes men on all the same, the more the less he listens."""
    some, little, none = (_takes(discipline=d)["dribble"] for d in (11, 8, 1))
    assert 0.5 < some < little < none < 1.32        # never quite as he would by himself
    assert _takes(discipline=8)["press"] < 0.9 and _takes(discipline=8)["line"] == 0.9       # the line belongs to the side, not to him


def test_nothing_to_disobey_without_a_wish():
    usual = {"dribble": 1.0, "shoot": 0.014, "press": 0.4, "roam": 1.0}
    got = base.takes_it(dict(usual), _man(discipline=5, dribbling=13))
    assert all(abs(got[k] - v) < 1e-9 for k, v in usual.items())


def test_who_plays_for_the_others_goes_alone_less():
    selfish, helpful = _takes(teamwork=6), _takes(teamwork=18)
    assert selfish["dribble"] > helpful["dribble"] and selfish["shoot"] < helpful["shoot"]


def test_a_substitute_has_habits_of_his_own():
    place = dict(TOLD)
    first = base.takes_it(place, _man(discipline=5))
    assert base.takes_it(place, _man(discipline=5)) is first
    assert base.takes_it(place, _man(number=19, discipline=18))["dribble"] == 0.5


# They have the ball at the halfway line, we stand in three lines; the winger is 6 m ahead of the midfield.
OURS = [(10, 34), (34, 12), (32, 26), (32, 42), (34, 56), (43, 24), (41, 34), (43, 46), (50, 14), (56, 34), (50, 54)]
THEIRS = [(100, 34), (72, 54), (68, 40), (68, 28), (72, 14), (58, 50), (52, 34), (58, 20), (44, 60), (34, 33), (44, 8)]


def _forward(me: int, wish: str, **about_him) -> float:
    """How far forward he goes, in metres, while everybody else stands."""
    moves = []
    for start in (100, 400, 700, 1000):
        moves += _one_man(me, OURS, THEIRS, (52.0, 34.0), "team_b_6", ticks=30, start=start, more=f"team: {{between_the_lines: {wish}}}", **about_him)
    return sum(a.dx * a.speed for a in moves if type(a).__name__ == "Move") / 12


def test_the_coach_decides_how_close_the_lines_stand():
    """Issue #454. He comes closer to the others for a coach who wants them compact: one who listens does, the other less."""
    assert _forward(5, "close", discipline=16) < _forward(5, "apart", discipline=16) - 0.5
    listens = _forward(5, "apart", discipline=18) - _forward(5, "close", discipline=18)
    does_not = _forward(5, "apart", discipline=4) - _forward(5, "close", discipline=4)
    assert listens > does_not
