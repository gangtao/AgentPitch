"""Issue #41 — shirt colour resolution."""

from itertools import combinations, permutations

import pytest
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


# 48 usual pairs of home and away shirts, many of them alike.
KITS = """
    ffffff/0a7a3d 75aadb/1d2a6b ffcd00/0b3d2e d7142a/ffffff c8102e/a7d3f0 1b3f94/ffffff
    ffdc02/1b3fa0 d52b1e/ffffff 12409f/ffffff fcd116/101820 e3262e/141b4d 00469b/f9d616
    d0142c/ffffff 3aa0e6/c8102e ffd400/17307a c8102e/ffffff ffffff/c8102e 1f2f6f/ffffff
    ffffff/7a2a86 ffffff/e0b000 00209f/d21034 ffffff/d32011 0b7a3b/ffffff f77f00/ffffff
    17256b/ffffff ffffff/c8102e 0b6b3a/ffffff b5121b/ffffff f36c21/16325c ffffff/111111
    ba0c2f/ffffff d21034/ffffff d52b1e/1c3f94 b3132b/e9e4d4 7d1538/ffffff 0a6c3a/ffffff
    16274f/f0d9dc ffffff/0b7a3b ffb81c/0a6b43 d6202f/151515 c60b1e/f2e6b8 ffcd00/1b4f9c
    d6001c/ffffff ffffff/d0142c d3102a/ffffff 63b1e5/ffffff ffffff/1c2f6b 1674c4/ffffff
""".split()


def test_every_pairing_is_distinguishable():
    teams = [tuple(f"#{c}" for c in kit.split("/")) for kit in KITS]
    assert len(teams) == 48
    for a, b in permutations(teams, 2):
        r = match_colors(a, b)
        assert color_distance(*_shirts(r)) >= MIN_DISTANCE, (a, b)
        everyone = [*_shirts(r), r["team_a"]["gk_color"], r["team_b"]["gk_color"]]
        assert min(color_distance(x, y) for x, y in combinations(everyone, 2)) > 100, everyone


@pytest.mark.parametrize("bad", ["red", "#fff", "#12345g", "javascript:alert(1)"])
def test_invalid_colours_are_rejected(bad):
    players = [{"player_id": f"team_a_{i}", "role": r, "speed": 5, "skill": 5, "strength": 5,
                "save": 0, "discipline": 5, "dribbling": 5}
               for i, r in enumerate(["GK", "DEF", "DEF", "MID", "FWD"])]
    with pytest.raises(ValidationError):
        TeamConfig(team_id="x", name="X", players=players, color=bad)
