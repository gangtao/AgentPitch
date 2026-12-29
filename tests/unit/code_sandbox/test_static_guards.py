"""Checks moved from run time to compile time must block exactly the same code."""
import pytest

from src.foundation.sandbox.python_sandbox import RestrictedPythonSandbox
from src.foundation.sandbox.status import ExecutionStatus

GS = {"ball": {"position": (3.0, 4.0)}, "__class__": "secret"}


def _run(body: str, history=()):
    sandbox = RestrictedPythonSandbox(timeout_ms=200)
    compiled = sandbox.compile("team_a_0", "def decide(game_state, player_state, history):\n" + body)
    assert compiled.status is ExecutionStatus.SUCCESS, compiled.error_message
    return sandbox.execute("team_a_0", GS, {}, list(history))


@pytest.mark.parametrize("body", [
    '    return Move(game_state["ball"]["position"][0], game_state["ball"]["position"][1], 1.0)\n',
    '    x, y = game_state["ball"]["position"]\n    return Move(x, y, 1.0)\n',
    '    for a, (b, c) in [(0, (3.0, 4.0))]:\n        return Move(b, c, 1.0)\n',
    '    k = "ball"\n    p = game_state[k]["position"]\n    return Move(p[-2], p[-1], 1.0)\n',
])
def test_reads_and_unpacking_work(body):
    result = _run(body)
    assert result.status is ExecutionStatus.SUCCESS, result.error_message
    assert (result.action.dx, result.action.dy) == (3.0, 4.0)


@pytest.mark.parametrize("body", [
    '    return Move(game_state["__class__"], 0.0, 1.0)\n',
    '    k = "__cla" + "ss__"\n    return Move(game_state[k], 0.0, 1.0)\n',
])
def test_dunder_keys_stay_blocked(body):
    result = _run(body)
    assert result.status is ExecutionStatus.EXCEPTION
    assert result.error_type == "AttributeError"


def test_augmented_assignment():
    result = _run("    x = 1\n    x += 5\n    x *= 2\n    x -= 3\n    x /= 3\n    return Move(x, 0.0, 1.0)\n")
    assert result.action.dx == 3.0


def test_augmented_assignment_never_changes_a_shared_list():
    result = _run("    a = [1]\n    b = a\n    b += [2]\n    return Move(float(len(a)), float(len(b)), 1.0)\n")
    assert (result.action.dx, result.action.dy) == (1.0, 2.0)


@pytest.mark.parametrize("op", ["**=", "//=", "%=", "|=", "<<="])
def test_other_augmented_operators_stay_blocked(op):
    result = _run(f"    x = 4\n    x {op} 2\n    return Hold()\n")
    assert (result.status, result.error_type) == (ExecutionStatus.EXCEPTION, "SyntaxError")


def test_wrong_unpacking_still_raises():
    assert _run('    a, b, c = game_state["ball"]["position"]\n    return Hold()\n').error_type == "ValueError"


def test_subscript_writes_still_go_through_the_write_guard():
    result = _run("    Move[0] = 1\n    return Hold()\n")
    assert result.status is ExecutionStatus.EXCEPTION


def test_history_reaches_strategies_that_use_it():
    used = _run("    return Move(float(len(history)), 0.0, 1.0)\n", history=[{"tick": 1}, {"tick": 2}])
    assert used.action.dx == 2.0


def test_history_is_not_copied_when_unused():
    class NoCopy(list):
        def __reduce_ex__(self, protocol):
            raise AssertionError("history was copied")

    sandbox = RestrictedPythonSandbox()
    sandbox.compile("team_a_0", "def decide(g, p, h):\n    return Hold()\n")
    assert sandbox.execute("team_a_0", GS, {}, NoCopy([1])).status is ExecutionStatus.SUCCESS


@pytest.mark.parametrize("body, dx", [
    ('    return Move(game_state.get("ball").get("position")[0], 0.0, 1.0)\n', 3.0),
    ('    p = game_state["ball"]["position"][-2:]\n    return Move(p[0], 0.0, 1.0)\n', 3.0),
    ('    a, *b = [3.0, 4.0, 5.0]\n    return Move(a, float(len(b)), 1.0)\n', 3.0),
    ('    return Move(sum(b for a, b in [(0, 1.0), (0, 2.0)]), 0.0, 1.0)\n', 3.0),
    ('    none = game_state.no_such_thing\n    return Move(3.0 if none is None else 0.0, 0.0, 1.0)\n', 3.0),
])
def test_attributes_slices_and_loops_work(body, dx):
    result = _run(body)
    assert result.status is ExecutionStatus.SUCCESS, result.error_message
    assert result.action.dx == dx


@pytest.mark.parametrize("body, error", [
    ('    return "{0.__class__}".format(1)\n', "NotImplementedError"),
    ('    return "{a}".format_map({"a": 1})\n', "NotImplementedError"),
    ('    f = str.format\n    return f("{0.__class__}", 1)\n', "NotImplementedError"),
    ('    for a, b in 5:\n        pass\n', "TypeError"),
    ('    Move.speed = 1\n    return Hold()\n', "TypeError"),
    ('    del Move.speed\n    return Hold()\n', "TypeError"),
    ('    Move.speed, x = 1, 2\n    return Hold()\n', "TypeError"),
    ('    for Move.speed in [1]:\n        pass\n', "TypeError"),
])
def test_what_depends_on_the_object_is_still_checked_when_it_runs(body, error):
    result = _run(body)
    assert (result.status, result.error_type) == (ExecutionStatus.EXCEPTION, error), result.error_message


@pytest.mark.parametrize("body", [
    "    return game_state.__class__\n",
    "    return (lambda: 1).gi_frame\n",
    "    return _plain_getattr_(Move, '__mro__', None)\n",
    "    return _getattr_(Move, 'mro')\n",
    "    _getitem_ = 1\n    return Hold()\n",
    "    for _getiter_ in []:\n        pass\n",
    "    a, _write_ = 1, 2\n    return Hold()\n",
])
def test_forbidden_names_do_not_compile(body):
    code = "def decide(game_state, player_state, history):\n" + body
    assert RestrictedPythonSandbox().compile("team_a_0", code).status is ExecutionStatus.COMPILE_ERROR
