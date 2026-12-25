#!/usr/bin/env python3
"""Measure how closely recorded matches resemble real soccer (issue #30).

Usage:
    python tools/realism_report.py data/matches/match_*          # table
    python tools/realism_report.py --json data/matches/match_*   # raw numbers

Every metric is computed from events.jsonl + meta.json alone, so any two
engine versions can be compared on the same fixtures.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import Counter
from pathlib import Path

GOAL_SIDE_MIN_DEPTH = 12.0
TEAMS = ("team_a", "team_b")
_RESTART_KEYS = ("out_of_bounds", "offside", "foul")


def _other(team: str) -> str:
    return "team_b" if team == "team_a" else "team_a"


def _percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))]


def _mean(values) -> float:
    values = list(values)
    return sum(values) / len(values) if values else 0.0


def _swap_ticks(meta: dict) -> list[int]:
    """Ticks from which attack directions are mirrored (each half-time end)."""
    return [t["tick"] for t in meta.get("phase_transitions", [])
            if t.get("old_phase") == "half_time"
            and t.get("new_phase") in ("kick_off", "et_second_half")]


def analyse_match(meta: dict, ticks: list[dict]) -> dict:
    """Return raw realism metrics for one match."""
    width = meta.get("field_width", 100.0)
    height = meta.get("field_height", 60.0)
    tick_rate = meta.get("tick_rate", 10)
    roles: dict[str, str] = {}
    for team in TEAMS:
        for p in meta["teams"][team]["roster"]:
            roles[p["player_id"]] = p["role"]

    swaps = _swap_ticks(meta)
    kickoffs = {t["tick"] for t in meta.get("phase_transitions", [])
                if t.get("new_phase") in ("kick_off", "et_first_half", "et_second_half")}

    loose = 0
    flight = 0          # ticks since the live pass was struck
    flight_team = None  # team that struck it
    completed_flight = 0
    goal_side: list[int] = []
    gk_dist: list[float] = []
    gk_offset: list[float] = []
    extents: list[float] = []
    inverted = fwd_deepest = shape_samples = 0
    shot_dists: list[float] = []
    shooters: dict[str, Counter] = {t: Counter() for t in TEAMS}
    passes = clears = tackles = 0
    restarts: Counter = Counter()
    jumps = 0
    in_play_speeds: list[float] = []
    accelerations: list[float] = []      # 3D physics (issue #129) from here on
    old_velocity: dict[str, tuple[float, float]] = {}
    heights = [rec.get("ball_height", 0.0) for rec in ticks]
    headers = saves = beaten = received = 0
    passing_team = None                  # side whose pass nobody has touched yet
    prev: dict | None = None
    prev_ball = None

    for rec in ticks:
        tick = rec["tick"]
        swapped = sum(1 for s in swaps if tick >= s) % 2 == 1
        goal_x = {"team_a": width if swapped else 0.0,
                  "team_b": 0.0 if swapped else width}
        pos = rec["player_positions"]
        ball = rec["ball_position"]
        if rec["ball_possession"] is None:
            loose += 1
            flight += 1
        elif flight_team is not None:
            if rec["ball_possession"] == flight_team:
                completed_flight += flight
            flight_team = None

        restarted = False
        came_on = set()  # slots whose occupant changed: not a teleport
        for act in rec["actions"]:
            details = act.get("details", {})
            kind = act["action"]
            pid = act["player_id"]
            if pid == "system":
                if details.get("substitution"):
                    came_on.add(details["slot"])
                elif any(details.get(k) for k in _RESTART_KEYS):
                    restarted = True
                    restarts[details.get("restart_type", "unknown")] += 1
                continue
            if details.get("goalkeeper_save") in ("success", "blocked"):
                saves += 1
            elif details.get("goalkeeper_save") == "failed":
                beaten += 1
            if act["result"] == "cooldown_blocked":
                continue
            header = bool(details.get("header"))
            headers += header
            if (header or details.get("ball_pickup") == "success"
                    or details.get("goalkeeper_save") == "success"):
                received += passing_team == act["team"]
                passing_team = None
            if kind == "Pass" and act["result"] in ("ok", "power_capped"):
                passes += 1
                passing_team = act["team"]
                flight, flight_team = 1, act["team"]
            elif kind == "Clear" and act["result"] in ("ok", "power_capped"):
                clears += 1
            elif kind == "Tackle":
                tackles += 1
            elif kind == "Shoot" and details.get("result") in ("ok", "power_capped"):
                team = act["team"]
                shooters[team][pid] += 1
                src = pos.get(pid) or prev_ball
                if src is not None:
                    gx = goal_x[_other(team)]
                    shot_dists.append(((src[0] - gx) ** 2 + (src[1] - height / 2) ** 2) ** 0.5)

        for team in TEAMS:
            outfield = {p: xy for p, xy in pos.items()
                        if p.startswith(team) and roles.get(p) != "GK"}
            if not outfield:
                continue
            own_dist = {p: abs(xy[0] - goal_x[team]) for p, xy in outfield.items()}
            by_role = {r: [d for p, d in own_dist.items() if roles.get(p) == r]
                       for r in ("DEF", "MID", "FWD")}
            shape_samples += 1
            extents.append(max(own_dist.values()) - min(own_dist.values()))
            if by_role["DEF"] and by_role["FWD"]:
                if _mean(by_role["DEF"]) > _mean(by_role["FWD"]):
                    inverted += 1
                deepest = min(own_dist, key=lambda p: own_dist[p])
                if roles.get(deepest) == "FWD":
                    fwd_deepest += 1
            ball_dist = abs(ball[0] - goal_x[team])
            # Closer than the 12-yard band nobody can be goal-side of the ball
            # (corners, saves), so those ticks would only add noise.
            if (GOAL_SIDE_MIN_DEPTH < ball_dist < width / 3
                    and rec["ball_possession"] != team and by_role["DEF"]):
                goal_side.append(100.0 * sum(1 for d in by_role["DEF"] if d < ball_dist)
                                 / len(by_role["DEF"]))
            for p, xy in pos.items():
                if p.startswith(team) and roles.get(p) == "GK":
                    gk_dist.append(abs(xy[0] - goal_x[team]))
                    if abs(xy[0] - goal_x[team]) < 8:
                        gk_offset.append(abs(xy[1] - height / 2))

        # After a goal the ball rolls on until the teams are placed for the kick-off.
        placed = (prev is not None
                  and math.dist(prev["ball_position"], (width / 2, height / 2)) > 5.0
                  and math.dist(ball, (width / 2, height / 2)) < 3.0
                  and prev["ball_possession"] is None)

        velocity: dict[str, tuple[float, float]] = {}
        if prev is not None and prev["tick"] == tick - 1 and tick not in kickoffs and not placed:
            for p, xy in pos.items():
                old = prev["player_positions"].get(p)
                if old is None or p in came_on:
                    continue
                speed = ((xy[0] - old[0]) ** 2 + (xy[1] - old[1]) ** 2) ** 0.5 * tick_rate
                if speed > 15.0:
                    jumps += 1
                elif not restarted:
                    in_play_speeds.append(speed)
                    velocity[p] = ((xy[0] - old[0]) * tick_rate, (xy[1] - old[1]) * tick_rate)
                    if p in old_velocity:
                        before = old_velocity[p]
                        accelerations.append(((velocity[p][0] - before[0]) ** 2
                                              + (velocity[p][1] - before[1]) ** 2) ** 0.5 * tick_rate)
        old_velocity = velocity
        prev = rec
        prev_ball = ball

    n = max(1, len(ticks))
    shots = sum(sum(c.values()) for c in shooters.values())
    goals = sum(meta["final_score"].values())
    top_share = {t: (max(c.values()) / sum(c.values()) if sum(c.values()) >= 5 else None)
                 for t, c in shooters.items()}
    return {
        "loose_pct": 100.0 * loose / n,
        # A pass that reaches a team-mate was never really loose.
        "uncontrolled_pct": 100.0 * (loose - completed_flight) / n,
        "defenders_goal_side_pct": _mean(goal_side),
        "inverted_lines_pct": 100.0 * inverted / max(1, shape_samples),
        "fwd_deepest_pct": 100.0 * fwd_deepest / max(1, shape_samples),
        "gk_max_dist": max(gk_dist, default=0.0),
        "gk_mean_dist": _mean(gk_dist),
        "gk_mean_offset_y": _mean(gk_offset),
        "team_length_median": statistics.median(extents) if extents else 0.0,
        "team_length_p95": _percentile(extents, 0.95),
        "shots": shots,
        "passes": passes,
        "clears": clears,
        "tackles": tackles,
        "pass_per_shot": passes / max(1, shots),
        "shot_dist_median": statistics.median(shot_dists) if shot_dists else 0.0,
        "shot_dist_max": max(shot_dists, default=0.0),
        "goals": goals,
        "conversion_pct": 100.0 * goals / max(1, shots),
        "corner_kicks": restarts["corner_kick"],
        "throw_ins": restarts["throw_in"],
        "goal_kicks": restarts["goal_kick"],
        "teleports": jumps,
        "player_speed_p99": _percentile(in_play_speeds, 0.99),
        "player_accel_p99": _percentile(accelerations, 0.99),
        "pass_completion_pct": 100.0 * received / max(1, passes),
        "save_pct": 100.0 * saves / max(1, saves + beaten),
        "headers": headers,
        "ball_airborne_pct": 100.0 * sum(h > 0.3 for h in heights) / n,
        "ball_height_max": max(heights, default=0.0),
        "top_shooter_share_pct": 100.0 * max(
            (s for s in top_share.values() if s is not None), default=0.0),
    }


def load_match(match_dir: Path) -> tuple[dict, list[dict]]:
    meta = json.loads((match_dir / "meta.json").read_text(encoding="utf-8"))
    lines = (match_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
    return meta, [json.loads(line) for line in lines if line.strip()]


def aggregate(results: list[dict]) -> dict:
    """Mean of every metric, except the *_max family which keeps the worst case."""
    if not results:
        return {}
    out = {}
    for key in results[0]:
        values = [r[key] for r in results]
        out[key] = max(values) if key in ("gk_max_dist", "shot_dist_max", "ball_height_max") else _mean(values)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("match_dirs", nargs="+")
    parser.add_argument("--json", action="store_true", help="print machine-readable output")
    args = parser.parse_args()

    results = {}
    for d in args.match_dirs:
        path = Path(d)
        if (path / "meta.json").exists():
            results[path.name] = analyse_match(*load_match(path))
    summary = aggregate(list(results.values()))
    if args.json:
        print(json.dumps({"matches": results, "mean": summary}, indent=2))
        return
    print(f"{len(results)} matches")
    for key, value in summary.items():
        print(f"  {key:26s} {value:8.2f}")


if __name__ == "__main__":
    main()
