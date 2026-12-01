"""RevO: relay on four M3 screws instead of the sealant pocket; lower cover on six screws.

Upper case = RevM with
- the relay pocket (X 76.25..126.85, Y 29.2..63.8, floor Z 28.5) filled back to the inner face Z 26.5;
- four bosses under the relay's own mounting holes (44 x 28 mm, hole 3.0 mm), 2.5 mm tall, with a 2.5 mm
  pilot for M3 x 6 screws threaded into the plastic (1 mm skin left on the display face);
- two extra lower-cover bosses in the middle of the long walls (X 78), M2.5 pilot 2.0 mm like the corners.
Relay = RevK placement moved 2.5 mm to the open side (PCB on the bosses, solder pins 0.5 mm off the face).
Lower cover = RevM without the old RevJ holes (4 carrier-standoff holes, 2 relay-clamp notches, the unused
corner hole at X 152.36) and with two more screw holes + lip notches at the new bosses: 6 x M2.5 x 8.

Run: ~/Workspace/patyx/.venv/bin/python -I tools/revo_case_cover.py
"""
import sys
from pathlib import Path

import cadquery as cq
from OCP.BRepAdaptor import BRepAdaptor_Surface

sys.path.insert(0, str(Path(__file__).resolve().parent))
import revl_upper_case as L  # noqa: E402
import revm_case_cover as M  # noqa: E402
import revm_viewer_parts as V  # noqa: E402

ROOT = L.ROOT
REVM = ROOT / "design/RevM"
OUT = ROOT / "design/RevO"
STEP_OUT = OUT / "parts_STEP"
VIEW = OUT / "viewer"

# relay
RELAY_POCKET = (76.25, 126.85, 29.2, 63.8)       # measured pocket outline, floor Z 28.5
INNER_Z = 26.5                                   # inner face of the display wall around the relay
BOSS_H = 2.5                                     # solder pins stand 2.0 mm off the relay PCB
RELAY_DZ = -BOSS_H                               # relay PCB top was at Z 26.5, now on the bosses at 24.0
RELAY_HOLES = [(79.6, 32.52), (79.6, 60.52), (123.6, 32.52), (123.6, 60.52)]   # relay hole 3.0 mm, 44 x 28
RELAY_BOSS_R, RELAY_PILOT_R = 3.0, 1.25          # boss 6 mm, pilot 2.5 mm for M3 into PETG/ASA
PILOT_TOP_Z = 29.5                               # 1 mm skin under the display face (Z 30.5)
M3_HEAD_D, M3_HEAD_H, M3_L = 5.5, 2.4, 6.0       # M3 x 6 DIN 7985 / ISO 7045 pan head

# lower cover
COVER_SCREWS_NEW = [(78.0, 3.5), (78.0, 66.5)]
COVER_BOSS_R, COVER_BOSS_Z, COVER_PILOT_R = 3.0, 9.0, 1.0
OLD_STANDOFF_HOLES = [(8.0, 13.5), (8.0, 59.5), (27.0, 13.5), (37.0, 59.5)]   # RevJ carrier M3, plate Z -4.5..-2
OLD_CLAMP_NOTCHES = [(86.0, 64.3), (116.0, 64.3)]                              # RevJ relay columns, lip r2.15
OLD_CORNER_HOLE = (152.36, 66.5)                                               # r1.0 through skirt+lip, no screw


def cyl(x, y, r, z0, z1):
    return cq.Solid.makeCylinder(r, z1 - z0, cq.Vector(x, y, z0))


def upper_case():
    case = L.load(REVM / "01_Upper_case_RevM.step")
    x0, x1, y0, y1 = RELAY_POCKET
    case = case.fuse(L.box(x0, x1, y0, y1, INNER_Z - 0.01, 28.6))
    for x, y in RELAY_HOLES:
        case = case.fuse(cyl(x, y, RELAY_BOSS_R, INNER_Z - BOSS_H, INNER_Z + 0.1))
    for x, y in COVER_SCREWS_NEW:
        boss = cyl(x, y, COVER_BOSS_R, 0.0, COVER_BOSS_Z)
        # 45 deg cone above the boss so it prints face-down without support
        boss = boss.fuse(cq.Solid.makeCone(COVER_BOSS_R, 0.0, COVER_BOSS_R, cq.Vector(x, y, COVER_BOSS_Z)))
        case = case.fuse(boss)
    case = case.clean()
    for x, y in RELAY_HOLES:
        case = case.cut(cyl(x, y, RELAY_PILOT_R, INNER_Z - BOSS_H - 0.1, PILOT_TOP_Z))
    for x, y in COVER_SCREWS_NEW:
        case = case.cut(cyl(x, y, COVER_PILOT_R, -0.1, COVER_BOSS_Z))
    return case.clean()


def lower_cover():
    cv = L.load(REVM / "02_Lower_cover_RevM.step")
    fill = [cyl(x, y, 3.0, -4.5, -2.0) for x, y in OLD_STANDOFF_HOLES]
    fill += [cyl(x, y, 2.15, -2.0, 2.0).intersect(L.box(x - 3, x + 3, 65.0, 67.6, -2.0, 2.0)) for x, y in OLD_CLAMP_NOTCHES]
    fill.append(cyl(*OLD_CORNER_HOLE, 1.0, -2.0, 2.0))
    for f in fill:
        cv = cv.fuse(f)
    cv = cv.clean()
    for x, y in COVER_SCREWS_NEW:
        cv = cv.cut(cyl(x, y, 1.4, -4.6, 0.0))                 # M2.5 clearance, as the corners
        cv = cv.cut(cyl(x, y, COVER_BOSS_R + 0.2, 0.0, 2.1))   # lip notch round the case boss
    return cv.clean()


def relay():
    return L.load(ROOT / "design/RevK/10_Relay_FC65_RevK_placed.step").translate(cq.Vector(0, 0, RELAY_DZ))


def m3_screw(x, y):
    z_head = INNER_Z - BOSS_H - 1.6                              # under the relay PCB (1.6 mm)
    return cyl(x, y, M3_HEAD_D / 2, z_head - M3_HEAD_H, z_head).fuse(cyl(x, y, 1.5, z_head, z_head + M3_L))


def cover_screws():
    base = L.load(L.PARTS / "37_Lower_cover_M2p5x6_1_RevJ.step").translate(cq.Vector(0, 0, -2.0))   # at (3.5, 3.5)
    out = {f"37_Lower_cover_M2p5x8_{i}_RevO": L.load(L.PARTS / f"37_Lower_cover_M2p5x6_{i}_RevJ.step").translate(cq.Vector(0, 0, -2.0))
           for i in range(1, 5)}
    for i, (x, y) in enumerate(COVER_SCREWS_NEW, 5):
        out[f"37_Lower_cover_M2p5x8_{i}_RevO"] = base.translate(cq.Vector(x - 3.5, y - 3.5, 0))
    return out


def holes(shape, rmax=3.5):
    found = set()
    for f in shape.Faces():
        if f.geomType() == "CYLINDER":
            c = BRepAdaptor_Surface(f.wrapped).Cylinder()
            if abs(c.Axis().Direction().Z()) > 0.99 and c.Radius() < rmax:
                found.add((round(c.Location().X(), 2), round(c.Location().Y(), 2), round(c.Radius(), 2)))
    return found


def export(shape, name, stl_dir=None):
    cq.exporters.export(cq.Workplane().add(shape), str(STEP_OUT / f"{name}.step"))
    if stl_dir:
        cq.exporters.export(cq.Workplane().add(shape), str(stl_dir / f"{name}.stl"), tolerance=0.05, angularTolerance=0.25)


def main():
    for d in (OUT, STEP_OUT, VIEW):
        d.mkdir(parents=True, exist_ok=True)
    case, cover, rly = upper_case(), lower_cover(), relay()
    m3 = {f"38_Relay_M3x6_{i}_RevO": m3_screw(x, y) for i, (x, y) in enumerate(RELAY_HOLES, 1)}
    m25 = cover_screws()
    print(f"upper case RevO: solids={len(case.Solids())} vol={case.Volume():.1f}")
    print(f"lower cover RevO: solids={len(cover.Solids())} vol={cover.Volume():.1f}")
    old_h, new_h = holes(L.load(REVM / "02_Lower_cover_RevM.step")), holes(cover)
    print("cover holes removed:", sorted(old_h - new_h))
    print("cover holes added:", sorted(new_h - old_h))
    rb = rly.BoundingBox()
    print(f"relay RevO: Z {rb.zmin:.2f}..{rb.zmax:.2f}")

    P = L.PARTS
    esp = L.load(P / "04_WeAct_envelope_USB_two_ports.step").translate(cq.Vector(0, M.ESP32_SHIFT_Y, 0))
    parts = {n: L.load(P / f"{n}.step") for n in (
        "05_TFT_GMT02002_58x28_RevI", "07_Tact_3bit_35x14", "09_Button_cradle_RevD", "30_Protective_glass_52x36x2_RevI",
        "11_PG7_1_Standard12p5_RevJ", "11_PG7_2_Standard12p5_RevJ", "11_PG7_3_Standard12p5_RevJ", "13_KLS5-254-2_Holder",
        "14_XT60E_M_Inside_RevI", "15_XT60_M2p5x6_4.25_RevI", "25_RT1_MF72_5D13_5ohm_5A")}
    parts["ESP32"] = esp
    parts["ESP32 retainer"] = M.esp32_retainer()
    parts["carrier RevF"] = L.load(REVM / "03_Carrier_RevF_placed.step")
    parts["relay RevO"] = rly
    parts["dcdc RevK"] = L.load(ROOT / "design/RevK/22_TPS54560_RevK_placed.step")
    for name, z in M.PLUG_ZONES.items():
        parts[name] = M.to_case_box(*z, L.PCB_Z0 - 6.1, L.PCB_Z0)
    known = {"dcdc RevK": 1.2}
    ok = True
    print("interference (mm^3):")
    for body_name, body in (("upper case", case), ("lower cover", cover)):
        for n, p in parts.items():
            v = body.intersect(p).Volume()
            if v > 0.01:
                bad = v > known.get(n, 0)
                ok &= not bad
                print(f"  {body_name} x {n}: {v:.2f}{'  <-- CHECK' if bad else ''}")
    v = case.intersect(cover).Volume()
    print(f"  upper case x lower cover: {v:.2f}{'  <-- CHECK' if v > 0.01 else ''}")
    ok &= v <= 0.01
    # M3 heads against the relay components (shank passes the relay's own 3.0 mm hole)
    for n, s in m3.items():
        head = s.intersect(L.box(-1e3, 1e3, -1e3, 1e3, -1e3, INNER_Z - BOSS_H - 1.6))
        v = head.intersect(rly).Volume()
        # heads 1, 2 and 4 touch the header / terminal block of the relay MODEL; owner accepted (real module fits)
        print(f"  {n} head x relay model: {v:.2f} (info, accepted by the owner)")
        v = s.intersect(case).Volume()
        print(f"  {n} x case (thread in pilot): {v:.2f}")
    for n, s in m25.items():
        v = s.intersect(cover).Volume()
        if v > 0.05:
            print(f"  {n} x cover: {v:.2f}  <-- CHECK")
            ok = False
    print("RESULT:", "clean" if ok else "see CHECK lines")

    # files: printable parts, placed parts, viewer meshes, full assembly
    for name, solid in (("01_Upper_case_RevO", case), ("02_Lower_cover_RevO", cover)):
        cq.exporters.export(cq.Workplane().add(solid), str(OUT / f"{name}.step"))
        cq.exporters.export(cq.Workplane().add(solid), str(OUT / f"{name}.stl"), tolerance=0.01, angularTolerance=0.1)
    slice_ = case.intersect(cq.Solid.makeBox(10, 80, 40, cq.Vector(24, -5, -5))).fuse(L.box(24.0, 34.0, 1.0, 45.0, 28.5, 30.5)).clean()
    cq.exporters.export(cq.Workplane().add(slice_), str(OUT / "00_Fit_test_slice_RevO.stl"), tolerance=0.01, angularTolerance=0.1)
    new = {"01_Upper_case_RevO": case, "02_Lower_cover_RevO": cover, "10_Relay_FC65_RevO": rly} | m3 | m25
    for name, shape in new.items():
        export(shape, name, VIEW)
    replaced = {"01_Upper_case_RevM", "02_Lower_cover_RevM", "10_Relay_FC65_RevK"} | {f"37_Lower_cover_M2p5x8_{i}_RevM" for i in range(1, 5)}
    kept_m = [p for p in sorted((REVM / "parts_STEP").glob("*.step")) if p.stem not in replaced]
    for p in kept_m:
        (STEP_OUT / p.name).write_bytes(p.read_bytes())
    kept_j = [L.load(f) for f in sorted(P.glob("*.step")) if f.stem not in V.REMOVED and f.stem not in V.REPLACED]
    asm = cq.Compound.makeCompound(list(new.values()) + [L.load(p) for p in kept_m] + kept_j)
    cq.exporters.export(cq.Workplane().add(asm), str(OUT / "JK_BMS_RevO_Assembly.step"))
    print(f"assembly: {len(new)} new + {len(kept_m)} RevM + {len(kept_j)} RevJ parts")


if __name__ == "__main__":
    main()
