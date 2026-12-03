#!/usr/bin/env python3
"""Find the rigid transform that puts a library part (own coordinates) onto a placed part (product coordinates).
Both are STEP files; the vertex points (VERTEX_POINT -> CARTESIAN_POINT) of the placed part must equal the
transformed vertex points of the library part. Tries the 24 axis rotations, then a PCA rotation as a fallback.
"""
import re, itertools, numpy as np

def vertices(path):
    s = open(path, encoding="latin-1").read()
    pts = {m.group(1): m.group(2) for m in re.finditer(r"#(\d+)\s*=\s*CARTESIAN_POINT\s*\(\s*'[^']*'\s*,\s*\(([^)]*)\)", s)}
    vp = re.findall(r"VERTEX_POINT\s*\(\s*'[^']*'\s*,\s*#(\d+)", s)
    out = [list(map(float, pts[i].split(","))) for i in vp if i in pts]
    return np.unique(np.round(np.array(out), 4), axis=0)

def rotations():
    rs = []
    for perm in itertools.permutations(range(3)):
        for signs in itertools.product((1, -1), repeat=3):
            R = np.zeros((3, 3))
            for i, (p, s) in enumerate(zip(perm, signs)):
                R[i, p] = s
            if np.linalg.det(R) > 0:
                rs.append(R)
    return rs

def nn(a, b):
    """mean and max distance from each point of a to its nearest point of b"""
    d = np.full(len(a), np.inf)
    for i in range(0, len(b), 2000):
        bb = b[i:i + 2000]
        d = np.minimum(d, np.sqrt(((a[:, None, :] - bb[None, :, :]) ** 2).sum(-1)).min(1))
    return d.mean(), d.max()

def register(lib, placed, tol=0.02):
    L, P = vertices(lib), vertices(placed)
    if len(L) == 0 or len(P) == 0:
        return None
    rng = np.random.default_rng(0)
    Ls = L[rng.choice(len(L), min(len(L), 1500), replace=False)]
    cL, cP = L.mean(0), P.mean(0)
    best = None
    cands = rotations()
    # PCA fallback rotations
    def axes(X):
        w, v = np.linalg.eigh(np.cov((X - X.mean(0)).T)); return v
    vL, vP = axes(L), axes(P)
    for signs in itertools.product((1, -1), repeat=3):
        R = vP @ np.diag(signs) @ vL.T
        if np.linalg.det(R) > 0:
            cands.append(R)
    for R in cands:
        t = cP - R @ cL
        mean, mx = nn(Ls @ R.T + t, P)
        if best is None or mean < best[2]:
            best = (R, t, mean, mx)
    R, t, mean, mx = best
    return dict(R=R.round(6).tolist(), t=t.round(4).tolist(), mean=float(mean), max=float(mx),
                nL=len(L), nP=len(P), ok=bool(mean < tol))


def find_all(lib, placed_paths, sample=40, tol=0.02, L=None, P=None):
    """every placement of `lib` inside the union of `placed_paths` (axis rotations only): list of (R, t)"""
    from scipy.spatial import cKDTree
    L = vertices(lib) if L is None else L
    P = np.vstack([vertices(p) for p in placed_paths]) if P is None else P
    tree = cKDTree(P)
    rng = np.random.default_rng(1)
    hits = []
    for R in rotations():
        Lr = L @ R.T
        a = Lr[0]
        S = Lr[rng.choice(len(Lr), min(len(Lr), sample), replace=False)]
        for p in P:
            t = p - a
            if tree.query(S + t)[0].max() < tol and tree.query(Lr + t)[0].max() < tol:
                if not any(np.allclose(R, R2) and np.allclose(t, t2, atol=0.05) for R2, t2 in hits):
                    hits.append((R, t))
    out, seen = [], []
    for R, t in hits:
        c = tuple(np.round((L @ R.T + t).mean(0), 2))
        if not any(np.allclose(c, s2, atol=0.05) for s2 in seen):
            seen.append(c); out.append(dict(R=R.round(6).tolist(), t=np.round(t, 4).tolist(), centre=[float(x) for x in c]))
    return out
