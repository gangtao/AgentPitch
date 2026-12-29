"""Match Log System - Core schemas and logging infrastructure.

This module implements the foundational schemas for match logging:
- TickRecord: Immutable per-tick snapshot of match state
- ActionRecord: Immutable per-player action within a tick
- MatchLog: Central logging coordinator with validation and state management

Design Document: design/gdd/match-log-system.md
Architecture: docs/architecture/architecture.md (MLS section)
Story: production/epics/match-log-system/story-001-tickrecord-schemas-construction.md
"""

from __future__ import annotations
import json
import logging
import os
import re
from collections import Counter, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from src import match_recording

# Tuning knob (default; loaded from config in production)
HISTORY_MAX_TICKS = 10

# Tuning knobs (defaults; loaded from config in production)
MLS_LOG_DIR = "logs/"

# Match state machine
MatchLogState = Literal["LIVE", "FINALIZED"]

# Validation regex for match_id (path-injection guard per AC-MLS-15)
_MATCH_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")

logger = logging.getLogger(__name__)


class MatchAlreadyFinalizedError(Exception):
    """Raised when a record_* method is called after finalize()."""


class MatchNotFinalizedError(Exception):
    """Raised when serialize() is called before finalize()."""


@dataclass(frozen=True)
class ActionRecord:
    """Immutable per-player action record within a tick.

    `details` schema varies by action type — see GDD Rule 9.
    """
    player_id: str
    team: str
    action: str          # "move" | "pass" | "shoot" | "tackle" | "hold"
    result: str          # "success" | "fail" | "goal" | "save" | "out_of_bounds"
    details: dict[str, Any]


@dataclass(frozen=True)
class TickRecord:
    """Immutable per-tick snapshot — the simulation's authoritative record.

    Frozen to prevent mid-tick mutation. Constructed by Tick Engine after action
    resolution; passed to MatchLog.record_tick().
    """
    tick: int
    ball_position: tuple[float, float]
    ball_possession: str | None       # "team_a" | "team_b" | None
    score: dict[str, int]             # {"team_a": int, "team_b": int}
    player_positions: dict[str, list[float]]  # {player_id: [x, y]} per Field Renderer cross-GDD amendment
    actions: list[ActionRecord]       # 10 entries (one per player)
    is_key_event: bool
    event_type: str | None            # "goal" | "half_time" | "kick_off" | "fallback" | "exception" | "out_of_bounds" | None
    ball_height: float = 0.0          # metres above the grass (issue #129)


class MatchLog:
    """The simulation's authoritative record. Single instance per match.

    Owned by Tick Engine. Transitions LIVE → FINALIZED on finalize() call.

    After open() every tick goes straight to disk and only the last few stay in
    memory: read them back with src.match_recording.read_ticks(). Without open()
    the ticks wait in memory until serialize() writes them.
    """

    def __init__(self, match_id: str) -> None:
        """Initialise an empty MatchLog in LIVE state.

        Args:
            match_id: identifier matching [a-zA-Z0-9_-]+ (AC-MLS-15 path-injection guard).

        Raises:
            ValueError: if match_id contains path separators or special characters.
        """
        if not _MATCH_ID_PATTERN.fullmatch(match_id):
            raise ValueError(
                f"match_id {match_id!r} contains invalid characters; "
                f"must match [a-zA-Z0-9_-]+"
            )
        self.match_id = match_id

        # Internal data structures (GDD Rule 3)
        self._ticks: list[TickRecord] = []       # empty while they are written to disk
        self._tick_count = 0
        self._last_tick: int | None = None
        self._writer: match_recording.Writer | None = None
        self.match_dir: Path | None = None       # where the match is written, once that is known
        self._key_events: list[int] = []         # tick indices where is_key_event == True
        self._history_deque: deque[TickRecord] = deque(maxlen=HISTORY_MAX_TICKS)
        self._fallback_events: list[Any] = []    # FallbackEvent shape — typed in Fallback Handler epic
        self._fallback_count = 0
        self._phase_transitions: list[tuple[int, str, str]] = []  # (tick, old_phase, new_phase)
        # Finalised match state dict. Initialised to {} so _build_meta() is
        # safe to call even before finalize() (e.g. in tests). finalize()
        # overwrites this with the real dict from gsm.get_final_state().
        self._final_state: dict = {}

        # Optional team rosters for meta.json — populated by TickEngine via
        # set_strategies_meta(). Per-team strategy provenance recorded per-match.
        self._strategies_meta: dict | None = None
        # Optional per-team strategy source code, populated by TickEngine via
        # set_strategy_codes(). When present, open() drops a snapshot at
        # <match_dir>/strategy_<team>.py so the API viewer can serve the exact
        # code that ran in this match (instead of whatever current.py points
        # at globally).
        self._strategy_codes: dict[str, str] | None = None
        self._strategy_languages: dict[str, str] | None = None
        # set_teams_meta(). Used by the browser to display "A #4" instead of
        # the raw player_id. None means rosters weren't published; the UI
        # falls back to deriving numbers from the player_id index.
        self._teams_meta: dict | None = None
        # Optional match-clock parameters (tick_rate, duration_minutes,
        # total_ticks). Published by TickEngine via set_match_meta(). The
        # browser reads these to render MM:SS broadcast-style. None means
        # not published; the UI falls back to a hardcoded tick_rate=10.
        self._match_meta: dict | None = None

        # How long the ticks took, for perf.json: per measure, how often each time
        # (in ms, to three digits) came up. Populated by TickEngine via
        # record_tick_perf() on each active tick (pause ticks are omitted).
        self._perf_ticks = 0
        self._perf: dict[str, Counter[float]] = {}

        # State machine (Story 003)
        self._state: MatchLogState = "LIVE"

    def record_tick(self, tick_record: TickRecord) -> None:
        """Append a TickRecord to the match log. Append-only, monotonic.

        EC-MLS-25: tick must be strictly greater than the previous tick.
        Updates _history_deque (Story 004 reads from this).
        Updates _key_events index when tick_record.is_key_event is True.

        Raises:
            ValueError: if tick_record.tick is not strictly greater than the previous tick.
            MatchAlreadyFinalizedError: if state is FINALIZED.
        """
        if self._state != "LIVE":
            raise MatchAlreadyFinalizedError(
                f"record_tick called on FINALIZED match {self.match_id!r}"
            )

        # Monotonicity check (EC-MLS-25)
        if self._last_tick is not None and tick_record.tick <= self._last_tick:
            raise ValueError(
                f"TickRecord tick {tick_record.tick} is non-monotonic: "
                f"expected > {self._last_tick}, got {tick_record.tick}"
            )

        if self._writer is None:
            self._ticks.append(tick_record)
        else:
            self._writer.tick(self._tick_dict(tick_record))
        self._last_tick = tick_record.tick
        self._history_deque.append(tick_record)

        # Key event index update
        if tick_record.is_key_event:
            self._key_events.append(self._tick_count)
        self._tick_count += 1

    def record_fallback(self, fallback_event: Any) -> None:
        """Append a FallbackEvent to the match log.

        Order-independent with record_tick (EC-MLS-07).
        """
        if self._state != "LIVE":
            raise MatchAlreadyFinalizedError(
                f"record_fallback called on FINALIZED match {self.match_id!r}"
            )
        self._fallback_count += 1
        if self._writer is None:
            self._fallback_events.append(fallback_event)

    def record_phase_transition(
        self, tick: int, old_phase: str, new_phase: str
    ) -> None:
        """Append a phase transition record. Stored separately from TickRecord."""
        if self._state != "LIVE":
            raise MatchAlreadyFinalizedError(
                f"record_phase_transition called on FINALIZED match {self.match_id!r}"
            )
        self._phase_transitions.append((tick, old_phase, new_phase))
        if self._writer is not None:
            self._writer.phase(tick, old_phase, new_phase)

    def record_tick_perf(self, perf: dict) -> None:
        """Count the times of a tick.

        Called once per active tick by TickEngine after are.resolve_tick().
        Silently drops records when FINALIZED so compile-phase overhead
        (tick=0 sandbox compile) doesn't cause state-machine violations.

        Expected shape:
          {
            "tick": int,
            "tick_total_ms": float,   # wall-clock for entire active tick
            "snapshot_ms": float,     # Phase 1 snapshot build time
            "callbacks_ms": float,    # Phase 2+ ARE resolution time
            "players": {              # per-player sandbox timing
              "<player_id>": {
                "lang": str,          # "python" | "javascript" | "rust"
                "exec_ms": float,     # SandboxResult.execution_time_ms
              }, ...
            }
          }
        """
        if self._state != "LIVE":
            return
        self._perf_ticks += 1
        for name in ("tick_total_ms", "snapshot_ms", "callbacks_ms"):
            self._perf.setdefault(name, Counter())[round(perf[name], 3)] += 1
        for times in perf.get("players", {}).values():
            for name in ("serial_ms", "exec_ms"):
                key = f"{times.get('lang', 'unknown')}/{name}"
                self._perf.setdefault(key, Counter())[round(times.get(name, 0.0), 3)] += 1

    def finalize(self, final_state: dict) -> None:
        """Transition LIVE → FINALIZED. Triggered by Tick Engine at FULL_TIME.

        After finalize:
        - record_* methods raise MatchAlreadyFinalizedError (already enforced in Story 002)
        - Serialization to disk triggered (Story 007 — separate call from Tick Engine)

        EC-MLS-12: second call is a no-op + WARNING. Data not corrupted.
        EC-MLS-11: finalize with no ticks is valid; summary still producible.

        Args:
            final_state: dict from gsm.get_final_state() — populates MatchMetadata.final_score
                         (Story 006 reads this for the summary template)
        """
        if self._state == "FINALIZED":
            logger.warning(
                "finalize called on already-FINALIZED match %s — no-op",
                self.match_id,
            )
            return

        self._final_state = final_state
        self._state = "FINALIZED"

    def get_history(self) -> list[dict]:
        """Return the rolling history window as ASCI Rule 7 schema dicts.

        Available in both LIVE and FINALIZED states. Tick Engine calls this once
        per tick per player to populate the third argument to decide() callbacks.

        Returns:
            list[dict]: last HISTORY_MAX_TICKS TickRecords as ASCI Rule 7 dicts,
                        oldest first. Empty list if no ticks recorded yet (EC-MLS-13).

        Note: Internal TickRecord fields (ball_possession, is_key_event, event_type,
        player_positions) are stripped per EC-MLS-24. Only ASCI-schema fields are
        emitted — preserves the cross-system contract.
        """
        return [self._tick_record_to_history_dict(tr) for tr in self._history_deque]

    @staticmethod
    def _tick_record_to_history_dict(tr: TickRecord) -> dict:
        """Convert a TickRecord to the ASCI Rule 7 history dict schema.

        ASCI Rule 7 schema:
        - tick: int
        - ball_position: [float, float]
        - ball_height: float (issue #129)
        - score: {"team_a": int, "team_b": int}
        - actions: [{player_id, team, action, result, details}, ...]

        Excluded: ball_possession, is_key_event, event_type, player_positions.
        """
        return {
            "tick": tr.tick,
            "ball_position": list(tr.ball_position),  # tuple → list for JSON-friendly
            "ball_height": tr.ball_height,
            "score": dict(tr.score),                   # fresh dict
            "actions": [
                {
                    "player_id": ar.player_id,
                    "team": ar.team,
                    "action": ar.action,
                    "result": ar.result,
                    "details": dict(ar.details),       # fresh dict so callbacks can't mutate
                }
                for ar in tr.actions
            ],
        }

    def open(self, log_dir: str = MLS_LOG_DIR) -> Path:
        """Start the recording in {log_dir}/match_{match_id}/ and write every tick from now on.

        Call it when the set_*() methods have been called: the first line of the
        recording holds what is known about the match, so that a match in progress,
        or one that never ends, can be shown.

        Files of an earlier match with the same id go: meta.json says that a match
        is over, and an old one next to a new recording would lie (ADR-0005).

        Raises:
            OSError: any disk write failure, here and in the record_* methods.
        """
        match_dir = Path(log_dir) / f"match_{self.match_id}"
        match_dir.mkdir(parents=True, exist_ok=True)
        # EC-MLS-15: overwrite warning
        for name in (match_recording.FILE, match_recording.OLD_FILE, "meta.json", "perf.json", "perf.jsonl"):
            path = match_dir / name
            if path.exists():
                logger.warning("%s already exists at %s (size=%d) — overwriting", name, path, path.stat().st_size)
                path.unlink()
        self._write_strategies(match_dir)
        self.match_dir = match_dir
        self._writer = match_recording.Writer(match_dir, self._known_before())
        for tick, old, new in self._phase_transitions:
            self._writer.phase(tick, old, new)
        waiting, self._ticks = self._ticks, []
        try:
            for record in waiting:
                self._writer.tick(self._tick_dict(record))
        except BaseException:
            self._writer.close()
            raise
        return match_dir

    def serialize(self, log_dir: str = MLS_LOG_DIR) -> Path:
        """Finish the match on disk: the rest of the recording, then meta.json.

        Writes the whole recording when open() was not called. meta.json is written
        LAST via atomic temp+rename, so that a recording without it is one of a match
        in progress or cut off (ADR-0005, EC-MLS-16).

        Returns:
            Path: the directory containing the written files.

        Raises:
            MatchNotFinalizedError: if state is LIVE.
            IOError / OSError: any disk write failure.
        """
        if self._state != "FINALIZED":
            raise MatchNotFinalizedError(
                f"serialize called on LIVE match {self.match_id!r} — call finalize() first"
            )
        if self._writer is None:
            self.open(log_dir)
        self._writer.close()

        # How fast the match ran differs from run to run, so it has its own file:
        # the others are the same whenever the same match is played.
        if self._perf_ticks:
            (self.match_dir / "perf.json").write_text(json.dumps(self._build_perf_summary(), indent=2))

        meta_path = self.match_dir / "meta.json"
        meta_tmp_path = self.match_dir / "meta.json.tmp"
        with meta_tmp_path.open("w") as f:
            json.dump(self._build_meta(), f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(meta_tmp_path, meta_path)

        return self.match_dir

    def _write_strategies(self, match_dir: Path) -> None:
        """The code of both teams as it is played. Best-effort: an error here is
        logged, and the match goes on."""
        for team_id, code in (self._strategy_codes or {}).items():
            lang = (self._strategy_languages or {}).get(team_id, "python")
            ext = {"python": ".py", "javascript": ".js", "rust": ".rs"}.get(lang, ".py")
            try:
                (match_dir / f"strategy_{team_id}{ext}").write_text(code)
            except OSError:
                logger.exception("Failed to write strategy snapshot for %s in %s", team_id, match_dir)

    @staticmethod
    def _tick_dict(tr: TickRecord) -> dict:
        """A tick as src.match_recording takes it and gives it back."""
        return {
            "tick": tr.tick,
            "ball_position": tr.ball_position,
            "ball_height": tr.ball_height,
            "ball_possession": tr.ball_possession,
            "score": tr.score,
            "player_positions": tr.player_positions,
            "actions": [
                {"player_id": ar.player_id, "team": ar.team, "action": ar.action, "result": ar.result, "details": ar.details}
                for ar in tr.actions
            ],
            "is_key_event": tr.is_key_event,
            "event_type": tr.event_type,
        }

    def set_teams_meta(self, teams_meta: dict) -> None:
        """Publish team rosters and display data for inclusion in meta.json.

        Expected shape (per team_id key 'team_a' / 'team_b'):
          {
            "team_id": "manchester",   # slug from data/configs/teams/<slug>.yaml
            "name": "Manchester United",  # display name
            "roster": [{"player_id", "name", "number", "role"}, ...],
          }

        Used by the browser to render team and player display names in the
        event log + on player dots. Optional — if not called, meta.json
        omits "teams" and the UI falls back to slot-id-based labels.
        """
        self._teams_meta = teams_meta

    def set_match_meta(self, match_meta: dict) -> None:
        """Publish match-clock parameters for inclusion in meta.json.

        Expected shape:
          {"tick_rate": int, "duration_minutes": int, "total_ticks": int}

        Used by the browser to convert tick numbers to MM:SS broadcast
        time. Optional — if not called, meta.json omits these fields and
        the UI falls back to inferring tick_rate=10 from project default.
        """
        self._match_meta = match_meta

    def set_strategy_codes(
        self,
        strategy_codes: dict[str, str],
        team_languages: dict[str, str] | None = None,
    ) -> None:
        """Publish per-team strategy source code for per-match disk snapshot.

        Expected shape: {"team_a": "<source>", "team_b": "<source>"}.

        team_languages (optional) declares each team's language so open()
        writes the snapshot with the correct file extension (.py for python,
        .js for javascript). Defaults to python for both when omitted.

        Optional — if not called, open() omits the per-match strategy
        files and the API viewer 404s. Used by the single-match path so the
        match dir is self-contained (no dependency on a global current.py).
        """
        self._strategy_codes = strategy_codes
        self._strategy_languages = team_languages

    def set_strategies_meta(self, strategies_meta: dict) -> None:
        """Publish per-team strategy provenance for inclusion in meta.json.

        Expected shape:
          {"team_a": {"provider": str, "model": str, "name": str, "version": int},
           "team_b": {...}}

        Recorded per-match so the matches list UI can show "openai/gpt-4o vs
        anthropic/claude" instead of "unknown vs unknown". Optional — if not
        called, meta.json omits "strategies" and the API returns "unknown".
        """
        self._strategies_meta = strategies_meta

    def _build_meta(self) -> dict:
        """Build meta.json content."""
        final_score = self._final_state.get("final_score", {"team_a": 0, "team_b": 0})
        meta = {
            "format": match_recording.FORMAT,
            "match_id": self.match_id,
            "final_score": final_score,
            "final_tick": self._last_tick or 0,
            "tick_count": self._tick_count,
            "key_event_indices": list(self._key_events),
            "fallback_count": self._fallback_count,
            "phase_transitions": [
                {"tick": t, "old_phase": old, "new_phase": new}
                for (t, old, new) in self._phase_transitions
            ],
        }
        # Issue #83 — knockout outcome metadata (None on non-knockout matches).
        fs = self._final_state
        meta["decided_by"] = fs.get("decided_by", "regulation")
        meta["regulation_score"] = fs.get("regulation_score")
        meta["after_extra_time_score"] = fs.get("after_extra_time_score")
        meta["shootout"] = fs.get("shootout")

        meta.update(self._known_before())
        return meta

    def _known_before(self) -> dict:
        """What meta.json says that is known before the first tick."""
        known: dict = {"match_id": self.match_id}
        if self._teams_meta is not None:
            known["teams"] = self._teams_meta
        if self._match_meta is not None:
            known.update(self._match_meta)
        if self._strategies_meta is not None:
            known["strategies"] = self._strategies_meta
        return known

    def _build_perf_summary(self) -> dict:
        """What the ticks took, for perf.json."""
        def _stats(name: str) -> dict:
            times = self._perf[name]
            ordered, count = sorted(times.items()), sum(times.values())

            def at(rank: int) -> float:
                for value, often in ordered:
                    rank -= often
                    if rank < 0:
                        return value
                return ordered[-1][0]

            def percentile(p: int) -> float:
                whole, part = divmod(p * (count - 1), 100)
                low, high = at(whole), at(min(whole + 1, count - 1))
                return round(low + (high - low) * part / 100, 4)

            return {"mean": round(sum(v * n for v, n in ordered) / count, 4),
                    "p50": percentile(50), "p95": percentile(95), "p99": percentile(99)}

        languages = sorted({name.split("/")[0] for name in self._perf if "/" in name})
        return {
            "active_ticks": self._perf_ticks,
            "tick_total_ms": _stats("tick_total_ms"),
            "snapshot_ms": _stats("snapshot_ms"),
            "callbacks_ms": _stats("callbacks_ms"),
            "by_language": {lang: {name: _stats(f"{lang}/{name}") for name in ("serial_ms", "exec_ms")} for lang in languages},
        }
