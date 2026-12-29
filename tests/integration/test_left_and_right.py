"""Issue #245: left is left, for both teams and in both halves."""
import pytest

from src.match_recording import read_ticks
from src.foundation.config_models import MatchConfig, MatchParams, OutputConfig, PlayerConfig, TeamConfig
from src.orchestration.tick_engine import TickEngine

ROLES = ["GK"] + ["DEF"] * 4 + ["MID"] * 3 + ["FWD"] * 3      # each line from left to right
LEFT, RIGHT = (1, 8), (4, 10)                                 # full-backs and wingers
KEEP_YOUR_PLACE = """
def decide(game_state, player_state, history):
    if player_state["has_ball"]:
        return Clear(angle=0.0, power=20)
    x, y = player_state["position"]
    home = player_state["formation_zone"]
    dx, dy = home["x"] - x, home["y"] - y
    far = max(1.0, (dx * dx + dy * dy) ** 0.5)
    return Move(direction=(dx / far, dy / far))
"""


def _team(slot):
    players = [PlayerConfig(player_id=f"{slot}_{i}", role=role, speed=14, skill=12, strength=12,
                            save=14 if role == "GK" else 0, discipline=12, dribbling=12)
               for i, role in enumerate(ROLES)]
    return TeamConfig(team_id=slot, name=slot, players=players)


@pytest.fixture(scope="module")
def ticks(tmp_path_factory):
    config = MatchConfig(
        match=MatchParams(seed=5, tick_rate=10, duration_minutes=3, field_width=100.0, field_height=60.0, match_id="sides"),
        output=OutputConfig(log_dir=str(tmp_path_factory.mktemp("log"))), team_a=_team("team_a"), team_b=_team("team_b"))
    folder = TickEngine().run_match(config, team_codes={"team_a": KEEP_YOUR_PLACE, "team_b": KEEP_YOUR_PLACE}).match_dir
    return list(read_ticks(folder))


@pytest.mark.parametrize("slot", ["team_a", "team_b"])
@pytest.mark.parametrize("half", [0, 1])
def test_the_first_of_a_line_plays_on_the_left(ticks, slot, half):
    records = [t for t in ticks if (t["tick"] >= len(ticks) // 2) == bool(half)]
    attacks_right = (slot == "team_a") != bool(half)

    def side(index):
        """Average side as the team sees it: negative = left. y grows downwards."""
        ys = [t["player_positions"][f"{slot}_{index}"][1] for t in records]
        return (sum(ys) / len(ys) - 30.0) * (1 if attacks_right else -1)

    assert all(side(i) < -5 for i in LEFT), [round(side(i), 1) for i in LEFT]
    assert all(side(i) > 5 for i in RIGHT), [round(side(i), 1) for i in RIGHT]
