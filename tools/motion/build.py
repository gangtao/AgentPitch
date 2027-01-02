"""Clips → static/clips3d.js, the recorded and hand-made movement that motion3d.js plays.

    python tools/motion/build.py [100STYLE]

Without the folder of 100STYLE the strides in cycles.npz are used, which an earlier run cut out of 100STYLE."""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

import numpy as np
from bones import COLUMNS, SHIN, THIGH, Take, read_gf, retarget
from cmu import kicks
from cycles import ROWS, loop, strides, take_of

# Steady movement: which way, metres a second it stands for, the take, the speed looked for in it, how many strides are mixed, and
# whether left and right are made alike.
CYCLES = [("ahead", 0.6, "Neutral", "FW", 0.6, 4, False), ("ahead", 0.9, "Neutral", "FW", 0.9, 5, False), ("ahead", 2.0, "Rushed", "FW", 2.05, 5, True),
          ("ahead", 2.3, "Neutral", "FR", 1.8, 3, True), ("ahead", 2.8, "Rushed", "FR", 2.72, 3, True), ("ahead", 3.4, "Rushed", "FR", 3.37, 1, True),
          ("back", 0.65, "Neutral", "BW", 0.68, 5, False), ("back", 1.1, "Neutral", "BR", 1.05, 5, False), ("back", 1.9, "Rushed", "BR", 1.85, 4, True),
          ("side", 0.6, "Neutral", "SW", 0.6, 4, False), ("side", 1.2, "Neutral", "SR", 1.2, 4, False), ("side", 2.1, "Rushed", "SR", 2.1, 2, False)]
# In a hurry he runs bent forward with his arms thrown about. Trunk and arms of those strides are mostly the calm man's.
CALM = {"ahead 2.0": ("ahead 0.9", 0.5), "ahead 2.8": ("ahead 2.3", 0.75), "ahead 3.4": ("ahead 2.3", 0.6)}
RUNS = [(5.2, "templates/walkD000"), (7.2, "templates/sprintD000")]        # faster than 100STYLE goes: trunk and arms of these
MIRRORED = [k for k in ("pelvis", "tilt", "twist", "roll")] + [f"{k}{s}" for s in "LR" for k in ("right", "swivel", "open", "uy", "fy")]


# Played when the recording has a ball struck, so that the touch falls on that moment.
ACTS = {"shot": ["shot/**/*.anim"], "tap": ["ballcontrol/**/*.anim"], "pass": ["pass/**/*.anim"], "trap": ["trap/**/*.anim"], "tackle": ["interfere/**/*.anim"]}


def rounded(rows: np.ndarray, wide: float) -> np.ndarray:
    """Without corners, all the way round a stride."""
    k = np.arange(-4, 5)
    w = np.exp(-0.5 * (k / wide) ** 2)
    return sum(a * np.roll(rows, int(i), 0) for a, i in zip(w / w.sum(), k))


def mirror(rows: np.ndarray) -> np.ndarray:
    """The same movement with left and right exchanged."""
    order = [COLUMNS.index(c[:-1] + {"L": "R", "R": "L"}[c[-1]] if c[-1] in "LR" else c) for c in COLUMNS]
    return rows[:, order] * np.array([-1 if c in MIRRORED else 1 for c in COLUMNS])


def cut(folder: Path) -> dict[str, np.ndarray]:
    """The strides of CYCLES out of 100STYLE. A side step goes to the right; those to the left count as its mirror image."""
    out = {}
    for way, name, style, kind, speed, many, even in CYCLES:
        found = strides(take_of(folder, style, kind), {"ahead": 0.0, "back": np.pi, "side": None}[way])
        if way == "side":
            found = [s for s in found if abs(abs(np.degrees(s.way)) - 85) < 14 and s.way > 0]
        else:
            found = [s for s in found if abs(s.other - 0.5) < 0.07]
        best = sorted(found, key=lambda s: 4 * abs(s.speed / speed - 1) + s.gap + 0.15 * s.bend)[:many]
        rows, on, long = loop(best)
        if even:
            rows, on = (rows + np.roll(mirror(rows), ROWS // 2, 0)) / 2, (on | np.roll(on[:, ::-1], ROWS // 2, 0))
        # A stride for another speed than it was recorded at is partly longer and partly quicker.
        real = float(np.mean([s.speed for s in best]))
        longer = (name / real) ** 0.6
        for c in ("aheadL", "aheadR", "rightL", "rightR"):
            mid = rows[:, COLUMNS.index(c)].mean()
            rows[:, COLUMNS.index(c)] = mid + (rows[:, COLUMNS.index(c)] - mid) * longer
        key = f"{way} {name}"
        out[key], out[key + " on"], out[key + " long"] = rows, on, np.array(long * longer)
        print(f"{key:10s} from {style}_{kind} at {real:.2f} m/s, {len(best)} strides of {long:.2f} m, drawn as {long * longer:.2f} m, feet down {on.mean(0).round(2)}")
    return out


# What a man does without the ball, and turns that exist only with one.
CHANGES = ["movement/**/*.anim"] + [f"ballcontrol/{n}.anim" for n in ("sprint/045_decel", "sprint/090_decel_decel", "sprint/180_decel_decel_decel", "walk/000_decel_decel", "walk/045", "walk/090_strongfoot",
                                                                         "walk/135_decel_decel", "walk/180_decel", "walk/180_decel_decel")]
LEFT_OUT = {"movement/walk/000_accel.anim"}          # a foot is twisted in it, and the loops do the same
KEYS = 33.0          # kept pictures a second


def soft(v: np.ndarray, wide: float) -> np.ndarray:
    k = np.exp(-0.5 * (np.arange(-int(3 * wide), int(3 * wide) + 1) / wide) ** 2)
    pad = len(k) // 2
    return np.convolve(np.pad(v, pad, mode="edge"), k / k.sum(), "valid")


def facing(take: Take) -> np.ndarray:
    """Which way he faces, without the swing of hips and shoulders: from the first to the last picture as the body goes round."""
    def yaw(n: str) -> np.ndarray:
        return np.unwrap(np.arctan2(take.turn[n][:, 1, 0], take.turn[n][:, 0, 0]))
    a, b = yaw("pelvis"), yaw("chest")
    mid = (a + b + 2 * np.pi * np.round((a[0] - b[0]) / (2 * np.pi))) / 2
    line = mid[0] + (mid[-1] - mid[0]) * np.linspace(0, 1, len(mid))
    return line + soft(mid - line, 5)


def contacts(take: Take) -> np.ndarray:
    """Pictures × 2: is the foot on the ground?"""
    out = []
    for s in "LR":
        points = [take.at["foot" + s] + np.einsum("nij,j->ni", take.turn["foot" + s], np.array(v)) for v in ([-0.05, 0, -0.08], [0.13, 0, -0.08])]
        high = np.minimum(*[p[:, 2] for p in points])
        low = np.where(points[0][:, 2] < points[1][:, 2], 0, 1)
        fast = np.stack([np.linalg.norm(np.gradient(p[:, :2], axis=0), axis=1) * take.rate for p in points], 1)[np.arange(len(low)), low]
        out.append((high < 0.04) & (fast < 1.4))
    return np.stack(out, 1)


def pack(takes: list[Take], cycles: list[dict], drawn: list[np.ndarray]) -> dict:
    size = (THIGH + SHIN) / 0.861
    col = {c: i for i, c in enumerate(COLUMNS)}
    clips, numbers = [], []
    for take in takes:
        kind = take.meta.get("act")
        root, n = take.at["pelvis"][:, :2] * size, len(take.at["pelvis"])
        face = facing(take)
        poses, on = retarget(take, face), contacts(take)
        poses = np.stack([soft(c, 0.7 if take.name.startswith("cmu/") else 2.5) for c in poses.T], 1)          # between hand-set keys the curves have corners
        keep = np.linspace(0, n - 1, max(4, round((n - 1) / take.rate * KEYS) + 1))
        at = np.stack([np.interp(keep, np.arange(n), c) for c in poses.T], 1)
        legs = lambda row, a, b: np.array([row[col[k + s]] for s in (a, b) for k in ("ahead", "down")])        # noqa: E731
        flips = bool(np.abs(legs(poses[-1], "R", "L") - legs(poses[0], "L", "R")).sum() < np.abs(legs(poses[-1], "L", "R") - legs(poses[0], "L", "R")).sum())
        speed = lambda a, b: [round(float(v), 2) for v in (root[b] - root[a]) / (b - a) * take.rate]           # noqa: E731
        more = {}
        if kind:
            # Everything is scaled to our legs. Where the ball is against him, and which way it goes, when he plays it.
            touch = take.meta["touch"]
            n_ = int(round(touch * take.rate))
            ball = np.array(take.meta["ball"]) * [size, size, 1]
            c, d = np.cos(face[n_]), np.sin(face[n_])
            dx, dy = ball[0] - root[n_][0], ball[1] - root[n_][1]
            # Who keeps it goes with it: then the ball goes where he does.
            way = take.meta.get("balldirection") or (root[-1] - root[-12] if np.linalg.norm(root[-1] - root[-12]) > 0.06 else [np.cos(face[-1]), np.sin(face[-1])])
            come = take.meta.get("incomingballdirection") if kind == "trap" else None
            if kind == "tackle":
                way = [dx, dy]
            feet = [np.linalg.norm((take.at["foot" + s][n_] - take.meta["ball"])) for s in "LR"]
            more = {"act": kind, "power": float(take.meta.get("touch_maxpowerfactor", 1)), "touch": round(touch, 3), "ball": [round(float(v), 3) for v in (dx * c + dy * d, dy * c - dx * d, ball[2])], "way": round(float(np.arctan2(way[1], way[0]) - face[n_]), 3),
                    "side": int(np.argmin(feet)), **({"comes": round(float(np.arctan2(come[1], come[0]) - face[n_]), 3)} if come else {}), "path": [[round(float(np.interp(k, np.arange(n), root[:, a])) - float(root[0, a]), 3) for a in (0, 1)] for k in keep]}
        clips.append({**more, "name": take.name, "keys": len(keep), "long": round((n - 1) / take.rate, 3), "flips": flips,
                      "go": [round(float(v), 3) for v in root[-1] - root[0]], "v0": speed(0, 4), "v1": speed(n - 5, n - 1),
                      "face": [round(float(np.interp(k, np.arange(n), face)), 3) for k in keep],
                      "on": ["".join(str(int(on[int(round(k)), i])) for k in keep) for i in (0, 1)]})
        numbers.append(np.clip(np.round(at * 1000), -32767, 32767).astype("<i2"))
    numbers += [np.clip(np.round(rows * 1000), -32767, 32767).astype("<i2") for rows in drawn]
    return {"columns": COLUMNS, "clips": clips, "cycles": cycles, "rows": ROWS, "numbers": base64.b64encode(np.concatenate(numbers).tobytes()).decode()}


def main() -> None:
    here = Path(__file__).resolve().parent
    folder, out = here / "clips", here.parents[1] / "src/api/http_server/static/clips3d.js"
    takes = []
    for pattern in CHANGES:
        for path in sorted(folder.glob(pattern)):
            if path.stem != "000_idlelevel1" and path.relative_to(folder).as_posix() not in LEFT_OUT:
                take = read_gf(path)
                take.name = str(path.relative_to(folder).with_suffix(""))
                takes.append(take)
    for act, patterns in ACTS.items():
        for path in sorted(p for pattern in patterns for p in folder.glob(pattern)):
            take = read_gf(path)
            take.name = str(path.relative_to(folder).with_suffix(""))
            take.meta["act"] = act
            takes.append(take)
    for take in kicks():
        take.meta["act"] = "shot"
        takes.append(take)
    store = here / "cycles.npz"
    if len(sys.argv) > 1:
        np.savez_compressed(store, **{k: v.astype(np.float32) if v.dtype.kind == "f" else v for k, v in cut(Path(sys.argv[1])).items()})
    kept = np.load(store)
    cycles, drawn = [], []
    for way, name, *_ in CYCLES:
        key, on = f"{way} {name}", kept[f"{way} {name} on"]
        cycles.append({"way": way, "speed": name, "long": round(float(kept[key + " long"]), 3), "on": ["".join(str(int(v)) for v in on[:, i]) for i in (0, 1)]})
        rows = kept[key][:, :len(COLUMNS)].copy()
        if key in CALM:
            other, much = CALM[key]
            upper = [i for i, c in enumerate(COLUMNS) if c in ("pelvis", "bow", "tilt", "lean", "twist", "roll") or c[0] in "uf" and c[1] in "xyz"]
            rows[:, upper] = (1 - much) * rows[:, upper] + much * kept[other][:, upper]
        # He bends forward by up to 30 degrees in the small room; a footballer runs more upright. The movement of the trunk stays.
        lean = rows[:, COLUMNS.index("lean")]
        lean -= 0.65 * max(0.0, lean.mean() - (0.13 if name > 2.2 else 0.08))
        drawn.append(rounded(rows, 0.6))
    for speed, name in RUNS:
        take = read_gf(folder / f"{name}.anim")
        rows = retarget(take, facing(take))
        step = np.stack([np.interp(np.linspace(0, len(rows) - 1, ROWS // 2 + 1)[:-1], np.arange(len(rows)), c) for c in rows.T], 1)
        # His left foot has been down for 0.14 of a stride when such a clip begins.
        drawn.append(rounded(np.roll(np.concatenate([step, mirror(step)]), round(0.14 * ROWS), 0), 1.3))
        cycles.append({"way": "ahead", "speed": speed, "long": 0, "on": ["", ""]})
    out.write_text("// Written by tools/motion/build.py. Movement from Gameplay Football (public domain) and from 100STYLE by Ian Mason, Sebastian Starke and\n// Taku Komura (CC BY 4.0, changed); sources and changes: tools/motion/clips/SOURCES.md.\n// The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.\nwindow.Clips3D = "
                   + json.dumps(pack(takes, cycles, drawn), separators=(",", ":")) + ";\n")
    print(len(takes), "clips,", out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
