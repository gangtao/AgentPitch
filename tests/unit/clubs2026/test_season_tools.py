"""Issue #165 — comparing whole seasons and calibrating the clubs."""
import json
import random
import sys
from argparse import Namespace
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
for folder in ("clubs2026", "tools"):
    sys.path.insert(0, str(ROOT / folder))

import build  # noqa: E402
import calibrate_clubs  # noqa: E402
import reality_check  # noqa: E402
import season_check  # noqa: E402

KEYS = ("possession", "shots", "on_target", "corners", "fouls", "offsides", "yellow", "xg", "passes", "goals", "throw_ins")


def _game(home, away, seed, value):
    side = lambda club, rival: {k: value(club, rival, k) for k in KEYS}  # noqa: E731
    return {"clubs": {"home": home, "away": away}, "seed": seed,
            "home": side(home, away), "away": side(away, home)}


def test_every_club_has_real_averages():
    assert set(season_check.real_season()) == set(build.tactics())


def test_each_pair_of_a_league_meets_once_per_round():
    games = season_check.schedule(2)
    real = season_check.real_season()
    assert len(games) == 2 * (55 + 36)
    assert all(real[h]["league"] == real[a]["league"] for h, a, _ in games)
    first = {frozenset(g[:2]): g[0] for g in games if g[2] == 1}
    second = {frozenset(g[:2]): g[0] for g in games if g[2] == 2}
    assert len(first) == 91 and all(first[pair] != second[pair] for pair in first)


def test_a_perfect_season_correlates_perfectly():
    real = season_check.real_season()
    games = [_game(h, a, s, lambda c, r, k: real[c].get(k, 1.0)) for h, a, s in season_check.schedule(1)]
    lines = {line.split()[0]: line.split() for line in season_check.report(games).splitlines() if line.strip()}
    assert float(lines["possession"][-1]) == pytest.approx(1.0)
    assert float(lines["shots"][3]) == pytest.approx(1.0)
    assert "68.9/68.9" in season_check.report(games)


def test_a_match_can_be_played_with_other_settings(tmp_path):
    game = season_check.play(("hull", "leeds", 1, {}, 1, str(tmp_path), {"hull": {"press": 1.0}}))
    assert game["clubs"] == {"home": "hull", "away": "leeds"}
    assert game["home"]["failures"] == game["away"]["failures"] == 0
    assert not list(tmp_path.iterdir()), "recorded matches are removed"


def test_calibration_moves_the_setting_that_matters(tmp_path):
    """If only `keep` drives possession, clubs with much of the ball must get a high `keep`."""
    pytest.importorskip("numpy")
    rng = random.Random(1)
    keep = calibrate_clubs.SETTINGS.index("keep")
    with (tmp_path / "games.jsonl").open("w") as log:
        for home, away, seed in season_check.schedule(4):
            tweaks = {c: calibrate_clubs.shifted(c, rng) for c in (home, away)}

            def value(club, rival, key, t=tweaks):
                if key == "possession":
                    return 50.0 + 30.0 * (t[club]["keep"] - t[rival]["keep"])
                return 10.0 + rng.gauss(0.0, 0.5)
            log.write(json.dumps({**_game(home, away, seed, value), "tweaks": tweaks}) + "\n")
    text = calibrate_clubs.fit(Namespace(out=str(tmp_path)))
    effects = {line.split()[0]: float(line.split()[1]) for line in text.splitlines()[4:4 + len(calibrate_clubs.SETTINGS)]}
    assert effects["keep"] == pytest.approx(9.0, abs=1.5)
    assert all(abs(v) < 1.5 for k, v in effects.items() if k != "keep")
    new = json.loads((tmp_path / "suggested.json").read_text())
    assert new["barcelona"]["keep"] > new["hull"]["keep"] + 0.4
    assert all(0.0 <= v <= calibrate_clubs.HIGHEST.get(k, 1.0)
               for t in new.values() for k, v in t.items() if k != "shoot")
    assert keep == 2


def test_encoding_round_trips():
    for tactics in build.tactics().values():
        back = calibrate_clubs.decode(calibrate_clubs.encode(tactics))
        assert back == pytest.approx({k: tactics[k] for k in calibrate_clubs.SETTINGS}, abs=0.006)


def test_trusted_strategies_play_the_same_match(tmp_path):
    """Skipping the sandbox must not change a single event."""
    from src.foundation.config_models import MatchConfig, MatchParams, OutputConfig, PlayerConfig, TeamConfig
    from src.orchestration.tick_engine import TickEngine
    from trusted_strategies import trusted

    def events(folder):
        teams = {}
        for slot, club in (("team_a", "liverpool"), ("team_b", "hull")):
            squad = build.squad(club)
            squad.pop("bench", None)
            players = [PlayerConfig(**p, player_id=f"{slot}_{i}") for i, p in enumerate(squad.pop("players"))]
            teams[slot] = TeamConfig(**squad, players=players)
        config = MatchConfig(match=MatchParams(seed=3, tick_rate=10, duration_minutes=1, field_width=100.0,
                                               field_height=60.0, match_id="same"),
                             output=OutputConfig(log_dir=str(folder)), **teams)
        TickEngine().run_match(config, team_codes={"team_a": build.strategy("liverpool"),
                                                   "team_b": build.strategy("hull")})
        return next(folder.iterdir()).joinpath("events.jsonl").read_text(encoding="utf-8")

    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    sandboxed = events(tmp_path / "a")
    with trusted():
        assert events(tmp_path / "b") == sandboxed


def test_the_parts_of_a_season_cover_every_match_once():
    games = season_check.schedule(1)
    parts = [season_check.part(games, f"{n}/10") for n in range(1, 11)]
    assert sorted(g for p in parts for g in p) == sorted(games)
    assert max(map(len, parts)) - min(map(len, parts)) <= 1
    assert season_check.part(games, None) == games
    with pytest.raises(ValueError):
        season_check.part(games, "11/10")


def test_parts_are_joined_into_one_report(tmp_path, monkeypatch, capsys):
    real = season_check.real_season()
    games = [_game(h, a, s, lambda c, r, k: real[c].get(k, 1.0)) for h, a, s in season_check.schedule(1)]
    for n in (1, 2):
        (tmp_path / str(n)).mkdir()
        (tmp_path / str(n) / "games.json").write_text(json.dumps(season_check.part(games, f"{n}/2")))
    monkeypatch.setattr(sys, "argv", ["season_check.py", "--join", str(tmp_path)])
    season_check.main()
    assert "91 simulated matches, 20 clubs" in capsys.readouterr().out


@pytest.mark.parametrize("start, target, cross", [
    ((92.0, 5.0), (93.0, 28.0), True),     # from the wing to the penalty spot
    ((8.0, 57.0), (9.0, 33.0), True),      # the same at the other end
    ((92.0, 25.0), (93.0, 32.0), False),   # from the middle
    ((60.0, 5.0), (93.0, 30.0), False),    # too far out: a long ball
    ((92.0, 5.0), (80.0, 28.0), False),    # not into the box
])
def test_what_counts_as_a_cross(start, target, cross):
    assert reality_check._is_cross(start, target, 100.0, 60.0) == cross


def test_shots_from_inside_the_box():
    assert reality_check._in_box((88.0, 40.0), 100.0, 60.0)
    assert not reality_check._in_box((80.0, 30.0), 100.0, 60.0)
    assert not reality_check._in_box((95.0, 5.0), 100.0, 60.0)


def test_pass_completion_counts_the_next_touch():
    act = lambda team, action="Hold", **details: {  # noqa: E731
        "team": team, "action": action, "result": "ok", "details": details}
    ticks = [{"actions": [a]} for a in (
        act("team_a", "Pass"), act("team_a", ball_pickup="success"),      # completed
        act("team_a", "Pass"), act("team_b", ball_pickup="success"),      # intercepted
        act("team_b", "Pass"), act("team_b", "Pass"),                     # first-time pass
        act("team_a", restart_type="throw_in"))]                          # out of play
    assert reality_check.pass_completion(ticks) == {"team_a": 50.0, "team_b": 50.0}


def test_how_the_goals_come_about():
    side = lambda **k: {"goals": 0, "header_goals": 0, "corner_goals": 0, "corners": 5, "on_target": 5, **k}  # noqa: E731
    lines = season_check._goals([{"home": side(goals=2, header_goals=1, corner_goals=1), "away": side()}])
    values = {line[:30].strip(): float(line.split()[-1]) for line in lines if line}
    assert values == {"goals per club and match": 1.0, "headed goals %": 50.0, "goals after corners %": 50.0,
                      "goals per 100 corners": 10.0, "goals per 100 shots on target": 20.0}


def test_movement_of_a_team():
    # Two outfield players: one walks 0.1 m a tick, one sprints 0.7 m a tick.
    ticks = [{"tick": t, "player_positions": {
        "team_a_0": [2.0, 30.0], "team_a_1": [30.0 + 0.1 * t, 10.0], "team_a_2": [40.0 + 0.7 * t, 20.0],
        "team_b_0": [98.0, 30.0], "team_b_1": [60.0, 30.0]}} for t in range(11)]
    runs = reality_check.movement(ticks, 100.0)
    assert runs["team_a"]["metres_per_minute"] == pytest.approx(240.0)
    assert runs["team_a"]["walking"] == runs["team_a"]["high_speed"] == pytest.approx(50.0)
    assert runs["team_b"]["line_height"] == pytest.approx(40.0 * 10 / 11)


def test_influential_players_are_known_to_the_club_set():
    rows = [r for r in (build.HERE / "data/stars.csv").read_text(encoding="utf-8").splitlines() if not r.startswith("#")]
    for row in rows[1:]:
        club, player = row.split(",")[:2]
        assert player in build.pool()[club]


def test_statistics_follow_the_player_not_the_slot():
    act = lambda pid, action="Hold", **details: {  # noqa: E731
        "player_id": pid, "team": pid[:6], "action": action, "result": "ok", "details": details}
    roster = [{"player_id": f"team_a_{i}", "name": n} for i, n in ((9, "Star"), (10, "Maker"), (11, "Sub"))]
    meta = {"teams": {"team_a": {"roster": roster}, "team_b": {"roster": [{"player_id": "team_b_1", "name": "Rival"}]}}}
    steps = [[act("team_a_10", "Pass")], [act("team_a_9", "Shoot")],
             [{**act("system"), "details": {"substitution": True, "slot": "team_a_9", "player_on": "team_a_11"}}],
             [act("team_a_10", "Pass")], [act("team_b_1", ball_pickup="success")],
             [act("team_a_9", "Shoot", dribble_result="success")],
             [act("team_b_1", goal_scored="team_a", scored_by="team_a_9")]]
    ticks = [{"actions": s, "player_positions": {"team_a_9": [0, 0], "team_a_10": [0, 0], "team_b_1": [0, 0]}} for s in steps]
    people = reality_check.players(ticks, meta)["team_a"]
    assert (people["Star"]["shots"], people["Star"]["goals"]) == (1, 0)
    assert (people["Sub"]["shots"], people["Sub"]["goals"], people["Sub"]["dribbles"]) == (1, 1, 1)
    assert (people["Maker"]["passes"], people["Maker"]["key_passes"]) == (2, 1), "the lost pass made no chance"
