"""Stops a callback that never returns where the system has no CPU timer signal (Windows).

Elsewhere `python_sandbox` uses `SIGVTALRM`. Both count the CPU time of the
process, not the time on the clock, so a busy computer changes no match.
"""

from __future__ import annotations

import ctypes
import threading
import time
from typing import Any, Callable

_LOOK_EVERY = 0.005  # seconds


class Watchdog:
    """One thread that looks at the running callback and raises `error` inside it when its time is up."""

    def __init__(self, error: type[BaseException]) -> None:
        self._error = error
        self._call: tuple[int, float] | None = None      # (thread, CPU time at which it is over)
        self._firing = False
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None

    def run(self, seconds: float, fn: Callable[..., Any], *args: Any) -> Any:
        """`fn(*args)`; raises the error if it uses more CPU time than `seconds`."""
        if self._thread is None or not self._thread.is_alive():
            self._thread = threading.Thread(target=self._watch, name="sandbox-watchdog", daemon=True)
            self._thread.start()
        self._call = (threading.get_ident(), time.process_time() + seconds)
        self._wake.set()
        try:
            return fn(*args)
        finally:
            # The error can still arrive here, after the callback: it is dropped.
            while True:
                try:
                    self._call = None
                    while self._firing:
                        time.sleep(0)
                    _raise_in(threading.get_ident(), None)
                    break
                except self._error:
                    continue

    def _watch(self) -> None:
        while True:
            call = self._call
            if call is None:
                self._wake.clear()
                if self._call is None:
                    self._wake.wait()
                continue
            time.sleep(_LOOK_EVERY)
            if time.process_time() < call[1]:
                continue
            self._firing = True
            if self._call is call:
                self._call = None
                _raise_in(call[0], self._error)
            self._firing = False


def _raise_in(thread: int, error: type[BaseException] | None) -> None:
    """Raise `error` in the thread at its next step; None takes back one that has not arrived."""
    ctypes.pythonapi.PyThreadState_SetAsyncExc(
        ctypes.c_ulong(thread), ctypes.py_object(error) if error else ctypes.py_object())
