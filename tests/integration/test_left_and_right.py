"""Issue #245: left is left, for real players, both teams and both halves."""
import sys
from pathlib import Path

import pytest

from src.foundation.config_models import MatchConfig
from src.orchestration.tick_engine import TickEngine
from tests.unit.game_state_manager.conftest import _create_test_config

sys.path.insert(0, str(Path("clubs2026").resolve()))
import build  # noqa: E402

LEFT = {"man_city": ("Doku", "Gvardiol"), "barcelona": ("Gordon", "Gerard Martín")}
RIGHT = {"man_city": ("Ndiaye", "Khusanov"), "barcelona": ("Adeyemi", "Koundé")}


def test_squads_list_each_line_from_left_to_right():
    for club in build.tactics():
        slots, players = build.slots_of(club), build.squad(club)["players"]
        assert [build.ROLE.get(line, "GK") for line, _ in slots] == [p["role"] for p in players]
        for role in ("DEF", "MID", "FWD"):
            sides = [side for line, side in slots if build.ROLE.get(line) == role]
            assert sides == sorted(sides, reverse=True), club          # + = left


@pytest.fixture(scope="module")
def ticks(tmp_path_factory):
    folder = str(tmp_path_factory.mktemp("log"))
    data = _create_test_config(seed=5, duration_minutes=4, log_dir=folder, match_id="sides").model_dump()
    for slot, club in (("team_a", "man_city"), ("team_b", "barcelona")):
        squad = build.squad(club)
        squad.pop("bench", None)
        data[slot] = {**squad, "players": [{**p, "player_id": f"{slot}_{i}"} for i, p in enumerate(squad["players"])]}
    config = MatchConfig(**data)
    log = TickEngine().run_match(config, team_codes={"team_a": build.strategy("man_city"), "team_b": build.strategy("barcelona")})
    return config, log


@pytest.mark.parametrize("slot, club", [("team_a", "man_city"), ("team_b", "barcelona")])
@pytest.mark.parametrize("half", [0, 1])
def test_wingers_and_full_backs_play_on_their_side(ticks, slot, club, half):
    config, log = ticks
    names = {p.name: p.player_id for p in getattr(config, slot).players}
    records = [t for t in log._ticks if (t.tick >= len(log._ticks) // 2) == bool(half)]
    attacks_right = (slot == "team_a") != bool(half)

    def side(name):
        """Average side as the team sees it: negative = left. y grows downwards."""
        ys = [t.player_positions[names[name]][1] for t in records if names[name] in t.player_positions]
        return (sum(ys) / len(ys) - 30.0) * (1 if attacks_right else -1)

    assert all(side(name) < -5 for name in LEFT[club]), {n: round(side(n), 1) for n in LEFT[club]}
    assert all(side(name) > 5 for name in RIGHT[club]), {n: round(side(n), 1) for n in RIGHT[club]}
