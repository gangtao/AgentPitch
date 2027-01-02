"""The bare man: MakeHuman's base mesh in the build we want, and how it hangs on the skeleton of motion3d.js.

Coordinates are those of the viewer: [ahead, right, up] in metres, feet on the ground, 1.80 m tall. His left is at y < 0.
MakeHuman stands with his arms half raised and his legs apart. He stays like that in the file: skin that is bound half way bends well in
both directions. `fit` says for each bone how it is turned and moved from there to the way the viewer's skeleton rests, arms down.
"""
import json
from pathlib import Path

import numpy as np

HIP, SHOULDER, UPPER, FORE = 0.095, 0.185, 0.29, 0.26          # as in motion3d.js
BONES = ["pelvis", "spine", "chest", "head", "thighL", "shinL", "footL", "toeL", "thighR", "shinR", "footR", "toeR",
         "armL", "foreL", "handL", "armR", "foreR", "handR"]
AT = {name: i for i, name in enumerate(BONES)}
REST = {"pelvis": [0, 0, 0.96], "spine": [0, 0, 1.05], "chest": [0, 0, 1.2], "head": [0, 0, 1.54]}
for side, s in (("L", -1), ("R", 1)):
    REST |= {f"thigh{side}": [0, s * HIP, 0.96], f"shin{side}": [0, s * HIP, 0.52], f"foot{side}": [0, s * HIP, 0.08], f"toe{side}": [0.12, s * HIP, 0.03],
             f"arm{side}": [0, s * SHOULDER, 1.45], f"fore{side}": [0, s * SHOULDER, 1.45 - UPPER], f"hand{side}": [0, s * SHOULDER, 1.45 - UPPER - FORE]}

# Which of our bones carries what MakeHuman's carry, by the start of the name; the first that fits counts.
CARRIES = [("neck01", {"chest": 0.65, "head": 0.35}), ("neck02", {"chest": 0.35, "head": 0.65}), ("neck03", {"chest": 0.1, "head": 0.9}),
           ("spine05", {"pelvis": 1}), ("spine04", {"pelvis": 0.5, "spine": 0.5}), ("spine03", {"spine": 1}), ("spine02", {"spine": 0.4, "chest": 0.6}), ("spine01", {"chest": 1}),
           ("root", {"pelvis": 1}), ("pelvis", {"pelvis": 1}), ("breast", {"chest": 1}), ("clavicle", {"chest": 1}), ("shoulder", {"chest": 0.6, "arm": 0.4}), ("upperarm", {"arm": 1}),
           ("lowerarm", {"fore": 1}), ("wrist", {"hand": 1}), ("metacarpal", {"hand": 1}), ("finger", {"hand": 1}), ("upperleg", {"thigh": 1}), ("lowerleg", {"shin": 1}),
           ("foot", {"foot": 1}), ("toe", {"toe": 1}), ("", {"head": 1})]


STANDS = {"mouth/mouth-angles-up": 0.35}          # MakeHuman's mouth is a little sad


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


class Man:
    """`parts` of MakeHuman's shapes, by the name of the file and how much of each."""

    def __init__(self, data: Path, shapes: dict):
        self.data, points, self.faces, group = data, [], [], ""
        self.groups = []
        for line in (data / "3dobjs/base.obj").open():
            if line.startswith("v "):
                points.append([float(x) for x in line.split()[1:4]])
            elif line.startswith("g "):
                group = line[2:].strip()
            elif line.startswith("f "):
                self.faces.append([int(x.split("/")[0]) - 1 for x in line.split()[1:]])
                self.groups.append(group)
        raw = np.array(points)
        for name, much in shapes.items():
            for line in (data / f"targets/{name}.target").open():
                cells = line.split()
                if len(cells) == 4 and not line.startswith("#"):
                    raw[int(cells[0])] += much * np.array(cells[1:], float)
        self.raw, body = raw, np.unique(self.triangles("body"))
        low, high = raw[body, 1].min(), raw[body, 1].max()
        self.at = np.stack([raw[:, 2], -raw[:, 0], raw[:, 1] - low], 1) * 1.80 / (high - low)
        self.size = 1.80 / (high - low)
        self.rig = json.loads((data / "rigs/default.mhskel").read_text())
        self.at[:, 0] -= 0.5 * (self.joint("upperleg01.L")[0] + self.joint("upperleg01.R")[0])
        self.upright()
        self.fit = self.fits()

    def triangles(self, *groups):
        out = []
        for face, group in zip(self.faces, self.groups):
            if group in groups:
                out += [[face[0], face[2], face[1]]] + ([[face[0], face[3], face[2]]] if len(face) == 4 else [])
        return np.array(out)

    def joint(self, bone, end="head"):
        return self.at[self.rig["joints"][self.rig["bones"][bone][end]]].mean(0)

    def upright(self):
        """He carries his head less far in front: the forehead has to be where motion3d.js heads the ball."""
        k = np.clip((self.at[:, 2] - 1.44) / 0.16, 0, 1) * (np.abs(self.at[:, 1]) < 0.16)
        self.at[:, 0] -= 0.030 * k * k * (3 - 2 * k)

    def weights(self):
        """How much each of our bones carries of every point."""
        out = np.zeros((len(self.at), len(BONES)))
        for name, pairs in json.loads((self.data / "rigs/default_weights.mhw").read_text())["weights"].items():
            side = name[-1] if name[-2:] in (".L", ".R") else ""
            for bone, much in next(v for k, v in CARRIES if name.startswith(k)).items():
                column = AT.get(bone, AT.get(bone + side))
                for i, w in pairs:
                    out[i, column] += w * much
        return out / np.maximum(out.sum(1, keepdims=True), 1e-9)

    def fits(self):
        """For each bone a 3x4 matrix from where he stands in the file to the rest of the viewer's skeleton."""
        fit = {name: np.eye(4)[:3] for name in BONES}

        def put(name, start, axes, rest_axes, long=1.0):
            # axes: [along the bone, sideways]; rest_axes: where these two point at rest
            full = lambda a, b: np.stack([unit(a), unit(b - unit(a) * (unit(a) @ b)), np.cross(unit(a), unit(b - unit(a) * (unit(a) @ b)))], 1)
            m = full(*map(np.array, rest_axes)) @ np.diag([long, 1, 1]) @ full(*axes).T
            fit[name] = np.concatenate([m, (np.array(REST[name]) - m @ start)[:, None]], 1)

        down, ahead = [0, 0, -1.0], [1.0, 0, 0]
        for side, s in (("L", -1), ("R", 1)):
            hip, knee, ankle = np.array([0, s * HIP, 0.96]), self.joint(f"lowerleg01.{side}"), self.joint(f"foot.{side}")
            put(f"thigh{side}", hip, (knee - hip, np.array(ahead)), (down, ahead), 0.44 / np.linalg.norm(knee - hip))
            put(f"shin{side}", knee, (ankle - knee, np.array(ahead)), (down, ahead), 0.44 / np.linalg.norm(ankle - knee))
            toes = self.joint(f"toe3-1.{side}") - ankle
            put(f"foot{side}", ankle, (toes * [1, 1, 0], np.array([0, 0, 1.0])), (ahead, [0, 0, 1.0]), 0.95)
            fit[f"toe{side}"] = fit[f"foot{side}"]
            shoulder, elbow, wrist = np.array([0.006, s * 0.192, 1.464]), self.joint(f"lowerarm01.{side}"), self.joint(f"wrist.{side}")
            bend = np.cross(elbow - shoulder, wrist - elbow)         # the axis of the elbow
            hinge = np.cross(down, ahead)
            put(f"arm{side}", shoulder, (elbow - shoulder, bend), (down, hinge), UPPER / np.linalg.norm(elbow - shoulder))
            put(f"fore{side}", elbow, (wrist - elbow, bend), (down, hinge), FORE / np.linalg.norm(wrist - elbow))
            # The hand hangs with its palm to the body and the thumb in front.
            thumb = self.joint(f"finger2-1.{side}") - self.joint(f"finger5-1.{side}")
            put(f"hand{side}", wrist, (self.joint(f"finger3-1.{side}") - wrist, thumb), (down, ahead), 0.97)
        return fit


def moved(fit, v):
    return v @ fit[:, :3].T + fit[:, 3]


def back(fit, v):
    return (v - fit[:, 3]) @ np.linalg.inv(fit[:, :3]).T


def athlete(data: Path, strong: float):
    """A footballer: -1 slender, 0 as most are, 1 powerful."""
    lean, usual, heavy = {"averagemuscle-minweight": 0.6, "minmuscle-minweight": 0.4}, {"maxmuscle-minweight": 0.5, "averagemuscle-averageweight": 0.5}, {"maxmuscle-averageweight": 0.6, "maxmuscle-maxweight": 0.4}
    mix = {-1: lean, 0: usual, 1: heavy}[strong]
    shapes = {**STANDS, **{f"macrodetails/{people}-male-young": 1 / 3 for people in ("african", "asian", "caucasian")}}
    for kind, much in mix.items():
        shapes[f"macrodetails/universal-male-young-{kind}"] = much
        shapes[f"macrodetails/proportions/male-young-{kind}-idealproportions"] = much
    return Man(data, shapes)
