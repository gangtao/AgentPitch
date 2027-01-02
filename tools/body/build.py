"""MakeHuman's body → static/body3d.js: a footballer in his kit, in three degrees of detail.

    git clone --filter=blob:none https://github.com/makehumancommunity/makehuman     (the data is CC0, see SOURCES.md)
    pip install numpy scipy trimesh rtree embreex pyfqmr
    python tools/body/build.py makehuman/makehuman/data

Shirt, shorts and socks are the body itself, smoothed, hung out and cut off; boots are wrapped round the foot. A second shape,
`more`, says how each corner moves for a man who is more powerful than most, or less; `face` the same for two ways in which heads differ.
"""
import base64
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from cloth import Piece, nearest, outside, turn_radius
from human import AT, BONES, REST, STANDS, Man, athlete, back, moved
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

SKIN, SHIRT, SHORTS, SOCKS, BOOTS, HAIR, GLOVES, TRIM, SOLE, SLEEVE, EYE = range(11)      # as in scene3d.js
SIDES = (("L", -1), ("R", 1))
# Between two bones lies a joint that turns half as much, so that knees and shoulders do not cave in. scene3d.js has the same list.
JOINTS = [(a + s, b + s) if a != "pelvis" and a != "chest" else (a, b + s) for s in "LR" for a, b in (("pelvis", "thigh"), ("thigh", "shin"), ("chest", "arm"), ("arm", "fore"))] + [("chest", "head")]
# Triangles of each piece (left and right each) for a man who fills the picture, one in an ordinary picture, and a small one
TRIANGLES = {"head": (3000, 640, 190), "hair": (900, 260, 90), "eyes": (72, 24, 12), "shirt": (2200, 800, 260), "shorts": (1400, 480, 150), "sock": (420, 140, 44),
             "leg": (320, 130, 40), "arm": (420, 150, 44), "hand": (900, 150, 36), "boot": (520, 180, 56), "sole": (300, 70, 26)}
# Two ways in which heads differ: [shapes at one end, shapes at the other]. Nobody's portrait: every man gets his own share of each.
both = lambda name, much: {f"{kind}/{side}-{rest}": much for kind, rest in [name.split("/")] for side in "lr"}
FACES = [({"head/head-square": 0.7, "chin/chin-width-incr": 0.6, "head/head-fat-incr": 0.35, "nose/nose-scale-horiz-incr": 0.5, "mouth/mouth-scale-horiz-incr": 0.35, "chin/chin-height-decr": 0.3},
          {"head/head-oval": 0.8, "chin/chin-width-decr": 0.5, "chin/chin-height-incr": 0.45, "nose/nose-scale-vert-incr": 0.4, "nose/nose-hump-incr": 0.5, **both("cheek/cheek-volume-decr", 0.5)}),
         ({"macrodetails/african-male-young": 1.0, "forehead/forehead-nubian-incr": 0.2}, {"macrodetails/caucasian-male-young": 1.0, "nose/nose-point-up": 0.3})]
ROUND = (40, 18, 9)         # corners round a collar, a cuff and every other edge of cloth


def step(a, b, v):
    u = np.clip((v - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


class Kit:
    def __init__(self, data):
        self.man = man = athlete(data, 0)
        self.w, self.faces_end = man.weights(), man.triangles("body").max() + 1
        self.more = (self.beside(athlete(data, 1)) - self.beside(athlete(data, -1))) / 2
        self.own = np.concatenate([self.w, self.more, *(self.face(data, *shapes) for shapes in FACES)], 1)
        self.faces = man.triangles("body")
        self.skin = Piece(man.at, self.faces, self.own)
        self.skin_count = len(self.skin.at)
        self.skin_n = self.skin.normals()
        self.parts, self.bands = {}, {}

    def beside(self, other):
        """The corners of another man, brought to where this one has them: only the shape of his limbs is left."""
        out = np.zeros_like(other.at)
        for i, name in enumerate(BONES):
            out += self.w[:, i:i + 1] * back(self.man.fit[name], moved(other.fit[name], other.at))
        return out

    def face(self, data, plus, minus):
        """Half the way from one shape of head to another."""
        change = (Man(data, STANDS | plus).raw - Man(data, STANDS | minus).raw)[:, [2, 0, 1]] * [1, -1, 1] * self.man.size / 2
        z = self.man.at[:, 2]
        neck = (self.w[:, AT["head"]] > 0.3) & (z > 1.50) & (z < 1.55) & (np.arange(len(z)) < self.faces_end)
        return (change - change[neck].mean(0)) * (step(1.52, 1.58, z) * (np.abs(self.man.at[:, 1]) < 0.16))[:, None]

    def carried(self, *names):
        return self.w[:, [AT[n] for n in names]].sum(1)

    def along(self, at, bone, end):
        """How far along a limb places lie, 0 at its joint and 1 at the next."""
        a, b = (back(self.man.fit[n], np.array(REST[n], float)) for n in (bone, end))
        return (at - a) @ (b - a) / ((b - a) @ (b - a)), a, b

    def piece(self, mask):
        return Piece(self.man.at, self.faces[mask[self.faces].all(1)], self.own)

    def finer(self, p):
        e, key, _ = p.edge_pairs()
        find = {tuple(k): i + len(p.at) for i, k in enumerate(key)}
        at, own = np.concatenate([p.at, p.at[key].mean(1)]), np.concatenate([p.own, p.own[key].mean(1)])
        f = []
        for a, b, c in p.faces:
            ab, bc, ca = (find[(min(x, y), max(x, y))] for x, y in ((a, b), (b, c), (c, a)))
            f += [[a, ab, ca], [ab, b, bc], [ca, bc, c], [ab, bc, ca]]
        return Piece(at, np.array(f), own)

    # ── What he wears ────────────────────────────────────────────────
    def trunk(self):
        """How far the shirt hangs from the middle of the body, by angle and height."""
        arms = self.carried("armL", "armR", "foreL", "foreR", "handL", "handR")
        at = np.concatenate([self.finer(self.piece(arms < 0.45)).at, self.parts["shorts"][1].at])
        at = at[(at[:, 2] > 0.80) & (at[:, 2] < 1.50)]
        nz, na = 71, 48
        angle = np.floor((np.arctan2(at[:, 1], at[:, 0] - 0.03) / (2 * np.pi) % 1) * na).astype(int) % na
        row = np.clip(np.round((at[:, 2] - 0.80) * 100).astype(int), 0, nz - 1)
        r = np.zeros((nz, na))
        for k in (-1, 0, 1):
            np.maximum.at(r, (np.clip(row + k, 0, nz - 1), angle), np.hypot(at[:, 1], at[:, 0] - 0.03))
        for _ in range(4):                     # fill what no corner fell into
            hole = r == 0
            r[hole] = np.maximum(np.roll(r, 1, 1), np.roll(r, -1, 1))[hole]
        r = gaussian_filter(r, (1.2, 1.0), mode=("nearest", "wrap"))
        r[:9] = np.minimum(r[:9], r[9])      # his legs are apart in the file
        hang = r.copy()
        a = (np.arange(na) + 0.5) / na * 2 * np.pi
        falls = 0.10 + 0.14 * np.sin(a) ** 2 + 0.05 * (np.cos(a) < 0)
        for i in range(nz - 12, -1, -1):
            hang[i] = np.maximum(r[i] + 0.012 + (0.010 - 0.012 * step(-0.2, -0.8, np.cos(a))) * step(1.15, 0.90, 0.80 + i / 100), hang[i + 1] - falls * 0.01)
        self.hang = gaussian_filter(hang, (2.0, 1.2), mode=("nearest", "wrap"))

    def hung(self, at):
        """The radius of the shirt at the angle and height of these places."""
        nz, na = self.hang.shape
        a = (np.arctan2(at[:, 1], at[:, 0] - 0.03) / (2 * np.pi) % 1) * na - 0.5
        z = np.clip((at[:, 2] - 0.80) * 100, 0, nz - 1.001)
        i, j = np.floor(z).astype(int), np.floor(a).astype(int)
        u, v = z - i, a - j
        g = lambda p, q: self.hang[p, q % na]
        return (1 - u) * ((1 - v) * g(i, j) + v * g(i, j + 1)) + u * ((1 - v) * g(i + 1, j) + v * g(i + 1, j + 1))

    def shirt(self):
        self.trunk()
        p = self.piece(self.carried("handL", "handR", "foreL", "foreR", "footL", "footR", "shinL", "shinR") < 0.5)
        inside = np.ones(len(p.at))
        x, y, z = p.at.T
        opening = lambda x, y, z: np.minimum(np.maximum(1.538 - (x + 0.06) * 0.42 - z, np.hypot(0.9 * (x - 0.008), y) - 0.076), 1.56 - z)
        inside = np.minimum(inside, opening(x, y, z))
        for side, s in SIDES:
            t, *_ = self.along(p.at, "arm" + side, "fore" + side)
            inside = np.where(p.own[:, AT["arm" + side]] > 0.3, np.minimum(inside, 0.66 - t), inside)
        p = p.cut(inside)
        p = p.cut(p.at[:, 2] - 0.945)
        p = self.finer(p).smooth(14, own=True).smooth(18)
        p.at += 0.007 * p.normals()
        outside(p, self.skin.at, self.skin_n, 0.006)
        arms = sum(p.own[:, AT["arm" + side]] for side, _ in SIDES)
        r = np.hypot(p.at[:, 0] - 0.03, p.at[:, 1])
        k = (1 + (self.hung(p.at) / r - 1) * step(1.40, 1.26, p.at[:, 2]) * step(0.35, 0.05, arms))[:, None]
        p.at[:, :2] = [0.03, 0] + (p.at[:, :2] - [0.03, 0]) * k
        for side, s in SIDES:
            t, a, b = self.along(p.at, "arm" + side, "fore" + side)
            far, angle, r, e, g = turn_radius(p.at, a + [0.004, 0, 0], b - a, np.array([1.0, 0, 0]))
            want = np.maximum(r + 0.004, 0.061 + 0.010 * step(0.3, 0.66, t) + 0.006 * step(0.3, 0.66, t) * np.sin(3 * angle + 0.7))
            k = step(0.15, 0.5, t) * (p.own[:, AT["arm" + side]] > 0.5)
            p.at += (k * (want - r))[:, None] * (np.cos(angle)[:, None] * e + np.sin(angle)[:, None] * g)
        p.smooth(5)
        outside(p, self.skin.at, self.skin_n, 0.006)

        # Below the waist it goes with the hips and the thighs, as what it lies on does.
        def even(at):
            # Round the hem every corner has its own angle: the cleft of the seat would fold it
            a = np.unwrap(np.arctan2(at[:, 1], at[:, 0] - 0.03))
            way = np.sign(a[-1] - a[0]) * 2 * np.pi / len(a) * np.arange(len(a))
            return gaussian_filter(a - way, 6, mode="wrap") + way

        def row(z):
            def made(base, own):
                a = even(base)
                at = np.column_stack([0.03 + np.cos(a), np.sin(a), np.full(len(a), z)])
                r = self.hung(at) + 0.0035 * step(0.95, 0.87, z) * np.sin(7 * a + 1.3) * np.sin(2 * a + 0.4)
                return np.column_stack([0.03 + r * np.cos(a), r * np.sin(a), at[:, 2] + 0.006 * np.sin(a) ** 2]), own
            return made
        loop = p.rim(np.array([0.03, 0, 0.94]))
        p.at[loop] = row(0.945)(p.at[loop], None)[0]
        p.longer(np.array([0.03, 0, 0.94]), [row(z) for z in (0.934, 0.923, 0.912, 0.901, 0.890, 0.880, 0.870)])
        low = p.at[:, 2] < 1.02
        _, which, share = nearest(self.skin, p.at[low])
        p.own[low] = (self.own[self.faces[which]] * share[..., None]).sum(1)
        behind = 0.6 * step(1.0, 0.92, p.at[:, 2]) * step(0.02, -0.04, p.at[:, 0])       # at the back it hangs from the seat
        for bone in ("thighL", "thighR"):
            p.own[:, AT["pelvis"]] += behind * p.own[:, AT[bone]]
            p.own[:, AT[bone]] *= 1 - behind
        p.smooth(24, own=True, hold=step(1.0, 1.1, p.at[:, 2]))
        p.smooth(2, 0.4, hold=(p.at[:, 2] > 0.96) * 1.0)
        # It lies over the shorts.
        under = self.parts["shorts"][1]
        for _ in range(3):
            outside(p, under.at, under.normals(), 0.007)
            p.smooth(2, 0.5, hold=step(0.98, 1.04, p.at[:, 2]))
        self.parts["shirt"] = (SHIRT, p)
        under.at = self.tight
        # Collar, cuffs and hem are bands round the edges: they stay clean with few triangles.
        n = p.normals()
        down = np.array([0, 0, -1.0])
        self.band("hem", SHIRT, p, n, np.array([0.03, 0, 0.870]), down, [(-0.025, 0.0022), (0.0, 0.0030), (0.0015, -0.002), (-0.03, -0.006)])
        self.band("collar", TRIM, p, n, np.array([0.0, 0, 1.52]), np.array([0.30, 0, 0.95]), [(-0.017, 0.0025), (-0.008, 0.0045), (0.003, 0.0035), (0.003, -0.003), (-0.02, -0.006)])
        for side, s in SIDES:
            t, a, b = self.along(p.at, "arm" + side, "fore" + side)
            self.band("cuff" + side, TRIM, p, n, a + 0.66 * (b - a), unit_rows((b - a)[None])[0], [(-0.018, 0.0025), (0.001, 0.0035), (0.001, -0.003), (-0.03, -0.007)])

    def band(self, name, kind, p, normal, near, ahead, rows):
        """Strips round an open edge. Each of `rows`: how far ahead of the edge, and how far out of the cloth."""
        loop = p.rim(near)
        at = gaussian_filter(p.at[loop], (1.5, 0), mode="wrap")
        out = unit_rows(gaussian_filter(normal[loop], (2, 0), mode="wrap"))
        ahead = unit_rows(ahead - out * (out @ ahead)[:, None])
        # Along the cloth, across the edge
        made = [Piece.ringed([at + ahead * a + out * (o + loose * (o > 0)) for a, o in rows], p.own[loop], n) for n, loose in zip(ROUND, (0, 0.002, 0.005))]
        for p in made:
            n = len(p.at) // len(rows)
            p.inner = np.repeat([0.4 if o < 0 else 1.0 for _, o in rows], n)
            # The inside looks the same way as the outside, or it would come through when the cloth flaps.
            side = np.tile(p.normal[:n], (len(rows), 1))
            p.normal = np.where((p.normal * side).sum(1, keepdims=True) < 0, -p.normal, p.normal)
        self.bands[name] = (kind, made)

    def shorts(self):
        p = self.piece(self.carried("pelvis", "spine", "thighL", "thighR") > 0.5)
        p = p.cut(0.915 - p.at[:, 2])
        inside = np.ones(len(p.at))
        for side, s in SIDES:
            t, *_ = self.along(p.at, "thigh" + side, "shin" + side)
            inside = np.where(p.own[:, AT["thigh" + side]] > 0.5, np.minimum(inside, 0.80 - t), inside)
        p = self.finer(p.cut(inside)).smooth(12, own=True).smooth(26)
        p.at += 0.009 * p.normals()
        outside(p, self.skin.at, self.skin_n, 0.008)
        for side, s in SIDES:
            t, a, b = self.along(p.at, "thigh" + side, "shin" + side)
            far, angle, r, e, g = turn_radius(p.at, a + [0.012, 0, 0], b - a, np.array([1.0, 0, 0]))
            hem = step(0.30, 0.80, t)
            want = np.maximum(r + 0.003, 0.088 + 0.018 * hem + 0.006 * hem * np.cos(2 * angle) + 0.007 * hem * np.sin(5 * angle + s) * np.sin(2 * angle + 0.5))
            k = step(0.22, 0.55, t) * (p.own[:, AT["thigh" + side]] > 0.5)
            p.at += (k * (want - r))[:, None] * (np.cos(angle)[:, None] * e + np.sin(angle)[:, None] * g)
        p.smooth(6)
        outside(p, self.skin.at, self.skin_n, 0.007)
        for side, s in SIDES:
            t, a, b = self.along(p.at, "thigh" + side, "shin" + side)
            self.band("leghem" + side, SHORTS, p, p.normals(), a + 0.8 * (b - a), b - a, [(-0.025, 0.0016), (0.001, 0.0020), (0.001, -0.002), (-0.05, -0.008)])
        # Under the shirt they lie close to him, or they would come through it when he lifts a leg.
        far, i = cKDTree(self.skin.at).query(p.at)
        k = step(0.865, 0.905, p.at[:, 2])[:, None]
        self.parts["shorts"] = (SHORTS, p)
        self.tight = p.at - k * np.maximum(0, ((p.at - self.skin.at[i]) * self.skin_n[i]).sum(1, keepdims=True) - 0.003) * self.skin_n[i]

    def legs(self):
        for side, s in SIDES:
            p = self.piece(self.carried("thigh" + side, "shin" + side) > 0.6)
            t, *_ = self.along(p.at, "thigh" + side, "shin" + side)
            p = p.cut(t - 0.50)
            u, *_ = self.along(p.at, "shin" + side, "foot" + side)
            self.parts["leg" + side] = (SKIN, p.cut(0.16 - u))
            sock = self.piece(self.carried("shin" + side, "foot" + side) > 0.6)
            u, a, b = self.along(sock.at, "shin" + side, "foot" + side)
            sock = sock.cut(np.minimum(u - 0.125, 0.98 - u)).smooth(3, own=True).smooth(3)
            u, *_ = self.along(sock.at, "shin" + side, "foot" + side)
            n = sock.normals()
            # A pad on the shin, and the sock a little thicker round the ankle
            sock.at += n * (0.0045 + 0.005 * step(0.3, 0.9, n[:, 0]) * step(0.2, 0.3, u) * step(0.72, 0.6, u) - 0.0035 * step(0.86, 0.94, u))[:, None]
            self.band("band" + side, TRIM, sock, n, a + 0.125 * (b - a), a - b, [(-0.030, 0.0030), (-0.027, 0.0050), (0.0, 0.0045), (0.003, 0.0), (-0.01, -0.008)])
            self.parts["sock" + side] = (SOCKS, sock)
            self.boot(side, s)

    def boot(self, side, s):
        """Wrapped round the foot like tape: slices from heel to toe."""
        from scipy.spatial import ConvexHull
        fit = self.man.fit["foot" + side]
        foot = moved(fit, self.finer(self.finer(self.piece(self.carried("foot" + side, "toe" + side, "shin" + side) > 0.5))).at)
        foot = foot[foot[:, 2] < 0.13]
        heel, toe, n = foot[:, 0].min(), foot[:, 0].max(), 28
        rows, soles = [], []
        places = heel + (toe - heel) * (0.5 - 0.5 * np.cos(np.linspace(0.10, 0.96, 25) * np.pi))
        for x in places:
            high = 0.098 - 0.022 * step(heel + 0.03, heel + 0.10, x)           # lower in front of the ankle
            near = foot[(np.abs(foot[:, 0] - x) < 0.011) & (foot[:, 2] < high + 0.012)][:, 1:]
            near = near.copy()
            near[:, 1] = np.minimum(near[:, 1], high)
            hull = near[ConvexHull(near).vertices]
            c = (hull.min(0) + hull.max(0)) / 2
            a = np.arange(n) / n * 2 * np.pi
            way = np.stack([np.cos(a), np.sin(a)], 1)
            # Where a ray from the middle leaves the hull
            nxt = np.roll(hull, -1, 0) - hull
            out = np.full(n, 0.0)
            for p, e in zip(hull - c, nxt):
                det = way[:, 0] * e[1] - way[:, 1] * e[0]
                with np.errstate(divide="ignore", invalid="ignore"):
                    far, where = (p[0] * e[1] - p[1] * e[0]) / det, (p[0] * way[:, 1] - p[1] * way[:, 0]) / det
                ok = (far > 0) & (where >= -1e-6) & (where <= 1 + 1e-6)
                out[ok] = np.maximum(out[ok], far[ok])
            yz = c + way * (out[:, None] + 0.0065)
            yz[:, 1] = np.maximum(yz[:, 1], 0.011)
            rows.append(np.column_stack([np.full(n, x), yz]))
            soles.append([x, near[near[:, 1] < 0.035][:, 0].min() - 0.005, near[near[:, 1] < 0.035][:, 0].max() + 0.005])
        rows = np.array(rows)
        for _ in range(3):
            rows[1:-1] = 0.5 * rows[1:-1] + 0.25 * (rows[:-2] + rows[2:])
            rows = 0.5 * rows + 0.25 * (np.roll(rows, 1, 1) + np.roll(rows, -1, 1))
        # Round at both ends
        for first, k, way in ((0, 1, -1), (-1, -2, 1)):
            c = rows[first].mean(0)
            rows = np.concatenate([[c + (rows[0] - c) * 0.72 - [0.0075, 0, 0]], rows]) if first == 0 else np.concatenate([rows, [c + (rows[-1] - c) * 0.70 + [0.007, 0, 0]]])
        m = len(rows)
        at = np.concatenate([rows.reshape(-1, 3), [rows[0].mean(0) - [0.002, 0, 0], rows[-1].mean(0) + [0.002, 0, 0]]])
        faces = []
        for i in range(m - 1):
            for k in range(n):
                a, b = i * n + k, i * n + (k + 1) % n
                faces += [[a, a + n, b], [b, a + n, b + n]]
        faces += [[m * n, k, (k + 1) % n] for k in range(n)] + [[m * n + 1, (m - 1) * n + (k + 1) % n, (m - 1) * n + k] for k in range(n)]
        self.parts["boot" + side] = (BOOTS, self.shod(at, faces, side, fit))
        # The sole: its outline, and the same a little lower
        soles = np.array(soles)
        for _ in range(2):
            soles[1:-1, 1:] = 0.5 * soles[1:-1, 1:] + 0.25 * (soles[:-2, 1:] + soles[2:, 1:])
        line = np.concatenate([np.column_stack([soles[:, 0], soles[:, 1]]), np.column_stack([soles[:, 0], soles[:, 2]])[::-1]])
        k, mid = len(line), line.mean(0)
        layers = [(0.021, 1.0), (0.012, 1.015), (0.006, 0.98), (0.006, 0.90)]
        at = np.concatenate([np.column_stack([mid + (line - mid) * f, np.full(k, z)]) for z, f in layers] + [[[*mid, 0.006]]])
        faces = [t for i in range(len(layers) - 1) for j in range(k) for t in ([i * k + j, i * k + (j + 1) % k, (i + 1) * k + j], [i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j])]
        faces += [[len(at) - 1, (len(layers) - 1) * k + j, (len(layers) - 1) * k + (j + 1) % k] for j in range(k)]
        studs = []
        for sx, sy in ((0.11, 0.3), (0.11, 0.7), (0.60, 0.16), (0.60, 0.84), (0.76, 0.2), (0.76, 0.8), (0.90, 0.5)):
            x = heel + sx * (toe - heel)
            low, high = (np.interp(x, soles[:, 0], soles[:, q]) for q in (1, 2))
            c, r0 = np.array([x, low + sy * (high - low)]), len(at) + 12 * len(studs)
            ring = np.stack([np.cos(np.arange(6) * np.pi / 3), np.sin(np.arange(6) * np.pi / 3)], 1)
            studs.append(np.concatenate([np.column_stack([c + ring * 0.0065, np.full(6, 0.0065)]), np.column_stack([c + ring * 0.0045, np.full(6, -0.003)])]))
            faces += [t for j in range(6) for t in ([r0 + j, r0 + (j + 1) % 6, r0 + 6 + j], [r0 + (j + 1) % 6, r0 + 6 + (j + 1) % 6, r0 + 6 + j])] + [[r0 + 6, r0 + 6 + j, r0 + 7 + j] for j in range(1, 5)]
        self.parts["sole" + side] = (SOLE, self.shod(np.concatenate([at, *studs]), faces, side, fit))

    def shod(self, at, faces, side, fit):
        faces, own = np.array(faces), np.zeros((len(at), self.own.shape[1]))
        bend = step(0.085, 0.145, at[:, 0])
        own[:, AT["toe" + side]], own[:, AT["foot" + side]] = bend, 1 - bend
        p = Piece(back(fit, at), faces, own)
        q = p.at[p.faces]                 # every triangle looks outwards
        if (np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]) * (q.mean(1) - p.at.mean(0))).sum() < 0:
            p.faces = p.faces[:, ::-1]
        return p

    # ── What of him one sees ─────────────────────────────────────────
    def body(self):
        x, y, z = self.man.at.T
        head = self.piece((z > 1.40) & (np.abs(y) < 0.15))
        x, y, z = head.at.T
        # What nobody sees from outside is left out: the inside of mouth, nose and eyelids.
        n = head.normals()
        seen = self.dark(head.at, n, trimesh.Trimesh(head.at, head.faces, process=False), 1.0)
        head = Piece(head.at, head.faces[seen[head.faces].max(1) > 0.10], head.own)
        x, y, z = head.at.T
        self.parts["head"] = (SKIN, head.cut(np.minimum(z - (1.480 - (x + 0.06) * 0.36), 0.105 - np.hypot(0.9 * x, y) + 2 * step(1.53, 1.56, z))))
        hair = self.piece((self.man.at[:, 2] > 1.56) & (self.w[:, AT["head"]] > 0.9) & (np.abs(self.man.at[:, 1]) < 0.0815))
        self.parts["hair"] = (HAIR, self.scalp(hair))
        eyes = self.man.triangles("helper-l-eye", "helper-r-eye")
        own = self.own.copy()
        own[:, :21] = np.eye(1, 21, AT["head"])
        eye = Piece(self.man.at, eyes, own)
        front = np.array([eye.at[eye.at[:, 1] * s > 0, 0].mean() for s in (-1, 1)])
        self.parts["eyes"] = (EYE, eye.cut(eye.at[:, 0] - front.mean() - 0.002))
        for side, s in SIDES:
            p = self.piece(self.carried("arm" + side, "fore" + side, "hand" + side) > 0.6)
            t, *_ = self.along(p.at, "arm" + side, "fore" + side)
            p = p.cut(np.where(p.own[:, AT["arm" + side]] > 0.5, t - 0.42, 1))
            u, *_ = self.along(p.at, "fore" + side, "hand" + side)
            far = p.own[:, AT["arm" + side]] > 0.5
            self.parts["arm" + side] = (SLEEVE, p.cut(np.where(far, 1, 1.05 - u)))
            self.parts["hand" + side] = (GLOVES, self.relaxed(p.cut(np.where(far, -1, u - 1.0)), side))

    def scalp(self, p):
        x, y, z = p.at.T
        # As hairline() in scene3d.js for the man whose hair begins lowest, and a little lower
        x = x - 0.027
        front, behind, s = step(0.030, 0.072, x), step(-0.012, -0.038, x), np.abs(y)
        low = 1.690 + 0.040 * front - 0.030 * (1 - front) - 0.043 * behind + front * (0.010 * step(0.018, 0.044, s) - 0.05 * np.maximum(0, s - 0.054))
        p = p.cut(z - low + 0.016)
        p.smooth(4)
        p.at += 0.0025 * p.normals() * step(0.0, 0.03, p.at[:, 2] - 1.70)[:, None]          # or the skull would look out at the crown
        return p

    def relaxed(self, p, side):
        """The fingers a little bent and closer together, as they are when nobody thinks of them."""
        man, w = self.man, {}
        raw = json.loads((man.data / "rigs/default_weights.mhw").read_text())["weights"]
        for f in range(1, 6):
            for k in range(1, 4):
                v = np.zeros((len(man.at), 1))
                for i, much in raw[f"finger{f}-{k}.{side}"]:
                    v[i] = much
                w[f, k] = v
        from scipy.spatial.transform import Rotation
        near = cKDTree(man.at[:self.skin_count]).query(p.at)[1]
        wrist, middle = man.joint(f"wrist.{side}"), man.joint(f"finger3-1.{side}")
        ahead, wide = unit_rows((middle - wrist)[None])[0], man.joint(f"finger2-1.{side}") - man.joint(f"finger5-1.{side}")
        palm = np.cross(ahead, wide) * (1 if side == "L" else -1)
        for f in range(2, 6):
            # First towards the middle finger, then bent at its three joints
            root, way = man.joint(f"finger{f}-1.{side}"), man.joint(f"finger{f}-3.{side}", "tail") - man.joint(f"finger{f}-1.{side}")
            flat = way - unit_rows(palm[None])[0] * (way @ unit_rows(palm[None])[0])
            close = np.cross(unit_rows(flat[None])[0], ahead) * 0.6
            turns = [(root, close)] + [(man.joint(f"finger{f}-{k}.{side}"), None) for k in (1, 2, 3)]
            hinge = unit_rows(np.cross(palm, way)[None])[0]
            for n, (pivot, turn) in reversed(list(enumerate(turns))):
                share = sum(w[f, k] for k in range(max(1, n), 4))[near]
                r = Rotation.from_rotvec(turn if turn is not None else hinge * (0.20 + 0.07 * (f - 2)) * (0.8 if n == 1 else 1))
                p.at = p.at + share * (r.apply(p.at - pivot) + pivot - p.at)
        return p

    # ── Into the file ────────────────────────────────────────────────
    def dark(self, at, normal, scene, reach=0.28):
        """How much of the light from everywhere arrives at a place, 0 to 1."""
        rng, rays = np.random.default_rng(7), 72
        d = unit_rows(rng.normal(size=(rays, 3)))
        out = np.zeros(len(at))
        from_ = at + 0.004 * normal
        for v in d:
            way = np.where((normal @ v)[:, None] > 0, v, -v)
            hit = scene.ray.intersects_first(from_, way)
            far = np.full(len(at), 9.0)
            on = hit >= 0
            tri = scene.triangles[hit[on]]
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            far[on] = ((tri[:, 0] - from_[on]) * n).sum(1) / ((way[on] * n).sum(1) + 1e-12)
            out += 2 * np.abs(normal @ v) * step(0.0, reach, far)
        return np.clip(out / rays, 0, 1)

    def levels(self):
        out = []
        for level in range(3):
            pieces = []
            for name, (kind, p) in self.parts.items():
                many = TRIANGLES[name.rstrip("LR")][level]
                if many:
                    pieces.append((kind, p.fewer(many)))
            pieces += [(kind, made[level]) for kind, made in self.bands.values()]
            out.append(pieces)
        scene = trimesh.Trimesh(*joined([p for _, p in out[1]]), process=False)
        return [[(kind, p, self.dark(p.at, p.normal, scene) * getattr(p, "inner", 1)) for kind, p in pieces] for pieces in out]


def unit_rows(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)


def joined(pieces):
    at, faces, n = [], [], 0
    for p in pieces:
        at.append(p.at)
        faces.append(p.faces + n)
        n += len(p.at)
    return np.concatenate(at), np.concatenate(faces)


def bound(w):
    """Weights of the bones → of bones and joints, the four that carry most."""
    w = np.maximum(w, 0)
    w = w / w.sum(1, keepdims=True)
    out = np.concatenate([w, np.zeros((len(w), len(JOINTS)))], 1)
    for j, (a, b) in enumerate(JOINTS):
        a, b = AT[a], AT[b]
        both = w[:, a] + w[:, b]
        t = w[:, b] / np.maximum(both, 1e-9)
        half = both * np.minimum(1, 2 * np.minimum(t, 1 - t))
        # What the half one takes, it takes from both sides alike.
        take = np.minimum(np.minimum(half / 2, out[:, a]), out[:, b])
        out[:, a] -= take
        out[:, b] -= take
        out[:, len(BONES) + j] += 2 * take
    top = np.argsort(-out, 1)[:, :4]
    much = np.take_along_axis(out, top, 1)
    much = much / much.sum(1, keepdims=True)
    whole = np.round(much * 255).astype(int)
    whole[:, 0] += 255 - whole.sum(1)
    top[whole == 0] = 0
    return top.astype(np.uint8), whole.astype(np.uint8)


def written(kit, levels):
    blocks, heads = [], []
    for pieces in levels:
        at, faces = joined([p for _, p, _ in pieces])
        own = np.concatenate([p.own for _, p, _ in pieces])
        normal = unit_rows(np.concatenate([p.normal for _, p, _ in pieces]))
        kind = np.concatenate([np.full(len(p.at), k, np.uint8) for k, p, _ in pieces])
        dark = np.concatenate([np.round(255 * d).astype(np.uint8) for _, _, d in pieces])
        bone, weight = bound(own[:, :18])
        more, face = (np.clip(np.round(v * 5000), -127, 127).astype(np.int8) for v in (own[:, 18:21], own[:, 21:27]))
        first = sum(len(p.at) for k, p, _ in pieces if k in (HAIR, EYE)) + len(pieces[0][1].at)        # only the head has a face
        heads.append([len(at), len(faces), first])
        for part in (np.round(at * 10000).astype("<i2"), faces.astype("<u2"), np.round(normal * 127).astype(np.int8), more, bone, weight, kind, dark, face[:first]):
            blocks.append(part.tobytes() + b"\0" * (part.nbytes % 2))
    fit = {name: [round(float(v), 5) for v in m.ravel()] for name, m in kit.man.fit.items() if not np.allclose(m, np.eye(4)[:3])}
    numbers = base64.b64encode(b"".join(blocks)).decode()
    return ("// Written by tools/body/build.py. The body of the players, made from the base mesh and shapes of MakeHuman (makehumancommunity.org),\n"
            "// which its authors gave to everybody (CC0 1.0); sources and changes: tools/body/SOURCES.md.\n"
            f"window.Body3D = {json.dumps({'levels': heads, 'fit': fit, 'joints': JOINTS}, separators=(',', ':'))[:-1]},\"numbers\":\"{numbers}\"}};\n")


def main(data, out=None):
    kit = Kit(Path(data))
    kit.shorts()
    kit.shirt()
    kit.legs()
    kit.body()
    kit.parts = {name: kit.parts[name] for name in sorted(kit.parts, key=lambda name: name not in ("head", "hair", "eyes"))}
    levels = kit.levels()
    for pieces in levels:
        print(sum(len(p.at) for _, p, _ in pieces), "corners", sum(len(p.faces) for _, p, _ in pieces), "triangles")
    text = written(kit, levels)
    out = Path(out or Path(__file__).resolve().parents[2] / "src/api/http_server/static/body3d.js")
    out.write_text(text, encoding="utf-8")
    print(out, len(text))
    return kit, levels


if __name__ == "__main__":
    main(*sys.argv[1:])
