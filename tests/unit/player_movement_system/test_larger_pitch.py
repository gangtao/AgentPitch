"""Players reach every part of the pitch, also when it is larger than 100 by 60 metres."""
import pytest

from src.foundation.action import Move
from tests.unit.action_resolution_engine.test_phase4_movement import mock_dependencies  # noqa: F401  (fixture)
from src.core import player_movement_system
from src.foundation.action_resolution_engine.engine import ActionResolutionEngine


@pytest.mark.parametrize("start", [(103.0, 40.0), (50.0, 65.0)])
def test_a_player_moves_on_beyond_the_old_size(mock_dependencies, start):  # noqa: F811
    deps = dict(mock_dependencies, pms=player_movement_system)
    deps["gsm"].config.simulation.physics_3d_enabled = False
    player = {"player_id": "team_a_1", "team": "team_a", "position": start, "formation_position": start,
              "speed": 15, "dribbling": 10, "strength": 10, "discipline": 10, "has_ball": False}
    deps["gsm"].build_player_state.return_value = player
    snap = {"tick": 1, "players": {"team_a_1": player}, "field": {"width": 105.0, "height": 68.0},
            "ball": {"position": (50.0, 30.0), "carrier_id": None}}
    ActionResolutionEngine(**deps)._resolve_phase4({"team_a_1": Move(dx=1.0, dy=0.0, speed=1.0)}, snap, 1)
    x, _ = deps["gsm"].apply_move.call_args[0][1]
    assert x > start[0]
