"""What a callback is given is its own: nothing it does reaches the match or another player."""
import copy

import pytest

from src.foundation.action import Move
from src.foundation.sandbox.python_sandbox import RestrictedPythonSandbox, _copier


def _state(tick=1):
    return {
        "tick": tick,
        "players": {f"team_a_{i}": {"position": (1.0 * i, 2.0), "zone": {"x": (0.0, 1.0)}} for i in range(3)},
        "ball": {"position": (3.0, 4.0), "path": [(1.0, 2.0, 0.0), (2.0, 3.0, 0.0)]},
        "restart": None,
    }


@pytest.mark.parametrize("value", [
    3, "text", (1.0, 2.0), None, {}, [], _state(), [{"a": [1, [2, {"b": 3}]]}],
    {"tuple": ([1, 2], {"a": 1})}, {"set": {1, 2}}, [bytearray(b"x")],
])
def test_a_copy_is_equal_and_shares_nothing_that_can_change(value):
    def changeable(item):
        inside = item.values() if isinstance(item, dict) else item if isinstance(item, (list, tuple)) else ()
        found = {id(item)} if isinstance(item, (dict, list, set, bytearray)) else set()
        return found.union(*map(changeable, inside))

    make = _copier(value)
    first, second = make(), make()
    assert first == second == value and type(first) is type(value)
    assert not changeable(first) & changeable(second)
    assert not (changeable(first) | changeable(second)) & changeable(value)


def test_the_order_of_entries_is_kept():
    state = _state()
    assert repr(_copier(state)()) == repr(state)


SCRIBBLER = """
def decide(gs, ps, history):
    seen = gs["tick"] + 10 * len(gs["players"]) + 100 * len(gs["ball"]["path"]) + 1000 * len(ps["zone"])
    for p in gs["players"].values():
        p["zone"].clear()
        p["position"] = None
    gs["players"].popitem()
    gs["ball"]["path"].append(0)
    gs["ball"]["position"] = (0.0, 0.0)
    gs["tick"] = 99
    ps["zone"]["y"] = 1
    return Move(float(seen), 0.0, 1.0)
"""


def test_scribbling_harms_neither_the_match_nor_the_next_player():
    sandbox = RestrictedPythonSandbox(timeout_ms=200)
    for pid in ("team_a_0", "team_a_1"):
        sandbox.compile(pid, SCRIBBLER)
    for tick in (1, 2):
        state, own = _state(tick), {"zone": {"x": (0.0, 1.0)}}
        before = copy.deepcopy((state, own))
        for pid in ("team_a_0", "team_a_1"):
            result = sandbox.execute(pid, {**state, "my_player_id": pid}, own, [])
            assert result.action == Move(1230.0 + tick, 0.0, 1.0), result.error_message
        assert (state, own) == before


def test_players_with_the_same_code_have_their_own_memory():
    sandbox = RestrictedPythonSandbox(timeout_ms=200)
    code = "CALLS = []\ndef decide(gs, ps, h):\n    CALLS.append(1)\n    return Move(float(len(CALLS)), 0.0, 1.0)\n"
    sandbox.compile("team_a_0", code)
    sandbox.compile("team_a_1", code)
    calls = [sandbox.execute(pid, {}, {}, []).action.dx for pid in ("team_a_0", "team_a_0", "team_a_1")]
    assert calls == [1.0, 2.0, 1.0]
