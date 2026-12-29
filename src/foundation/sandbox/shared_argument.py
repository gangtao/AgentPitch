"""Encode an argument once when many calls in a row receive the same object.

The tick engine hands every player on the pitch the same `history` list. It is
by far the largest argument, and encoding it again for each of 22 players took
most of a match's running time.
"""

from __future__ import annotations

from typing import Any, Callable


class SharedArgument:
    """Remembers the encoding of the last object it saw.

    The object is recognised by identity, so callers must build a new one when
    its content changes; the tick engine creates a fresh history every tick.
    Keeping a reference guarantees that the identity is not reused meanwhile.
    """

    def __init__(self, encode: Callable[[Any], Any]) -> None:
        self._encode = encode
        self._last: Any = self          # a value no caller can pass
        self._encoded: Any = None

    def __call__(self, value: Any) -> Any:
        if value is not self._last:
            self._encoded = self._encode(value)
            self._last = value
        return self._encoded


class SharedEntries:
    """A `SharedArgument` for each entry of the game state.

    Players are told the same about the ball, the field and each other; only a few
    entries, like `my_player_id`, are their own. The same rule holds: whoever changes
    an entry must put a new object there. The engine builds them anew every tick.
    """

    def __init__(self, encode: Callable[[Any], Any]) -> None:
        self._encode = encode
        self._entries: dict[Any, SharedArgument] = {}

    def __call__(self, key: Any, value: Any) -> Any:
        entry = self._entries.get(key)
        if entry is None:
            entry = self._entries[key] = SharedArgument(self._encode)
        return entry(value)
