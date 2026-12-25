"""The club set must be complete, up to date and playable."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "clubs2026"))
sys.path.insert(0, str(ROOT / "tools"))

import build  # noqa: E402
import reality_check  # noqa: E402
from src.foundation.config_models import PlayerConfig, TeamConfig  # noqa: E402
from src.foundation.sandbox.python_sandbox import RestrictedPythonSandbox  # noqa: E402
from src.foundation.sandbox.status import ExecutionStatus  # noqa: E402

CLUBS = sorted(build.tactics())


def test_generated_files_are_up_to_date():
    stale = [str(p) for p, text in build.outputs().items()
             if not p.exists() or p.read_text(encoding="utf-8") != text]
    assert not stale, "run python clubs2026/build.py"


def test_every_player_of_the_real_line_ups_is_rated():
    missing = [(m["id"], n) for m in build.real_matches() for side in ("home", "away")
               for n in m["lineups"][side] if n not in build.pool()[m[side]]]
    assert not missing


def test_players_wear_their_real_numbers():
    numbers = build.shirt_numbers()
    for club, players in build.pool().items():
        assert set(numbers[club]) == set(players), club
        assert len(set(numbers[club].values())) == len(players), f"{club}: a number is used twice"
    worn = {p["name"]: p["number"] for p in build.squad("real_madrid")["players"]}
    worn |= numbers["real_madrid"]
    assert (worn["Mbappé"], worn["Vinícius Júnior"], worn["Courtois"]) == (10, 7, 1)


def test_scores_match_the_goals():
    for m in build.real_matches():
        assert m["score"] == [sum(g["team"] == s for g in m["goals"]) for s in ("home", "away")]


@pytest.mark.parametrize("club", CLUBS)
def test_team_and_strategy_are_valid(club):
    squad = build.squad(club)
    players = [PlayerConfig(**p, player_id=f"team_a_{i}") for i, p in enumerate(squad.pop("players"))]
    bench = [PlayerConfig(**p, player_id=f"team_a_{11 + i}") for i, p in enumerate(squad.pop("bench", []))]
    assert len(TeamConfig(**squad, players=players, bench=bench).players) == 11
    result = RestrictedPythonSandbox().compile("team_a_0", build.strategy(club))
    assert result.status is ExecutionStatus.SUCCESS, result.error_message


def test_a_fixture_can_be_replayed(tmp_path):
    match = next(m for m in build.real_matches() if m["home"] == "barcelona" and m["away"] == "man_city")
    sim = reality_check.simulate((match, 1, {}, str(tmp_path), 1))
    assert sim["home"]["failures"] + sim["away"]["failures"] == 0
    assert "barcelona - man_city" in reality_check.report([match], [sim])
