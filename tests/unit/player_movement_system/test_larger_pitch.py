"""Players reach every part of the pitch, also when it is larger than 100 by 60 metres."""
import pytest

from src.core.player_movement_system import resolve_movement


@pytest.mark.parametrize("start", [(103.0, 40.0), (50.0, 65.0)])
def test_a_player_moves_on_beyond_the_old_size(start):
    player = {"position": start, "speed": 15, "has_ball": False, "team": "team_a"}
    (x, _), _ = resolve_movement("team_a_1", {"type": "move", "dx": 1.0, "dy": 0.0, "speed": 1.0}, player,
                                 {"players": {}}, field_width=105.0, field_height=68.0)
    assert x > start[0]
