"""These tests check the rules around play on bare stand-ins for the match state.

The physics has its own tests on the real thing (tests/integration/action_resolution_engine,
tests/unit/physics), so here it is replaced by one in which nothing special happens.
"""

from unittest.mock import MagicMock

import pytest

import src.foundation.action_resolution_engine.engine as engine_module


def _quiet_physics(engine):
    physics = MagicMock(name="physics")
    physics.penalty_in_flight = False
    physics.ball_path.return_value = []
    physics.dead_ball.return_value = None
    physics.running_control.return_value = 1.0
    physics.footing.return_value = 1.0
    physics.shielding.return_value = 1.0
    physics.balance.return_value = 1.0
    physics.is_down.return_value = False
    physics.hits = []
    physics.kick_error.return_value = 1.0
    physics.inspired.return_value = False
    physics.recovering.return_value = False
    physics.heavy_touch.return_value = False
    physics.poked_out.return_value = None
    physics.deflection.side_effect = lambda spot, angle, pid, tick: angle
    physics.choose_loft.return_value = 0.0
    physics.intended_receiver.return_value = None
    for kick in ("pass_velocity", "clear_velocity", "shot_velocity"):
        getattr(physics, kick).return_value = {"velocity": (0.0, 0.0, 0.0), "height": 0.0}
    physics.advance_ball.return_value = {"event": None}

    def move_players(displacements, coasting, snap, min_separation, settling=frozenset()):
        spots = {}
        for pid, (dx, dy) in displacements.items():
            x, y = snap["players"][pid]["position"]
            spots[pid] = (x + dx, y + dy)
            engine.gsm.apply_move(pid, spots[pid])
        return spots
    physics.move_players.side_effect = move_players
    return physics


@pytest.fixture(autouse=True)
def quiet_physics(monkeypatch):
    monkeypatch.setattr(engine_module, "Physics3D", _quiet_physics)
