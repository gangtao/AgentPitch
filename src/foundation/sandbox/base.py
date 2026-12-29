"""Sandbox Protocol — the contract every per-language sandbox must satisfy.

ADR-0024. Implementations live in sibling modules:
  - python_sandbox.RestrictedPythonSandbox  (ADR-0001)
  - quickjs_sandbox.QuickJSSandbox          (ADR-0025, future)
  - wasm_sandbox.WasmSandbox                (ADR-0026, future)
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from src.foundation.sandbox.result import SandboxResult


# CPU time one decision may take. The base tactic needs up to 2 ms on a fast computer; an old laptop is several times
# slower, and there men stood still for a moment when the limit was 5 ms.
DECISION_MS = 25.0


@runtime_checkable
class Sandbox(Protocol):
    """Language-agnostic sandbox protocol."""

    timeout_ms: float
    consecutive_failures_limit: int

    @property
    def language(self) -> str: ...

    def compile(self, player_id: str, source: str) -> SandboxResult: ...

    def execute(
        self,
        player_id: str,
        game_state,
        player_state,
        history,
    ) -> SandboxResult: ...

    def disable(self, player_id: str) -> None: ...