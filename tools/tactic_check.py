"""Does every setting of the base tactic do what it says? (issue #293)

    python tools/tactic_check.py                      # all settings, 4 matches each
    python tools/tactic_check.py passing marking -n 8 # some of them, more matches
    python tools/tactic_check.py --players            # only the player settings

Two equal squads play each other. One has the first option of a setting, the other
the last one (or two named ones), nothing else differs; they change sides after half
of the matches. PROMISES says what must be different and in which direction.
A setting that does not keep its promise has no place in the description.
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import statistics as st
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import yaml  # noqa: E402

from src.tactic import compile_tactic  # noqa: E402
from src.tactic.presets import FORMATIONS  # noqa: E402

W, H = 105.0, 68.0
PLACES = ["GK", *FORMATIONS["4-3-3"]]

# setting → (option on one side, option on the other, what is measured there, the first one is lower (<) or higher (>))
TEAM_PROMISES = {
    "mentality": ("very_defensive", "very_attacking", "men_ahead", "<"),
    "tempo": ("slow", "fast", "hold_time", ">"),
    "tempo/2": ("slow", "fast", "pace_forward", "<"),
    "width": ("narrow", "wide", "attack_width", "<"),
    "men_forward": ("few", "many", "men_ahead", "<"),
    "passing": ("much_shorter", "much_more_direct", "pass_length", "<"),
    "passing/2": ("shorter", "more_direct", "pace_forward", "<"),
    "possession": ("take_risks", "keep_it", "completion", "<"),
    "through_balls": ("rarely", "often", "behind_line", "<"),
    "attack_down": ("left", "right", "left_share", ">"),
    "attack_down/2": ("wings", "middle", "wing_share", ">"),
    "overload": ("left", "right", "midfield_side", "<"),
    "runs_in_behind": ("rarely", "often", "runs", "<"),
    "crossing": ("rarely", "often", "crosses", "<"),
    "crossing/2": ("early", "often", "cross_depth", "<"),
    "dribbling": ("less", "more", "carried", "<"),
    "shooting": ("work_it_in", "shoot_early", "xg_per_shot", ">"),
    "long_shots": ("rarely", "often", "long_shots", "<"),
    "full_backs": ("stay_back", "overlap", "full_back_height", "<"),
    "defensive_line": ("much_deeper", "much_higher", "back_line", "<"),
    "pressing": ("own_box", "everywhere", "pressed_high", "<"),
    "pressers": ("one", "three", "third_man", ">"),
    "marking": ("zonal", "man_to_man", "marker_distance", ">"),
    "tightness": ("loose", "tight", "marker_distance", ">"),
    "tackling": ("stay_on_feet", "hard", "tackles", "<"),
    "block_width": ("narrow", "wide", "block_width", "<"),
    "between_the_lines": ("close", "apart", "block_length", "<"),
    "after_losing_the_ball": ("regroup", "counter_press", "chaser_after_loss", ">"),
    "after_winning_the_ball": ("keep_it", "counter", "ground_after_win", "<"),
    "substitutions": ("early", "late", "first_change", "<"),
    "corners": ("near_post", "far_post", "corner_side", "<"),
    "corners/2": ("short", "penalty_spot", "corner_length", "<"),
    "throw_ins": ("normal", "long", "long_throws", "<"),
    "corner_defence": ("zonal", "man_to_man", "corner_guards", ">"),
}
# The same for one player: the place he plays and the measure for him alone.
PLAYER_PROMISES = {
    "forward_runs": ("LCM", "hold_position", "get_forward", "p_height", "<"),
    "runs_in_behind": ("LCM", "never", "often", "p_runs", "<"),
    "position": ("LCM", "stay", "roam", "p_roam", "<"),
    "width": ("LW", "narrow", "wide", "p_width", "<"),
    "build_up": ("DM", "normal", "drop_between", "p_build_up_height", ">"),
    "support_run": ("LB", "overlap", "underlap", "p_inside", "<"),
    "dribbling": ("LW", "less", "more", "p_carried", "<"),
    "run_with_ball": ("LW", "outside", "inside", "p_carry_inside", "<"),
    "on_the_ball": ("LCM", "play_quickly", "hold_it_up", "p_hold_time", "<"),
    "shooting": ("ST", "less", "more", "p_shots", "<"),
    "passing": ("DM", "shorter", "more_direct", "p_pass_forward", "<"),
    "risk": ("DM", "safe", "risky", "p_completion", ">"),
    "direction": ("DM", "left", "right", "p_pass_left", ">"),
    "direction/2": ("DM", "inside", "outside", "p_pass_wide", "<"),
    "crossing": ("RW", "less", "more", "p_crosses", "<"),
    "pressing": ("ST", "less", "more", "p_near_ball", ">"),
    "marking": ("DM", "zonal", "tight", "p_marker", ">"),
    "sweeping": ("GK", "stay_on_line", "sweep", "p_off_line", "<"),
    "distribution": ("GK", "short", "long", "p_kick_length", "<"),
    "tackling": ("DM", "stay_on_feet", "hard", "p_tackles", "<"),
}


def squad() -> list[dict]:
    """Eleven ordinary players; both teams get the same."""
    base = dict(speed=14, skill=13, strength=13, save=0, dribbling=13, stamina=15, passing=14, shooting=13, height_cm=182,
                heading=12, jumping=13, discipline=13, offensive=11)
    keeper = {**base, "speed": 10, "save": 15, "shooting": 4, "dribbling": 6, "height_cm": 191, "heading": 8}
    line = {"FB": "DEF", "CB": "DEF", "WB": "DEF", "WG": "FWD", "ST": "FWD"}
    return [{**keeper, "role": "GK", "name": "GK"}] + [
        {**base, "role": line.get(kind, "MID"), "name": place} for place, (kind, _) in FORMATIONS["4-3-3"].items()]


def play(job: tuple) -> dict[str, dict]:
    """One match between two descriptions: measures of both sides."""
    first, second, seed, minutes, place = job
    from trusted_strategies import trusted

    from src.foundation.config_models import MatchConfig, MatchParams, OutputConfig, PlayerConfig, SimulationConfig, TeamConfig
    from src.match_recording import read_ticks
    from src.orchestration.tick_engine import TickEngine

    bench = [squad()[i] for i in (0, 2, 3, 5, 6, 8, 10)]
    teams = {side: TeamConfig(team_id=name, name=name, players=[PlayerConfig(**p, player_id=f"{side}_{i}") for i, p in enumerate(squad())],
                              bench=[PlayerConfig(**{**p, "name": f"{p['name']} 2"}, player_id=f"{side}_{11 + i}") for i, p in enumerate(bench)])
             for side, name in (("team_a", "red_lions"), ("team_b", "blue_sharks"))}
    with tempfile.TemporaryDirectory() as folder:
        config = MatchConfig(match=MatchParams(seed=seed, tick_rate=10, duration_minutes=minutes, field_width=W, field_height=H, match_id="check"),
                             simulation=SimulationConfig(), output=OutputConfig(log_dir=folder), **teams)
        with trusted():
            TickEngine().run_match(config, team_codes={"team_a": compile_tactic(first), "team_b": compile_tactic(second)})
        ticks = list(read_ticks(Path(folder) / "match_check"))
    return {side: measure(ticks, side, place) for side in ("team_a", "team_b")}


def _far(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def measure(ticks: list[dict], me: str, place: str | None = None) -> dict[str, float]:
    """What a team did. Positions are turned so that it attacks to the right and its left is y = 0."""
    out: dict[str, list[float]] = {}
    count = dict.fromkeys(("passes", "good", "crosses", "dribbles", "long_shots", "tackles", "runs", "behind_line", "shots", "long_throws",
                           "p_runs", "p_dribbles", "p_shots", "p_crosses", "p_tackles", "p_passes", "p_good"), 0.0)
    him = f"{me}_{PLACES.index(place)}" if place else None
    owner, before, since, lost, won, running = None, None, 0, -999, -999, {}
    half = max(range(1, len(ticks)), key=lambda i: sum(_far(p, ticks[i - 1]["player_positions"].get(q, p)) for q, p in ticks[i]["player_positions"].items()))

    changed = [n for n, tick in enumerate(ticks) for a in tick["actions"]
               if a["details"].get("substitution") and a["details"]["team"] == me and a["details"]["reason"] == "tactical"]
    if changed:
        out["first_change"] = [changed[0] / len(ticks)]

    def add(name: str, value: float) -> None:
        out.setdefault(name, []).append(value)

    def carrier(tick: dict) -> str | None:
        """The log says which team has the ball: it is the man standing at it."""
        team = tick["ball_possession"]
        men = [q for q in tick["player_positions"] if team and q.startswith(team)]
        return min(men, key=lambda q: _far(tick["player_positions"][q], tick["ball_position"])) if men else None

    for n, tick in enumerate(ticks):
        flip = (me == "team_b") != (n >= half)

        def turn(p, flip=flip):
            return (W - p[0], H - p[1]) if flip else (p[0], p[1])

        men = {q: turn(p) for q, p in tick["player_positions"].items()}
        mine = {q: p for q, p in men.items() if q.startswith(me) and not q.endswith("_0")}
        others = {q: p for q, p in men.items() if not q.startswith(me) and not q.endswith("_0")}
        ball = turn(tick["ball_position"])
        holder = carrier(tick)
        if len(mine) < 9 or len(others) < 9:
            continue
        line = sorted((p[0] for p in others.values()), reverse=True)[1]
        restart = any(a["details"].get("restart_type") for a in tick["actions"])
        for action in tick["actions"]:
            q, info = action["player_id"], action["details"]
            if info.get("restart_type") == "corner_kick":
                corner = n if info["restart_team"] == me else -n
                running["corner"] = corner
            if not q.startswith(me) or action["result"] == "no_op_settled":
                continue
            own = q == him
            if action["action"] == "Pass" and action["result"] == "ok" and info.get("landing_pos") and not info.get("header"):
                a, b = men[q], turn(info["landing_pos"])
                count["passes"] += 1
                loose = next((i for i in range(n + 1, min(len(ticks), n + 45)) if not ticks[i]["ball_possession"]), n + 1)
                good = next((t["ball_possession"] for t in ticks[loose:n + 45] if t["ball_possession"]), None) == me
                count["good"] += good
                add("pass_length", _far(a, b))
                count["behind_line"] += b[0] > line + 0.5 and 30 < a[0] < 75
                if a[0] > 60:
                    add("left_share", float(b[1] < H / 2))
                add("wing_share", float(abs(b[1] - H / 2) > 18))
                if running.get("corner", 0) > 0 and n - running["corner"] < 130 and a[0] > W - 3 and min(a[1], H - a[1]) < 3:
                    add("corner_side", (b[1] - H / 2) * (1 if a[1] < H / 2 else -1))
                    add("corner_length", _far(a, b))
                    running["corner"] = 0
                elif a[0] > 68 and abs(a[1] - H / 2) > 12 and b[0] > 88 and abs(b[1] - H / 2) < 13:
                    count["crosses"] += 1
                    add("cross_depth", a[0])
                    count["p_crosses"] += own
                elif min(a[1], H - a[1]) < 1.2 and a[0] > 78 and b[0] > W - 16 and abs(b[1] - H / 2) < 14:
                    count["long_throws"] += 1
                if own:
                    add("p_kick_length", _far(a, b))
                    count["p_passes"] += 1
                    count["p_good"] += good
                    add("p_pass_forward", b[0] - a[0])
                    add("p_pass_left", float(b[1] < a[1]))
                    add("p_pass_wide", abs(b[1] - H / 2))
            elif action["action"] == "Shoot" and action["result"] == "ok" and "xg" in info and not info.get("header"):
                count["shots"] += 1
                add("xg_per_shot", info["xg"])
                count["long_shots"] += info["shot_distance"] > 17
                count["p_shots"] += own
            elif action["action"] == "Tackle":
                count["tackles"] += 1
                count["p_tackles"] += own
            if info.get("dribble_result"):
                count["dribbles"] += 1
                count["p_dribbles"] += own
        # who has the ball, and since when
        if before and before.startswith(me) and holder != before and ball[0] < 75:
            add("hold_time", n - since)
            add("carried", _far(ball, running.get("got_at", ball)))
            if before == him:
                add("p_hold_time", n - since)
                add("p_carried", _far(ball, running.get("got_at", ball)))
        if holder and holder != before:
            since, running["got_at"] = n, ball
            if owner is not None and holder[:6] != owner:
                start = running.get("spell")
                if owner == me and start and n - start[0] > 30:      # how fast the ball came forward while it was theirs
                    add("pace_forward", 10.0 * (ball[0] - start[1]) / (n - start[0]))
                running["spell"] = (n, ball[0])
            if owner is not None and holder[:6] != owner and not restart:
                lost, won = (n, won) if owner == me else (lost, n)
            owner = holder[:6]
        if before == him and him and holder == him and ball[0] > 55:
            step = turn(ticks[n - 1]["ball_position"])
            add("p_carry_inside", (abs(step[1] - H / 2) - abs(ball[1] - H / 2)) * 10)
        before = holder
        for q, p in mine.items():
            fast = n >= 5 and q in ticks[n - 5]["player_positions"] and p[0] - turn(ticks[n - 5]["player_positions"][q])[0] > 2.6
            if owner == me and fast and p[0] > line - 1 and ball[0] < p[0] - 5 and n - running.get(q, -99) > 40:
                count["runs"] += 1
                count["p_runs"] += q == him
                running[q] = n
        if won > 0 and n == won + 60:
            add("ground_after_win", ball[0] - running.get("won_at", ball[0]))
        if won == n:
            running["won_at"] = ball[0]
        # Nobody chases a keeper who has the ball in his hands.
        if (lost > 0 and n - lost in (15, 25, 35) and owner != me and not str(holder).endswith("_0") and ball[0] > 35.0
                and _far(ball, turn(ticks[lost]["ball_position"])) < 15.0):      # it is still where they lost it, and not in front of their goal
            add("chaser_after_loss", st.mean(sorted(_far(p, ball) for p in mine.values())[:4]))      # the four nearest
        if running.get("corner", 0) < 0 and n + running["corner"] == 60:
            box = [p for p in others.values() if p[0] < 17 and abs(p[1] - H / 2) < 20]
            if box:
                add("corner_guards", sum(p[0] < 7 and abs(p[1] - H / 2) < 10 for p in mine.values()))
        if n % 5 or restart or n - since > 200:
            continue
        if him in men and ball[0] > 40:
            add("p_off_line", men[him][0])
        xs = sorted(p[0] for p in mine.values())
        if owner == me and holder:
            if 35 < ball[0] < 80:
                add("midfield_side", st.mean(mine[q][1] for q in mine if q[-2:] in ("_5", "_6", "_7")) if any(q[-2:] in ("_5", "_6", "_7") for q in mine) else H / 2)
            if ball[0] > 45:
                add("men_ahead", sum(p[0] > ball[0] - 5 for p in mine.values()))
                add("full_back_height", max(men[f"{me}_{i}"][0] for i in (1, 4) if f"{me}_{i}" in men) - ball[0])
                add("attack_width", max(p[1] for p in mine.values()) - min(p[1] for p in mine.values()))
            if him in mine:
                p = mine[him]
                add("p_height", p[0] - ball[0])
                add("p_width", abs(p[1] - H / 2))
                add("p_roam_x", p[0] - ball[0])
                add("p_roam_y", p[1])
                if ball[0] > 60 and ball[1] < 0.23 * H:
                    add("p_inside", p[1] - ball[1])
            if him in mine and ball[0] < 50:
                add("p_build_up_height", mine[him][0] - st.mean(sorted(p[0] for q, p in mine.items() if q != him)[:2]))
        elif owner and owner != me and holder:
            near = sorted(_far(p, ball) for p in mine.values())
            add("back_line", st.mean(xs[:4]) - 0.4 * ball[0])
            if ball[0] < 45:
                add("third_man", near[2])
            if 30 < ball[0] < 75:
                add("block_length", xs[-1] - xs[0])
            add("block_width", max(p[1] for p in mine.values()) - min(p[1] for p in mine.values()))
            if ball[0] > 60:
                add("pressed_high", float(near[0] < 3.5))
            if 20 < ball[0] < 70:
                gaps = [min(_far(p, o) for o in mine.values()) for p in others.values() if p[0] < ball[0] + 20]
                if gaps:
                    add("marker_distance", st.median(gaps))
            if him in mine:
                add("p_near_ball", _far(mine[him], ball))
                add("p_marker", min(_far(mine[him], o) for o in others.values()))
    result = {name: st.mean(values) for name, values in out.items()}
    if "p_roam_x" in out:
        result["p_roam"] = st.pstdev(out["p_roam_y"])
    result |= count
    result["completion"] = count["good"] / max(1, count["passes"])
    result["p_completion"] = count["p_good"] / max(1, count["p_passes"])
    return result


def _jobs(names: list[str], players: bool | None, matches: int, minutes: int) -> list[tuple]:
    jobs = []
    for table, wanted in ((TEAM_PROMISES, players is not True), (PLAYER_PROMISES, players is not False)):
        for key, promise in table.items():
            setting = key.split("/")[0]
            if not wanted or names and setting not in names:
                continue
            place = promise[0] if table is PLAYER_PROMISES else None
            low, high, metric, sign = promise[1:] if place else promise
            text = [yaml.safe_dump({"formation": "4-3-3", **({"players": {place: {setting: option}}} if place else {"team": {setting: option}})})
                    for option in (low, high)]
            for n in range(matches):
                pair = text if n % 2 == 0 else text[::-1]
                jobs.append((key, place, low, high, metric, sign, n % 2, (*pair, 100 + n, minutes, place)))
    return jobs


def _quiet() -> None:
    logging.disable(logging.WARNING)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("settings", nargs="*")
    parser.add_argument("-n", "--matches", type=int, default=4)
    parser.add_argument("--minutes", type=int, default=10)
    parser.add_argument("--players", action="store_true", help="only player settings")
    parser.add_argument("--team", action="store_true", help="only team settings")
    parser.add_argument("--part", metavar="N/OF", help="only this share of the settings")
    args = parser.parse_args()
    jobs = _jobs(args.settings, True if args.players else False if args.team else None, args.matches, args.minutes)
    if args.part:
        part, of = map(int, args.part.split("/"))
        mine = set(list(dict.fromkeys(job[:6] for job in jobs))[part - 1::of])
        jobs = [job for job in jobs if job[:6] in mine]
    found: dict[tuple, list[tuple[float | None, float | None]]] = {job[:6]: [] for job in jobs}
    left = {key: args.matches for key in found}
    with ProcessPoolExecutor(initializer=_quiet) as pool:
        for job, result in zip(jobs, pool.map(play, [j[-1] for j in jobs]), strict=True):
            sides = ("team_a", "team_b") if job[6] == 0 else ("team_b", "team_a")
            found[job[:6]].append(tuple(result[side].get(job[4]) for side in sides))
            left[job[:6]] -= 1
            if not left[job[:6]]:
                _show(job[:6], found[job[:6]])
    broken = [key[0] for key, values in found.items() if not _kept(key[5], values)]
    print("\nno effect as promised: " + ", ".join(broken) if broken else "\nevery setting does what it says")
    return bool(broken)


def _means(values: list[tuple[float | None, float | None]]) -> tuple[float, float] | None:
    """Mean of each side over the matches where there was something to measure."""
    seen = [[v[i] for v in values if v[i] is not None] for i in (0, 1)]
    return (st.mean(seen[0]), st.mean(seen[1])) if all(seen) else None


def _kept(sign: str, values: list[tuple[float | None, float | None]]) -> bool:
    means = _means(values)
    if not means:
        return False
    a, b = means if sign == "<" else means[::-1]
    pairs = [(y - x) if sign == "<" else (x - y) for x, y in values if x is not None and y is not None]
    return b - a > 0.04 * max(abs(a), abs(b), 1e-9) and sum(w > 0 for w in pairs) >= sum(w < 0 for w in pairs)


def _show(key: tuple, values: list[tuple[float, float]]) -> None:
    name, place, low, high, metric, sign = key
    means = _means(values)
    if not means:
        print(f"FAIL {name:28s} {metric} never happened", flush=True)
        return
    a, b = means
    print(f"{'ok  ' if _kept(sign, values) else 'FAIL'} {(place + ' ' if place else '') + name:28s} {metric:18s} {low} {a:.2f}   {high} {b:.2f}", flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
