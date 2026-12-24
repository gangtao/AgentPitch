"""What happened in a match, per team, as feedback for the next strategy.

Reads the tick records the engine really writes: actions are capitalised
("Pass"), their result is "ok" once executed, and the outcome of a kick shows
up later on another player's record (issue #141).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Iterable

LONG_PASS = 25.0
SHOT_BANDS = ((12.0, "under 12"), (16.0, "12-16"), (20.0, "16-20"), (math.inf, "over 20"))
_TACKLE_NO_CONTEST = frozenset({"out_of_range", "cooldown_blocked", "no_op_settled",
                                "no_op_carrier_changed", "no_op_restart_pending", "same_team_tackle"})
TEAMS = ("team_a", "team_b")


@dataclass
class TeamReport:
    passes: int = 0
    completed: int = 0
    long_passes: int = 0
    long_completed: int = 0
    shots: int = 0
    on_target: int = 0
    blocked: int = 0
    goals: int = 0
    headers: int = 0
    bands: dict[str, list[int]] = field(default_factory=lambda: {name: [0, 0] for _, name in SHOT_BANDS})
    shooters: dict[str, int] = field(default_factory=dict)
    tackles: int = 0
    tackles_won: int = 0
    dribbles: int = 0
    dribbles_won: int = 0
    fouls: int = 0
    cards: int = 0
    corners: int = 0
    goal_lines: list[str] = field(default_factory=list)


def _band(distance: float) -> str:
    return next(name for limit, name in SHOT_BANDS if distance < limit)


def _other(team: str) -> str:
    return "team_b" if team == "team_a" else "team_a"


def analyse(ticks: Iterable[Any]) -> dict[str, TeamReport]:
    """Per-team report from TickRecords, in order."""
    reports = {team: TeamReport() for team in TEAMS}
    flying: dict | None = None               # the pass nobody has touched yet
    last_shot: dict[str, dict] = {}
    move = {"team": None, "passes": 0}       # completed passes since the ball was won

    for record in ticks:
        for act in record.actions:
            details = act.details if isinstance(act.details, dict) else {}
            team, report = act.team, reports.get(act.team)

            if act.player_id == "system" or report is None:
                _count_restart(details, reports, record.tick)
                if details.get("restart_type"):
                    flying, move = None, {"team": None, "passes": 0}
                continue

            kind, result = act.action.lower(), act.result
            header = bool(details.get("header"))

            touched = (header or details.get("ball_pickup") == "success"
                       or details.get("goalkeeper_save") in ("success", "blocked"))
            if touched and flying is not None and record.tick > flying["tick"]:
                if flying["team"] == team:
                    reports[team].completed += 1
                    reports[team].long_completed += flying["long"]
                flying = None
            if touched or details.get("dribble_result") == "failed":
                holder = _other(team) if details.get("dribble_result") == "failed" else team
                if move["team"] != holder:
                    move = {"team": holder, "passes": 0}

            if kind == "pass" and result in ("ok", "power_capped"):
                start, target = record.player_positions.get(act.player_id), details.get("landing_pos")
                far = bool(start and target and math.dist(start, target) >= LONG_PASS)
                report.passes += 1
                report.long_passes += far
                flying = {"tick": record.tick, "team": team, "long": far}
                if move["team"] != team:
                    move = {"team": team, "passes": 0}
                move["passes"] += 1
            elif kind == "shoot" and result in ("ok", "power_capped"):
                distance = details.get("shot_distance") or 0.0
                report.shots += 1
                report.headers += header
                report.bands[_band(distance)][0] += 1
                report.shooters[act.player_id] = report.shooters.get(act.player_id, 0) + 1
                last_shot[team] = {"by": act.player_id, "distance": distance, "header": header,
                                   "passes": move["passes"] if move["team"] == team else 0}
                flying = None
            elif kind == "tackle" and result not in _TACKLE_NO_CONTEST:
                report.tackles += 1
                report.tackles_won += result in ("controlled", "blocked")
                if result == "controlled":
                    move = {"team": team, "passes": 0}

            if details.get("dribble_result"):
                report.dribbles += 1
                report.dribbles_won += details["dribble_result"] == "success"
            if details.get("goalkeeper_save") in ("success", "blocked"):
                shooter = str(details.get("saved_from") or "").rsplit("_", 1)[0]
                if shooter in reports:
                    reports[shooter].on_target += 1
            if details.get("shot_deflection") and details.get("deflected_kick") == "Shoot":
                reports[_other(team)].blocked += 1
            if details.get("goal_scored") in reports:
                _count_goal(details, reports, last_shot, record.tick)
                move = {"team": None, "passes": 0}
    return reports


def _count_restart(details: dict, reports: dict[str, TeamReport], tick: int) -> None:
    to_team = details.get("restart_team")
    if details.get("restart_type") == "corner_kick" and to_team in reports:
        reports[to_team].corners += 1
    if details.get("foul") and to_team in reports:
        offender = reports[_other(to_team)]
        offender.fouls += 1
        offender.cards += details.get("card") in ("yellow", "red")
        if details.get("penalty_outcome") == "goal":
            reports[to_team].goals += 1
            reports[to_team].goal_lines.append(f"[{tick}] {to_team}: penalty")
            return
    if details.get("goal_scored") in reports and not details.get("foul"):
        _count_goal(details, reports, {}, tick)


def _count_goal(details: dict, reports: dict[str, TeamReport], last_shot: dict, tick: int) -> None:
    team, scorer = details["goal_scored"], details.get("scored_by") or "unknown"
    report, shot = reports[team], last_shot.get(team)
    report.goals += 1
    report.on_target += 1
    line = f"[{tick}] {team}: {scorer}"
    if shot is not None and shot["by"] == scorer:
        report.bands[_band(shot["distance"])][1] += 1
        line += (f" {'headed' if shot['header'] else 'shot'} from {shot['distance']:.0f} units,"
                 f" {shot['passes']} passes in the move")
    report.goal_lines.append(line)


def render(report: TeamReport) -> list[str]:
    """Lines that say more than the plain totals. Empty groups are left out."""
    lines = []
    if report.long_passes:
        lines.append(f"  Long passes ({LONG_PASS:.0f}+ units): {report.long_passes} attempted, "
                     f"{report.long_completed} success")
    if report.shots:
        bands = ", ".join(f"{name}: {n} ({goals} goals)" if goals else f"{name}: {n}"
                          for name, (n, goals) in report.bands.items() if n)
        top, most = max(report.shooters.items(), key=lambda kv: kv[1])
        lines.append(f"  Shots by distance to goal: {bands}")
        lines.append(f"  Shots blocked: {report.blocked}, headed: {report.headers}, "
                     f"most by one player: {most} ({top})")
    if report.dribbles:
        lines.append(f"  Dribbles past an opponent: {report.dribbles_won} of {report.dribbles}")
    if report.corners or report.fouls:
        lines.append(f"  Corners: {report.corners}, fouls committed: {report.fouls}, cards: {report.cards}")
    return lines
