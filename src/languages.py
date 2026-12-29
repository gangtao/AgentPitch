"""Languages of the interface (issue #321): the files, and messages that can be translated.

A language is one JSON file in `api/http_server/static/lang/`, key → text. The page
translates; `static/lang.js` says how. Python code only marks what it says to people:

    raise PackError(say("pack.no_teams", "The pack has no teams"))
    raise PackError(say("pack.too_many", "The pack has more than {n} files", n=1000))

`say` returns the English text, an ordinary string that also knows its code and its
values. The API sends both, and the page looks for the text `api.<code>`. The
English stays in the code; en.json has only the texts of the page itself.

Pure file access without engine code, so the API layer may use it (ADR-0006).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

FOLDER = Path(__file__).parent / "api" / "http_server" / "static" / "lang"
SOURCE = "en"


class Message(str):
    """An English text that knows its code and values."""

    code: str
    values: dict[str, Any]

    def __str__(self) -> str:        # str(error) keeps them
        return self


def say(code: str, text: str, /, **values: Any) -> Message:
    message = Message(text.format(**values))
    message.code, message.values = code, values
    return message


def _value(value: Any) -> Any:
    if isinstance(value, Message):
        return {"code": value.code, "values": {k: _value(v) for k, v in value.values.items()}, "detail": str.__str__(value)}
    return value if isinstance(value, (int, float)) else str(value)


def as_json(message: str) -> dict:
    """`{"detail": text}`, with `code` and `values` for a text that can be translated."""
    return _value(message) if isinstance(message, Message) else {"detail": message}


def languages() -> dict[str, dict]:
    """Code → texts of every language there is a file for."""
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in sorted(FOLDER.glob("*.json"))}


# What Pydantic finds in the fields of a request: type of its error → the same in words that can be translated.
_INVALID = {
    "missing": lambda field, given: say("invalid.missing", "{field} is missing", field=field),
    "greater_than_equal": lambda field, given: say("invalid.at_least", "{field} must be at least {limit}", field=field, limit=given["ge"]),
    "less_than_equal": lambda field, given: say("invalid.at_most", "{field} must be at most {limit}", field=field, limit=given["le"]),
    "greater_than": lambda field, given: say("invalid.more_than", "{field} must be more than {limit}", field=field, limit=given["gt"]),
    "string_too_short": lambda field, given: say("invalid.short", "{field} needs at least {n} characters", field=field, n=given["min_length"]),
    "string_too_long": lambda field, given: say("invalid.long", "{field} can have at most {n} characters", field=field, n=given["max_length"]),
    "too_short": lambda field, given: say("invalid.few", "{field} needs at least {n} entries", field=field, n=given["min_length"]),
    "too_long": lambda field, given: say("invalid.many", "{field} can have at most {n} entries", field=field, n=given["max_length"]),
    "string_pattern_mismatch": lambda field, given: say("invalid.characters", "{field} has characters that are not allowed", field=field),
    "literal_error": lambda field, given: say("invalid.choice", "{field} must be {choices}", field=field, choices=given["expected"]),
    "extra_forbidden": lambda field, given: say("invalid.extra", "{field} is not known here", field=field),
}
_INVALID |= {kind: lambda field, given: say("invalid.number", "{field} must be a number", field=field)
             for kind in ("int_parsing", "int_type", "int_from_float", "float_parsing", "float_type", "finite_number")}


def invalid(error: dict) -> dict:
    """`code` and `values` for one of `ValidationError.errors()`; empty for a rare one, whose `msg` stays English."""
    given = error.get("ctx") or {}
    field = ".".join(str(part) for part in error["loc"] if part != "body")
    if error["type"] == "value_error":        # raised by one of our validators
        message = next(iter(getattr(given.get("error"), "args", ())), None)
    else:
        message = _INVALID[error["type"]](field, given) if error["type"] in _INVALID else None
    return {key: value for key, value in as_json(message).items() if key != "detail"} if isinstance(message, Message) else {}
