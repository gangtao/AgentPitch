#!/usr/bin/env python3
"""Find tactical settings with which every club plays like its real self.

    python tools/calibrate_clubs.py play --rounds 3 --out /tmp/cal   # hours of CPU time
    python tools/calibrate_clubs.py fit --out /tmp/cal               # prints new settings

`play` simulates round robins in which the settings of all clubs in
clubs2026/data/tactics.yaml are shifted at random. `fit` estimates from those
matches how each setting changes a team's statistics and those of its
opponent, and then looks for the settings that bring each club closest to its
real season averages. The current settings act as a prior: they come from
reports on how the clubs play, so a setting only moves when the statistics
clearly ask for it. Needs numpy.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for path in (ROOT, ROOT / "clubs2026", ROOT / "tools"):
    sys.path.insert(0, str(path))

import build  # noqa: E402  (clubs2026/build.py)
import reality_check  # noqa: E402
import season_check  # noqa: E402

SETTINGS = ("press", "line", "keep", "direct", "overlap", "cross", "commit", "behind", "mark", "shoot", "long")
HIGHEST = {"keep": 1.3, "long": 1.3}   # every other setting ends at 1
# Statistics to match, with their weight.
TARGETS = {"possession": 2.0, "shots": 1.0, "shots_against": 1.0, "on_target": 0.5, "corners": 0.5, "offsides": 0.3}
SPREAD = 0.3          # largest random shift of a setting
PRIOR = 0.5           # how strongly the current settings hold (1 = as much as a statistic)
# Largest change of a setting in one fit. How much a club values the ball follows
# from its possession; everything else is known from reports for clubs with a `style`.
REACH = {"guessed": dict.fromkeys(SETTINGS, 0.35) | {"keep": 0.4, "direct": 0.4},
         "known": dict.fromkeys(SETTINGS, 0.2) | {"keep": 0.4, "line": 0.08, "behind": 0.25}}
SIGNIFICANT = 2.0     # effects below this many standard errors are ignored


def encode(tactics: dict) -> list[float]:
    """Settings as numbers of similar size; `shoot` works as a ratio."""
    return [math.log(tactics[k] / 0.03) / 1.5 if k == "shoot" else tactics[k] for k in SETTINGS]


def decode(values: list[float]) -> dict[str, float]:
    return {k: round(0.03 * math.exp(1.5 * v), 4) if k == "shoot" else round(v, 2)
            for k, v in zip(SETTINGS, values, strict=True)}


def shifted(club: str, rng: random.Random) -> dict[str, float]:
    base = encode(build.tactics()[club])
    return decode([v + rng.uniform(-SPREAD, SPREAD) if k == "shoot" else
                   min(HIGHEST.get(k, 1.0), max(0.0, v + rng.uniform(-SPREAD, SPREAD))) for k, v in zip(SETTINGS, base, strict=True)])


def play(args: argparse.Namespace) -> None:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.first_seed)
    with tempfile.TemporaryDirectory() as tmp:
        jobs = []
        for home, away, seed in season_check.schedule(args.rounds, args.first_seed):
            tweaks = {home: shifted(home, rng), away: shifted(away, rng)}
            jobs.append((home, away, seed, {}, args.minutes, tmp, tweaks))
        jobs = season_check.part(jobs, args.part)
        log_file = out / "games.jsonl"
        done = len(log_file.read_text(encoding="utf-8").splitlines()) if log_file.exists() else 0
        jobs = jobs[done:]                          # carry on after an interruption
        with ProcessPoolExecutor(args.jobs, initializer=reality_check._quiet) as pool, \
                log_file.open("a", encoding="utf-8") as log:
            for job, game in zip(jobs, pool.map(season_check.play, jobs), strict=True):
                log.write(json.dumps({**game, "tweaks": job[6]}) + "\n")
                log.flush()


def fit(args: argparse.Namespace) -> str:
    import numpy as np

    games = [json.loads(line) for line in (Path(args.out) / "games.jsonl").read_text(encoding="utf-8").splitlines()]
    clubs = sorted({c for g in games for c in g["clubs"].values()})
    base = {c: np.array(encode(build.tactics()[c])) for c in clubs}
    real, n, k = season_check.real_season(), len(clubs), len(SETTINGS)
    rows, stats = [], []
    for g in games:
        for side, other in (("home", "away"), ("away", "home")):
            me, rival = g["clubs"][side], g["clubs"][other]
            row = np.zeros(2 * n + 2 * k)
            row[clubs.index(me)] = row[n + clubs.index(rival)] = 1.0
            row[2 * n:2 * n + k] = np.array(encode(g["tweaks"][me])) - base[me]
            row[2 * n + k:] = np.array(encode(g["tweaks"][rival])) - base[rival]
            rows.append(row)
            stats.append([g[side][s] if not s.endswith("_against") else g[other][s[:-8]] for s in TARGETS])
    design, seen = np.array(rows), np.array(stats, float)
    mean, spread = seen.mean(0), seen.std(0)
    # Ridge regression: club effects and settings shrink towards "no effect".
    ridge = np.diag([3.0] * (2 * n) + [1.0] * (2 * k))
    inverse = np.linalg.inv(design.T @ design + ridge)
    weights = inverse @ design.T @ ((seen - mean) / spread) * spread
    noise = (seen - mean - design @ weights).std(0)
    error = np.sqrt(np.diag(inverse))[:, None] * noise
    own = weights[2 * n:2 * n + k]
    own = np.where(np.abs(own) >= SIGNIFICANT * error[2 * n:2 * n + k], own, 0.0)
    lines = [f"{len(games)} matches", "", "effect of +0.3 on a team's own statistics (per match), 0 = not significant:",
             f"{'':10s}" + "".join(f"{s:>15s}" for s in TARGETS)]
    lines += [f"{name:10s}" + "".join(f"{0.3 * v:15.2f}" for v in own[i]) for i, name in enumerate(SETTINGS)]

    names = list(TARGETS)
    wanted = np.array([[real[c][s] for s in names] for c in clubs])
    # Compare clubs with each other: the level of the whole league is the engine's business.
    ratio = mean / wanted.mean(0)
    ratio[names.index("possession")] = 1.0
    goal = mean + (wanted - wanted.mean(0)) * ratio
    scale = (wanted.std(0) * ratio) / np.array([TARGETS[s] for s in names])
    lines += ["", "suggested settings (now -> new):"]
    result = {}
    for i, c in enumerate(clubs):
        now = mean + weights[i]
        a = np.vstack([(own / scale).T, np.eye(k) * PRIOR / 0.3])
        b = np.concatenate([(goal[i] - now) / scale, np.zeros(k)])
        known = "known" if build.tactics()[c].get("style") else "guessed"
        reach = np.array([REACH[known][s] for s in SETTINGS])
        low = np.maximum(-reach, np.array([-1.5 if s == "shoot" else 0.0 for s in SETTINGS]) - base[c])
        high = np.minimum(reach, np.array([HIGHEST.get(s, 1.0) for s in SETTINGS]) - base[c])
        x = np.zeros(k)
        for _ in range(4000):                       # projected gradient descent on a small convex problem
            x = np.clip(x - 0.5 / np.linalg.norm(a, 2) ** 2 * (a.T @ (a @ x - b)), low, high)
        new, old = decode(list(base[c] + x)), decode(list(base[c]))
        result[c] = new
        after = now + own.T @ x
        lines.append(f"{c:16s}" + " ".join(f"{s} {old[s]:g}->{new[s]:g}" for s in SETTINGS))
        lines.append(" " * 16 + " ".join(f"{s} {now[j]:.1f}->{after[j]:.1f} (goal {goal[i][j]:.1f})"
                                         for j, s in enumerate(names)))
    (Path(args.out) / "suggested.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("play", "fit"))
    parser.add_argument("--rounds", type=int, default=3, help="round robins per league (91 matches each)")
    parser.add_argument("--first-seed", type=int, default=1000)
    parser.add_argument("--minutes", type=int, default=14)
    parser.add_argument("--out", required=True)
    parser.add_argument("--jobs", type=int, default=os.cpu_count())
    parser.add_argument("--part", metavar="N/OF", help="play only this share of the matches")
    args = parser.parse_args()
    if args.command == "play":
        play(args)
    else:
        print(fit(args))


if __name__ == "__main__":
    main()
