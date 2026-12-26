"""Issue #242: the check after generation accepts what works in a match and finds what does not."""
import re
from pathlib import Path

import pytest

from src.foundation.sandbox import Sandbox
from src.orchestration.cli.generate_strategy import _smoke_situations, _smoke_test

PROMPT = Path("src/foundation/system_prompt_builder/prompt_files/generation.jinja2").read_text(encoding="utf-8")


def check(code):
    sandbox = Sandbox(timeout_ms=500.0)
    sandbox.compile("standalone", code)
    return _smoke_test(sandbox)


def documented(name):
    """Top-level fields that the prompt promises for `name`."""
    block = PROMPT[PROMPT.index(f"\n{name} = {{"):]
    block = block[:block.index("\n}")]
    return {key for line in block.split("\n") if re.match(r'    "', line)
            for key in re.findall(r'"(\w+)":', re.sub(r"\{.*|#.*", "", line))}


def test_input_has_every_documented_field():
    state, player, _ = _smoke_situations()[0]
    assert "restart_kicker" in documented("game_state") and "yellow_cards" in documented("player_state")
    assert documented("game_state") <= set(state)
    assert documented("player_state") <= set(player)


def test_every_player_is_tried():
    situations = _smoke_situations()
    assert len(situations) == 22
    assert {player["role"] for _, player, _ in situations} == {"GK", "DEF", "MID", "FWD"}
    kickers = [player for state, player, _ in situations if state["restart_kicker"] == player["player_id"]]
    assert len(kickers) == 1 and kickers[0]["has_ball"]


@pytest.mark.parametrize("path", ["src/strategy/baseline.py", "clubs2026/strategies/liverpool.py"])
def test_strategies_that_work_are_accepted(path):
    assert check(Path(path).read_text(encoding="utf-8")) is None


def test_an_error_in_one_role_is_found():
    code = """
def decide(game_state, player_state, history):
    if player_state["role"] == "FWD":
        return Shoot(angle=player_state["no_such_field"], power=15)
    return Hold()
"""
    result = check(code)
    assert result is not None and result.error_type == "KeyError"
