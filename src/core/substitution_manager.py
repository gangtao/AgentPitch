"""Substitutions (issue #101, IFAB Law 3): the bench and the limits.

Who comes off, when, and for whom is up to the strategies: a player returns
`Substitute(on=...)` while play is stopped (issue #288). The manager says who
is available, keeps to the limits of the Law, and has one opinion of its own:
somebody who cannot go on is replaced even if his strategy says nothing.
GameStateManager.substitute() performs the swap.

Slot vs. person: a substitute takes over the SLOT id of the player they
replace ("team_a_10" stays "team_a_10"). Strategies assign duties by id, so
the incoming player inherits the tactical role, while `occupants` records
which roster member currently fills each slot for logs and statistics.

Everything here is deterministic: no randomness, ties broken by player id.
"""

from __future__ import annotations

from typing import Any

from src.core.injury_model import MAJOR, MINOR

TEAMS = ("team_a", "team_b")
TIRED = 0.5      # share of full health below which the log calls a change "fatigue"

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
# What a strategy learns about the men on its bench.
_SHOWN = ("role", "number", "speed", "skill", "strength", "save", "discipline", "dribbling", "passing", "shooting",
          "stamina", "foot", "height_cm", "jumping", "heading", "positioning", "off_ball")


def role_rating(player: dict[str, Any], role: str) -> float:
    """Average of the attributes that matter for `role`."""
    names = _ROLE_ATTRIBUTES[role]
    return sum(player.get(n, 0) for n in names) / len(names)


class SubstitutionManager:
    """Tracks both benches and carries out what the strategies ask for."""

    def __init__(self, benches: dict[str, list[dict[str, Any]]], sim: Any, health_max: float) -> None:
        self._bench = {t: list(benches.get(t, [])) for t in TEAMS}
        self._health_max = health_max
        self._subs_left = {t: sim.max_substitutions for t in TEAMS}
        self._windows_left = {t: sim.substitution_windows for t in TEAMS}
        self._used = {t: 0 for t in TEAMS}
        self._extra_time_bonus = sim.extra_time_extra_substitution
        self._window = {t: None for t in TEAMS}      # the stoppage a team last paid a window for

    def remaining(self, team: str, stoppage: Any = None, *, free: bool = False) -> int:
        """Changes `team` can still make, at this stoppage if one is given."""
        paid = free or stoppage is not None and self._window[team] == stoppage
        if self._windows_left[team] <= 0 and not paid:
            return 0
        return min(self._subs_left[team], len(self._bench[team]))

    def info(self, team: str, stoppage: Any, *, free: bool = False) -> dict[str, Any] | None:
        """What a strategy sees while play is stopped; None when it can change nobody."""
        left = self.remaining(team, stoppage, free=free)
        if not left:
            return None
        return {"left": left, "used": self._used[team], "windows": max(0, self._windows_left[team]),
                "bench": [{"id": b["roster_id"], **{k: b[k] for k in _SHOWN if k in b}} for b in self._bench[team]]}

    def grant_extra_time(self) -> None:
        """Law 3: one additional substitution and window in extra time."""
        if self._extra_time_bonus:
            for team in TEAMS:
                self._subs_left[team] += 1
                self._windows_left[team] += 1

    def make(self, wishes: dict[str, str | None], players: dict[str, dict[str, Any]], stoppage: Any,
             *, free: bool = False, protected: frozenset[str] = frozenset()) -> list[dict[str, Any]]:
        """The changes of both teams at this stoppage.

        Args:
            wishes: slot → roster id of the man who shall come on, or None for the most suitable one.
            players: the GSM's live player records keyed by slot id.
            stoppage: identity of the stoppage; all changes in it cost one window.
            free: half-time and the start of extra time cost no window (Law 3).
            protected: slots that may not come off now (the restart taker).
        """
        wishes = dict(sorted(wishes.items()))
        for slot, p in sorted(players.items()):
            if p.get("injury_severity") == MAJOR:
                wishes.setdefault(slot, None)
        changes: list[dict[str, Any]] = []
        for slot, wanted in wishes.items():
            player = players.get(slot)
            if player is None or player.get("sent_off", False) or slot in protected:
                continue
            team = player["team"]
            if not self.remaining(team, stoppage, free=free):
                continue
            incoming = self._incoming(team, player["role"], wanted)
            if incoming is None:
                continue
            if not free and self._window[team] != stoppage:
                self._windows_left[team] -= 1
                self._window[team] = stoppage
            self._bench[team].remove(incoming)
            self._subs_left[team] -= 1
            self._used[team] += 1
            changes.append({"team": team, "slot": slot, "incoming": incoming, "reason": self._reason(player)})
        return changes

    def _incoming(self, team: str, role: str, wanted: str | None) -> dict[str, Any] | None:
        if wanted is not None:
            return next((b for b in self._bench[team] if b["roster_id"] == wanted), None)
        fits = [(_ADJACENT_ROLES[role].index(b["role"]), -role_rating(b, role), b["roster_id"], b)
                for b in self._bench[team] if b["role"] in _ADJACENT_ROLES[role]]
        return min(fits, key=lambda c: c[:3])[3] if fits else None

    def _reason(self, player: dict[str, Any]) -> str:
        if player.get("injury_severity") in (MINOR, MAJOR):
            return "injury"
        return "fatigue" if player["current_health"] < TIRED * self._health_max else "tactical"
