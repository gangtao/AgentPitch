"""These tests check the rules around play on bare stand-ins for the match state.

The physics has its own tests on the real thing (tests/integration/action_resolution_engine,
tests/unit/physics), so here it is replaced by one in which nothing special happens.
"""

import math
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
    physics.harried.return_value = 0.0
    physics.inspired.return_value = False
    physics.recovering.return_value = False
    physics.hold.return_value = 1.0
    physics.cover.return_value = 0.5

    def way_to_ball(carrier, defender):
        """The ball is where the man is."""
        moved = getattr(engine, "move_results", {})
        spots = [moved[p["player_id"]][0] if p["player_id"] in moved else p.get("position", (0.0, 0.0)) for p in (carrier, defender)]
        return math.dist(*spots)

    def nearest_to_ball(carrier, players, tick):
        close = [(way_to_ball(carrier, p), pid) for pid, p in players.items() if p["team"] != carrier["team"]]
        close = [c for c in close if not physics.is_down(c[1]) and not physics.recovering(carrier["player_id"], c[1], tick)]
        return min(close)[1] if close else None
    physics.way_to_ball.side_effect, physics.nearest_to_ball.side_effect = way_to_ball, nearest_to_ball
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
