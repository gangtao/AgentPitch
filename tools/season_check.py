#!/usr/bin/env python3
"""Does every club play like itself? A simulated season against the real averages.

    python tools/season_check.py                     # one round robin per league
    python tools/season_check.py --rounds 2 --out /tmp/season
    python tools/season_check.py --part 3/10 --out /tmp/part3   # one tenth of the matches
    python tools/season_check.py --join /tmp/parts              # report on all parts

The Premier League clubs of clubs2026/ play each other, and so do the LaLiga
clubs. Each club's averages are compared with its real season so far
(clubs2026/data/season_averages.csv). The real averages are against the whole
league, the simulated ones against the clubs of the set, which are a little
stronger than the league as a whole.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for path in (ROOT, ROOT / "clubs2026", ROOT / "tools"):
    sys.path.insert(0, str(path))

import build  # noqa: E402  (clubs2026/build.py)
import reality_check  # noqa: E402

STATS = ("possession", "shots", "shots_against", "on_target", "on_target_against", "corners",
         "fouls", "offsides", "yellow", "xg", "xg_against", "passes")
# Not every club has these; volumes such as dribbles cannot be compared one to one.
DETAILS = ("pass_completion", "crosses", "inside_box", "blocked", "long_balls", "dribbles", "tackles", "clearances")
LEAGUES = ("premier_league", "laliga")


def real_season() -> dict[str, dict]:
    """club -> real averages per match (missing values are left out)."""
    clubs: dict[str, dict] = {}
    for name in ("season_averages.csv", "season_details.csv"):
        text = (build.HERE / "data" / name).read_text(encoding="utf-8")
        for row in csv.DictReader(line for line in text.splitlines() if not line.startswith("#")):
            club = clubs.setdefault(row.pop("club"), {})
            club.update({k: v if k == "league" else float(v) for k, v in row.items() if v})
    return clubs


def schedule(rounds: int, first_seed: int = 1) -> list[tuple[str, str, int]]:
    """(home, away, seed): every pair of a league meets once per round, home advantage alternating."""
    real = real_season()
    games = []
    for r in range(rounds):
        for league in LEAGUES:
            clubs = [c for c in real if real[c]["league"] == league]
            for i, (a, b) in enumerate(combinations(clubs, 2)):
                games.append((*((a, b) if (i + r) % 2 else (b, a)), first_seed + r))
    return games


def part(jobs: list, share: str | None) -> list:
    """`"3/10"` → every tenth job, starting with the third."""
    if not share:
        return jobs
    number, of = (int(x) for x in share.split("/"))
    if not 1 <= number <= of:
        raise ValueError(f"no part {number} of {of}")
    return jobs[number - 1::of]


def play(job: tuple) -> dict:
    """One match between the latest line-ups. `tweaks`: club -> tactical settings to override."""
    home, away, seed, overrides, minutes, out, tweaks = job
    from src.foundation.config_models import (
        MatchConfig, MatchParams, OutputConfig, PlayerConfig, SimulationConfig, TeamConfig)
    from src.orchestration.tick_engine import TickEngine
    from trusted_strategies import trusted

    teams, codes = {}, {}
    for club, slot in ((home, "team_a"), (away, "team_b")):
        data = build.squad(club)
        players = [PlayerConfig(**p, player_id=f"{slot}_{i}") for i, p in enumerate(data.pop("players"))]
        bench = [PlayerConfig(**p, player_id=f"{slot}_{11 + i}") for i, p in enumerate(data.pop("bench", []))]
        teams[slot] = TeamConfig(**data, players=players, bench=bench)
        codes[slot] = build.strategy(club, **tweaks.get(club, {}))
    with tempfile.TemporaryDirectory(dir=out) as folder:
        config = MatchConfig(
            match=MatchParams(seed=seed, tick_rate=10, duration_minutes=minutes, field_width=100.0,
                              field_height=60.0, match_id=f"{home}-vs-{away}-s{seed}"),
            simulation=SimulationConfig(**overrides), output=OutputConfig(log_dir=folder), **teams)
        with trusted():
            TickEngine().run_match(config, team_codes=codes)
        result = reality_check.measure(next(Path(folder).iterdir()))
    for side in ("home", "away"):
        result[side].pop("distances")
    return {"clubs": {"home": home, "away": away}, "seed": seed, **result}


def averages(games: list[dict]) -> dict[str, dict[str, float]]:
    """club -> simulated averages per match, named like the real ones."""
    per_club: dict[str, list[dict]] = {}
    for g in games:
        for side, other in (("home", "away"), ("away", "home")):
            row = dict(g[side])
            row.update({f"{k}_against": g[other][k] for k in ("shots", "on_target", "xg", "goals")})
            per_club.setdefault(g["clubs"][side], []).append(row)
    return {club: {k: statistics.mean(r[k] for r in rows) for k in rows[0] if k != "players"} for club, rows in per_club.items()}


# Real values: headed goals and goals per shot on target from the 22 fixtures of real_matches.json;
# corners from Opta (theanalyst.com), 13.9-18% of all goals and 3.0-4.1% of corners in recent Premier League seasons.
REAL_GOALS = {"headed goals %": 17.8, "goals after corners %": 16.0, "goals per 100 corners": 3.5,
              "goals per 100 shots on target": 32.6}


# Bradley et al. 2010 (minutes, speeds), PMC8919887 (line). Real players rest while the ball is dead,
# which takes 40% of a real match and 13% of a simulated one: in play they cover about 140 m a minute.
REAL_MOVEMENT = {"metres_per_minute": ("metres per minute", 115.0), "walking": ("standing or walking %", 65.0),
                 "high_speed": ("faster than 5.5 m/s %", 2.6), "line_height": ("last defender to goal line", 37.0)}


# 13,615 in the 380 matches of the Premier League 2025/26 (Opta, premierleague.com/news/4729254). A simulated
# match has about 0.6 times the real number of passes, so about 0.6 times the throw-ins is as real.
REAL_THROW_INS = 35.8


def _throw_ins(games: list[dict]) -> str:
    total = sum(g[s]["throw_ins"] for g in games for s in ("home", "away"))
    return f"{'throw-ins per match':30s}{REAL_THROW_INS:8.1f}{total / len(games):8.1f}"


def _movement(games: list[dict]) -> list[str]:
    sides = [g[s] for g in games for s in ("home", "away") if "walking" in g[s]]
    return [f"{name:30s}{real:8.1f}{statistics.mean(s[key] for s in sides):8.1f}"
            for key, (name, real) in REAL_MOVEMENT.items()] if sides else []


def _goals(games: list[dict]) -> list[str]:
    """How the goals come about, over all matches."""
    total = {k: sum(g[s].get(k, 0) for g in games for s in ("home", "away"))
             for k in ("goals", "header_goals", "corner_goals", "corners", "on_target")}
    share = lambda a, b: 100.0 * total[a] / max(1, total[b])  # noqa: E731
    sim = (share("header_goals", "goals"), share("corner_goals", "goals"),
           share("corner_goals", "corners"), share("goals", "on_target"))
    return ["", f"{'goals per club and match':30s}{'':8s}{total['goals'] / (2 * len(games)):8.2f}",
            *(f"{name:30s}{real:8.1f}{value:8.1f}" for (name, real), value in zip(REAL_GOALS.items(), sim, strict=True))]


def _stars(games: list[dict]) -> list[str]:
    """Do the influential players stand out as they do in reality? Per 90 minutes, real / simulated."""
    text = (build.HERE / "data/stars.csv").read_text(encoding="utf-8")
    rows = list(csv.DictReader(line for line in text.splitlines() if not line.startswith("#")))
    seen: dict[tuple[str, str], dict[str, float]] = {}
    goals: dict[str, int] = {}
    for g in games:
        for side in ("home", "away"):
            club = g["clubs"][side]
            goals[club] = goals.get(club, 0) + g[side]["goals"]
            for name, stats in g[side].get("players", {}).items():
                total = seen.setdefault((club, name), dict.fromkeys(stats, 0.0))
                for key, value in stats.items():
                    total[key] += value
    if not seen:
        return []
    keys = ("shots", "dribbles", "key_passes")
    lines, pairs = [], {k: [] for k in (*keys, "goal_share")}
    for r in rows:
        sim = seen.get((r["club"], r["player"]))
        if not sim or sim["played"] < 0.9:
            continue
        values = {k: sim[k] / sim["played"] for k in keys}
        values["goal_share"] = 100.0 * sim["goals"] / max(1, goals[r["club"]])
        for k, v in values.items():
            if r[k]:
                pairs[k].append((float(r[k]), v))
        lines.append(f"{r['club']:16s}{r['player']:18s}" + "".join(
            f"{(r[k] or '-') + '/' + format(v, '.1f'):>14s}" for k, v in values.items()))
    head = [f"{'influential players':34s}" + "".join(f"{k:>14s}" for k in pairs)]
    for name, pick in (("real", 0), ("simulated", 1)):
        head.append(f"{name:34s}" + "".join(f"{statistics.mean(p[pick] for p in v):14.2f}" if v else f"{'-':>14s}"
                                            for v in pairs.values()))
    head.append(f"{'correlation':34s}" + "".join(
        f"{reality_check._corr([a for a, _ in v], [b for _, b in v]):14.2f}" for v in pairs.values()))
    return ["", *head, "", *lines]


def report(games: list[dict]) -> str:
    real, sim = real_season(), averages(games)
    clubs = [c for c in real if c in sim]
    lines = [f"{len(games)} simulated matches, {len(clubs)} clubs", "",
             f"{'per club and match':20s}{'real':>8s}{'sim':>8s}{'sim/real':>10s}{'spread r/s':>14s}{'correlation':>13s}"]
    for key in STATS + DETAILS:
        pairs = [(real[c][key], sim[c][key]) for c in clubs if key in real[c] and key in sim[c]]
        if not pairs:
            continue
        r, s = [p[0] for p in pairs], [p[1] for p in pairs]
        lines.append(f"{key:20s}{statistics.mean(r):8.2f}{statistics.mean(s):8.2f}"
                     f"{statistics.mean(s) / statistics.mean(r):10.2f}"
                     f"{statistics.pstdev(r):8.2f}/{statistics.pstdev(s):<5.2f}{reality_check._corr(r, s):13.2f}")
    lines += _goals(games) + [_throw_ins(games)] + _movement(games)
    lines += ["", f"{'real/sim':18s}" + "".join(f"{k:>14s}" for k in
              ("possession", "shots", "against", "corners", "fouls", "offsides", "completion", "in box", "goals sim"))]
    for c in sorted(clubs, key=lambda c: (real[c]["league"], -real[c]["possession"])):
        cells = [f"{real[c][k]:.1f}/{sim[c][k]:.1f}" if k in real[c] and k in sim[c] else "-" for k in
                 ("possession", "shots", "shots_against", "corners", "fouls", "offsides", "pass_completion", "inside_box")]
        lines.append(f"{c:18s}" + "".join(f"{x:>14s}" for x in cells)
                     + f"{sim[c]['goals']:9.1f}-{sim[c]['goals_against']:.1f}")
    lines += _stars(games)
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rounds", type=int, default=1, help="round robins per league (91 matches each)")
    parser.add_argument("--first-seed", type=int, default=1)
    parser.add_argument("--minutes", type=int, default=18)
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="override a simulation setting")
    parser.add_argument("--out", help="write report.txt and games.json to this directory")
    parser.add_argument("--jobs", type=int, default=os.cpu_count())
    parser.add_argument("--part", metavar="N/OF", help="play only this share of the matches")
    parser.add_argument("--join", metavar="DIR", help="play nothing, report on the games.json files below DIR")
    args = parser.parse_args()

    import yaml
    overrides = {k: yaml.safe_load(v) for k, v in (kv.split("=", 1) for kv in args.set)}
    if args.join:
        games = [g for f in sorted(Path(args.join).rglob("games.json"))
                 for g in json.loads(f.read_text(encoding="utf-8"))]
    else:
        with tempfile.TemporaryDirectory() as tmp:
            jobs = part([(h, a, seed, overrides, args.minutes, tmp, {})
                         for h, a, seed in schedule(args.rounds, args.first_seed)], args.part)
            with ProcessPoolExecutor(args.jobs, initializer=reality_check._quiet) as pool:
                games = list(pool.map(play, jobs))
    text = report(games)
    print(text)
    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "report.txt").write_text(text + "\n", encoding="utf-8")
        (out / "games.json").write_text(json.dumps(games), encoding="utf-8")


if __name__ == "__main__":
    main()
