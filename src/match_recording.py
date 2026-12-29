"""The recording of a match on disk: the one place that knows its format.

Tools read a match with

    from src.match_recording import read_ticks
    for tick in read_ticks("data/matches/match_x"):
        tick["tick"], tick["player_positions"]["team_a_3"], tick["actions"]

whichever version wrote it:

1. `events.jsonl`: a line for every tick, written out in full.
2. `events.jsonl.gz`: gzipped JSON lines, written while the match runs. The kinds
   of lines, told apart by their keys:

   {"format": 2, "match": {...}}      first line: what meta.json knows before the
                                      match (teams, seed, pitch, length, strategies)
   {"players": ["team_a_0", ...]}     whose positions follow, until the next such line
   {"phase": [tick, old, new]}        kick-off, half-time, full time and so on
   {"tick": 7, "ball": [x, y, height], "own": "team_a", "score": [0, 0],
    "pos": [x0, y0, x1, y1, ...], "acts": "HMMx", "more": [...], "event": "pass"}

   Lengths are whole millimetres. `own`, `acts`, `more` and `event` are left out when
   nobody has the ball, everybody moved, there is nothing more to say, and nothing
   happened. `acts` has a letter for every action: M and H are a plain move and hold
   of the next player in the order of `players`, x is the next record of `more`, in
   full. A letter is enough for 97 of 100 records, which made up most of version 1.

Every line can be read without the ones before it, except for the names of the
players, and a file that ends in the middle, because the match was stopped, can be
read up to there. The same match gives the same bytes.

static/recording.js reads the same lines in the browser.
Plain file reading and writing, no engine code: every layer may import it.
"""
from __future__ import annotations

import json
import logging
import math
import zlib
from pathlib import Path
from typing import Any, Iterable, Iterator

FORMAT = 2
FILE, OLD_FILE = "events.jsonl.gz", "events.jsonl"
FLUSH_TICKS = 50        # a reader of a running match is at most this far behind

_SAME = ("action", "result", "tick")        # details that repeat the record or the line
_LETTER = {"Move": "M", "Hold": "H"}
_ACTION = {letter: action for action, letter in _LETTER.items()}

logger = logging.getLogger(__name__)


# ── Reading ──────────────────────────────────────────────────────────

def find(match_dir: str | Path) -> Path | None:
    """The recording in the directory of a match, or None."""
    return next((path for name in (FILE, OLD_FILE) if (path := Path(match_dir) / name).exists()), None)


def _chunks(path: Path) -> Iterator[bytes]:
    """The text of the file; for a file that was cut off, as much as there is."""
    unpack = zlib.decompressobj(31) if path.suffix == ".gz" else None
    with path.open("rb") as file:
        while piece := file.read(1 << 16):
            if unpack is None:
                yield piece
                continue
            try:
                yield unpack.decompress(piece)
            except zlib.error:
                return


def read_lines(path: Path) -> Iterator[bytes]:
    """The lines of a recording, without empty ones and without a last one that is not complete."""
    rest = b""
    for chunk in _chunks(path):
        *lines, rest = (rest + chunk).split(b"\n")
        for line in lines:
            if line.strip():
                yield line
    if rest.strip():
        try:
            json.loads(rest)
        except ValueError:
            return
        yield rest


def _lines_of(where: str | Path) -> Iterator[bytes]:
    path = Path(where)
    found = find(path) if path.is_dir() else path
    if found is None:
        raise FileNotFoundError(f"no {FILE} or {OLD_FILE} in {where}")
    return read_lines(found)


def read_ticks(where: str | Path, routine: bool = True) -> Iterator[dict]:
    """The ticks of a match in the form of version 1, one after the other.

    `where` is the directory of the match, or the file. The keys: tick, ball_position,
    ball_height, ball_possession, score, player_positions, actions (player_id, team,
    action, result, details), is_key_event, event_type.
    With routine=False the records that only say "he moved" or "he stood still" are
    left out. That is several times faster, and nothing counts them.
    """
    return decode(_lines_of(where), routine)


def decode(lines: Iterable[bytes], routine: bool = True) -> Iterator[dict]:
    """read_ticks for lines that are at hand already."""
    players: list[str] = []
    for text in lines:
        line = parse(text)
        if "players" in line:
            players = line["players"]
        elif "pos" in line:
            yield _tick(line, players, routine)
        elif "format" not in line and "phase" not in line:      # version 1
            if not routine and line.get("actions"):
                line["actions"] = [record for record in line["actions"] if not is_routine(record)]
            yield line


def parse(text: bytes) -> dict:
    """A line of either version. Version 1 could hold NaN, which nobody can count with and no browser reads."""
    line = json.loads(text)
    return _finite(line) if b"NaN" in text or b"Infinity" in text else line


def is_routine(record: dict) -> bool:
    """Does this record of an action only say "he moved" or "he stood still"?"""
    return (record.get("action") in _LETTER and record.get("result") == "ok"
            and set(record.get("details") or ()) <= {*_SAME, "engine_move"})


def _metres(value: int | None) -> float | None:
    return None if value is None else value / 1000


def _tick(line: dict, players: list[str], routine: bool) -> dict:
    spots = [_metres(v) for v in line["pos"]]
    ball = [_metres(v) for v in line["ball"]]
    event = line.get("event")
    more = line.get("more", [])
    if not routine:
        actions = [record for record in more if not is_routine(record)]
    else:
        actions, told, order = [], iter(more), iter(players)
        waiting = next(order, None)     # the player whose turn it is
        for letter in line.get("acts", "M" * len(players)):
            if letter == "x":
                record = next(told)
                if record["player_id"] == waiting:
                    waiting = next(order, None)
            else:
                action = _ACTION[letter]
                record = {"player_id": waiting, "team": waiting[:6], "action": action, "result": "ok",
                          "details": {"action": action, "result": "ok", "tick": line["tick"]}}
                waiting = next(order, None)
            actions.append(record)
    return {
        "tick": line["tick"],
        "ball_position": ball[:2],
        "ball_height": ball[2],
        "ball_possession": line.get("own"),
        "score": {"team_a": line["score"][0], "team_b": line["score"][1]},
        "player_positions": {pid: spots[2 * i:2 * i + 2] for i, pid in enumerate(players)},
        "actions": actions,
        "is_key_event": line.get("key", event is not None),
        "event_type": event,
    }


def read_start(where: str | Path) -> dict:
    """What the recording says about its match before the first tick; {} for version 1."""
    first = next(_lines_of(where), b"{}")
    return json.loads(first).get("match") or {}


def last_tick(path: Path) -> int:
    """The number of the last tick in the file, 0 when there is none."""
    end = b""
    if path.suffix == ".gz":
        for chunk in _chunks(path):
            end = (end + chunk)[-65536:]
    else:
        with path.open("rb") as file:
            file.seek(max(0, path.stat().st_size - 65536))
            end = file.read()
    for line in reversed(end.splitlines()):
        try:
            tick = json.loads(line).get("tick")
        except (ValueError, AttributeError):
            continue        # the start is cut off, and the end may be half written
        if isinstance(tick, int):
            return tick
    return 0


# ── Writing ──────────────────────────────────────────────────────────

def _millimetres(value: float) -> int | None:
    return round(value * 1000) if math.isfinite(value) else None


def _finite(value: Any) -> Any:
    """`value` with None for NaN and Infinity, which are valid for Python's json, but not for a browser."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: _finite(v) for key, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_finite(v) for v in value]
    return value


def _dumps(value: Any) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


class Encoder:
    """Ticks in the form of version 1 → lines of version 2."""

    def __init__(self) -> None:
        self._players: list[str] | None = None

    def start(self, match: dict) -> str:
        return self._text({"format": FORMAT, "match": match})

    def phase(self, tick: int, old: str, new: str) -> str:
        return self._text({"phase": [tick, old, new]})

    def tick(self, tick: dict) -> str:
        """The line of a tick, after one with the players when they have changed."""
        if not {"player_positions", "ball_position", "score", "actions"} <= tick.keys():
            return self._text(tick)     # an old line that lacks something: as it is
        positions, number = tick["player_positions"], tick["tick"]
        before = ""
        players = list(positions)
        if players != self._players:
            self._players = players
            before = self._text({"players": players})
        x, y = tick["ball_position"]
        line: dict[str, Any] = {"tick": number, "ball": [_millimetres(v) for v in (x, y, tick.get("ball_height") or 0.0)]}
        if tick.get("ball_possession") is not None:
            line["own"] = tick["ball_possession"]
        line["score"] = [tick["score"]["team_a"], tick["score"]["team_b"]]
        line["pos"] = [_millimetres(v) for spot in positions.values() for v in spot]

        acts, more, turn = [], [], 0
        for record in tick["actions"]:
            waiting = players[turn] if turn < len(players) else None
            action, details = record["action"], record["details"]
            if (action in _LETTER and record["result"] == "ok" and record["player_id"] == waiting
                    and record["team"] == waiting[:6] and len(details) == 3
                    and details.get("action") == action and details.get("result") == "ok" and details.get("tick") == number):
                acts.append(_LETTER[action])
                turn += 1
                continue
            acts.append("x")
            more.append(record)
            turn += record["player_id"] == waiting
        letters = "".join(acts)
        if letters != "M" * len(players):
            line["acts"] = letters
        if more:
            line["more"] = more
        event = tick.get("event_type")
        if event is not None:
            line["event"] = event
        if bool(tick.get("is_key_event")) != (event is not None):
            line["key"] = bool(tick.get("is_key_event"))
        return before + self._text(line)

    @staticmethod
    def _text(line: dict) -> str:
        try:
            return _dumps(line) + "\n"
        except (TypeError, ValueError):
            return _dumps(_writable(line)) + "\n"


def _writable(line: dict) -> dict:
    """The line without what JSON cannot say: details that cannot be written are marked, the rest stays."""
    line = _finite(line)
    for record in line.get("more", []):
        try:
            json.dumps(record["details"])
        except (TypeError, ValueError) as error:
            logger.error("Tick %s (%s.%s): details non-serializable (%s)",
                         line.get("tick"), record["player_id"], record["action"], error)
            record["details"] = "__SERIALIZATION_ERROR__"
    return line


class Writer:
    """Writes the recording of a match into its directory while the match runs."""

    def __init__(self, match_dir: Path, match: dict) -> None:
        self.path = match_dir / FILE
        self._encoder = Encoder()
        self._pack = zlib.compressobj(6, zlib.DEFLATED, 31)     # 31: with the frame of a gzip file, which then has no date
        self._file = self.path.open("wb")
        self._waiting = 0
        self._write(self._encoder.start(match))

    def _write(self, text: str) -> None:
        self._file.write(self._pack.compress(text.encode("utf-8")))

    def tick(self, tick: dict) -> None:
        self._write(self._encoder.tick(tick))
        self._waiting += 1
        # Counted in ticks, not seconds: the bytes must not depend on the speed of the machine.
        if self._waiting >= FLUSH_TICKS:
            self._waiting = 0
            self._file.write(self._pack.flush(zlib.Z_SYNC_FLUSH))
            self._file.flush()

    def phase(self, tick: int, old: str, new: str) -> None:
        self._write(self._encoder.phase(tick, old, new))

    def close(self) -> None:
        if not self._file.closed:
            self._file.write(self._pack.flush())
            self._file.close()


def to_text(match: dict, ticks: Iterable[dict]) -> str:
    """A whole recording as the text of version 2, for example of a match that version 1 wrote."""
    encoder = Encoder()
    return encoder.start(match) + "".join(encoder.tick(tick) for tick in ticks)
