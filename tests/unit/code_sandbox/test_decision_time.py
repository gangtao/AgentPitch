"""A slower computer must not make players stand still (the Intel Mac build of v0.8.0)."""
import inspect
import time

import pytest

from src.foundation.sandbox.base import DECISION_MS
from src.foundation.sandbox.python_sandbox import RestrictedPythonSandbox
from src.foundation.sandbox.quickjs_sandbox import QuickJSSandbox
from src.foundation.sandbox.status import ExecutionStatus
from src.foundation.sandbox.wasm_sandbox import WasmtimeSandbox


@pytest.mark.parametrize("sandbox", [RestrictedPythonSandbox, QuickJSSandbox, WasmtimeSandbox])
def test_every_language_has_the_same_time(sandbox):
    assert inspect.signature(sandbox.__init__).parameters["timeout_ms"].default == DECISION_MS >= 25.0


def test_an_endless_loop_is_still_stopped():
    box = RestrictedPythonSandbox()
    box.compile("team_a_0", "def decide(g, p, h):\n    while True:\n        pass\n")
    started = time.perf_counter()
    assert box.execute("team_a_0", {}, {}, []).status == ExecutionStatus.TIMEOUT
    assert time.perf_counter() - started < 5.0
