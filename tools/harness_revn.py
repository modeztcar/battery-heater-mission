"""RevN harnesses for case RevM + carrier RevF (JST XH S#B-XH-A side entry on the bottom side).

Routes every internal wire as a polyline in the case frame (Z=0 open side, Z=30.5 display face),
checks the centre line against the case, cover, carrier and modules, and writes cut lengths,
routes, swept-tube STEP per harness (for SOLIDWORKS) and STL per wire (for the viewer).

Board-side terminations: XHP-n housing + SXH-001T-P0.6 contact into J3..J7.
Relay (flipped in RevK) and DC/DC (flipped) terminal positions are the RevJ ones mapped through
the same 180 deg flip used to lay the modules into their pockets.
Input power wires (H01, battery side) are AWG14 as decided by the owner.

Run: ~/Workspace/patyx/.venv/bin/python -I tools/harness_revn.py [RevN|RevO]
RevO: case/cover RevO, relay on M3 bosses 2.5 mm lower (tools/revo_case_cover.py).
"""
import csv
import json
import math
import sys
from pathlib import Path

import cadquery as cq
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_IN

sys.path.insert(0, str(Path(__file__).resolve().parent))
import revl_upper_case as L  # noqa: E402

ROOT = L.ROOT
REV = sys.argv[1] if len(sys.argv) > 1 else "RevN"
OUT = ROOT / f"design/{REV}/harness"
RELAY_DZ = -2.5 if REV == "RevO" else 0.0
PINS = json.loads((ROOT / "design/RevM/xh_pins_case.json").read_text())
Z_PLUG = 2.0            # wire exit height of an XHP housing under the board (board bottom at Z=5)
PLUG = 4.5              # XHP housing beyond the header courtyard entry edge (same zone as the RevM check)
OD = {"14": 3.2, "20": 1.9, "24": 1.3, "26": 1.05}


def relay(p):            # RevJ relay frame -> RevK (flipped onto the pocket floor)
    x, y, z = p
    return (x, 92.5 - y, 31.6 - z + RELAY_DZ)


def dcdc(p):             # RevJ TPS54560 frame -> RevK; pads are soldered on the component side (Z 26.9)
    x, y, z = p
    return (x + 1.25, 29.35 - y, 46.0 - 19.1 if abs(z - 17.5) < 0.01 else 46.0 - z)


K1_COM, K1_NO = relay((125, 41.1, 10.1)), relay((125, 46.2, 10.1))
K1_5V, K1_GND, K1_IN = relay((76.5, 41.0, 10.1)), relay((76.5, 46.1, 10.1)), relay((76.5, 51.2, 10.1))
VIN_P, VIN_N = dcdc((81, 10, 17.5)), dcdc((81, 20, 17.5))
OUT_P, OUT_N = dcdc((117, 10, 17.5)), dcdc((117, 20, 17.5))


def plug_end(ref, pin):
    x, y = PINS[ref]["pins"][str(pin)]
    x0, x1, y0, y1 = PINS[ref]["courtyard_case"]
    if ref in ("J3", "J6"):            # entry towards case +X (DC/DC, relay side)
        return (x1 + PLUG, y, Z_PLUG)
    if ref == "J4":                    # entry towards the groove edge (case -Y)
        return (x, y0 - PLUG, Z_PLUG)
    return (x, y1 + PLUG, Z_PLUG)      # J5, J7: towards the hook edge (case +Y)


W = []   # (id, harness, net, from, to, color, awg, service, term, points, inside, note)


def wire(wid, net, frm, to, color, awg, service, term, pts, note="Відрізати після примірки"):
    W.append(dict(id=wid, harness=wid.rsplit("-", 1)[0], net=net, frm=frm, to=to, color=color, awg=awg,
                  service=service, term=term, pts=[tuple(round(c, 2) for c in p) for p in pts], note=note))


# H01 input power: AWG14, routes as RevJ (PG7-1/2 -> fuse / ground splice)
wire("H01_POWER_IN-01", "BAT58", "PG7-1 / АКБ+", "FU1 / вхід", "red", "14", 12, 12,
     [(149, 29, 14.46), (136, 29, 11), (125, 23, 11), (127, 12.42, 14.46)], "Безперервний провід через PG7-1 до XT90 (зовнішня частина — за місцем)")
wire("H01_POWER_IN-02", "GND", "PG7-2 / АКБ−", "SP_GND", "black", "14", 12, 12,
     [(149, 45.5, 14.46), (138, 52, 11), (132, 60, 10), (130, 64, 10)], "Безперервний провід через PG7-2 до XT90 (зовнішня частина — за місцем)")
# H02 fused 58 V
wire("H02_58V_BRANCH-01", "58V_FUSED", "FU1 / вихід", "SP_58V", "red", "20", 12, 10, [(137, 18.5, 14.46), (134, 22, 12), (131, 25, 11)])
wire("H02_58V_BRANCH-02", "58V_FUSED", "SP_58V", "K1 COM", "red", "20", 30, 10,
     [(131, 25, 11), (129, 40, 15), (128.2, K1_COM[1], K1_COM[2]), K1_COM])
wire("H02_58V_BRANCH-03", "58V_FUSED", "SP_58V", "RT1 / вхід", "red", "20", 12, 10, [(131, 25, 11), (133.7, 30, 14), (133.7, 35, 18)])
# H03 DC/DC input (DC/DC now PCB-down, pads on the component side facing the open side)
wire("H03_DCDC_INPUT-01", "DCDC_VIN", "RT1 / вихід", "TPS54560 VIN+", "red", "20", 35, 10,
     [(141.2, 35, 18), (138, 28, 13), (128, 27.2, 12), (90, 27.2, 12), (VIN_P[0], VIN_P[1], 14), VIN_P])
wire("H03_DCDC_INPUT-02", "GND", "SP_GND", "TPS54560 VIN−", "black", "20", 35, 10,
     [(130, 64, 10), (128.2, 60, 10), (128.2, 28.2, 10), (92, 28.2, 10), (VIN_N[0], VIN_N[1], 14), VIN_N])


def to_dcdc_out(ref_pin, target):
    p0 = plug_end(*ref_pin)
    return [p0, (75.5, p0[1], 1.5), (target[0] - 3, target[1], 1.5), (target[0], target[1], 14), target]


wire("H04_5V_CARRIER-01", "+5V", "TPS54560 OUT+", "J3.1 +5V (XHP-2)", "red", "24", 35, 10, to_dcdc_out(("J3", 1), OUT_P)[::-1])
wire("H04_5V_CARRIER-02", "GND", "TPS54560 OUT−", "J3.2 GND (XHP-2)", "black", "24", 35, 10, to_dcdc_out(("J3", 2), OUT_N)[::-1])
# H05 heater out
wire("H05_HEATER_OUT-01", "58V_HEAT", "K1 NO", "XT60E-M / +", "red", "20", 30, 10,
     [K1_NO, (128.2, K1_NO[1], K1_NO[2]), (132, 58, 18.1), (139.8, 60.7, 18.1)])
wire("H05_HEATER_OUT-02", "GND", "SP_GND", "XT60E-M / −", "black", "20", 12, 10, [(130, 64, 10), (135, 62, 10.5), (139.8, 60.7, 10.9)])

# H06 TFT: J4 (XHP-8, pin 8 NC) -> round the groove edge through the rail gap (case X 10.5..25) -> TFT pins from below
TFT = {1: ("GND", "black", 14.6), 2: ("+3V3", "red", 17.1), 3: ("TFT_SCK", "yellow", 19.7), 4: ("TFT_MOSI", "green", 22.2),
       5: ("TFT_RST", "blue", 24.8), 6: ("TFT_DC", "white", 27.3), 7: ("TFT_CS", "orange", 29.8)}
for pin, (net, col, ty) in TFT.items():
    p0 = plug_end("J4", pin)
    xg = 12.0 + (pin - 1) * 1.6                    # fan into the rail gap
    wire(f"H06_TFT-0{pin}", net, f"J4.{pin} (XHP-8)", f"TFT {pin} / {net}", col, "26", 25, 10,
         [p0, (xg, 8.2, 1.6), (xg, 8.2, 20.5), (9.7, ty, 20.5), (9.7, ty, 22.9)])
# H07 probe: J5 (XHP-3) -> hook edge between the corner boss and the left hook -> PG7-3
PROBE = {1: ("GND", "black", 50.1), 2: ("ONEWIRE", "yellow", 51.0), 3: ("+3V3", "red", 51.9)}
for pin, (net, col, py) in PROBE.items():
    p0 = plug_end("J5", pin)
    xg = 7.0 + (pin - 1) * 1.1
    wire(f"H07_SENSOR-0{pin}", net, f"J5.{pin} (XHP-3)", f"PG7-3 / TS1 {net}", col, "26", 20, 8,
         [p0, (xg, 64.4, 1.6), (xg, 64.4, 15.5), (6.5, py + 4, 15.5), (5.5, py, 15.5)],
         "Провід зонда DS18B20: заводський кабель через PG7-3 обтиснути в XHP-3; довжина — внутрішній припуск, не нарізати")
# H08 keys: J7 (XHP-4) -> hook edge between the two hooks (case X 16..26) -> key module pads
KEYS = {1: ("GND", "black", 40.9), 2: ("BTN_UP", "green", 37.4), 3: ("BTN_DOWN", "blue", 33.9), 4: ("BTN_OK", "white", 30.4)}
for pin, (net, col, kx) in KEYS.items():
    p0 = plug_end("J7", pin)
    xg = 18.5 + (pin - 1) * 1.6
    wire(f"H08_KEYS-0{pin}", net, f"J7.{pin} (XHP-4)", f"SW1 / {net}", col, "26", 25, 10,
         [p0, (xg, 64.4, 1.6), (xg, 64.4, 20.5), (kx, 49.6, 20.5), (kx, 49.6, 22.9)])
# H09 relay control: J6 (XHP-3) -> carrier short edge -> relay control terminal block (open-side facing after flip)
for pin, (net, col, tgt) in {1: ("+5V", "red", K1_5V), 2: ("GND", "black", K1_GND), 3: ("RELAY_IN", "yellow", K1_IN)}.items():
    p0 = plug_end("J6", pin)
    wire(f"H09_RELAY_CTRL-0{pin}", net, f"J6.{pin} (XHP-3)", f"K1 / {net}", col, "26", 30, 10,
         [p0, (75.3, p0[1], 1.6), (75.3, tgt[1], 12), (75.3, tgt[1], tgt[2]), tgt])


def length(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


def check(solids):
    cls = {n: BRepClass3d_SolidClassifier(s.wrapped) for n, s in solids.items()}
    hits = []
    for w in W:
        pts = w["pts"]
        L_ = length(pts)
        s_acc = 0.0
        for a, b in zip(pts, pts[1:]):
            seg = math.dist(a, b)
            n = max(1, int(seg / 0.5))
            for k in range(n + 1):
                t = k / n
                s = s_acc + t * seg
                if s < 3.0 or s > L_ - 3.0:          # terminations sit inside the parts they connect to
                    continue
                p = gp_Pnt(*(a[i] + t * (b[i] - a[i]) for i in range(3)))
                for name, c in cls.items():
                    c.Perform(p, 1e-4)
                    if c.State() == TopAbs_IN:
                        hits.append((w["id"], name, tuple(round(v, 1) for v in (p.X(), p.Y(), p.Z()))))
            s_acc += seg
    return hits


def tube(pts, d):
    """Wire body: a cylinder per segment plus a sphere at each bend (robust for sharp corners)."""
    parts = []
    for a, b in zip(pts, pts[1:]):
        va, vb = cq.Vector(*a), cq.Vector(*b)
        if (vb - va).Length < 1e-3:
            continue
        parts.append(cq.Solid.makeCylinder(d / 2, (vb - va).Length, va, (vb - va).normalized()))
    for p in pts[1:-1]:
        parts.append(cq.Solid.makeSphere(d / 2, cq.Vector(*p), angleDegrees1=-90, angleDegrees2=90))
    return cq.Compound.makeCompound(parts)


CASE = {"RevN": ("RevM/01_Upper_case_RevM.step", "RevM/02_Lower_cover_RevM.step", "RevK/10_Relay_FC65_RevK_placed.step"),
        "RevO": ("RevO/01_Upper_case_RevO.step", "RevO/02_Lower_cover_RevO.step", "RevO/parts_STEP/10_Relay_FC65_RevO.step")}[REV]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    P = L.PARTS
    R = ROOT / "design"
    solids = {
        "case": L.load(R / CASE[0]), "cover": L.load(R / CASE[1]),
        "board": L.load(R / "RevM/parts_STEP/03_Carrier_RevF.step"), "sockets": L.load(R / "RevM/parts_STEP/03a_Carrier_RevF_sockets_J1_J2.step"),
        "relay": L.load(R / CASE[2]), "dcdc": L.load(R / "RevK/22_TPS54560_RevK_placed.step"),
        "esp32": L.load(R / "RevM/parts_STEP/04_WeAct_envelope_RevM.step"), "retainer": L.load(R / "RevM/parts_STEP/32_ESP32_retainer_RevM.step"),
        "tft": L.load(P / "05_TFT_GMT02002_58x28_RevI.step"), "cradle": L.load(P / "09_Button_cradle_RevD.step"),
        "ntc": L.load(P / "25_RT1_MF72_5D13_5ohm_5A.step"), "xt60": L.load(P / "14_XT60E_M_Inside_RevI.step"),
        "fuseholder": L.load(P / "13_KLS5-254-2_Holder.step")}
    flat = {}
    for n, s in solids.items():
        for k, so in enumerate(s.Solids()):
            flat[f"{n}#{k}"] = so
    hits = check(flat)
    by = {}
    for wid, name, p in hits:
        by.setdefault((wid, name.split("#")[0]), []).append(p)
    print("collisions:", "none" if not by else "")
    for (wid, name), ps in sorted(by.items()):
        print(f"  {wid} x {name}: {len(ps)} samples, e.g. {ps[0]} .. {ps[-1]}")

    rows, routes = [], []
    tot = {}
    for w in W:
        r = length(w["pts"])
        cut = int(math.ceil((r + w["service"] + w["term"]) / 5.0) * 5)
        tot[w["awg"]] = tot.get(w["awg"], 0) + cut
        rows.append([w["id"], w["harness"], w["net"], w["frm"], w["to"], w["color"], w["awg"], round(r, 1), w["service"], w["term"], cut, w["note"]])
        routes.append({"id": w["id"], "harness": w["harness"], "net": w["net"], "from": w["frm"], "to": w["to"], "color": w["color"],
                       "AWG": w["awg"], "outer_diameter_mm": OD[w["awg"]], "route_mm": round(r, 1), "service_allowance_mm": w["service"],
                       "termination_allowance_total_mm": w["term"], "cut_length_mm": cut, "inside_case": True,
                       "cut_note": w["note"], "points_mm": [list(p) for p in w["pts"]]})
    with open(OUT / f"Wire_lengths_inside_{REV}.csv", "w", newline="", encoding="utf-8-sig") as f:
        cw = csv.writer(f)
        cw.writerow(["id", "harness", "net", "from", "to", "color", "AWG", "route_mm", "service_allowance_mm",
                     "termination_allowance_total_mm", "cut_length_mm", "cut_note"])
        cw.writerows(rows)
    (OUT / f"wire_routes_{REV}.json").write_text(json.dumps(routes, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / f"length_summary_{REV}.json").write_text(json.dumps(
        {"internal_wires": len(W), "cut_totals_mm_by_AWG": tot, "collisions": len(by),
         "note": f"{REV}: case {CASE[0].split('/')[0]}, relay {CASE[2]}, carrier RevF (JST XH side entry, bottom side). Estimates with service loops; fit before cutting."},
        ensure_ascii=False, indent=1), encoding="utf-8")
    for r in rows:
        print(f"  {r[0]:<22} AWG{r[6]:<3} route {r[7]:>6} -> cut {r[10]} mm")
    print("totals by AWG (mm):", tot)

    (OUT / "step").mkdir(exist_ok=True)
    (OUT / "stl").mkdir(exist_ok=True)
    harn = {}
    for w in W:
        t = tube(w["pts"], OD[w["awg"]])
        harn.setdefault(w["harness"], []).append(t)
        cq.exporters.export(cq.Workplane().add(t), str(OUT / "stl" / f"{w['id']}.stl"), tolerance=0.05, angularTolerance=0.3)
    for h, ts in harn.items():
        cq.exporters.export(cq.Workplane().add(cq.Compound.makeCompound(ts)), str(OUT / "step" / f"WIRE_{h}_{REV}.step"))
    print("harness STEP:", len(harn), "wire STL:", len(W))


if __name__ == "__main__":
    main()
