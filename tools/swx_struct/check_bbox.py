import json, csv, re, numpy as np
CAT = "/mnt/c/Users/Admin/Documents/loko_3.0/bms_tester_heater/JK_BMS_Complete_RevO_20261201/05_SOLIDWORKS/Native_models_catalogue_RevO.csv"
cat = {r["name"]: json.loads(r["expected_bounds_mm"]) for r in csv.DictReader(open(CAT, encoding="utf-8-sig"))}
def cb(stem):
    for n in sorted(cat, key=len, reverse=True):
        if stem.startswith(n) or n.startswith(stem): return n, np.array(cat[n])
    # strip suffixes
    s = re.sub(r"(_Rev[A-Z])+(_PinRow2p8|_FinalFit)?$", "", stem)
    for n in cat:
        if n == s or n.startswith(s): return n, np.array(cat[n])
    return None, None
def box(b, R, t):
    c = np.array([[x, y, z] for x in (b[0], b[3]) for y in (b[1], b[4]) for z in (b[2], b[5])]) @ np.array(R).T + t
    return np.r_[c.min(0), c.max(0)]
res = json.load(open("placements.json"))
for r in res:
    ln, lb = cb(r["lib"])
    pbs = [cb(p.split("/")[-1].replace("11_PG7", "P10_11_PG7"))[1] for p in r["placed"]]
    pbs = [b for b in pbs if b is not None]
    U = np.r_[np.min([b[:3] for b in pbs], 0), np.max([b[3:] for b in pbs], 0)] if pbs else None
    for h in r["hits"]:
        bx = box(lb, h["R"], h["t"]) if lb is not None else None
        ok = None
        if bx is not None and U is not None:
            ok = bool((bx[:3] >= U[:3] - 0.05).all() and (bx[3:] <= U[3:] + 0.05).all())
            exact = [bool(np.allclose(bx, b, atol=0.05)) for b in pbs]
        print(f"{r['lib'][:40]:40s} {('IN ' if ok else 'OUT') if ok is not None else '?? '} box {np.round(bx,1) if bx is not None else ''}  exact {exact if bx is not None and U is not None else ''}")
    if not r["hits"]: print(f"{r['lib'][:40]:40s} NONE  placed union {np.round(U,1) if U is not None else ''}")
