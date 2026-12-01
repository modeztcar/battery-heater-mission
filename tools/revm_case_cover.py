"""RevM: upper case + 2 mm deeper lower cover for carrier RevF (JST XH on the bottom side).

Upper case = RevL rebuilt with a continuous groove rail: RevF keeps both long edges free, so
the only rail gap left is case X 10.5..25 where the TFT harness from J4 goes round the edge.
Lower cover = RevJ cover moved 2 mm down plus a 2 mm skirt (same outline, screw holes through),
giving 7 mm under the carrier PCB for the 6.1 mm side-entry XH headers and their plugs.
Lower cover screws become M2.5x8 (were x6).

Run: ~/Workspace/patyx/.venv/bin/python -I tools/revm_case_cover.py
"""
import sys
from pathlib import Path

import cadquery as cq

sys.path.insert(0, str(Path(__file__).resolve().parent))
import revl_upper_case as L  # noqa: E402  (shared geometry helpers and constants)

ROOT = L.ROOT
OUT = ROOT / "design/RevM"
COVER_DROP = 2.0
RAIL_SEGMENTS = [(6.0, 10.5), (25.0, 74.3)]
ESP32_SHIFT_Y = 1.5                       # J1/J2 sockets moved +1.5 mm in RevF

# XH plug + wire exit zones (KiCad board coords x0, x1, y0, y1), 5 mm beyond each entry
PLUG_ZONES = {
    "J4 TFT plug": (95.5, 118.0, 51.5, 56.0),
    "J5 probe plug": (107.5, 117.5, 97.0, 102.0),
    "J7 keys plug": (93.5, 106.0, 97.0, 102.0),
    "J3 5V plug": (59.5, 64.5, 56.5, 64.0),
    "J6 relay plug": (59.5, 64.5, 82.5, 92.5),
}


def to_case_box(x0, x1, y0, y1, z0, z1):
    return L.box(124.0 - x1, 124.0 - x0, y0 - 40.5, y1 - 40.5, z0, z1)


def upper_case():
    case = L.load(ROOT / "design/RevK/01_Upper_case_RevK.step")
    user = L.load(L.REVJ / "08_Instructions_Service/sources/RevJ_User/Upper_case_user_20261130.step")
    cut = None
    for b in L.STANDOFFS:
        s = L.box(*b)
        cut = s if cut is None else cut.fuse(s)
    case = case.cut(cut).fuse(user.intersect(cut))
    feats = [L.rail(*seg) for seg in RAIL_SEGMENTS] + [L.end_stop(), L.left_stop()] + [L.hook(*h) for h in L.HOOKS_X]
    for f in feats:
        case = case.fuse(f)
    return case.clean()


def lower_cover():
    old = L.load(L.PARTS / "02_Lower_cover_RevJ.step")
    bb = old.BoundingBox()
    # skirt: the 2.5 mm plate's outline (with its screw holes), 2 mm tall, hollowed inside the walls
    skirt = old.intersect(L.box(bb.xmin - 1, bb.xmax + 1, bb.ymin - 1, bb.ymax + 1, -2.5, -2.5 + COVER_DROP))
    skirt = skirt.translate(cq.Vector(0, 0, 2.5 - COVER_DROP))            # Z -2.0 .. 0.0
    w = L.WALL_X_LEFT
    cavity = L.box(w, 155.86 - w, w, 70.0 - w, -COVER_DROP - 0.1, 0.1)
    for cx, cy in ((0, 0), (155.86, 0), (0, 70.0), (142.85, 70.0)):        # keep solid around the 4 screws
        cavity = cavity.cut(L.box(cx - 7.5, cx + 7.5, cy - 7.5, cy + 7.5, -5, 5))
    skirt = skirt.cut(cavity)
    return old.translate(cq.Vector(0, 0, -COVER_DROP)).fuse(skirt).clean()


def esp32_retainer():
    """RevJ U-retainer trimmed 1.5 mm on the socket side (sockets moved +1.5 mm); screw holes unchanged."""
    r = L.load(L.PARTS / "32_ESP32_removable_retainer_RevJ.step")
    bb = r.BoundingBox()
    return r.intersect(L.box(bb.xmin - 1, bb.xmax + 1, bb.ymin + ESP32_SHIFT_Y, bb.ymax + 1, bb.zmin - 1, bb.zmax + 1))


def carrier_revf():
    c = L.load(ROOT / "design/Carrier_RevF/JK_BMS_Carrier_RevF.step")
    c = c.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), 180)
    return c.translate(cq.Vector(124.0, -40.5, L.PCB_Z0))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    case = upper_case()
    cover = lower_cover()
    carrier = carrier_revf()
    print(f"upper case RevM: solids={len(case.Solids())} vol={case.Volume():.1f}")
    print(f"lower cover RevM: solids={len(cover.Solids())} vol={cover.Volume():.1f} bbox Z "
          f"{cover.BoundingBox().zmin:.2f}..{cover.BoundingBox().zmax:.2f}")
    cb = carrier.BoundingBox()
    print(f"carrier RevF: X {cb.xmin:.2f}..{cb.xmax:.2f} Y {cb.ymin:.2f}..{cb.ymax:.2f} Z {cb.zmin:.2f}..{cb.zmax:.2f}")

    P = L.PARTS
    esp = L.load(P / "04_WeAct_envelope_USB_two_ports.step").translate(cq.Vector(0, ESP32_SHIFT_Y, 0))
    parts = {n: L.load(P / f"{n}.step") for n in (
        "05_TFT_GMT02002_58x28_RevI", "07_Tact_3bit_35x14", "09_Button_cradle_RevD",
        "30_Protective_glass_52x36x2_RevI",
        "11_PG7_3_Standard12p5_RevJ", "13_KLS5-254-2_Holder", "14_XT60E_M_Inside_RevI",
        "15_XT60_M2p5x6_4.25_RevI")}
    parts["ESP32 (shifted +1.5)"] = esp
    retainer = esp32_retainer()
    parts["ESP32 retainer RevM"] = retainer
    parts["carrier RevF"] = carrier
    parts["relay RevK"] = L.load(ROOT / "design/RevK/10_Relay_FC65_RevK_placed.step")
    parts["dcdc RevK"] = L.load(ROOT / "design/RevK/22_TPS54560_RevK_placed.step")
    for name, z in PLUG_ZONES.items():
        parts[name] = to_case_box(*z, L.PCB_Z0 - 6.1, L.PCB_Z0)

    known = {"dcdc RevK": 1.2}   # press fit in its 40.0 mm pocket, as printed
    print("interference (mm^3):")
    ok = True
    for body_name, body in (("upper case", case), ("lower cover", cover)):
        for n, p in parts.items():
            v = body.intersect(p).Volume()
            if v > 0.01:
                flag = "" if v <= known.get(n, 0) else "  <-- CHECK"
                ok &= not flag
                print(f"  {body_name} x {n}: {v:.2f}{flag}")
    for n in ("ESP32 (shifted +1.5)", "ESP32 retainer RevM", "05_TFT_GMT02002_58x28_RevI") + tuple(PLUG_ZONES):
        v = carrier.intersect(parts[n]).Volume() if n in parts else 0
        if v > 0.01 and not n.startswith("J"):
            print(f"  carrier x {n}: {v:.2f}  <-- CHECK")
            ok = False
    v = esp.intersect(retainer).Volume()
    print(f"  ESP32 shifted x retainer: {v:.2f}")
    print("RESULT:", "clean" if ok else "see CHECK lines")

    for name, solid in (("01_Upper_case_RevM", case), ("02_Lower_cover_RevM", cover)):
        cq.exporters.export(cq.Workplane().add(solid), str(OUT / f"{name}.step"))
        cq.exporters.export(cq.Workplane().add(solid), str(OUT / f"{name}.stl"), tolerance=0.01, angularTolerance=0.1)
    cq.exporters.export(cq.Workplane().add(carrier), str(OUT / "03_Carrier_RevF_placed.step"))
    r = retainer.translate(cq.Vector(0, 0, -retainer.BoundingBox().zmin))
    cq.exporters.export(cq.Workplane().add(r), str(OUT / "ESP32_retainer_RevM.stl"), tolerance=0.01, angularTolerance=0.1)
    slice_ = case.intersect(cq.Solid.makeBox(10, 80, 40, cq.Vector(24, -5, -5)))
    # test-only tie bar across the display window so the groove-to-hook spacing (54 mm PCB) is fixed
    slice_ = slice_.fuse(L.box(24.0, 34.0, 1.0, 45.0, 28.5, 30.5)).clean()
    cq.exporters.export(cq.Workplane().add(slice_), str(OUT / "00_Fit_test_slice_RevM.stl"), tolerance=0.01, angularTolerance=0.1)


if __name__ == "__main__":
    main()
