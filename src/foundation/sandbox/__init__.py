"""Code Sandbox package — safe LLM code compilation and execution.

Re-exports the public surface defined across this subpackage.
"""

from src.foundation.sandbox.match_sandboxes import MatchSandboxes
from src.foundation.sandbox.python_sandbox import RestrictedPythonSandbox
from src.foundation.sandbox.result import PlayerSandboxContext, SandboxResult
from src.foundation.sandbox.status import ExecutionStatus

try:
    from src.foundation.sandbox.quickjs_sandbox import QuickJSSandbox
except ImportError:
    QuickJSSandbox = None  # type: ignore[assignment,misc]

__all__ = [
    "ExecutionStatus",
    "MatchSandboxes",
    "PlayerSandboxContext",
    "QuickJSSandbox",
    "RestrictedPythonSandbox",
    "SandboxResult",
]
