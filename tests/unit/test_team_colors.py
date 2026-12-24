"""Issue #41 — shirt colour resolution."""

from itertools import combinations, permutations
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from src.foundation.config_models import TeamConfig
from src.foundation.team_colors import DEFAULT_COLORS, MIN_DISTANCE, color_distance, match_colors

RED, WHITE, BLUE = "#d52b1e", "#ffffff", "#1b3fa0"


def _shirts(result):
    return result["team_a"]["color"], result["team_b"]["color"]


def test_distinct_home_shirts_are_kept():
    assert _shirts(match_colors((RED, WHITE), (BLUE, WHITE))) == (RED, BLUE)


def test_visitors_change_on_a_clash():
    assert _shirts(match_colors((RED, WHITE), ("#c8102e", BLUE))) == (RED, BLUE)


def test_home_side_changes_when_the_visitors_cannot():
    assert _shirts(match_colors((RED, WHITE), ("#c8102e", None))) == (WHITE, "#c8102e")


def test_unsolvable_clash_uses_a_default():
    a, b = _shirts(match_colors((RED, None), (RED, None)))
    assert a == RED and b in DEFAULT_COLORS.values()


def test_no_colours_keeps_the_viewer_default():
    assert match_colors((None, None), (None, None)) is None
    assert _shirts(match_colors((None, None), (BLUE, None)))[0] == DEFAULT_COLORS["team_a"]


def test_every_world_cup_pairing_is_distinguishable():
    teams = [yaml.safe_load(p.read_text(encoding="utf-8"))
             for p in sorted((Path(__file__).parents[2] / "fifa2026/teams").glob("*.yaml"))]
    assert len(teams) == 48
    for a, b in permutations(teams, 2):
        r = match_colors((a["color"], a["away_color"]), (b["color"], b["away_color"]))
        assert color_distance(*_shirts(r)) >= MIN_DISTANCE, (a["name"], b["name"])
        everyone = [*_shirts(r), r["team_a"]["gk_color"], r["team_b"]["gk_color"]]
        assert min(color_distance(x, y) for x, y in combinations(everyone, 2)) > 100, everyone


@pytest.mark.parametrize("bad", ["red", "#fff", "#12345g", "javascript:alert(1)"])
def test_invalid_colours_are_rejected(bad):
    players = [{"player_id": f"team_a_{i}", "role": r, "speed": 5, "skill": 5, "strength": 5,
                "save": 0, "discipline": 5, "dribbling": 5}
               for i, r in enumerate(["GK", "DEF", "DEF", "MID", "FWD"])]
    with pytest.raises(ValidationError):
        TeamConfig(team_id="x", name="X", players=players, color=bad)
