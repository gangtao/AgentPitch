"""Pieces of a surface that carry their numbers with them: cutting, smoothing, hanging loose, fewer triangles."""
import numpy as np
import pyfqmr
import scipy.sparse as sp
from scipy.spatial import cKDTree


class Piece:
    """`at` are its corners, `faces` its triangles, `own` numbers of every corner that go along with everything."""

    def __init__(self, at, faces, own):
        used, faces = np.unique(faces, return_inverse=True)
        self.at, self.faces, self.own = at[used].copy(), faces.reshape(-1, 3), own[used].copy()

    def cut(self, inside):
        """Keeps what has `inside` > 0, with a clean edge."""
        d, f = inside + 1e-9, self.faces
        n = (d[f] > 0).sum(1)
        whole, edges, faces = f[n == 3], {}, []
        at, own = list(self.at), list(self.own)

        def between(a, b):
            key = (min(a, b), max(a, b))
            if key not in edges:
                t = d[a] / (d[a] - d[b])
                edges[key] = len(at)
                at.append(self.at[a] + t * (self.at[b] - self.at[a]))
                own.append(self.own[a] + t * (self.own[b] - self.own[a]))
            return edges[key]
        for tri in f[(n == 1) | (n == 2)]:
            lone = [k for k in range(3) if (d[tri[k]] > 0) == ((d[tri] > 0).sum() == 1)][0]
            a, b, c = tri[lone], tri[(lone + 1) % 3], tri[(lone + 2) % 3]
            ab, ac = between(a, b), between(a, c)
            faces += [[a, ab, ac]] if d[a] > 0 else [[ab, b, c], [ab, c, ac]]
        return Piece(np.array(at), np.concatenate([whole, np.array(faces, int).reshape(-1, 3)]), np.array(own))

    def welded(self):
        """Corners that lie in one place become one."""
        _, first, same = np.unique(np.round(self.at, 6), axis=0, return_index=True, return_inverse=True)
        f = first[same.reshape(-1)][self.faces]
        return Piece(self.at, f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 2] != f[:, 0])], self.own)

    def edge_pairs(self):
        f = self.faces
        e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
        key, back, many = np.unique(np.sort(e, 1), axis=0, return_inverse=True, return_counts=True)
        return e, key, many[back.reshape(-1)] == 1

    def smooth(self, rounds, much=0.5, own=False, hold=None):
        """Every corner moves towards the middle of its neighbours, on an edge only along the edge. `hold`: who stays, 0 to 1."""
        e, key, open_ = self.edge_pairs()
        n, rim = len(self.at), np.zeros(len(self.at), bool)
        rim[e[open_]] = True
        pairs = np.concatenate([key[~(rim[key[:, 0]] | rim[key[:, 1]])], key[rim[key[:, 0]] ^ rim[key[:, 1]]]])
        a = sp.coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), (n, n)).tocsr()
        a = a + a.T
        a = sp.diags((~rim).astype(float)) @ a
        b = e[open_]
        c = sp.coo_matrix((np.ones(len(b)), (b[:, 0], b[:, 1])), (n, n)).tocsr()
        a = a + c + c.T
        deg = np.asarray(a.sum(1)).ravel()
        a = sp.diags(1 / np.maximum(deg, 1)) @ a
        k = (much * (deg > 0) * (1 if hold is None else 1 - hold))[:, None]
        for _ in range(rounds):
            if own:
                self.own = self.own + k * (a @ self.own - self.own)
            else:
                self.at = self.at + k * (a @ self.at - self.at)
        return self

    def normals(self):
        p = self.at[self.faces]
        n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        out = np.stack([np.bincount(self.faces.ravel(), np.repeat(n[:, k], 3), len(self.at)) for k in range(3)], 1)
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)

    def rim(self, near):
        """The corners of the open edge that lies nearest to a point, in order."""
        e, _, open_ = self.edge_pairs()
        after = {a: b for a, b in e[open_]}
        loops = []
        while after:
            start, at = (k := next(iter(after))), after.pop(k)
            loop = [start]
            while at != start and at in after:
                loop.append(at)
                at = after.pop(at)
            loops.append(loop)
        loops = [x for x in loops if len(x) > 6]
        return min(loops, key=lambda x: np.linalg.norm(self.at[x].mean(0) - near))

    def longer(self, near, rows):
        """More rows of corners on the open edge near a point. Each of `rows` gives (places, numbers) from the ones of the edge."""
        loop = self.rim(near)
        base, own = self.at[loop], self.own[loop]
        n, at, more, faces, last = len(loop), [self.at], [self.own], [self.faces], np.array(loop)
        for row in rows:
            p, w = row(base, own)
            new = len(np.concatenate(at)) + np.arange(n)
            a, b, c, d = last, np.roll(last, -1), np.roll(new, -1), new
            faces += [np.stack([b, a, d], 1), np.stack([b, d, c], 1)]
            at.append(p)
            more.append(w)
            last = new
        self.at, self.own, self.faces = np.concatenate(at), np.concatenate(more), np.concatenate(faces)
        return self

    @staticmethod
    def ringed(rows, own, n):
        """A strip of `n` corners round, out of closed lines that run side by side."""
        gone = np.concatenate([[0], np.cumsum(np.linalg.norm(np.roll(rows[0], -1, 0) - rows[0], axis=1))])
        want = np.arange(n) / n * gone[-1]
        pick = lambda v: np.stack([np.interp(want, gone, np.append(v[:, k], v[0, k])) for k in range(v.shape[1])], 1)
        m, faces = len(rows), []
        for i in range(m - 1):
            for k in range(n):
                a, b = i * n + k, i * n + (k + 1) % n
                faces += [[a, b, a + n], [b, b + n, a + n]]
        p = Piece(np.concatenate([pick(r) for r in rows]), np.array(faces), np.tile(pick(own), (m, 1)))
        outward = rows[1] - rows[1].mean(0)
        if (p.normals()[n:2 * n] * pick(outward)).sum() < 0:
            p.faces = p.faces[:, ::-1]
        p.normal = p.normals()
        return p

    def fewer(self, triangles):
        """The same surface with fewer triangles. Numbers and normals come from the nearest place of the fine one."""
        fine_n = self.normals()
        if triangles < len(self.faces):
            less = pyfqmr.Simplify()
            less.setMesh(self.at * 100, self.faces)            # in centimetres: its thresholds are not made for metres
            less.simplify_mesh(target_count=triangles, max_iterations=200, aggressiveness=7, preserve_border=False, verbose=0)
            at, faces, _ = less.getMesh()
            at = at / 100
        else:
            at, faces = self.at, self.faces
        out = Piece(np.asarray(at, float), np.asarray(faces), np.zeros((len(at), 1)))
        where, which, share = nearest(self, out.at)
        out.own = (self.own[self.faces[which]] * share[..., None]).sum(1)
        out.normal = (fine_n[self.faces[which]] * share[..., None]).sum(1)
        # On a fold the nearest place can be on the other side.
        plain = out.normals()
        wrong = (out.normal * plain).sum(1) < 0.2
        out.normal[wrong] = plain[wrong]
        return out


def nearest(piece, points):
    import trimesh
    mesh = trimesh.Trimesh(piece.at, piece.faces, process=False)
    where, _, which = trimesh.proximity.closest_point(mesh, points)
    share = np.clip(trimesh.triangles.points_to_barycentric(mesh.triangles[which], where), 0, 1)
    return where, which, np.nan_to_num(share / share.sum(1, keepdims=True), nan=1 / 3)


def outside(piece, body, normal, ease):
    """Nothing of the cloth is nearer to the skin than `ease`."""
    far, i = cKDTree(body).query(piece.at, k=4)
    for k in range(4):
        depth = ((piece.at - body[i[:, k]]) * normal[i[:, k]]).sum(1)
        push = np.clip(ease - depth, 0, 0.05) * (far[:, k] < 0.06)
        piece.at += push[:, None] * normal[i[:, k]] * (0.6 if k else 1)
    return piece


def turn_radius(at, origin, axis, ahead):
    """Places round an axis: how far along it, the angle from `ahead`, and how far out."""
    axis = axis / np.linalg.norm(axis)
    a = ahead - axis * (ahead @ axis)
    a /= np.linalg.norm(a)
    b, d = np.cross(axis, a), at - origin
    x, y = d @ a, d @ b
    return d @ axis, np.arctan2(y, x), np.hypot(x, y), a, b
