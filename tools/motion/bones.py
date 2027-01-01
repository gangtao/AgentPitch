"""Recorded movement → poses of our figure. Reads the clips of Gameplay Football (.anim) and BVH files.

Everything is turned into one form first: `Take`, with the place and the turn of a few named joints for every picture, in
[ahead, right, up] metres. What follows does not know where a take came from.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

JOINTS = ["pelvis", "chest", "head", "thighL", "shinL", "footL", "thighR", "shinR", "footR", "armL", "foreL", "armR", "foreR"]
THIGH = SHIN = 0.44
UP = np.array([0.0, 0.0, 1.0])


@dataclass
class Take:
    name: str
    rate: float
    at: dict[str, np.ndarray]                    # joint → pictures × 3
    turn: dict[str, np.ndarray]                  # joint → pictures × 3 × 3, columns ahead, right, up
    meta: dict = field(default_factory=dict)


def quat(q: np.ndarray) -> np.ndarray:
    x, y, z, w = (q / np.linalg.norm(q, axis=-1, keepdims=True)).T
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
                     np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
                     np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], -2)


def smooth_keys(frames: np.ndarray, values: np.ndarray, at: np.ndarray, turns: bool) -> np.ndarray:
    """Through the keys on a curve without overshoot (PCHIP), so that hand-set keys do not show as corners."""
    values = values.copy()
    if turns:
        for i in range(1, len(values)):
            if values[i] @ values[i - 1] < 0:
                values[i] *= -1
    if len(frames) == 1:
        return np.repeat(values, len(at), 0)
    h = np.diff(frames).astype(float)[:, None]
    d = np.diff(values, axis=0) / h
    m = np.zeros_like(values)
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(values) - 1):
        same = d[i - 1] * d[i] > 0
        w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
        with np.errstate(divide="ignore", invalid="ignore"):
            m[i] = np.where(same, (w1 + w2) / (w1 / d[i - 1] + w2 / d[i]), 0)
    k = np.clip(np.searchsorted(frames, at, side="right") - 1, 0, len(h) - 1)
    t = np.clip((at - frames[k]) / h[k, 0], 0, 1)[:, None]
    return ((2 * t**3 - 3 * t**2 + 1) * values[k] + (t**3 - 2 * t**2 + t) * h[k] * m[k]
            + (3 * t**2 - 2 * t**3) * values[k + 1] + (t**3 - t**2) * h[k] * m[k + 1])


# ── Gameplay Football: x to his left, y behind him, z up; 100 pictures a second; sparse keys. ──
GF_TREE = {"body": (None, (0, 0, 0.96)), "middle": ("body", (0, 0, 0.15)), "neck": ("middle", (0, -0.03, 0.5)),
           "left_shoulder": ("middle", (0.16, -0.01, 0.48)), "left_elbow": ("left_shoulder", (-0.01, 0, -0.33)),
           "right_shoulder": ("middle", (-0.16, -0.01, 0.48)), "right_elbow": ("right_shoulder", (0.01, 0, -0.33)),
           "left_thigh": ("body", (0.087, 0, -0.01)), "left_knee": ("left_thigh", (0, 0, -0.42)), "left_ankle": ("left_knee", (0, -0.04, -0.44)),
           "right_thigh": ("body", (-0.087, 0, -0.01)), "right_knee": ("right_thigh", (0, 0, -0.42)), "right_ankle": ("right_knee", (0, -0.04, -0.44))}
GF_NAMES = {"pelvis": "body", "chest": "middle", "head": "neck", "thighL": "left_thigh", "shinL": "left_knee", "footL": "left_ankle",
            "thighR": "right_thigh", "shinR": "right_knee", "footR": "right_ankle", "armL": "left_shoulder", "foreL": "left_elbow",
            "armR": "right_shoulder", "foreR": "right_elbow"}


def read_gf(path: Path, rate: float = 100.0) -> Take:
    keys: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    text = path.read_text(encoding="latin1")
    for line in text.splitlines():
        part = [v for v in line.split(",") if v.strip()]
        if part and part[0] in {"player", *GF_TREE} and len(part) > 3:
            wide = 4 if part[0] == "player" else 5
            v = np.array([float(x) for x in part[1:]])
            v = v[: len(v) // wide * wide].reshape(-1, wide)
            keys[part[0]] = (v[:, 0], v[:, 1:])
    last = max(f[-1] for f, _ in keys.values())
    times = np.arange(0, last + 1e-6, 100 / rate)
    flip = np.array([[0, -1, 0], [-1, 0, 0], [0, 0, 1]])        # theirs → [ahead, right, up], a mirror
    root = smooth_keys(*keys["player"], times, False) if "player" in keys else np.zeros((len(times), 3))
    turn, at = {}, {}
    for name, (parent, offset) in GF_TREE.items():
        own = quat(smooth_keys(*keys[name], times, True))
        if parent is None:
            turn[name], at[name] = own, root + np.array(offset)
        else:
            turn[name], at[name] = turn[parent] @ own, at[parent] + turn[parent] @ np.array(offset, float)
    for side in ("left", "right"):
        at[side + "_hand"] = at[side + "_elbow"] + turn[side + "_elbow"] @ np.array([0, 0, -0.3])
    places = {**GF_NAMES, "handL": "left_hand", "handR": "right_hand"}
    ball = re.search(r"^extension,football,(.+)$", text, re.M)
    meta = dict(re.findall(r"<(\w+)>\s*([^<\s][^<]*?)\s*</", text))
    if ball:                                                    # when, and where against the start, the ball is played
        when, *where = [float(v) for v in ball[1].split(",")[:4]]
        meta["touch"], meta["ball"] = when / 100, (np.array(where) @ flip.T).tolist()
    for key in ("balldirection", "incomingballdirection"):
        if key in meta:
            meta[key] = (np.array([float(v) for v in meta[key].split(",")]) @ flip.T).tolist()
    return Take(path.stem, rate, {n: at[g] @ flip.T for n, g in places.items()}, {n: flip @ turn[g] @ flip.T for n, g in GF_NAMES.items()},
                meta)


# ── BVH: a tree of joints with offsets and angles. `names` says which joint is which. ──
BVH_NAMES = {"pelvis": "Hips", "chest": "Chest4", "head": "Head", "thighL": "LeftHip", "shinL": "LeftKnee", "footL": "LeftAnkle", "thighR": "RightHip",
             "shinR": "RightKnee", "footR": "RightAnkle", "armL": "LeftShoulder", "foreL": "LeftElbow", "armR": "RightShoulder", "foreR": "RightElbow",
             "handL": "LeftWrist", "handR": "RightWrist"}


def read_bvh(path: Path, names: dict[str, str] = BVH_NAMES, metres: float = 0.01) -> Take:
    """Y up, the figure at rest looks along +z with his left at +x and his arms out, as 100STYLE has it."""
    tree: list[dict] = []
    stack: list[int] = []
    lines = iter(path.read_text().splitlines())
    for line in lines:
        word = line.split()
        if not word:
            continue
        if word[0] in ("ROOT", "JOINT", "End"):
            tree.append({"name": word[1] if word[0] != "End" else f"{tree[stack[-1]]['name']}_end", "parent": stack[-1] if stack else None, "channels": []})
        elif word[0] == "{":
            stack.append(len(tree) - 1)
        elif word[0] == "}":
            stack.pop()
        elif word[0] == "OFFSET":
            tree[-1]["offset"] = np.array([float(v) for v in word[1:4]])
        elif word[0] == "CHANNELS":
            tree[-1]["channels"] = word[2:]
        elif word[0] == "Frames:":
            break
    step = float(next(lines).split()[-1])
    data = np.array([np.fromstring(line, sep=" ") for line in lines if line.strip()])
    flip = np.array([[0, 0, 1], [-1, 0, 0], [0, 1, 0]])         # theirs → [ahead, right, up], a mirror
    column, turn, at = 0, [], []
    for joint in tree:
        own, place = np.repeat(np.eye(3)[None], len(data), 0), np.repeat(joint["offset"][None], len(data), 0)
        for channel in joint["channels"]:
            v, axis = data[:, column], "XYZ".index(channel[0])
            column += 1
            if channel.endswith("position"):
                place = place.copy()
                place[:, axis] = v
            else:
                q = np.zeros((len(v), 4))
                q[:, axis], q[:, 3] = np.sin(np.radians(v) / 2), np.cos(np.radians(v) / 2)
                own = own @ quat(q)
        p = joint["parent"]
        turn.append(own if p is None else turn[p] @ own)
        at.append(place if p is None else at[p] + np.einsum("nij,nj->ni", turn[p], place))
    index = {j["name"]: i for i, j in enumerate(tree)}
    return Take(path.stem, 1 / step, {n: at[index[g]] @ flip.T * metres for n, g in names.items()}, {n: flip @ turn[index[g]] @ flip.T for n, g in names.items()})


# ── Retargeting: the angles that motion3d.js draws from. ──
def _angles(m: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Turned to the right, bent forward, tipped to the right."""
    return np.arctan2(m[:, 1, 0], m[:, 0, 0]), -np.arcsin(np.clip(m[:, 2, 0], -1, 1)), np.arctan2(-m[:, 2, 1], m[:, 2, 2])


def _yaw(a: np.ndarray) -> np.ndarray:
    c, s, o = np.cos(a), np.sin(a), np.zeros_like(a)
    return np.stack([np.stack([c, -s, o], -1), np.stack([s, c, o], -1), np.stack([o, o, o + 1], -1)], -2)


TRUNK = ["hip", "pelvis", "bow", "tilt", "lean", "twist", "roll"]
LEG = ["ahead", "right", "down", "foot", "swivel", "open"]
ARM = ["ux", "uy", "uz", "fx", "fy", "fz"]          # where the upper arm and the forearm point, against the chest
COLUMNS = TRUNK + [f"{k}{s}" for s in "LR" for k in LEG] + [f"{k}{s}" for s in "LR" for k in ARM]


def retarget(take: Take, heading: np.ndarray) -> np.ndarray:
    """Pictures × COLUMNS. `heading`: the way he faces in every picture; all angles are against it. Legs are given by where the
    ankle is from the hip joint, in metres of our figure, because steps are made longer or shorter later."""
    back = _yaw(-heading)
    at = {n: np.einsum("nij,nj->ni", back, v - take.at["pelvis"]) for n, v in take.at.items()}
    turn = {n: back @ v for n, v in take.turn.items()}
    length = np.mean([np.linalg.norm(at["shin" + s] - at["thigh" + s], axis=1).mean() + np.linalg.norm(at["foot" + s] - at["shin" + s], axis=1).mean() for s in "LR"])
    size = (THIGH + SHIN) / length
    out = {}
    out["pelvis"], pelvis_bend, out["tilt"] = _angles(turn["pelvis"])
    out["twist"], chest_bend, chest_roll = _angles(turn["chest"])
    out["lean"], out["bow"] = chest_bend / 1.12, pelvis_bend - 0.45 * chest_bend / 1.12
    out["roll"] = chest_roll + 0.7 * out["tilt"]
    out["hip"] = take.at["pelvis"][:, 2] * size
    for s, side in (("L", -1), ("R", 1)):
        leg, knee = (at["foot" + s] - at["thigh" + s]) * size, (at["shin" + s] - at["thigh" + s]) * size
        out["ahead" + s], out["right" + s], out["down" + s] = leg[:, 0], leg[:, 1], -leg[:, 2]
        out["foot" + s] = _angles(turn["foot" + s])[1]
        # How far the knee is turned out of the plane in which our leg bends.
        axis = leg / np.linalg.norm(leg, axis=1, keepdims=True)
        plane = np.cross(np.cross(axis, np.broadcast_to([1.0, 0, 0], axis.shape)), axis)
        off = knee - (knee * axis).sum(1, keepdims=True) * axis
        bent = np.linalg.norm(off, axis=1)
        raw = np.arctan2((np.cross(plane, off) * axis).sum(1), (plane * off).sum(1))
        out["swivel" + s] = np.clip(raw, -0.9, 0.9) * np.clip(bent / 0.08, 0, 1)
        out["open" + s] = np.clip(_angles(turn["foot" + s])[0] - side * 0.12, -0.8, 0.8)
        round_ = _yaw(-out["twist"])
        for key, bone, end in (("u", "arm", "fore"), ("f", "fore", "hand")):
            way = at[end + s] - at[bone + s]
            way = np.einsum("nij,nj->ni", round_, way / np.linalg.norm(way, axis=1, keepdims=True))
            for k, axis in enumerate("xyz"):
                out[key + axis + s] = way[:, k]
    return np.stack([out[c] for c in COLUMNS], 1)
