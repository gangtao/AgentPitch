#!/usr/bin/env python3
"""Replay real fixtures with their real line-ups and compare with what happened.

    python tools/reality_check.py --seeds 4                  # all 22 fixtures
    python tools/reality_check.py --only barcelona --seeds 8
    python tools/reality_check.py --set save_physics_scale=1.1 --out /tmp/try

A simulated match packs a real one into a few minutes, so counts such as passes
or throw-ins cannot be compared one to one. The report therefore compares goals
and shots per match, and everything else as a ratio (per shot, per goal). Eighteen
minutes give about as many goals and shots as a real match.
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import os
import statistics
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
for path in (ROOT, ROOT / "clubs2026", ROOT / "tools"):
    sys.path.insert(0, str(path))

import build  # noqa: E402  (clubs2026/build.py)
from src.api.http_server.match_stats import compute_match_stats  # noqa: E402

AFTER_CORNER = 100   # ticks (10 s) in which a goal still belongs to a corner
SIDES = (("home", "team_a"), ("away", "team_b"))


def _team(match: dict, side: str, slot: str):
    from src.foundation.config_models import PlayerConfig, TeamConfig
    data = build.squad(match[side], match["lineups"][side], match["subs_on"][side])
    players = [PlayerConfig(**p, player_id=f"{slot}_{i}") for i, p in enumerate(data.pop("players"))]
    bench = [PlayerConfig(**p, player_id=f"{slot}_{11 + i}") for i, p in enumerate(data.pop("bench", []))]
    return TeamConfig(**data, players=players, bench=bench)


def _quiet() -> None:
    """Workers would otherwise print the engine's log of every match."""
    logging.disable(logging.CRITICAL)
    sys.stderr = open(os.devnull, "w")


def simulate(job: tuple) -> dict:
    """Play one fixture with one seed and return its statistics per side."""
    match, seed, overrides, out, minutes = job
    from src.foundation.config_models import MatchConfig, MatchParams, OutputConfig, SimulationConfig
    from src.orchestration.tick_engine import TickEngine
    from trusted_strategies import trusted

    match_id = f"{match['home']}-vs-{match['away']}-{match['date'][5:]}-s{seed}"
    config = MatchConfig(
        match=MatchParams(seed=seed, tick_rate=10, duration_minutes=minutes, field_width=100.0,
                          field_height=60.0, match_id=match_id),
        simulation=SimulationConfig(**overrides), output=OutputConfig(log_dir=out),
        team_a=_team(match, "home", "team_a"), team_b=_team(match, "away", "team_b"))
    with trusted():
        TickEngine().run_match(config, team_codes={slot: build.strategy(match[side]) for side, slot in SIDES})
    folder = next(p for p in Path(out).iterdir() if p.name.endswith(match_id))
    return {"id": match["id"], "seed": seed, **measure(folder)}


def _in_box(spot: list, width: float, height: float) -> bool:
    return min(spot[0], width - spot[0]) < 16.5 and abs(spot[1] - height / 2.0) < 20.2


def _is_cross(start: list, target: list, width: float, height: float) -> bool:
    """From out wide in the last quarter of the pitch into the box in front of the goal."""
    same_end = (start[0] < width / 2.0) == (target[0] < width / 2.0)
    return (same_end and min(start[0], width - start[0]) < 25.0 and abs(start[1] - height / 2.0) > 12.0
            and _in_box(target, width, height) and abs(target[1] - height / 2.0) < 12.0)


def pass_completion(ticks: list[dict]) -> dict[str, float]:
    """Percentage of passes per team whose next touch is a team-mate's."""
    played, completed = dict.fromkeys(("team_a", "team_b"), 0), dict.fromkeys(("team_a", "team_b"), 0)
    flying = None
    for tick in ticks:
        for act in tick["actions"]:
            details, team = act["details"], act.get("team")
            kicked = act["action"] in ("Pass", "Shoot", "Clear") and act["result"] in ("ok", "power_capped")
            touched = (kicked or details.get("ball_pickup") == "success" or details.get("dribble_result")
                       or details.get("goalkeeper_save") in ("success", "blocked"))
            if flying and (touched or details.get("restart_type")):
                completed[flying] += team == flying and not details.get("restart_type")
                flying = None
            if kicked and act["action"] == "Pass" and team in played:
                played[team] += 1
                flying = team
    return {team: 100.0 * completed[team] / max(1, played[team]) for team in played}


def players(ticks: list[dict], meta: dict) -> dict[str, dict[str, dict[str, float]]]:
    """Per team and player name: share of the match played, shots, goals, completed dribbles, key passes, passes."""
    names = {p["player_id"]: p["name"] for team in meta["teams"].values() for p in team["roster"]}
    on = dict(names)                                       # slot -> who plays there now
    out: dict[str, dict] = {"team_a": {}, "team_b": {}}
    feeder: tuple | None = None                            # who played the last pass, for which team
    empty = {"played": 0.0, "shots": 0, "goals": 0, "dribbles": 0, "key_passes": 0, "passes": 0}

    def row(team: str, slot: str) -> dict:
        return out[team].setdefault(on.get(slot, slot), dict(empty))

    for i, tick in enumerate(ticks):
        for act in tick["actions"]:
            details, team, slot = act["details"], act.get("team"), act["player_id"]
            if details.get("substitution"):
                on[details["slot"]] = names.get(details["player_on"], details["player_on"])
            if details.get("goal_scored") in out and details.get("scored_by"):
                row(details["goal_scored"], details["scored_by"])["goals"] += 1
            if team not in out or slot == "system":
                continue
            kicked = act["result"] in ("ok", "power_capped")
            if act["action"] == "Shoot" and kicked:
                row(team, slot)["shots"] += 1
                if feeder and feeder[0] == team and feeder[1] != slot:
                    row(team, feeder[1])["key_passes"] += 1
            if act["action"] == "Pass" and kicked:
                row(team, slot)["passes"] += 1
                feeder = (team, slot)
            elif act["action"] in ("Shoot", "Clear") and kicked or feeder and feeder[0] != team and (
                    details.get("ball_pickup") == "success" or details.get("dribble_result")):
                feeder = None
            row(team, slot)["dribbles"] += details.get("dribble_result") == "success"
        if i % 10 == 0:
            for slot in tick["player_positions"]:
                row(slot[:6], slot)["played"] += 10.0 / len(ticks)
    return out


def movement(ticks: list[dict], width: float) -> dict[str, dict[str, float]]:
    """How the outfield players of each team run, and how high the last of them stands."""
    out = {}
    for team in ("team_a", "team_b"):
        far = steps = slow = fast = depth = 0.0
        for before, now in zip(ticks, ticks[1:]):
            if now["tick"] - before["tick"] != 1:
                continue
            spots = {p: xy for p, xy in now["player_positions"].items()
                     if p.startswith(team) and not p.endswith("_0")}
            for p, (x, y) in spots.items():
                old = before["player_positions"].get(p)
                metres = math.dist(old, (x, y)) if old else 99.0
                if metres > 1.15:
                    continue                              # a restart puts him somewhere else
                steps += 1
                far += metres
                slow += metres < 0.2
                fast += metres > 0.55
            goal = now["player_positions"].get(f"{team}_0", (0.0, 0.0))[0] < width / 2.0
            xs = [x if goal else width - x for x, _ in spots.values()]
            depth += min(xs, default=0.0)
        out[team] = {"metres_per_minute": 600.0 * far / max(1.0, steps), "walking": 100.0 * slow / max(1.0, steps),
                     "high_speed": 100.0 * fast / max(1.0, steps), "line_height": depth / max(1, len(ticks))}
    return out


def measure(folder: Path) -> dict:
    """Per-side statistics of a recorded match, named like the real data."""
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    ticks = [json.loads(x) for x in (folder / "events.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    teams = compute_match_stats(ticks, meta)["teams"]
    extra = {slot: {"blocked": 0, "header_goals": 0, "distances": [], "headed_shots": 0,
                    "inside_box": 0, "crosses": 0, "long_balls": 0, "corner_goals": 0} for _, slot in SIDES}
    last_shot: dict[str, dict] = {}
    width, height = meta["field_width"], meta["field_height"]
    before: dict[str, list] = {}
    corner = {"team": None, "tick": 0}
    for tick in ticks:
        for act in tick["actions"]:
            details = act["details"]
            start, target = before.get(act["player_id"]), details.get("landing_pos")
            if act["action"] in ("Pass", "Shoot") and act["result"] in ("ok", "power_capped") and start:
                if act["action"] == "Shoot":
                    extra[act["team"]]["inside_box"] += _in_box(start, width, height)
                elif target:
                    extra[act["team"]]["crosses"] += _is_cross(start, target, width, height)
                    extra[act["team"]]["long_balls"] += math.dist(start, target) >= 32.0
            if act["action"] == "Shoot" and act["team"] in extra:
                last_shot[act["team"]] = details
                extra[act["team"]]["headed_shots"] += bool(details.get("header"))
                if details.get("shot_distance"):
                    extra[act["team"]]["distances"].append(details["shot_distance"])
            if details.get("shot_deflection") and details.get("deflected_kick") == "Shoot":
                extra["team_b" if act["team"] == "team_a" else "team_a"]["blocked"] += 1
            if details.get("restart_type") == "corner_kick":
                corner = {"team": details.get("restart_team"), "tick": tick["tick"]}
            scorer = details.get("goal_scored")
            if scorer in extra and not details.get("foul"):
                extra[scorer]["header_goals"] += bool(last_shot.get(scorer, {}).get("header"))
                extra[scorer]["corner_goals"] += (corner["team"] == scorer
                                                  and tick["tick"] - corner["tick"] <= AFTER_CORNER)
        before = tick["player_positions"]
    result, completion, runs = {}, pass_completion(ticks), movement(ticks, width)
    people = players(ticks, meta)
    for side, slot in SIDES:
        t = teams[slot]
        result[side] = {
            "possession": t["possession_pct"], "goals": meta["final_score"][slot],
            "shots": t["shots"], "on_target": t["shots_on_target"],
            "corners": t["oob_corners"], "fouls": t["fouls"], "offsides": t["offsides"],
            "yellow": t["yellow_cards"], "red": t["red_cards"], "goal_kicks": t["oob_goal_kicks"],
            "throw_ins": t["oob_throw_ins"], "penalty_goals": t["penalties_scored"],
            "penalties": t["penalties_awarded"], "xg": t["xg"], "passes": t["passes_attempted"],
            "failures": t["callback_failures"], "tackles": t["tackles_attempted"],
            "pass_completion": completion[slot], "clearances": t["clearances"], "dribbles": t["dribbles_attempted"], **runs[slot], **extra[slot], "players": people[slot]}
    return result


def real_sides(match: dict) -> dict:
    out = {}
    for i, (side, _) in enumerate(SIDES):
        goals = [g for g in match["goals"] if g["team"] == side]
        out[side] = {**match["stats"][side], "goals": match["score"][i],
                     "header_goals": sum(g["method"] == "header" for g in goals),
                     "penalty_goals": sum(g["method"] == "penalty" for g in goals)}
    return out


def _corr(xs: list[float], ys: list[float]) -> float:
    if len(xs) < 3 or statistics.pstdev(xs) == 0 or statistics.pstdev(ys) == 0:
        return float("nan")
    return statistics.correlation(xs, ys)


def _sign(x: float) -> int:
    return (x > 0) - (x < 0)


def league(rows: list[dict]) -> dict[str, float]:
    """Averages over matches: absolute goals and shots, everything else as a ratio."""
    sides = [r[s] for r in rows for s in ("home", "away")]
    total = lambda key: sum(s.get(key, 0) for s in sides)  # noqa: E731
    per = lambda a, b: total(a) / max(1e-9, total(b))  # noqa: E731
    gaps = [abs(r["home"]["goals"] - r["away"]["goals"]) for r in rows]
    return {
        "goals per match": total("goals") / len(rows),
        "shots per match": total("shots") / len(rows),
        "shots on target %": 100 * per("on_target", "shots"),
        "shots blocked %": 100 * per("blocked", "shots"),
        "goals per shot %": 100 * per("goals", "shots"),
        "goals per shot on target %": 100 * per("goals", "on_target"),
        "headed goals %": 100 * per("header_goals", "goals"),
        "penalty goals %": 100 * per("penalty_goals", "goals"),
        "corners per shot": per("corners", "shots"),
        "offsides per shot": per("offsides", "shots"),
        "fouls per shot": per("fouls", "shots"),
        "yellow cards per foul": per("yellow", "fouls"),
        "throw-ins per shot": per("throw_ins", "shots"),
        "goal kicks per shot": per("goal_kicks", "shots"),
        "possession gap": statistics.mean(abs(r["home"]["possession"] - 50) * 2 for r in rows),
        "goal difference": statistics.mean(gaps),
        "draws %": 100 * sum(g == 0 for g in gaps) / len(rows),
        "wins by 3+ %": 100 * sum(g >= 3 for g in gaps) / len(rows),
        "home goal share %": 100 * sum(r["home"]["goals"] for r in rows) / max(1, total("goals")),
    }


def fixtures(matches: list[dict], sims: list[dict]) -> tuple[list[dict], dict[str, float]]:
    """How well each fixture's own story is reproduced."""
    rows, shares, hits, brier = [], [], [], []
    for m in matches:
        runs = [s for s in sims if s["id"] == m["id"]]
        if not runs:
            continue
        gd = [r["home"]["goals"] - r["away"]["goals"] for r in runs]
        real_gd = m["score"][0] - m["score"][1]
        prob = {k: sum(_sign(g) == k for g in gd) / len(gd) for k in (1, 0, -1)}
        mean = lambda side, key: statistics.mean(r[side][key] for r in runs)  # noqa: E731
        rows.append({
            "fixture": f"{m['home']} - {m['away']}", "real": f"{m['score'][0]}-{m['score'][1]}",
            "goals": (mean("home", "goals"), mean("away", "goals")),
            "possession": (m["stats"]["home"]["possession"], mean("home", "possession")),
            "shots": (m["stats"]["home"]["shots"], m["stats"]["away"]["shots"], mean("home", "shots"), mean("away", "shots")),
            "prob": prob, "real_gd": real_gd, "sim_gd": statistics.mean(gd)})
        shares.append((m["stats"]["home"]["shots"] / (m["stats"]["home"]["shots"] + m["stats"]["away"]["shots"]),
                       mean("home", "shots") / max(1e-9, mean("home", "shots") + mean("away", "shots"))))
        hits.append(prob[_sign(real_gd)])
        brier.append(sum((prob[k] - (k == _sign(real_gd))) ** 2 for k in prob))
    return rows, {
        "possession correlation": _corr([r["possession"][0] for r in rows], [r["possession"][1] for r in rows]),
        "possession error": statistics.mean(abs(r["possession"][0] - r["possession"][1]) for r in rows),
        "shot share correlation": _corr([a for a, _ in shares], [b for _, b in shares]),
        "goal difference correlation": _corr([r["real_gd"] for r in rows], [r["sim_gd"] for r in rows]),
        "chance given to the real result %": 100 * statistics.mean(hits),
        "Brier score (0.67 = guessing)": statistics.mean(brier),
    }


def report(matches: list[dict], sims: list[dict]) -> str:
    real, sim = league([real_sides(m) for m in matches]), league(sims)
    lines = [f"{len(matches)} fixtures, {len(sims)} simulated matches", "",
             f"{'':30s}{'real':>9s}{'sim':>9s}{'sim/real':>10s}"]
    for key, value in real.items():
        ratio = sim[key] / value if value else math.nan
        lines.append(f"{key:30s}{value:9.2f}{sim[key]:9.2f}{ratio:10.2f}")
    rows, summary = fixtures(matches, sims)
    lines += [""] + [f"{k:36s}{v:8.2f}" for k, v in summary.items()]
    lines += ["", f"{'fixture':34s}{'real':>6s}{'sim avg':>10s}{'poss real/sim':>15s}{'shots real':>12s}{'shots sim':>12s}{'W/D/L sim':>13s}"]
    for r in rows:
        lines.append(f"{r['fixture']:34s}{r['real']:>6s}{r['goals'][0]:6.1f}-{r['goals'][1]:.1f}"
                     f"{r['possession'][0]:9d}/{r['possession'][1]:<5.0f}{r['shots'][0]:8d}-{r['shots'][1]:<3d}"
                     f"{r['shots'][2]:8.1f}-{r['shots'][3]:<4.1f}"
                     + "  " + "/".join(f"{100 * r['prob'][k]:.0f}" for k in (1, 0, -1)))
    extra = [s[side] for s in sims for side in ("home", "away")]
    dist = [d for s in extra for d in s["distances"]]
    lines += ["", f"sim only: shot distance median {statistics.median(dist or [0.0]):.1f}, passes per match "
              f"{sum(s['passes'] for s in extra) / len(sims):.0f}, tackles {sum(s['tackles'] for s in extra) / len(sims):.0f}, "
              f"xG per match {sum(s['xg'] for s in extra) / len(sims):.2f}, strategy failures {sum(s['failures'] for s in extra)}"]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seeds", type=int, default=2, help="matches per fixture (default 2)")
    parser.add_argument("--first-seed", type=int, default=1)
    parser.add_argument("--only", help="fixtures of this club only")
    parser.add_argument("--minutes", type=int, default=18, help="length of a match (default 18)")
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="override a simulation setting")
    parser.add_argument("--out", help="keep the recorded matches in this directory")
    parser.add_argument("--jobs", type=int, default=os.cpu_count())
    args = parser.parse_args()

    overrides = {k: yaml.safe_load(v) for k, v in (kv.split("=", 1) for kv in args.set)}
    matches = [m for m in build.real_matches() if not args.only or args.only in (m["home"], m["away"])]
    with tempfile.TemporaryDirectory() as tmp:
        out = args.out or tmp
        Path(out).mkdir(parents=True, exist_ok=True)
        jobs = [(m, seed, overrides, out, args.minutes)
                for seed in range(args.first_seed, args.first_seed + args.seeds) for m in matches]
        with ProcessPoolExecutor(args.jobs, initializer=_quiet) as pool:
            sims = list(pool.map(simulate, jobs))
        text = report(matches, sims)
        print(text)
        if args.out:
            (Path(out) / "report.txt").write_text(text + "\n", encoding="utf-8")
            (Path(out) / "sims.json").write_text(json.dumps(sims), encoding="utf-8")


if __name__ == "__main__":
    main()
