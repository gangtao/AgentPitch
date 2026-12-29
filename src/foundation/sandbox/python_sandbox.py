"""RestrictedPython-based sandbox — public entry points for compile() and execute().

This is the **designated sandbox module** per technical-preferences.md, so
`exec()` is permitted here (and required for module-body evaluation of
RestrictedPython-compiled code). All other modules MUST NOT use exec().

Per ADR-0001 + ADR-0012.
"""

from __future__ import annotations

import ast
import copy
import gc
import inspect
import signal
import time
from functools import lru_cache
from types import CodeType
from typing import Any, Callable, Dict

from RestrictedPython import RestrictingNodeTransformer, compile_restricted

from src.foundation.action import Action, Hold
from src.foundation.sandbox.namespace import is_dunder_key, make_restricted_globals
from src.foundation.sandbox.result import PlayerSandboxContext, SandboxResult
from src.foundation.sandbox.shared_argument import SharedArgument
from src.foundation.sandbox.status import ExecutionStatus
from src.foundation.sandbox.watchdog import Watchdog


class _SandboxTimeoutError(BaseException):
    """Sentinel raised by the SIGVTALRM handler. Subclasses BaseException so
    LLM-generated `try: ... except Exception:` blocks cannot swallow it.
    """


_PLAIN = frozenset({int, float, str, bool, bytes, type(None)})


def _cannot_change(value: Any) -> bool:
    kind = type(value)
    return kind in _PLAIN or kind is tuple and all(map(_cannot_change, value))


def _copier(value: Any) -> Callable[[], Any]:
    """A function that returns a new independent copy of `value` on every call.

    What can be changed inside `value` is looked up once, here. A copy then only
    has to duplicate those dicts and lists and can share the numbers and texts in
    them, which is many times faster than `copy.deepcopy` or pickling.
    """
    if _cannot_change(value):
        return lambda: value
    if type(value) is dict:
        inner = [(key, _copier(item)) for key, item in value.items() if not _cannot_change(item)]
    elif type(value) is list:
        inner = [(index, _copier(item)) for index, item in enumerate(value) if not _cannot_change(item)]
    else:
        return lambda: copy.deepcopy(value)
    if not inner:
        return value.copy

    def copy_with_contents() -> Any:
        new = value.copy()
        for key, copy_item in inner:
            new[key] = copy_item()
        return new
    return copy_with_contents


# True only while a callback is running. The alarm can be delivered after the
# callback returned but before the timer is cancelled; raising then would
# escape execute() and abort the whole match.
_callback_running = False


# Windows has no timer for CPU time: a second thread watches there.
_HAS_CPU_TIMER = hasattr(signal, "SIGVTALRM") and hasattr(signal, "setitimer")
_watchdog = Watchdog(_SandboxTimeoutError)


def _start_timer(seconds: float) -> Any:
    """Returns the handler that was there before, for `_stop_timer`."""
    if not _HAS_CPU_TIMER:
        return None
    before = signal.signal(signal.SIGVTALRM, _timeout_handler)
    signal.setitimer(signal.ITIMER_VIRTUAL, seconds)
    return before


def _cancel_timer() -> None:
    if _HAS_CPU_TIMER:
        signal.setitimer(signal.ITIMER_VIRTUAL, 0)


def _timeout_handler(signum, frame):
    if _callback_running:
        raise _SandboxTimeoutError()


_INPLACE_OPERATORS = (ast.Add, ast.Sub, ast.Mult, ast.Div)


# Attributes whose guard has to look at the object, not only at the name.
_GUARDED_ATTRIBUTES = frozenset({"format", "format_map", "get_field", "get_value", "vformat", "Formatter"})


def _is_harmless_key(key: ast.expr) -> bool:
    """True if a subscript written like this can never be a dunder name."""
    if isinstance(key, ast.Constant):
        return type(key.value) is int or type(key.value) is str and not is_dunder_key(key.value)
    if isinstance(key, ast.UnaryOp):          # p[-1]
        return isinstance(key.operand, ast.Constant) and type(key.operand.value) is int
    return isinstance(key, ast.Slice)


class _StrategyPolicy(RestrictingNodeTransformer):
    """RestrictedPython's rules, without run-time checks that cannot fail.

    A check that only inspects something written in the source is done here once,
    instead of on every read: strategies read `ball["position"]` or `p[0]`
    hundreds of times per call.
    """

    def visit_Subscript(self, node: ast.Subscript):
        # `_safe_getitem` only inspects the key.
        if isinstance(node.ctx, ast.Load) and _is_harmless_key(node.slice):
            return self.node_contents_visit(node)
        return super().visit_Subscript(node)

    def visit_Attribute(self, node: ast.Attribute):
        # `safer_getattr` refuses names that `super()` has refused already, and
        # `format` on text. For every other name it is getattr(object, name, None).
        checked = super().visit_Attribute(node)
        if isinstance(node.ctx, ast.Load) and node.attr not in _GUARDED_ATTRIBUTES and node.attr != "_":
            checked.func.id = "_plain_getattr_"
            checked.args.append(ast.copy_location(ast.Constant(None), node))
        return checked

    # The guard for iteration is plain `iter` here (see namespace.py), which is
    # what Python calls anyway in loops and when it unpacks a sequence.
    def guard_iter(self, node):
        return self.node_contents_visit(node)

    def protect_unpack_sequence(self, target: ast.Tuple, value: ast.expr) -> ast.expr:
        return value

    def visit_AugAssign(self, node: ast.AugAssign):
        # Same meaning as `_safe_inplacevar`: x += y is x = x + y.
        if isinstance(node.target, ast.Name) and isinstance(node.op, _INPLACE_OPERATORS):
            node = self.node_contents_visit(node)
            value = ast.BinOp(ast.Name(node.target.id, ast.Load()), node.op, node.value)
            assign = ast.Assign(targets=[node.target], value=value)
            ast.copy_location(assign, node)
            return ast.fix_missing_locations(assign)
        return super().visit_AugAssign(node)


@lru_cache(maxsize=32)
def _translate(code_str: str) -> tuple[CodeType, bool]:
    """Restricted bytecode of a strategy, and whether it reads the history.

    All players of a team run the same code, so it is translated once. Bytecode
    cannot be changed; each player runs it in a namespace of his own.
    """
    return (compile_restricted(code_str, "<strategy>", "exec", policy=_StrategyPolicy),
            _reads_history(code_str))


def _reads_history(code_str: str) -> bool:
    """False when decide() never mentions its third parameter."""
    tree = ast.parse(code_str)
    decide = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "decide"), None)
    if decide is None or len(decide.args.args) != 3 or decide.args.vararg or decide.args.kwarg:
        return True
    name = decide.args.args[2].arg
    return any(isinstance(n, ast.Name) and n.id == name for n in ast.walk(tree))


class RestrictedPythonSandbox:
    """RestrictedPython-based sandbox — the original ADR-0001 implementation.

    Renamed from ``Sandbox`` per ADR-0024 (sandbox protocol abstraction).
    """

    def __init__(
        self,
        timeout_ms: float = 5.0,
        consecutive_failures_limit: int = 10,
    ) -> None:
        self.timeout_ms = timeout_ms
        self.consecutive_failures_limit = consecutive_failures_limit
        self._contexts: Dict[str, PlayerSandboxContext] = {}
        self._copy_history = SharedArgument(_copier)
        self._copy_shared: Dict[str, SharedArgument] = {}

    @property
    def language(self) -> str:
        return "python"

    def compile(self, player_id: str, code_str: str) -> SandboxResult:
        """Compile LLM-generated strategy code into a callable `decide` function.

        Stores the compiled function and module globals in the player's context
        on success. Returns SandboxResult — never raises on user-supplied
        invalid code.

        Per AC-7: a fresh context is installed UNCONDITIONALLY (recompile must
        replace any prior state, even if the new code fails to compile).
        """
        # Always start with a fresh context — recompile semantics
        ctx = PlayerSandboxContext(module_globals=make_restricted_globals())
        self._contexts[player_id] = ctx

        # Step 1: AST-level compile via RestrictedPython
        try:
            compiled, ctx.reads_history = _translate(code_str)
        except SyntaxError as e:
            return SandboxResult(
                status=ExecutionStatus.COMPILE_ERROR,
                error_type="SyntaxError",
                error_message=str(e),
            )
        except BaseException as e:  # noqa: BLE001 — defensive: RestrictedPython internals
            return SandboxResult(
                status=ExecutionStatus.COMPILE_ERROR,
                error_type=type(e).__name__,
                error_message=str(e),
            )

        # Step 2: execute the module body in the restricted namespace
        try:
            exec(compiled, ctx.module_globals)  # noqa: S102 — designated sandbox module
        except BaseException as e:  # noqa: BLE001 — module-level exec must not crash startup
            return SandboxResult(
                status=ExecutionStatus.COMPILE_ERROR,
                error_type=type(e).__name__,
                error_message=str(e),
            )

        # Step 3: verify a callable `decide` symbol is present
        decide = ctx.module_globals.get("decide")
        if decide is None or not callable(decide):
            return SandboxResult(
                status=ExecutionStatus.COMPILE_ERROR,
                error_type="MissingDecideFunction",
            )

        ctx.compiled_fn = decide
        return SandboxResult(status=ExecutionStatus.SUCCESS)

    def _copy_state(self, game_state: Dict[str, Any]) -> Dict[str, Any]:
        """Deep copy of the game state.

        In one tick all players are told of the same players, ball and field; only
        a few entries, like `my_player_id`, are their own. What is shared is built
        anew every tick, as `SharedArgument` demands.
        """
        own = dict(game_state)
        for key, value in game_state.items():
            if not _cannot_change(value):
                shared = self._copy_shared.get(key)
                if shared is None:
                    shared = self._copy_shared[key] = SharedArgument(_copier)
                own[key] = shared(value)()
        return own

    def execute(
        self,
        player_id: str,
        game_state,
        player_state,
        history,
    ) -> SandboxResult:
        """Run the player's compiled `decide` callback within a 5ms CPU-time budget.

        CPU time rather than wall-clock: a normal callback needs well under
        0.1 ms, so wall-clock timeouts came from the host being busy and made
        seeded matches irreproducible. An endless loop still burns CPU and is
        stopped. Garbage collection is paused for the same reason.

        Deep-copies all 3 args, arms `signal.setitimer(ITIMER_VIRTUAL)`, calls
        `compiled_fn(...)`, validates the return is an `Action` (rejects
        generators/coroutines/None), catches `BaseException` so SystemExit and
        KeyboardInterrupt are contained.

        Returns SandboxResult; never raises (callback failures contained).

        Main thread only — `signal.setitimer` requires it (per ADR-0001).
        """
        ctx = self._contexts.get(player_id)
        if ctx is None:
            return SandboxResult(
                status=ExecutionStatus.COMPILE_ERROR,
                error_type="NoCompiledContext",
            )

        # DISABLED short-circuit — pre-fills Hold() per ADR-0012.
        # Fresh Hold() per call (no shared singleton) so downstream code can't
        # mutate "the" Hold and corrupt future returns.
        if ctx.disabled:
            return SandboxResult(
                status=ExecutionStatus.DISABLED,
                action=Hold(),
                execution_time_ms=0.0,
            )

        # Deep-copy BEFORE arming timer (deep-copy is bounded; not subject to timeout).
        # Timed separately so callers can distinguish serialisation vs execution cost.
        serial_start_ns = time.perf_counter_ns()
        gs_copy = self._copy_state(game_state)
        ps_copy = _copier(player_state)()
        h_copy = self._copy_history(history)() if ctx.reads_history else []
        serial_ms = (time.perf_counter_ns() - serial_start_ns) / 1_000_000

        global _callback_running
        old_handler = _start_timer(self.timeout_ms / 1000.0)
        gc_was_enabled = gc.isenabled()
        gc.disable()
        start_ns = time.perf_counter_ns()

        try:
            try:
                _callback_running = True
                if _HAS_CPU_TIMER:
                    result = ctx.compiled_fn(gs_copy, ps_copy, h_copy)
                else:
                    result = _watchdog.run(self.timeout_ms / 1000.0, ctx.compiled_fn, gs_copy, ps_copy, h_copy)
                _callback_running = False
            except _SandboxTimeoutError:
                _callback_running = False
                elapsed_ms = (time.perf_counter_ns() - start_ns) / 1_000_000
                ctx.consecutive_timeout_count += 1
                # Circuit breaker — fire DISABLED after `consecutive_failures_limit`
                # consecutive timeouts. The 11th call (default limit=10) will short-
                # circuit at the top of the function on the next execute().
                if ctx.consecutive_timeout_count >= self.consecutive_failures_limit:
                    ctx.disabled = True
                return SandboxResult(
                    status=ExecutionStatus.TIMEOUT,
                    serialization_ms=serial_ms,
                    execution_time_ms=elapsed_ms,
                )
            except BaseException as e:  # noqa: BLE001 — must contain SystemExit/KeyboardInterrupt
                _callback_running = False
                # Cancel timer immediately so the signal cannot fire while we
                # compute elapsed_ms (SIGVTALRM can fire between bytecodes inside
                # an except handler, raising _SandboxTimeoutError a second time).
                _cancel_timer()
                elapsed_ms = (time.perf_counter_ns() - start_ns) / 1_000_000
                return SandboxResult(
                    status=ExecutionStatus.EXCEPTION,
                    serialization_ms=serial_ms,
                    execution_time_ms=elapsed_ms,
                    error_type=type(e).__name__,
                    error_message=str(e),
                )
        except _SandboxTimeoutError:
            # Safety net: timer fired inside an exception handler before the
            # setitimer(0) call above could execute.
            _callback_running = False
            elapsed_ms = (time.perf_counter_ns() - start_ns) / 1_000_000
            ctx.consecutive_timeout_count += 1
            if ctx.consecutive_timeout_count >= self.consecutive_failures_limit:
                ctx.disabled = True
            return SandboxResult(
                status=ExecutionStatus.TIMEOUT,
                serialization_ms=serial_ms,
                execution_time_ms=elapsed_ms,
            )
        finally:
            _callback_running = False
            _cancel_timer()
            if _HAS_CPU_TIMER:
                signal.signal(signal.SIGVTALRM, old_handler)  # restore prior handler
            if gc_was_enabled:
                gc.enable()

        elapsed_ms = (time.perf_counter_ns() - start_ns) / 1_000_000

        # Return validation — sandbox owns isinstance check only (parameter
        # range validation is ARE's job, per AC-SANDBOX-12).
        if (
            not isinstance(result, Action)
            or inspect.isgenerator(result)
            or inspect.iscoroutine(result)
        ):
            return SandboxResult(
                status=ExecutionStatus.INVALID_RETURN,
                serialization_ms=serial_ms,
                execution_time_ms=elapsed_ms,
            )

        # Success — reset timeout counter (a single good tick clears the streak,
        # per GDD EC-SANDBOX-10).
        ctx.consecutive_timeout_count = 0
        return SandboxResult(
            action=result,
            status=ExecutionStatus.SUCCESS,
            serialization_ms=serial_ms,
            execution_time_ms=elapsed_ms,
        )

    def disable(self, player_id: str) -> None:
        """Manually disable a player's callback.

        Subsequent execute() calls return DISABLED + Hold() without invoking
        the callback. Idempotent (calling twice is a no-op).

        Used by the Tick Engine on COMPILE_ERROR at match start: build the
        FallbackEvent at tick=0, then call disable() so subsequent ticks
        return DISABLED normally per ADR-0012.

        Raises:
            KeyError: if player_id has no compiled context.
        """
        ctx = self._contexts[player_id]  # KeyError surfaces caller bugs
        ctx.disabled = True