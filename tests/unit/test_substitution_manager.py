"""Issue #101 — substitution policy and limits."""

from types import SimpleNamespace

import pytest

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
    knobs = dict(max_substitutions=5, substitution_windows=3,
                 extra_time_extra_substitution=True, sub_health_threshold=50.0)
    return SubstitutionManager({"team_a": bench}, SimpleNamespace(**{**knobs, **sim}),
                               TOTAL, 100.0, 0.6)


def _ons(changes):
    return [(c["slot"], c["incoming"]["roster_id"], c["reason"]) for c in changes]


def test_tired_player_is_replaced_by_same_role():
    m = _manager(_bench(["GK", "FWD", "DEF"]))
    changes = m.decide(_squad(team_a_1=20.0), 560, "s1")
    assert _ons(changes) == [("team_a_1", "team_a_7", "fatigue")]


def test_no_fatigue_change_before_the_second_half():
    assert _manager(_bench(["DEF"])).decide(_squad(team_a_1=5.0), 490, "s1") == []


def test_team_without_bench_never_changes():
    assert _manager([]).decide(_squad(team_a_1=5.0), 900, "s1") == []


def test_each_stoppage_is_evaluated_once():
    m = _manager(_bench(["DEF", "DEF"]))
    assert len(m.decide(_squad(team_a_1=5.0), 560, "s1")) == 1
    assert m.decide(_squad(team_a_2=5.0), 401, "s1") == []


def test_window_and_substitution_limits():
    m = _manager(_bench(["DEF"] * 6), max_substitutions=3, substitution_windows=2)
    assert len(m.decide(_squad(team_a_1=5.0), 560, "s1")) == 1
    assert len(m.decide(_squad(team_a_1=5.0), 565, "s2")) == 1
    assert m.remaining("team_a") == 0                                  # windows spent
    assert m.decide(_squad(team_a_1=5.0), 570, "s3") == []
    assert len(m.decide(_squad(team_a_1=5.0), 575, "ht", uses_window=False)) == 1
    assert m.decide(_squad(team_a_1=5.0), 580, "ht2", uses_window=False) == []  # subs spent


def test_two_changes_in_one_stoppage_cost_one_window():
    m = _manager(_bench(["DEF", "DEF"]), substitution_windows=1)
    assert len(m.decide(_squad(team_a_1=5.0, team_a_2=6.0), 560, "s1")) == 2


def test_extra_time_grants_one_more():
    m = _manager(_bench(["DEF"] * 3), max_substitutions=1, substitution_windows=1)
    m.decide(_squad(team_a_1=5.0), 560, "s1")
    assert m.remaining("team_a") == 0
    m.grant_extra_time()
    assert m.remaining("team_a") == 1


def test_sent_off_and_protected_players_are_not_replaced():
    m = _manager(_bench(["DEF", "DEF"]))
    squad = _squad(team_a_1=5.0, team_a_2=5.0)
    squad["team_a_1"]["sent_off"] = True
    assert m.decide(squad, 560, "s1", protected=frozenset({"team_a_2"})) == []


def test_keeper_is_only_replaced_by_a_keeper():
    assert _manager(_bench(["DEF", "FWD"])).decide(_squad(team_a_0=5.0), 560, "s1") == []
    assert _ons(_manager(_bench(["DEF", "GK"])).decide(_squad(team_a_0=5.0), 560, "s1")) == [
        ("team_a_0", "team_a_6", "fatigue")]


def test_tactical_change_needs_a_comparable_player():
    assert _manager(_bench(["MID"], rating=5)).decide(_squad(team_a_3=95.0), 700, "s1") == []
    assert _ons(_manager(_bench(["MID"])).decide(_squad(team_a_3=95.0), 700, "s1")) == [
        ("team_a_3", "team_a_5", "tactical")]


def test_role_rating_uses_role_attributes():
    keeper = _player("team_a", "GK", rating=5) | {"save": 20}
    assert role_rating(keeper, "GK") > role_rating(keeper, "FWD")


@pytest.mark.parametrize("team", ["team_a", "team_b"])
def test_deterministic(team):
    def run():
        m = _manager(_bench(["DEF", "DEF", "MID", "FWD"]))
        return _ons(m.decide(_squad(team_a_1=30.0, team_a_2=30.0), 700, "s1"))
    assert run() == run()
