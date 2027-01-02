"""Whoever has just had the ball taken off him is caught on the wrong foot: no leg goes out in the next moment."""
import pytest

from src.foundation.action import Hold, Tackle
from tests.integration.action_resolution_engine.test_physics_3d import _place, build  # noqa: F401

LOSER, WINNER = "team_a_4", "team_b_2"


def _lost(build, **loser):  # noqa: F811
    """A match in which LOSER has the ball taken off him by a tackle: the state right after it."""
    for seed in range(60):
        gsm, are, sandbox = build(seed=seed)
        _place(gsm, **{LOSER: (50.0, 30.0), WINNER: (51.0, 30.0)})
        gsm.state.players[LOSER].update(loser)
        gsm.transfer_possession(None, LOSER)
        gsm.state.ball["position"] = (50.5, 30.0)
        for pid in gsm.state.players:
            sandbox.actions[pid] = Hold()
        sandbox.actions[WINNER] = Tackle(target_player_id=LOSER)
        are.resolve_tick(1, [])
        if gsm.state.ball["carrier_id"] == WINNER:
            sandbox.actions[WINNER] = Hold()
            return gsm, are, sandbox
    pytest.fail("nobody won the ball in 60 matches")


def test_he_cannot_kick_back_at_once(build):  # noqa: F811
    gsm, are, sandbox = _lost(build)
    sandbox.actions[LOSER] = Tackle(target_player_id=WINNER, force=1.3)
    for tick in range(2, 7):
        gsm.state.tick = tick
        records = are.resolve_tick(tick, [])
        assert records[LOSER]["action"] != "Tackle" or records[LOSER]["result"] not in ("foul", "controlled", "blocked", "failed"), (tick, records[LOSER])


@pytest.mark.parametrize("anticipation, at_least, at_most", [(18, 4, 7), (4, 8, 10)])
def test_who_reads_the_game_is_back_sooner(build, anticipation, at_least, at_most):  # noqa: F811
    gsm, _, _ = _lost(build, anticipation=anticipation)
    gsm.state.tick = 1
    assert at_least <= gsm.build_player_state(LOSER)["cooldown_remaining"] <= at_most
