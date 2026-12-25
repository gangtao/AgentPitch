"""Run our own strategies without the sandbox, for tools that play thousands of matches.

The sandbox copies the game state for every call and routes each access through
a guard. That protects a match against generated code. The club strategies are
part of this repository and only read what they are given, so the tools skip it;
tests/unit/clubs2026 checks that the match comes out the same, event by event.
Never use this for generated or uploaded strategies.
"""
from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache

from src.foundation.action import Action
from src.foundation.sandbox.namespace import make_restricted_globals
from src.foundation.sandbox.result import SandboxResult
from src.foundation.sandbox.status import ExecutionStatus
from src.orchestration.tick_engine import engine as tick_engine


@lru_cache(maxsize=64)
def _bytecode(code: str):
    return compile(code, "<strategy>", "exec")


class TrustedStrategies:
    """Same interface as RestrictedPythonSandbox, as far as the match needs it."""

    language = "python"

    def __init__(self) -> None:
        self._decide: dict = {}

    def compile(self, player_id: str, code: str) -> SandboxResult:
        scope = make_restricted_globals()       # same names as in the sandbox, own scope per player
        exec(_bytecode(code), scope)  # noqa: S102 — repository code, see module docstring
        self._decide[player_id] = scope["decide"]
        return SandboxResult(status=ExecutionStatus.SUCCESS)

    def execute(self, player_id, game_state, player_state, history) -> SandboxResult:
        try:
            action = self._decide[player_id](game_state, player_state, history)
        except Exception as e:  # noqa: BLE001 — recorded in the match log like in the sandbox
            return SandboxResult(status=ExecutionStatus.EXCEPTION, error_type=type(e).__name__, error_message=str(e))
        if not isinstance(action, Action):
            return SandboxResult(status=ExecutionStatus.INVALID_RETURN)
        return SandboxResult(status=ExecutionStatus.SUCCESS, action=action)


@contextmanager
def trusted():
    """Python strategies of matches started inside this block run without the sandbox."""
    original = tick_engine.RestrictedPythonSandbox
    tick_engine.RestrictedPythonSandbox = TrustedStrategies
    try:
        yield
    finally:
        tick_engine.RestrictedPythonSandbox = original
