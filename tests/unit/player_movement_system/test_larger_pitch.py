"""Players reach every part of the pitch, also when it is larger than 100 by 60 metres."""
from src.foundation.action import Move
from tests.unit.player_movement_system import _pitch_match


def test_a_player_runs_to_the_far_corner_of_a_full_size_pitch():
    match = _pitch_match(105.0, 68.0)
    match.put("team_a_1", (98.0, 58.0))
    for _ in range(40):
        match.tick({"team_a_1": Move(dx=0.6, dy=0.8, speed=1.0)})
    x, y = match.position("team_a_1")
    assert x > 101.0 and y > 63.0
