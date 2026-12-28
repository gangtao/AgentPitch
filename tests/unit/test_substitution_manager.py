"""Issues #101 and #288 — the bench and the limits; who comes off is up to the strategies."""

from types import SimpleNamespace

from src.core.substitution_manager import SubstitutionManager, role_rating

TOTAL = 1000


def _player(team, role, health=100.0, rating=12, **extra):
    attrs = dict.fromkeys(("speed", "skill", "strength", "save", "dribbling",
                           "passing", "shooting", "stamina"), rating)
    return {"team": team, "role": role, "current_health": health, **attrs, **extra}


def _squad(**health):
    roles = ["GK", "DEF", "DEF", "MID", "FWD"]
    return {f"{t}_{i}": _player(t, r, health.get(f"{t}_{i}", 100.0))
            for t in ("team_a", "team_b") for i, r in enumerate(roles)}


def _bench(roles, rating=12, team="team_a"):
    return [{**_player(team, r, rating=rating), "roster_id": f"{team}_{5 + i}", "name": r}
            for i, r in enumerate(roles)]


def _manager(bench, **sim):
    knobs = dict(max_substitutions=5, substitution_windows=3, extra_time_extra_substitution=True)
    return SubstitutionManager({"team_a": bench}, SimpleNamespace(**{**knobs, **sim}), 100.0)


def _ons(changes):
    return [(c["slot"], c["incoming"]["roster_id"], c["reason"]) for c in changes]


def test_the_man_who_is_asked_for_comes_on():
    m = _manager(_bench(["GK", "FWD", "DEF"]))
    assert _ons(m.make({"team_a_1": "team_a_6"}, _squad(team_a_1=20.0), "s1")) == [("team_a_1", "team_a_6", "fatigue")]
    assert _ons(m.make({"team_a_2": None}, _squad(), "s1")) == [("team_a_2", "team_a_7", "tactical")], "the most suitable one"


def test_nobody_is_changed_unless_he_asks():
    assert _manager(_bench(["DEF"])).make({}, _squad(team_a_1=5.0), "s1") == []


def test_wishes_that_cannot_be_met_are_ignored():
    m = _manager(_bench(["DEF", "FWD"]))
    wishes = {"team_a_0": None, "team_a_1": "team_a_99", "team_b_1": None, "team_a_77": None}
    assert m.make(wishes, _squad(), "s1") == [], "no keeper on the bench, unknown man, no bench, no such player"
    assert m.remaining("team_a") == 2 and m.info("team_a", "s1")["windows"] == 3


def test_the_same_man_cannot_come_on_twice():
    m = _manager(_bench(["DEF"]))
    assert len(m.make({"team_a_1": "team_a_5", "team_a_2": "team_a_5"}, _squad(), "s1")) == 1
    assert m.info("team_a", "s2") is None, "the bench is empty"


def test_window_and_substitution_limits():
    m = _manager(_bench(["DEF"] * 6), max_substitutions=4, substitution_windows=2)
    for stoppage in ("s1", "s1", "s2"):        # two in one stoppage cost one window
        assert len(m.make({"team_a_1": None}, _squad(), stoppage)) == 1
    assert m.make({"team_a_1": None}, _squad(), "s3") == [] and m.info("team_a", "s3") is None
    assert m.info("team_a", "ht", free=True) == {**m.info("team_a", "s2"), "left": 1, "used": 3, "windows": 0}
    assert len(m.make({"team_a_1": None}, _squad(), "ht", free=True)) == 1
    assert m.make({"team_a_1": None}, _squad(), "ht2", free=True) == []       # none left


def test_extra_time_grants_one_more():
    m = _manager(_bench(["DEF"] * 3), max_substitutions=1, substitution_windows=1)
    m.make({"team_a_1": None}, _squad(), "s1")
    assert m.remaining("team_a") == 0
    m.grant_extra_time()
    assert m.remaining("team_a") == 1


def test_sent_off_and_protected_players_are_not_replaced():
    m = _manager(_bench(["DEF", "DEF"]))
    squad = _squad()
    squad["team_a_1"]["sent_off"] = True
    assert m.make({"team_a_1": None, "team_a_2": None}, squad, "s1", protected=frozenset({"team_a_2"})) == []


def test_somebody_who_cannot_go_on_is_replaced_unasked():
    m = _manager(_bench(["DEF"]))
    squad = _squad()
    squad["team_a_2"]["injury_severity"], squad["team_a_1"]["injury_severity"] = "major", "minor"
    assert _ons(m.make({}, squad, "s1")) == [("team_a_2", "team_a_5", "injury")]


def test_role_rating_uses_role_attributes():
    keeper = _player("team_a", "GK", rating=5) | {"save": 20}
    assert role_rating(keeper, "GK") > role_rating(keeper, "FWD")
