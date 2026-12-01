"""RevK: relay and TPS54560 lie PCB-down in the user's pockets (fixed with sealant).

Removes the RevJ clamp columns for relay and DC/DC from the RevJ upper case,
restoring the user's original geometry in those places, then places the relay
and DC/DC flipped onto the pocket floors and checks interference.
Run: <python with cadquery> tools/revk_upper_case.py
"""
from pathlib import Path
import cadquery as cq

ROOT = Path(__file__).resolve().parents[1]
REVJ = ROOT / "release/RevJ"
PARTS = REVJ / "04_3D_Assembly_STEP/parts_STEP"
OUT = ROOT / "design/RevK"

POCKET_FLOOR_Z = 28.5  # bottom of the relay and DC/DC pockets (measured), from the open side
# pocket outlines measured at Z=28: relay X 76.3..126.9 Y 29.2..63.85; DC/DC X 80.25..120.25 Y 4.1..24.6
POCKET_CENTRE = {"relay": (101.6, 46.525), "dcdc": (100.25, 14.35)}

# RevJ clamp columns (XY footprint, from the RevJ-vs-user solid diff), margin 0.3 mm
COLUMNS = [
    (83.4, 88.6, 25.2, 29.3), (113.4, 118.6, 25.2, 29.3),   # relay
    (83.4, 88.6, 62.7, 66.9), (113.4, 118.6, 62.7, 66.9),   # relay
    (74.9, 80.1, 12.4, 17.6), (117.9, 123.1, 12.4, 17.6),   # DC/DC
]


def load(p):
    return cq.importers.importStep(str(p)).val()


def column_boxes():
    m = 0.3
    boxes = None
    for x0, x1, y0, y1 in COLUMNS:
        b = cq.Solid.makeBox(x1 - x0 + 2 * m, y1 - y0 + 2 * m, 40,
                             cq.Vector(x0 - m, y0 - m, -5))
        boxes = b if boxes is None else boxes.fuse(b)
    return boxes


def flip_onto_floor(part, key):
    """Rotate 180 deg about X, PCB face onto the pocket floor, PCB centred in the pocket."""
    bb = part.BoundingBox()
    c = cq.Vector((bb.xmin + bb.xmax) / 2, (bb.ymin + bb.ymax) / 2, (bb.zmin + bb.zmax) / 2)
    flipped = part.rotate(c, c + cq.Vector(1, 0, 0), 180)
    fb = flipped.BoundingBox()
    cx, cy = POCKET_CENTRE[key]
    return flipped.translate(cq.Vector(cx - (fb.xmin + fb.xmax) / 2, cy - (fb.ymin + fb.ymax) / 2,
                                       POCKET_FLOOR_Z - fb.zmax))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    revj = load(PARTS / "01_Upper_case_RevJ.step")
    user = load(REVJ / "08_Instructions_Service/sources/RevJ_User/Upper_case_user_20261130.step")
    boxes = column_boxes()
    case = revj.cut(boxes).fuse(user.intersect(boxes)).clean()
    solids = case.Solids()
    print(f"upper case RevK: solids={len(solids)} volume={case.Volume():.1f} (RevJ {revj.Volume():.1f})")

    relay = flip_onto_floor(load(PARTS / "10_Relay_FC65_cooler.step"), "relay")
    dcdc = flip_onto_floor(load(PARTS / "22_TPS54560_58V_to_5V.step"), "dcdc")

    others = {n: load(PARTS / f"{n}.step") for n in (
        "02_Lower_cover_RevJ", "03_Carrier_RevD_JST_XA", "04_WeAct_envelope_USB_two_ports",
        "05_TFT_GMT02002_58x28_RevI", "07_Tact_3bit_35x14", "09_Button_cradle_RevD",
        "32_ESP32_removable_retainer_RevJ", "13_KLS5-254-2_Holder", "14_XT60E_M_Inside_RevI",
        "25_RT1_MF72_5D13_5ohm_5A", "11_PG7_1_Standard12p5_RevJ", "11_PG7_2_Standard12p5_RevJ")}
    print("interference (mm^3):")
    for name, part in (("relay", relay), ("dcdc", dcdc)):
        bb = part.BoundingBox()
        print(f"  {name}: X {bb.xmin:.1f}..{bb.xmax:.1f} Y {bb.ymin:.1f}..{bb.ymax:.1f} Z {bb.zmin:.1f}..{bb.zmax:.1f}")
        print(f"    vs upper case RevK: {part.intersect(case).Volume():.2f}")
        for n, o in others.items():
            v = part.intersect(o).Volume()
            if v > 0.01:
                print(f"    vs {n}: {v:.2f}")
    print(f"  relay vs dcdc: {relay.intersect(dcdc).Volume():.2f}")

    cq.exporters.export(cq.Workplane().add(case), str(OUT / "01_Upper_case_RevK.step"))
    cq.exporters.export(cq.Workplane().add(case), str(OUT / "01_Upper_case_RevK.stl"),
                        tolerance=0.02, angularTolerance=0.1)
    cq.exporters.export(cq.Workplane().add(relay), str(OUT / "10_Relay_FC65_RevK_placed.step"))
    cq.exporters.export(cq.Workplane().add(dcdc), str(OUT / "22_TPS54560_RevK_placed.step"))


if __name__ == "__main__":
    main()
