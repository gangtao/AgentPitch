"""Does every ability of a player show in a match?

    python tools/ability_check.py                     # all abilities, 8 matches each
    python tools/ability_check.py speed vision -n 16  # some of them, more matches
    python tools/ability_check.py speed --all         # everything that was measured

Two squads play each other with the same tactic. All players of one have 18 in one
ability, those of the other 8, nothing else differs; they change sides after half
of the matches. PROMISES says what the better side must do more (>) or less (<) of.
An ability that changes nothing has no place in the team editor. Goalkeeping is not
here: a keeper faces too few shots in a match, so it is tested shot by shot in
tests/integration/action_resolution_engine/test_saves.py. So is how well a man
shoots: a good shooter also tries the harder ones, and that hides it in a match.
"""
from __future__ import annotations

import argparse
import logging
import math
import statistics as st
import sys
import tempfile
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from tactic_check import H, W, _far, squad  # noqa: E402

HIGH, LOW = 18, 8
MENTAL = ("vision", "decisions", "composure", "anticipation", "off_ball", "positioning", "flair", "teamwork", "temperament")
# ability → measures of which at least the first must differ, and in which direction
PROMISES = {
    "speed": (("sprint_speed", ">"), ("shots", ">")),
    "skill": (("shots", ">"),),
    "strength": (("knocked_over", "<"),),
    "dribbling": (("take_ons_won", ">"),),
    "stamina": (("sprint_speed", ">"),),
    "passing": (("shots", ">"), ("completion", ">")),
    "shooting": (("shots", ">"),),
    "offensive": (("fouls", ">"),),
    "discipline": (("take_ons", "<"),),       # both sides are told to dribble less, see WISH
    "teamwork": (("take_ons", "<"),),
    "temperament": (("fouls", "<"),),
    "height_cm": (("headers", ">"),),
    "jumping": (("headers", ">"),),
    "heading": (("xg", ">"),),       # how often he gets to it is a matter of height and jump
    "vision": (("behind_line", ">"), ("shots", ">")),
    "decisions": (("shots", ">"),),
    "composure": (("completion_pressed", ">"),),
    "anticipation": (("intercepted", ">"),),
    "off_ball": (("free", ">"), ("behind_line", ">")),       # not the number of runs: a man who is free has no need to run
    "positioning": (("take_ons_won", ">"),),
    "flair": (("take_ons_won", ">"),),
}

# Discipline shows only where the coach asks for something.
WISH = {"discipline": "\nteam: {dribbling: less}"}


def players(ability: str, level: int) -> list[dict]:
    """An ordinary squad in which one ability has this level."""
    found = []
    for man in squad():
        man = {**man, **dict.fromkeys(MENTAL, 13)}
        if ability == "height_cm":
            man["height_cm"] = 182 + round((level - 13) * 2.4)
        else:
            man[ability] = level
        found.append(man)
    return found


def play(job: tuple) -> dict[str, dict]:
    """One match of the better squad against the other: measures of both sides."""
    ability, seed, minutes, swap = job
    from trusted_strategies import trusted

    from src.foundation.config_models import MatchConfig, MatchParams, OutputConfig, PlayerConfig, SimulationConfig, TeamConfig
    from src.match_recording import read_ticks
    from src.orchestration.tick_engine import TickEngine
    from src.tactic import compile_tactic

    levels = (LOW, HIGH) if swap else (HIGH, LOW)
    teams = {}
    for (side, name), level in zip((("team_a", "red_lions"), ("team_b", "blue_sharks")), levels, strict=True):
        men = players(ability, level)
        teams[side] = TeamConfig(
            team_id=name, name=name, players=[PlayerConfig(**p, player_id=f"{side}_{i}") for i, p in enumerate(men)],
            bench=[PlayerConfig(**{**men[i], "name": f"{men[i]['name']} 2"}, player_id=f"{side}_{11 + n}") for n, i in enumerate((0, 2, 3, 5, 6, 8, 10))])
    with tempfile.TemporaryDirectory() as folder:
        config = MatchConfig(match=MatchParams(seed=seed, tick_rate=10, duration_minutes=minutes, field_width=W, field_height=H, match_id="check"),
                             simulation=SimulationConfig(), output=OutputConfig(log_dir=folder), **teams)
        code = compile_tactic("formation: 4-3-3" + WISH.get(ability, ""))
        with trusted():
            TickEngine().run_match(config, team_codes={"team_a": code, "team_b": code})
        ticks = list(read_ticks(Path(folder) / "match_check"))
    better, other = ("team_b", "team_a") if swap else ("team_a", "team_b")
    return {"better": measure(ticks, better), "other": measure(ticks, other)}


def _open(a: tuple, b: tuple, others) -> bool:
    """Is nobody in the way of a pass from `a` to `b`?"""
    long = _far(a, b)
    ux, uy = (b[0] - a[0]) / long, (b[1] - a[1]) / long
    for o in others:
        along = (o[0] - a[0]) * ux + (o[1] - a[1]) * uy
        if 1.0 < along < long and abs((o[0] - a[0]) * uy - (o[1] - a[1]) * ux) < 0.8 + 0.1 * along:
            return False
    return True


def measure(ticks: list[dict], me: str) -> dict[str, float]:
    """What a side did. Shares count only what there was a chance for."""
    end = len(ticks)
    half = max(range(1, end), key=lambda i: sum(_far(p, ticks[i - 1]["player_positions"].get(q, p)) for q, p in ticks[i]["player_positions"].items()))
    count: dict[str, float] = dict.fromkeys(("passes", "good", "pressed", "pressed_good", "headed", "headed_good", "behind_line", "shots", "xg", "target",
                                             "shots_against", "saved", "goals", "goals_against", "take_ons", "take_ons_won", "fouls", "cards", "headers",
                                             "their_passes", "intercepted", "forward_far", "loose", "loose_won", "runs", "knocked_over", "tackles", "ball_won", "heavy", "behind_midfield"), 0.0)
    speeds: list[float] = []
    quarter: list[float] = []
    whole: list[float] = []
    marks: list[float] = []
    room: list[float] = []      # metres to the nearest opponent of those who could be played now
    free: list[float] = []      # is he free and the way to him open, when a pass could reach him?
    ran: dict[str, int] = {}
    owner = None
    owners = [t["ball_possession"] for t in ticks]

    def after(n: int, wait: int = 45) -> str | None:
        """Who has the ball next once it left the foot."""
        gone = next((i for i in range(n, min(end, n + wait)) if not owners[i]), n)
        return next((o for o in owners[gone:n + wait] if o), None)

    for n, tick in enumerate(ticks):
        flip = (me == "team_b") != (n >= half)

        def turn(p, flip=flip):
            return (W - p[0], H - p[1]) if flip else (p[0], p[1])

        men = {q: turn(p) for q, p in tick["player_positions"].items()}
        mine = {q: p for q, p in men.items() if q.startswith(me) and not q.endswith("_0")}
        others = {q: p for q, p in men.items() if not q.startswith(me) and not q.endswith("_0")}
        if len(mine) < 7 or len(others) < 7:
            continue
        ball = turn(tick["ball_position"])
        line = sorted((p[0] for p in others.values()), reverse=True)[1]
        for action in tick["actions"]:
            q, info, ok = action["player_id"], action["details"], action["result"] == "ok"
            us = q.startswith(me)
            if action["action"] in ("Pass", "Clear") and ok and info.get("header"):
                count["headers"] += us
                if us:
                    count["headed"] += 1
                    count["headed_good"] += after(n + 1) == me
            elif action["action"] == "Pass" and ok and info.get("landing_pos"):
                got = after(n + 1)
                if us:
                    a, b = men[q], turn(info["landing_pos"])
                    count["passes"] += 1
                    count["good"] += got == me
                    count["forward_far"] += b[0] > a[0] + 12
                    count["behind_line"] += b[0] > line + 0.5 and 30 < a[0] < 80
                    if min(_far(a, o) for o in others.values()) < 3.0:
                        count["pressed"] += 1
                        count["pressed_good"] += got == me
                else:
                    count["their_passes"] += 1
                    count["intercepted"] += got == me
            elif action["action"] == "Shoot" and ok:
                stop = next((t for t in ticks[n:n + 30] for x in t["actions"] if x["details"].get("goalkeeper_save") or x["details"].get("goal_scored")), None)
                count["headers"] += us and bool(info.get("header"))
                if us:
                    count["shots"] += 1
                    count["xg"] += info.get("xg") or 0.0
                    count["target"] += stop is not None
                else:
                    count["shots_against"] += stop is not None
            elif action["action"] == "Tackle" and us and action["result"] in ("ok", "failed", "blocked", "foul"):
                count["tackles"] += 1
                count["ball_won"] += ok
            if info.get("dribble_result") and us:
                count["take_ons"] += 1
                count["take_ons_won"] += info["dribble_result"] == "success"
            count["heavy"] += us and bool(info.get("heavy_touch"))
            count["knocked_over"] += us and bool(info.get("knocked"))
            if info.get("foul"):
                count["fouls"] += info.get("fouling_team") == me
                count["cards"] += info.get("fouling_team") == me and bool(info.get("card"))
        if n and tick["score"] != ticks[n - 1]["score"]:
            for team, goals in tick["score"].items():
                count["goals" if team == me else "goals_against"] += goals - ticks[n - 1]["score"][team]
        if n and owners[n] and not owners[n - 1] and not any(a["details"].get("restart_type") for t in ticks[max(0, n - 20):n + 1] for a in t["actions"]):
            count["loose"] += 1
            # Who got it, and where: behind their midfield, between the lines or beyond the last of them?
            who = min(mine.values(), key=lambda p: _far(p, ball))
            midfield = sorted((p[0] for p in others.values()), reverse=True)[4:8]
            count["behind_midfield"] += owners[n] == me and _far(who, ball) < 3 and ball[0] > 45 and ball[0] > sum(midfield) / len(midfield) + 1
            count["loose_won"] += owners[n] == me
        owner = owners[n] or owner
        if n >= 10 and n % 5 == 0:
            before = ticks[n - 5]["player_positions"]
            steps = [_far(p, turn(before[q])) * 2 for q, p in mine.items() if q in before]
            steps = [s for s in steps if s < 12]
            speeds += steps
            whole += steps
            if n > 0.75 * end:
                quarter += steps
            for q, p in mine.items():
                fast = q in before and p[0] - turn(before[q])[0] > 2.6
                if owner == me and fast and p[0] > line - 1 and ball[0] < p[0] - 5 and n - ran.get(q, -99) > 40:
                    count["runs"] += 1
                    ran[q] = n
            if owners[n] == me and 25 < ball[0] < 90:
                for p in mine.values():
                    if 5 < _far(p, ball) < 30 and p[0] > ball[0] - 3:
                        near = min(_far(p, o) for o in others.values())
                        room.append(near)
                        free.append(float(near > 3.0 and _open(ball, p, others.values())))
            if owner != me and 20 < ball[0] < 70:
                marks.append(st.median(min(_far(p, o) for o in mine.values()) for p in others.values() if p[0] < ball[0] + 20) if any(p[0] < ball[0] + 20 for p in others.values()) else 0.0)
    c = count
    fast = sorted(speeds)
    return {
        "completion": c["good"] / max(1, c["passes"]), "completion_pressed": c["pressed_good"] / max(1, c["pressed"]),
        "header_completion": c["headed_good"] / max(1, c["headed"]), "on_target": c["target"] / max(1, c["shots"]),
        "saved": 1.0 - c["goals_against"] / max(1, c["shots_against"]), "take_ons_won": c["take_ons_won"] / max(1, c["take_ons"]),
        "intercepted": c["intercepted"] / max(1, c["their_passes"]), "loose_won": c["loose_won"] / max(1, c["loose"]),
        "goals_per_shot": c["goals"] / max(1, c["shots"]), "ball_won": c["ball_won"] / max(1, c["tackles"]), "xg_per_shot": c["xg"] / max(1, c["shots"]),
        "sprint_speed": fast[int(0.995 * len(fast))], "running": st.mean(whole) * 60, "last_quarter": st.mean(quarter) * 60, "marker_distance": st.mean(marks), "room": st.mean(room), "free": st.mean(free),
        **{k: c[k] for k in ("passes", "forward_far", "behind_line", "shots", "xg", "goals", "take_ons", "fouls", "cards", "headers", "runs", "knocked_over", "tackles", "heavy", "behind_midfield")},
    }


def _quiet() -> None:
    logging.disable(logging.WARNING)


def _kept(sign: str, pairs: list[tuple[float, float]]) -> bool:
    """The right way round, and by more than half of what chance alone would do."""
    return _sure(pairs) * (1 if sign == ">" else -1) > 0.5


def _sure(pairs: list[tuple[float, float]]) -> float:
    """The difference in standard errors."""
    gaps = [a - b for a, b in pairs]
    return st.mean(gaps) / max(1e-9, st.stdev(gaps) / math.sqrt(len(gaps))) if len(gaps) > 1 else 0.0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("abilities", nargs="*")
    parser.add_argument("-n", "--matches", type=int, default=8)
    parser.add_argument("--minutes", type=int, default=18)
    parser.add_argument("--all", action="store_true", help="show every measure that differs")
    parser.add_argument("--part", metavar="N/OF", help="only this share of the abilities")
    args = parser.parse_args()
    names = args.abilities or list(PROMISES)
    if args.part:
        part, of = map(int, args.part.split("/"))
        names = names[part - 1::of]
    broken = []
    say: Callable[[str], None] = lambda text: print(text, flush=True)
    with ProcessPoolExecutor(initializer=_quiet) as pool:
        for name in names:
            found = list(pool.map(play, [(name, 100 + n, args.minutes, n % 2) for n in range(args.matches)]))
            pairs = {k: [(r["better"][k], r["other"][k]) for r in found] for k in found[0]["better"]}
            for measure_, sign in PROMISES[name]:
                kept = _kept(sign, pairs[measure_])
                better, other = (st.mean(p[i] for p in pairs[measure_]) for i in (0, 1))
                say(f"{'ok  ' if kept else 'FAIL'} {name:13s} {measure_:18s} {HIGH}: {better:.2f}   {LOW}: {other:.2f}   ({_sure(pairs[measure_]):+.1f})")
                if not kept:
                    broken.append(name)
            if args.all:
                for k, v in sorted(pairs.items(), key=lambda x: -abs(_sure(x[1]))):
                    better, other = (st.mean(p[i] for p in v) for i in (0, 1))
                    say(f"  BAL {name:13s} {k:18s} {better:7.2f} {other:7.2f}  {_sure(v):+5.1f}")
    say("\nno effect as promised: " + ", ".join(dict.fromkeys(broken)) if broken else "\nevery ability does what it says")
    return bool(broken)


if __name__ == "__main__":
    raise SystemExit(main())
