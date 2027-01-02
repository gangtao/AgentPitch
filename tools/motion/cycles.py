"""Clean strides out of the long takes of 100STYLE: from one landing of the left foot to the next, going straight at an even speed."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from bones import BVH_NAMES, COLUMNS, LEG, SHIN, THIGH, Take, read_bvh, retarget

ROWS = 32                                        # pictures of a stride that are kept
SIZE = (THIGH + SHIN) / 0.870                    # our legs against his
MIRRORED = [k for k in ("pelvis", "tilt", "twist", "roll")] + [f"{k}{s}" for s in "LR" for k in ("right", "swivel", "open", "uy", "fy")]
NAMES = {**BVH_NAMES, "toeL": "LeftToe", "toeR": "RightToe"}


@lru_cache(maxsize=4)
def take_of(folder: Path, style: str, kind: str) -> Take:
    take = read_bvh(folder / style / f"{style}_{kind}.bvh", NAMES)
    row = next(r for r in csv.DictReader((folder / "Frame_Cuts.csv").open()) if r["STYLE_NAME"] == style)
    a, b = int(row[f"{kind}_START"]), int(row[f"{kind}_STOP"])
    return Take(f"{style}_{kind}", take.rate, {k: v[a:b] for k, v in take.at.items()}, {k: v[a:b] for k, v in take.turn.items()})


def soft(v: np.ndarray, wide: float) -> np.ndarray:
    k = np.exp(-0.5 * (np.arange(-int(3 * wide), int(3 * wide) + 1) / wide) ** 2)
    pad = len(k) // 2
    return np.convolve(np.pad(v, pad, mode="edge"), k / k.sum(), "valid")


def mirror(rows: np.ndarray) -> np.ndarray:
    """The same movement with left and right exchanged."""
    order = [COLUMNS.index(c[:-1] + {"L": "R", "R": "L"}[c[-1]] if c[-1] in "LR" else c) for c in COLUMNS]
    return rows[:, order] * np.array([-1 if c in MIRRORED else 1 for c in COLUMNS])


def standing(take: Take) -> np.ndarray:
    """Pictures × 2: does the heel or the ball of this foot rest on the ground?"""
    out = []
    for s in "LR":
        heel = take.at["foot" + s] + np.einsum("nij,j->ni", take.turn["foot" + s], np.array([-0.05, 0, -0.07]))
        points = [heel, take.at["toe" + s]]
        rests = np.zeros(len(heel), bool)
        for p in points:
            floor = np.percentile(p[:, 2], 3)
            fast = np.linalg.norm(np.gradient(p, axis=0), axis=1) * take.rate
            rests |= (p[:, 2] < floor + 0.05) & (soft(fast, 1) < 0.75)
        # No holes and no flickers of up to three pictures
        for want in (True, False):
            edge = np.flatnonzero(np.diff(np.concatenate([[0], rests == want, [0]]).astype(int)))
            for a, b in zip(edge[::2], edge[1::2]):
                if b - a <= 3 and a > 0 and b < len(rests):
                    rests[a:b] = not want
        out.append(rests)
    return np.stack(out, 1)


@dataclass
class Stride:
    speed: float
    way: float              # where he goes, against the way he faces
    long: float             # metres of our figure
    share: tuple[float, float]
    other: float            # when the right foot lands
    gap: float              # how far the end is from the start
    bend: float             # how much he turns or changes his speed
    span: tuple[int, int]
    rows: np.ndarray | None = None
    on: np.ndarray | None = None


def strides(take: Take, straight: float | None, size: float = SIZE) -> list[Stride]:
    """All strides of a take. `straight`: 0 when he faces the way he goes, pi backwards, None as he faces."""
    on = standing(take)
    lands = np.flatnonzero(~on[:-1, 0] & on[1:, 0]) + 1
    place = take.at["pelvis"][:, :2] * size
    out = []
    for a, b in zip(lands[:-1], lands[1:]):
        n = b - a
        if not 24 <= n <= 110:
            continue
        right = np.flatnonzero(~on[a:b - 1, 1] & on[a + 1:b, 1]) + 1
        if len(right) != 1:
            continue
        go = place[b] - place[a]
        long = float(np.hypot(*go))
        thirds = [place[a + (b - a) * (k + 1) // 2] - place[a + (b - a) * k // 2] for k in range(2)]
        ways = [np.arctan2(t[1], t[0]) for t in thirds]
        bend = abs(np.angle(np.exp(1j * (ways[1] - ways[0])))) + abs(np.hypot(*thirds[1]) - np.hypot(*thirds[0])) / long
        m = take.turn["pelvis"][a:b]
        face = np.angle(np.mean(np.exp(1j * np.arctan2(m[:, 1, 0], m[:, 0, 0]))))
        travel = np.arctan2(go[1], go[0])
        way = float(np.angle(np.exp(1j * (travel - face))))
        yaw = np.full(n + 1, travel - straight if straight is not None else face)
        part = Take(take.name, take.rate, {k: v[a:b + 1] for k, v in take.at.items()}, {k: v[a:b + 1] for k, v in take.turn.items()})
        rows = retarget(part, yaw)
        gap = float(np.abs(rows[-1] - rows[0]).mean())
        out.append(Stride(long / (n / take.rate), way, long, (float(on[a:b, 0].mean()), float(on[a:b, 1].mean())), float(right[0] / n), gap, float(bend), (a, b), rows, on[a:b + 1]))
    return out


def loop(strides_: list[Stride]) -> tuple[np.ndarray, np.ndarray, float]:
    """One closed stride, both landings half a stride apart, out of several that are alike: their middle keeps what they share."""
    at = np.arange(ROWS) / ROWS
    all_rows, all_on = [], []
    for s in strides_:
        n = len(s.rows) - 1
        t = np.interp(at, [0, 0.5, 1], [0, s.other, 1]) * n
        closed = s.rows + np.linspace(0.5, -0.5, n + 1)[:, None] * (s.rows[-1] - s.rows[0])
        all_rows.append(np.stack([np.interp(t, np.arange(n + 1), c) for c in closed.T], 1))
        all_on.append(s.on[np.round(t).astype(int)])
    return np.mean(all_rows, 0), np.mean(all_on, 0) > 0.5, float(np.mean([s.long for s in strides_]))


__all__ = ["COLUMNS", "LEG", "ROWS", "Stride", "loop", "mirror", "strides", "take_of"]
