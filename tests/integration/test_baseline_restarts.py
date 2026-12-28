"""A simple strategy takes its restarts instead of waiting for the engine."""

from pathlib import Path

from src.foundation.action import Hold, Pass
from src.foundation.sandbox.python_sandbox import RestrictedPythonSandbox
from src.orchestration.cli.generate_strategy import _smoke_situations

SOURCE = Path("tests/fixtures/simple_strategy.py").read_text(encoding="utf-8")


def _taker(cooldown):
    state, player, _ = _smoke_situations()[0]
    base = next(iter(state["players"].values()))
    spots = {"team_a_1": (40.0, 1.0), "team_a_2": (52.0, 12.0), "team_a_3": (15.0, 30.0),
             "team_b_1": (80.0, 30.0)}
    state["players"] = {pid: {**base, "team": pid[:6], "role": "MID", "position": pos}
                        for pid, pos in spots.items()}
    state["ball"].update(position=spots["team_a_1"], carrier_id="team_a_1", possession="team_a")
    state["restart_kicker"] = "team_a_1"
    player.update(player_id="team_a_1", team="team_a", role="MID", position=spots["team_a_1"],
                  has_ball=True, cooldown_remaining=cooldown)
    return state, player


def _decide(cooldown=0):
    sandbox = RestrictedPythonSandbox(timeout_ms=500.0)
    sandbox.compile("team_a_1", SOURCE)
    return sandbox.execute("team_a_1", *_taker(cooldown), []).action


def test_taker_passes_to_the_free_man_ahead():
    assert _decide() == Pass(target_pos=(52.0, 12.0), power=14)


def test_taker_waits_out_the_cooldown():
    assert _decide(cooldown=2) == Hold()
