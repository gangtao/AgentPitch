"""Substitutions (issue #101, IFAB Law 3).

Policy and bookkeeping for engine-driven substitutions. The manager decides
who comes off and who goes on at a stoppage; GameStateManager.substitute()
performs the swap.

Slot vs. person: a substitute takes over the SLOT id of the player they
replace ("team_a_10" stays "team_a_10"). Strategies assign duties by id, so
the incoming player inherits the tactical role, while `occupants` records
which roster member currently fills each slot for logs and statistics.

Everything here is deterministic: no randomness, ties broken by player id.
"""

from __future__ import annotations

from typing import Any

from src.core.injury_model import MAJOR, MINOR, NONE, SEVERITY_ORDER

TEAMS = ("team_a", "team_b")

# Planned (tactical) changes: from this fraction of regulation time, at the
# next stoppage, bring on up to this many fresh players.
TACTICAL_PLAN: tuple[tuple[float, int], ...] = ((0.60, 2), (0.75, 2), (0.87, 1))
# Fatigue changes wait for the second half: half-time restores everyone's
# health, so taking a tired player off before it would waste a change.
FATIGUE_EARLIEST_FRACTION = 0.55
# A planned change may weaken the side by at most this many rating points.
TACTICAL_TOLERANCE = 1.5

_ROLE_ATTRIBUTES = {
    "GK": ("save", "save", "skill", "passing"),
    "DEF": ("strength", "strength", "speed", "skill", "passing"),
    "MID": ("passing", "passing", "skill", "stamina", "dribbling"),
    "FWD": ("shooting", "shooting", "speed", "dribbling", "skill"),
}
_ADJACENT_ROLES = {
    "GK": ("GK",),
    "DEF": ("DEF", "MID", "FWD"),
    "MID": ("MID", "FWD", "DEF"),
    "FWD": ("FWD", "MID", "DEF"),
}


def role_rating(player: dict[str, Any], role: str) -> float:
    """Average of the attributes that matter for `role`."""
    names = _ROLE_ATTRIBUTES[role]
    return sum(player.get(n, 0) for n in names) / len(names)


class SubstitutionManager:
    """Tracks both benches and decides substitutions at stoppages."""

    def __init__(self, benches: dict[str, list[dict[str, Any]]], sim: Any,
                 regulation_ticks: int, health_max: float, health_floor: float) -> None:
        self._bench = {t: list(benches.get(t, [])) for t in TEAMS}
        self._regulation_ticks = max(1, regulation_ticks)
        self._health_max = health_max
        self._health_floor = health_floor
        self._health_threshold = sim.sub_health_threshold
        self._subs_left = {t: sim.max_substitutions for t in TEAMS}
        self._windows_left = {t: sim.substitution_windows for t in TEAMS}
        self._extra_time_bonus = sim.extra_time_extra_substitution
        self._plan_done = {t: 0 for t in TEAMS}
        self._last_stoppage: Any = None

    def remaining(self, team: str) -> int:
        """Changes `team` could still make right now."""
        if self._windows_left[team] <= 0:
            return 0
        return min(self._subs_left[team], len(self._bench[team]))

    def grant_extra_time(self) -> None:
        """Law 3: one additional substitution and window in extra time."""
        if self._extra_time_bonus:
            for team in TEAMS:
                self._subs_left[team] += 1
                self._windows_left[team] += 1

    def decide(self, players: dict[str, dict[str, Any]], tick: int, stoppage: Any,
               *, uses_window: bool = True,
               protected: frozenset[str] = frozenset()) -> list[dict[str, Any]]:
        """Return the changes both teams make at this stoppage.

        Args:
            players: the GSM's live player records keyed by slot id.
            tick: current tick.
            stoppage: hashable identity of the stoppage; each one is only
                evaluated once however many ticks it lasts.
            uses_window: False at half-time, which costs no window (Law 3).
            protected: slots that may not come off now (the restart taker).
        """
        if stoppage == self._last_stoppage:
            return []
        self._last_stoppage = stoppage
        changes: list[dict[str, Any]] = []
        for team in TEAMS:
            made = self._decide_team(team, players, tick, uses_window, protected)
            if made and uses_window:
                self._windows_left[team] -= 1
            changes.extend(made)
        return changes

    # ── internals ──────────────────────────────────────────────────

    def _decide_team(self, team, players, tick, uses_window, protected):
        progress = tick / self._regulation_ticks
        budget = min(self._subs_left[team], len(self._bench[team]))
        if budget <= 0 or (uses_window and self._windows_left[team] <= 0):
            return []

        squad = {pid: p for pid, p in players.items()
                 if p["team"] == team and not p.get("sent_off", False)
                 and pid not in protected}
        changes: list[dict[str, Any]] = []

        # Issue #102: injured players come off first, the worst cases before
        # the lighter ones. Knocks wear off and are played through.
        hurt = sorted((-SEVERITY_ORDER[p.get("injury_severity", NONE)], pid)
                      for pid, p in squad.items()
                      if p.get("injury_severity") in (MINOR, MAJOR))
        for _, pid in hurt:
            if len(changes) >= budget:
                break
            self._swap(team, pid, squad, "injury", changes, tolerance=None)

        if progress >= FATIGUE_EARLIEST_FRACTION:
            tired = sorted((p["current_health"], pid) for pid, p in squad.items()
                           if p["current_health"] < self._health_threshold)
            for _, pid in tired:
                if len(changes) >= budget:
                    break
                self._swap(team, pid, squad, "fatigue", changes, tolerance=None)

        planned = 0
        while (self._plan_done[team] < len(TACTICAL_PLAN)
               and progress >= TACTICAL_PLAN[self._plan_done[team]][0]):
            planned += TACTICAL_PLAN[self._plan_done[team]][1]
            self._plan_done[team] += 1
        planned -= len(changes)
        outfield = sorted((p["current_health"], pid) for pid, p in squad.items()
                          if p["role"] != "GK")
        for _, pid in outfield:
            if planned <= 0 or len(changes) >= budget:
                break
            if self._swap(team, pid, squad, "tactical", changes, tolerance=TACTICAL_TOLERANCE):
                planned -= 1
        return changes

    def _swap(self, team, slot, squad, reason, changes, *, tolerance) -> bool:
        """Append a change for `slot` if the bench has a suitable player."""
        if any(c["slot"] == slot for c in changes):
            return False
        player = squad[slot]
        role = player["role"]
        candidates = [
            (_ADJACENT_ROLES[role].index(b["role"]), -role_rating(b, role), b["roster_id"], b)
            for b in self._bench[team] if b["role"] in _ADJACENT_ROLES[role]
        ]
        if tolerance is not None:
            freshness = self._health_floor + (1.0 - self._health_floor) * (
                player["current_health"] / self._health_max)
            needed = role_rating(player, role) * freshness - tolerance
            candidates = [c for c in candidates if c[0] == 0 and -c[1] >= needed]
        if not candidates:
            return False
        incoming = min(candidates, key=lambda c: c[:3])[3]
        self._bench[team].remove(incoming)
        self._subs_left[team] -= 1
        changes.append({"team": team, "slot": slot, "incoming": incoming, "reason": reason})
        return True
