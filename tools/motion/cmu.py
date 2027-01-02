"""Kicks and runs out of the CMU Graphics Lab Motion Capture Database → cmu.npz, which build.py reads.

    python tools/motion/cmu.py FOLDER          with FOLDER/010/10_01.bvh ..., the BVH files of github.com/una-dinosauria/cmu-mocap

Only the second around each kick, and single strides of the runs, are kept, in our sizes. See clips/SOURCES.md."""
from __future__ import annotations

import sys
from pathlib import Path

import cycles
import numpy as np
from bones import SHIN, THIGH, Take, read_bvh

NAMES = {"pelvis": "Hips", "chest": "Spine1", "head": "Head", "thighL": "LeftUpLeg", "shinL": "LeftLeg", "footL": "LeftFoot", "thighR": "RightUpLeg", "shinR": "RightLeg", "footR": "RightFoot",
         "armL": "LeftArm", "foreL": "LeftForeArm", "armR": "RightArm", "foreR": "RightForeArm", "handL": "LeftHand", "handR": "RightHand"}
# Which take, and about which picture he strikes the ball. The ball itself was not recorded.
KICKS = [("010/10_01", 598), ("010/10_02", 350), ("010/10_03", 136), ("010/10_05", 300), ("010/10_06", 409), ("011/11_01", 406)]
BEFORE, AFTER, RATE = 0.5, 0.7, 60          # seconds kept around the contact; pictures a second
# Running straight ahead: metres a second the stride stands for, metres with both feet, and the takes it is the middle of.
RUNS = [(2.3, 1.74, ["016/16_35", "016/16_36", "002/02_03"]), (2.9, 2.20, ["016/16_35", "016/16_36", "002/02_03", "035/35_17"]),
        (3.6, 2.60, ["009/09_07", "009/09_09", "009/09_11", "035/35_20", "035/35_21", "035/35_23", "035/35_24"]), (5.0, 3.28, ["078/78_12"])]
STORE = Path(__file__).with_name("cmu.npz")


def load(path: Path, names: dict[str, str] = NAMES) -> Take:
    """Angles against how he stands in the first picture, which the conversion to BVH put there; sizes against our legs; the grass at 0."""
    raw = read_bvh(path, names, 1.0)
    leg = np.mean([np.linalg.norm(raw.at["shin" + s][0] - raw.at["thigh" + s][0]) + np.linalg.norm(raw.at["foot" + s][0] - raw.at["shin" + s][0]) for s in "LR"])
    at = {n: v[1:] * (THIGH + SHIN) / leg for n, v in raw.at.items()}
    turn = {n: v[1:] @ v[0].T for n, v in raw.turn.items()}
    at["pelvis"] = (at["thighL"] + at["thighR"]) / 2                           # theirs lies higher than the hip joints, ours between them
    grass = np.percentile(np.minimum(at["footL"][:, 2], at["footR"][:, 2]), 3) - 0.08
    for v in at.values():
        v[:, 2] -= grass
    return Take(path.stem, raw.rate, at, turn)


def cut(folder: Path) -> dict[str, np.ndarray]:
    out = {}
    for name, about in KICKS:
        take = load(folder / f"{name}.bvh")
        fast = np.gradient(take.at["footR"], axis=0) * take.rate
        level = np.linalg.norm(fast[:, :2], axis=1)
        hit = about - 6 + int(np.argmax(level[about - 6:about + 7]))           # where the boot goes fastest over the grass
        way = np.arctan2(*fast[hit - 2:hit + 3, 1::-1].mean(0))
        c, s = np.cos(way), np.sin(way)
        back = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])                    # turned so that the ball goes straight ahead
        every = take.rate / RATE
        keep = np.round(hit + np.arange(-round(BEFORE * RATE), round(AFTER * RATE) + 1) * every).astype(int)
        keep = keep[(keep >= 0) & (keep < len(level))]
        here = take.at["pelvis"][keep[0]] * [1, 1, 0]
        for n, v in take.at.items():
            out[f"{take.name} at {n}"] = ((v[keep] - here) @ back.T).astype(np.float32).round(4)
        for n, v in take.turn.items():
            out[f"{take.name} turn {n}"] = (back @ v[keep])[:, :, :2].astype(np.float32).round(4)
        out[f"{take.name} touch"] = np.array((hit - keep[0]) / take.rate)
    return out


def runs(folder: Path) -> dict[str, np.ndarray]:
    """One closed stride for each of RUNS, left and right alike, as build.py has those of 100STYLE."""
    out = {}
    for speed, long, names in RUNS:
        best = []
        for name in names:
            take = load(folder / f"{name}.bvh", {**NAMES, "toeL": "LeftToeBase", "toeR": "RightToeBase"})
            take = Take(take.name, take.rate / 2, {k: v[::2] for k, v in take.at.items()}, {k: v[::2] for k, v in take.turn.items()})
            best.append(min(cycles.strides(take, 0.0, 1.0), key=lambda s: s.gap))
        rows, on, real = cycles.loop(best)
        other = np.roll(cycles.mirror(rows), cycles.ROWS // 2, 0)
        rows, on = (rows + other) / 2, on | np.roll(on[:, ::-1], cycles.ROWS // 2, 0)
        on = on | np.roll(on, 1, 0) | np.roll(on, -1, 0) | np.roll(on, 2, 0)            # only the middle of it was still enough to be found
        for c in ("aheadL", "aheadR"):
            i = cycles.COLUMNS.index(c)
            rows[:, i] = rows[:, i].mean() + (rows[:, i] - rows[:, i].mean()) * long / real
        key = f"ahead {speed}"
        out[key], out[key + " on"], out[key + " long"] = rows.astype(np.float32), on, np.array(long)
        print(f"{key:10s} from {len(best)} strides at {np.mean([s.speed for s in best]):.2f} m/s of {real:.2f} m, drawn as {long:.2f} m, feet down {on.mean(0).round(2)}")
    return out


def kicks() -> list[Take]:
    """The same as takes, as if each had been read from a file of its own."""
    kept, takes = np.load(STORE), []
    for name in (k[:-6] for k in kept if k.endswith(" touch")):
        at = {k.split(" at ")[1]: kept[k].astype(float) for k in kept if k.startswith(f"{name} at ")}
        turn = {}
        for k in kept:
            if k.startswith(f"{name} turn "):
                a, r = kept[k].astype(float).transpose(2, 0, 1)
                turn[k.split(" turn ")[1]] = np.stack([a, r, np.cross(a, r)], -1)
        touch = float(kept[name + " touch"])
        boot = at["footR"][round(touch * RATE)]
        # The laces are at the ball: its middle is a boot's length in front of the ankle.
        takes.append(Take(f"cmu/{name}", RATE, at, turn, {"touch": touch, "ball": [boot[0] + 0.21, boot[1], 0.11], "balldirection": [1.0, 0.0, 0.0], "touch_maxpowerfactor": 1}))
    return takes


if __name__ == "__main__":
    np.savez_compressed(STORE, **cut(Path(sys.argv[1])), **runs(Path(sys.argv[1])))
    print(STORE.stat().st_size, "bytes", [(t.name, round(t.meta["touch"], 2), len(t.at["pelvis"])) for t in kicks()])
