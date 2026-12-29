"""Encoding the shared history once must not let players affect each other."""

import pytest

from src.foundation.action import Hold, Move
from src.foundation.sandbox.python_sandbox import RestrictedPythonSandbox
from src.foundation.sandbox.shared_argument import SharedArgument
from src.foundation.sandbox.status import ExecutionStatus

PY = """
def decide(game_state, player_state, history):
    n = len(history)
    history.append(1)
    game_state["seen"] = 1
    history[0]["score"]["team_a"] = 99
    return Move(float(n), 0.0, 1.0)
"""
JS = """
function decide(gs, ps, history) {
  const n = history.length + history[0].score.team_a;
  history.push(1); history[0].score.team_a = 99;
  return {type: "Move", dx: n, dy: 0, speed: 1};
}
"""


def _history(ticks=2):
    return [{"tick": t, "score": {"team_a": 0, "team_b": 0}, "actions": []} for t in range(ticks)]


def test_encodes_once_per_object():
    calls = []
    shared = SharedArgument(lambda value: calls.append(value) or len(value))
    first, second = [1], [1, 2]
    assert [shared(first), shared(first), shared(second), shared(first)] == [1, 1, 2, 1]
    assert calls == [first, second, first]


def test_python_players_get_independent_copies():
    sandbox = RestrictedPythonSandbox()
    history, state = _history(), {"tick": 1}
    for pid in ("team_a_0", "team_a_1"):
        sandbox.compile(pid, PY)
        assert sandbox.execute(pid, state, {}, history).action == Move(2.0, 0.0, 1.0)
    assert history == _history() and state == {"tick": 1}
    assert sandbox.execute("team_a_0", state, {}, _history(3)).action == Move(3.0, 0.0, 1.0)


def test_values_that_cannot_be_pickled_are_still_copied():
    sandbox = RestrictedPythonSandbox()
    sandbox.compile("team_a_0", PY)
    history = _history() + [{"odd": lambda: 0}]
    assert sandbox.execute("team_a_0", {}, {}, history).action == Move(3.0, 0.0, 1.0)


class TestJavaScript:
    @pytest.fixture
    def sandbox(self):
        pytest.importorskip("quickjs")
        from src.foundation.sandbox.quickjs_sandbox import QuickJSSandbox
        return QuickJSSandbox()

    def test_players_get_independent_copies(self, sandbox):
        history = _history()
        for pid in ("team_a_0", "team_a_1"):
            sandbox.compile(pid, JS)
            assert sandbox.execute(pid, {}, {}, history).action == Move(2.0, 0.0, 1.0)

    def test_endless_loop_is_stopped(self, sandbox):
        sandbox.compile("team_a_0", "function decide() { while (true) {} }")
        assert sandbox.execute("team_a_0", {}, {}, []).status == ExecutionStatus.TIMEOUT

    def test_nan_in_the_state_does_not_break_the_call(self, sandbox):
        sandbox.compile("team_a_0", "function decide(gs) { return isNaN(gs.x) ? "
                                    "{type: 'Move', dx: 1, dy: 0, speed: 1} : {type: 'Hold'}; }")
        assert sandbox.execute("team_a_0", {"x": float("nan")}, {}, []).action == Move(1.0, 0.0, 1.0)

    def test_text_with_quotes_and_line_separators_survives(self, sandbox):
        sandbox.compile("team_a_0", "function decide(gs) { return gs.name.length === 5 ? "
                                    "{type: 'Hold'} : {type: 'Move', dx: 1, dy: 0, speed: 1}; }")
        assert sandbox.execute("team_a_0", {"name": "a'\"\u2028b"}, {}, []).action == Hold()


@pytest.mark.parametrize("source, reads", [
    ("function decide(gs, ps, history) { return {type: 'Hold'}; }", False),
    ("const f = () => 0;\nfunction decide( gs,ps , h ) { return f(); }", False),
    ("function decide(gs, ps, history) { return history.length; }", True),
    ("function decide(gs, ps, h) { return arguments[2]; }", True),
    ("function decide(gs, ps, h) { return \\u0068.length; }", True),
    ("function decide(gs, ps, h) {}\ndecide = function (a, b, c) { return c; }", True),
    ("function decide(...all) { return all[2]; }", True),
    ("function decide(gs, ps, h = 1) { return 0; }", True),
    ("const decide = (gs, ps, h) => h;", True),
])
def test_javascript_that_ignores_the_history_is_recognised(source, reads):
    pytest.importorskip("quickjs")
    from src.foundation.sandbox.quickjs_sandbox import _reads_history
    assert _reads_history(source) is reads


def test_the_state_reaches_javascript_as_json_writes_it():
    pytest.importorskip("quickjs")
    import json

    from src.foundation.sandbox.quickjs_sandbox import QuickJSSandbox
    sandbox, ball = QuickJSSandbox(), {"position": (1.5, -2.0), "path": []}
    for state in ({}, {"ball": ball, "tick": 1, "name": 'a"é', "restart": None},
                  {"ball": ball, "tick": 2, "ok": True}, {"ball": {"position": (0.1, 1e-7)}}):
        assert sandbox._state_json(state) == json.dumps(state)
