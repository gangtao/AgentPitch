"""The time limit on systems without a CPU timer signal, i.e. Windows (issue #314)."""
import time

import pytest

from src.foundation.action import Hold
from src.foundation.sandbox import python_sandbox
from src.foundation.sandbox.python_sandbox import RestrictedPythonSandbox
from src.foundation.sandbox.status import ExecutionStatus

ENDLESS = "def decide(game_state, player_state, history):\n    while True:\n        pass\n"
QUICK = "def decide(game_state, player_state, history):\n    return Hold()\n"


@pytest.fixture
def sandbox(monkeypatch):
    monkeypatch.setattr(python_sandbox, "_HAS_CPU_TIMER", False)
    return RestrictedPythonSandbox(timeout_ms=30)


def test_an_endless_callback_is_stopped(sandbox):
    assert sandbox.compile("team_a_0", ENDLESS).status == ExecutionStatus.SUCCESS
    started = time.process_time()
    assert sandbox.execute("team_a_0", {}, {}, []).status == ExecutionStatus.TIMEOUT
    assert time.process_time() - started < 2.0


def test_the_next_callback_runs_as_usual(sandbox):
    sandbox.compile("team_a_0", ENDLESS)
    sandbox.compile("team_a_1", QUICK)
    for _ in range(3):
        assert sandbox.execute("team_a_0", {}, {}, []).status == ExecutionStatus.TIMEOUT
        result = sandbox.execute("team_a_1", {}, {}, [])
        assert result.status == ExecutionStatus.SUCCESS and isinstance(result.action, Hold)


def test_no_late_error_when_callbacks_end_just_in_time(monkeypatch):
    """The limit is reached while the callback returns: it is either stopped or not, never both."""
    monkeypatch.setattr(python_sandbox, "_HAS_CPU_TIMER", False)
    box = RestrictedPythonSandbox(timeout_ms=5)
    box.consecutive_failures_limit = 10 ** 9
    box.compile("team_a_0", "def decide(game_state, player_state, history):\n"
                            "    n = 0\n    for i in range(player_state['n']):\n        n = n + i\n    return Hold()\n")
    seen = set()
    for n in range(100_000, 1_200_000, 8_000):
        seen.add(box.execute("team_a_0", {}, {"n": n}, []).status)
    assert seen <= {ExecutionStatus.SUCCESS, ExecutionStatus.TIMEOUT} and ExecutionStatus.TIMEOUT in seen
