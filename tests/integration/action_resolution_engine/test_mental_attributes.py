"""Issue #216 — composure, anticipation and flair in the engine, the others for the strategies."""
import pytest

from src.core.game_state_manager import MENTAL
from src.foundation.action import Pass
from tests.integration.action_resolution_engine.test_physics_3d import _place, build  # noqa: F401


def _set(gsm, pid, **attributes):
    gsm.state.players[pid].update(attributes)


def test_blank_attributes_follow_the_others(build):  # noqa: F811
    gsm, _, _ = build()
    p = gsm.state.players["team_a_4"]
    assert p["vision"] == p["passing"] and p["positioning"] == p["discipline"] and p["flair"] == p["dribbling"]
    assert p["temperament"] == p["discipline"] and p["teamwork"] == 13
    assert p["decisions"] == p["anticipation"] == p["off_ball"] == p["skill"]
    assert abs(p["composure"] - (p["skill"] + p["discipline"]) / 2) <= 0.5
    assert set(MENTAL) <= set(gsm.build_player_state("team_a_4"))
    assert set(MENTAL) <= set(gsm.build_tick_snapshot()["players"]["team_b_2"])


@pytest.mark.parametrize("close", [True, False])
def test_composure_counts_only_under_pressure(build, close):  # noqa: F811
    def miss(composure):
        total = 0.0
        for seed in range(60):
            gsm, are, sandbox = build(seed=seed)
            _place(gsm, team_a_4=(50.0, 30.0), team_b_3=(50.0, 31.2) if close else (50.0, 45.0))
            _set(gsm, "team_a_4", composure=composure)
            gsm.transfer_possession(None, "team_a_4")
            sandbox.actions["team_a_4"] = Pass((70.0, 30.0), 12)
            x, y = are.resolve_tick(1, [])["team_a_4"]["landing_pos"]
            total += ((x - 70.0) ** 2 + (y - 30.0) ** 2) ** 0.5
        return total
    assert (miss(2) > 1.05 * miss(20)) if close else miss(2) == miss(20)


def test_anticipation_starts_the_reaction_earlier(build):  # noqa: F811
    gsm, are, _ = build()
    are._last_touching_team, are.physics._touch_tick = "team_a", 0
    player = gsm.state.players["team_b_3"]
    alert = {}
    for value in (player["skill"] - 8, player["skill"], player["skill"] + 6):
        _set(gsm, "team_b_3", anticipation=value)
        alert[value] = are.physics._alertness(6, player)
    assert list(alert.values()) == sorted(alert.values()) and len(set(alert.values())) == 3


def test_flair_surprises_the_opponents_now_and_then(build):  # noqa: F811
    gsm, are, _ = build()
    for flair, low, high in ((10, 0.0, 0.0), (15, 0.07, 0.13), (20, 0.17, 0.23)):
        _set(gsm, "team_a_4", flair=flair)
        assert low <= sum(are.physics.inspired("team_a_4", t) for t in range(4000)) / 4000 <= high
    are._last_touching_team = "team_a"
    rival = gsm.state.players["team_b_3"]
    seen = {}
    for tick in range(1, 60):
        are.physics.launch("team_a_4", {"velocity": (15.0, 0.0, 0.0), "height": 0.0}, tick)
        seen[are.physics.inspired("team_a_4", tick)] = are.physics._alertness(tick + 8, rival)
    assert seen[True] < seen[False]
