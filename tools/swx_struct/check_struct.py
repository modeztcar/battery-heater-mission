#!/usr/bin/env python3
"""Check the rebuilt top assembly: every leaf component's box (SOLIDWORKS, product coordinates) against the box
the same part had in RevO (catalogue bounds, transformed). Usage: check_struct.py <top_boxes.txt>"""
import csv, json, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
S = json.load(open(HERE / "structure.json", encoding="utf-8"))
P, A = S["parts"], S["asm"]
cat = {r["name"]: np.array(json.loads(r["expected_bounds_mm"])) + np.tile(json.loads(r["assembly_translation_mm"] or "[0,0,0]"), 2) for r in csv.DictReader(open(
    "/mnt/c/Users/Admin/Documents/loko_3.0/bms_tester_heater/JK_BMS_Complete_RevO_20261201/05_SOLIDWORKS/Native_models_catalogue_RevO.csv",
    encoding="utf-8-sig"))}


def local_box(k):
    stem = Path(P[k]["src"].replace("\\", "/")).stem
    if stem.startswith("JKBH-100-005"):
        return None
    name = max((n for n in cat if stem.startswith(n) or stem.startswith("LIB_" + n[4:])), key=len, default=None)
    if name is None:
        return None
    b = cat[name].copy()
    prep = P[k]["prep"]
    if prep[0] in ("move", "keep"):
        o = np.array(json.loads(prep[1]) if isinstance(prep[1], str) else prep[1])
        b = b - np.r_[o, o]
    return b


def xbox(b, T):
    T = np.array(T)
    c = np.array([[x, y, z] for x in (b[0], b[3]) for y in (b[1], b[4]) for z in (b[2], b[5])]) @ T[:3, :3].T + T[:3, 3]
    return np.r_[c.min(0), c.max(0)]


def leaves(k, T=np.eye(4), out=None):
    out = [] if out is None else out
    for c, Tc in A[k]["comps"]:
        Tg = T @ np.array(Tc)
        if c in A:
            leaves(c, Tg, out)
        else:
            out.append((c, Tg))
    return out


exp = leaves("top")
got = []
for line in open(sys.argv[1], encoding="utf-8-sig"):
    n, path, box = line.rstrip("\n").split("\t")
    got.append((Path(path.replace("\\", "/")).stem, np.array([float(x) for x in box.split()]) if box else None))
print("components: expected", len(exp), "in SOLIDWORKS", len(got))
bad = 0
used = set()
for k, T in exp:
    lb = local_box(k)
    if lb is None:
        continue
    e = xbox(lb, T)
    cands = [(i, b) for i, (st, b) in enumerate(got) if st == P[k]["name"] and i not in used and b is not None]
    if not cands:
        print("MISSING", P[k]["name"]); bad += 1; continue
    i, b = min(cands, key=lambda ib: np.abs(ib[1] - e).max())
    used.add(i)
    d = np.abs(b - e).max()
    if d > 0.6:
        bad += 1
        print(f"OFF {d:6.2f} mm  {P[k]['name']}\n   expected {np.round(e, 2)}\n   got      {np.round(b, 2)}")
print("components off by more than 0.6 mm (SOLIDWORKS boxes are slightly loose):", bad)
