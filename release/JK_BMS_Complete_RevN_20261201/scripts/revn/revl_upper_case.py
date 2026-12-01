"""RevL upper case: carrier PCB held over the display without standoffs.

Starts from RevK (relay and DC/DC PCB-down in the pockets, sealant). Changes:
- removes the four RevJ M3 standoffs of the carrier PCB (the ESP32 retainer bosses stay);
- bottom long edge of the PCB (case Y=9.5): a groove (paz) on rails fixed to the wall;
  the PCB goes into it at an angle and is swung into place;
- top long edge (case Y=63.5): two snap hooks from the floor catch the PCB;
- end stops left (on the wall) and right (end of the rail) keep it in X.
Rails and hooks avoid J3 wire entry, the J1/J2 socket pads and the ESP32 retainer bosses.
Then checks interference against the carrier RevE (exported from KiCad) and the other parts.

Run: ~/Workspace/patyx/.venv/bin/python -I tools/revl_upper_case.py
Case frame: Z=0 open side (lower cover), Z=30.5 display face.
"""
from pathlib import Path
import cadquery as cq

ROOT = Path(__file__).resolve().parents[1]
REVJ = ROOT / "release/RevJ"
PARTS = REVJ / "04_3D_Assembly_STEP/parts_STEP"
OUT = ROOT / "design/RevL"

# PCB in the case: X 4.0..74.0, Y 9.5..63.5, Z 5.0..6.6 (1.6 mm board)
PCB_Z0, PCB_T = 5.0, 1.6
WALL_Y_BOTTOM, WALL_Y_TOP, WALL_X_LEFT = 2.45, 67.55, 2.45   # inner faces, measured
FLOOR_Z = 26.55                                               # inner face of the display wall
RIM_Z = 4.1        # lower cover lip rises to Z=3.9 within 2.45 mm of the walls
RIM_W = 5.1        # lip occupies up to 5.0 from the outer walls

# groove (paz) at the bottom edge
SLOT_Z0, SLOT_Z1 = PCB_Z0 - 0.15, PCB_Z0 + PCB_T + 0.15        # 4.85 .. 6.75
SLOT_FLOOR_Y, JAW_Y = 9.0, 10.6                                # 0.5 mm play, 1.1 mm grip
RAIL_TOP_Z, RAIL_BOTTOM_Z = 8.25, 3.0
RAIL_SEGMENTS = [(6.0, 10.5), (25.0, 43.2), (47.1, 66.0), (70.0, 74.3)]  # gaps: J3 wires, J2, J1 pads
END_STOP_X = (74.3, 75.8)
LEFT_STOP = (WALL_X_LEFT - 0.15, 3.7, 18.0, 26.0)              # X0, X1, Y0, Y1

# snap hooks at the top edge
HOOKS_X = [(10.0, 16.0), (26.0, 32.0)]
HOOK_Y0, HOOK_T = 63.7, 2.0          # beam face 0.2 mm from the PCB edge, 2 mm thick
LIP = 1.4                            # catch under the PCB, tip at Y=62.3
LIP_LOW_Z = 2.5                      # lead-in ramp starts here (no cover lip under it)

# RevJ carrier standoffs to remove (from the RevJ-vs-user diff), restored to user geometry
STANDOFFS = [
    (2.3, 29.7, 9.3, 16.2, 6.3, 20.2),
    (5.3, 10.7, 56.8, 67.6, 6.3, 20.2),
    (34.3, 41.3, 56.8, 62.55, 6.3, 26.6),   # keeps the ESP32 retainer boss at Y 62.7+
]


def box(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, cq.Vector(x0, y0, z0))


def yz_prism(points, x0, x1):
    """Polygon in the YZ plane extruded along X from x0 to x1."""
    w = cq.Workplane("YZ", origin=(x0, 0, 0)).polyline(points).close().extrude(x1 - x0)
    return w.val()


def rail(x0, x1):
    s = box(x0, x1, WALL_Y_BOTTOM - 0.3, JAW_Y, RIM_Z, RAIL_TOP_Z)
    s = s.fuse(box(x0, x1, RIM_W, JAW_Y, RAIL_BOTTOM_Z, RIM_Z))
    # 45 deg print support above the rail (case is printed face down), capped below the ESP32
    s = s.fuse(yz_prism([(WALL_Y_BOTTOM - 0.3, RAIL_TOP_Z), (JAW_Y, RAIL_TOP_Z),
                         (4.6, 14.25), (WALL_Y_BOTTOM - 0.3, 14.25)], x0, x1))
    slot = box(x0 - 0.1, x1 + 0.1, SLOT_FLOOR_Y, JAW_Y + 0.1, SLOT_Z0, SLOT_Z1)
    # lead-in: 0.4 mm chamfers on both jaws at the mouth
    mouth = yz_prism([(JAW_Y - 0.4, SLOT_Z0), (JAW_Y + 0.1, SLOT_Z0 - 0.5),
                      (JAW_Y + 0.1, SLOT_Z1 + 0.5), (JAW_Y - 0.4, SLOT_Z1)], x0 - 0.1, x1 + 0.1)
    return s.cut(slot).cut(mouth)


def end_stop():
    x0, x1 = END_STOP_X
    s = box(x0, x1, WALL_Y_BOTTOM - 0.3, 11.0, RIM_Z, RAIL_TOP_Z)
    return s.fuse(box(x0, x1, RIM_W, 11.0, RAIL_BOTTOM_Z, RIM_Z))


def left_stop():
    x0, x1, y0, y1 = LEFT_STOP
    return box(x0, x1, y0, y1, RIM_Z, 9.0)


def hook(x0, x1):
    y1 = HOOK_Y0 + HOOK_T
    beam = box(x0, x1, HOOK_Y0, y1, RIM_Z, FLOOR_Z + 0.3)
    beam = beam.fuse(box(x0, x1, HOOK_Y0, 64.9, LIP_LOW_Z, RIM_Z + 0.01))   # clear of the cover lip (65.05)
    lip = yz_prism([(HOOK_Y0, LIP_LOW_Z), (HOOK_Y0, SLOT_Z0), (HOOK_Y0 - LIP, SLOT_Z0)], x0, x1)
    stop = yz_prism([(HOOK_Y0, SLOT_Z1), (HOOK_Y0 - 1.0, SLOT_Z1), (HOOK_Y0 - 1.0, SLOT_Z1 + 1.0),
                     (HOOK_Y0, SLOT_Z1 + 2.0)], x0, x1)
    return beam.fuse(lip).fuse(stop)


def load(p):
    return cq.importers.importStep(str(p)).val()


def carrier_reve():
    """KiCad export (x, -y, board bottom at Z=0) -> case frame: rotate 180 about Z, X=124-x, Y=y-40.5."""
    c = load(ROOT / "design/Carrier_RevE/JK_BMS_Carrier_RevE.step")
    c = c.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), 180)
    return c.translate(cq.Vector(124.0, -40.5, PCB_Z0))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    case = load(ROOT / "design/RevK/01_Upper_case_RevK.step")
    user = load(REVJ / "08_Instructions_Service/sources/RevJ_User/Upper_case_user_20261130.step")

    cut = None
    for b in STANDOFFS:
        s = box(*b)
        cut = s if cut is None else cut.fuse(s)
    case = case.cut(cut).fuse(user.intersect(cut))

    feats = [rail(*seg) for seg in RAIL_SEGMENTS] + [end_stop(), left_stop()] + [hook(*h) for h in HOOKS_X]
    for f in feats:
        case = case.fuse(f)
    case = case.clean()
    print(f"upper case RevL: solids={len(case.Solids())} volume={case.Volume():.1f}")

    carrier = carrier_reve()
    cb = carrier.BoundingBox()
    print(f"carrier RevE in case: X {cb.xmin:.2f}..{cb.xmax:.2f} Y {cb.ymin:.2f}..{cb.ymax:.2f} Z {cb.zmin:.2f}..{cb.zmax:.2f}")

    names = ["02_Lower_cover_RevJ", "04_WeAct_envelope_USB_two_ports", "05_TFT_GMT02002_58x28_RevI",
             "07_Tact_3bit_35x14", "09_Button_cradle_RevD", "30_Protective_glass_52x36x2_RevI",
             "32_ESP32_removable_retainer_RevJ", "33_Upper_retainer_M2x5_3_RevJ", "33_Upper_retainer_M2x5_4_RevJ",
             "21_J4_Mating_XAP_8", "21_J5_Mating_XAP_3", "21_J6_Mating_XAP_3", "21_J7_Mating_XAP_4",
             "11_PG7_3_Standard12p5_RevJ", "28_CS1_100nF_near_probe", "13_KLS5-254-2_Holder",
             "14_XT60E_M_Inside_RevI"]
    parts = {n: load(PARTS / f"{n}.step") for n in names}
    parts["carrier_RevE"] = carrier
    parts["relay_RevK"] = load(ROOT / "design/RevK/10_Relay_FC65_RevK_placed.step")
    parts["dcdc_RevK"] = load(ROOT / "design/RevK/22_TPS54560_RevK_placed.step")

    print("interference with the case (mm^3, > 0.01 shown):")
    clean = True
    for n, p in parts.items():
        v = case.intersect(p).Volume()
        if v > 0.01:
            clean = False
            print(f"  {n}: {v:.2f}")
    print("  none" if clean else "")

    # wires from RevJ are placeholders (lengths/routes predate RevK/RevE): report only
    wires = sorted((REVJ / "05_SOLIDWORKS/STEP_Sources").glob("WIRE_H0*.step"))
    for w in wires:
        v = case.intersect(load(w)).Volume()
        if v > 0.01:
            print(f"  wire placeholder {w.stem}: {v:.2f}")

    cq.exporters.export(cq.Workplane().add(case), str(OUT / "01_Upper_case_RevL.step"))
    cq.exporters.export(cq.Workplane().add(case), str(OUT / "01_Upper_case_RevL.stl"),
                        tolerance=0.01, angularTolerance=0.1)
    cq.exporters.export(cq.Workplane().add(carrier), str(OUT / "03_Carrier_RevE_placed.step"))


if __name__ == "__main__":
    main()
