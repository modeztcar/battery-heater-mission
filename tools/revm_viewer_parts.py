"""Geometry for the RevM release viewer and STEP set (run after revm_case_cover.py).

Writes design/RevM/parts_STEP/*.step (placed in the case frame), design/RevM/viewer/*.stl
(meshes for START_HERE.html) and design/RevM/JK_BMS_RevM_Assembly.step (all current parts).
The carrier RevF is split by height into board, ESP32 sockets and XH connectors so the viewer can colour them.

Run: ~/Workspace/patyx/.venv/bin/python -I tools/revm_viewer_parts.py
"""
import sys
from pathlib import Path

import cadquery as cq

sys.path.insert(0, str(Path(__file__).resolve().parent))
import revl_upper_case as L  # noqa: E402

ROOT = L.ROOT
REVM = ROOT / "design/RevM"
STEP_OUT = REVM / "parts_STEP"
VIEW = REVM / "viewer"
P = L.PARTS

# RevJ parts that RevM drops (standoffs, relay/DC-DC clamps, XA plugs, old carrier)
REMOVED = {"03_Carrier_RevD_JST_XA", "18_Upper_mount_M3x12_1_RevJ", "18_Upper_mount_M3x12_2_RevJ",
           "18_Upper_mount_M3x12_3_RevJ", "18_Upper_mount_M3x12_4_RevJ", "21_J4_Mating_XAP_8",
           "21_J5_Mating_XAP_3", "21_J6_Mating_XAP_3", "21_J7_Mating_XAP_4",
           "33_Upper_retainer_M2x5_1_RevJ", "33_Upper_retainer_M2x5_2_RevJ",
           "34_DCDC_washer_M2_1_RevJ", "34_DCDC_washer_M2_2_RevJ"} | \
          {f"35_Relay_edge_washer_M2_{i}_RevJ" for i in range(1, 5)} | \
          {f"36_Relay_edge_screw_M2x5_{i}_RevJ" for i in range(1, 5)}
REPLACED = {"01_Upper_case_RevJ", "02_Lower_cover_RevJ", "04_WeAct_envelope_USB_two_ports",
            "10_Relay_FC65_cooler", "22_TPS54560_58V_to_5V", "32_ESP32_removable_retainer_RevJ"} | \
           {f"37_Lower_cover_M2p5x6_{i}_RevJ" for i in range(1, 5)}


def export(shape, name):
    cq.exporters.export(cq.Workplane().add(shape), str(STEP_OUT / f"{name}.step"))
    cq.exporters.export(cq.Workplane().add(shape), str(VIEW / f"{name}.stl"), tolerance=0.05, angularTolerance=0.25)


def main():
    STEP_OUT.mkdir(parents=True, exist_ok=True)
    VIEW.mkdir(parents=True, exist_ok=True)
    new = {
        "01_Upper_case_RevM": L.load(REVM / "01_Upper_case_RevM.step"),
        "02_Lower_cover_RevM": L.load(REVM / "02_Lower_cover_RevM.step"),
        "04_WeAct_envelope_RevM": L.load(P / "04_WeAct_envelope_USB_two_ports.step").translate(cq.Vector(0, 1.5, 0)),
        "10_Relay_FC65_RevK": L.load(ROOT / "design/RevK/10_Relay_FC65_RevK_placed.step"),
        "22_TPS54560_RevK": L.load(ROOT / "design/RevK/22_TPS54560_RevK_placed.step"),
    }
    r = L.load(P / "32_ESP32_removable_retainer_RevJ.step")
    bb = r.BoundingBox()
    new["32_ESP32_retainer_RevM"] = r.intersect(L.box(bb.xmin - 1, bb.xmax + 1, bb.ymin + 1.5, bb.ymax + 1, bb.zmin - 1, bb.zmax + 1))
    for i in range(1, 5):
        new[f"37_Lower_cover_M2p5x8_{i}_RevM"] = L.load(P / f"37_Lower_cover_M2p5x6_{i}_RevJ.step").translate(cq.Vector(0, 0, -2.0))

    carrier = L.load(REVM / "03_Carrier_RevF_placed.step")
    board, sockets, xh = [], [], []
    for s in carrier.Solids():
        b = s.BoundingBox()
        if b.zmin < L.PCB_Z0 - 2.5:          # XH bodies hang 6.1 mm under the board
            xh.append(s)
        elif b.zlen > 6.0 and b.zmin >= L.PCB_Z0 - 4:
            sockets.append(s)
        else:
            board.append(s)
    new["03_Carrier_RevF"] = cq.Compound.makeCompound(board)
    new["03a_Carrier_RevF_sockets_J1_J2"] = cq.Compound.makeCompound(sockets)
    new["03b_Carrier_RevF_XH_J3_J7"] = cq.Compound.makeCompound(xh)
    print(f"carrier split: board {len(board)} sockets {len(sockets)} xh {len(xh)} solids")

    for name, shape in new.items():
        export(shape, name)

    kept = []
    for f in sorted(P.glob("*.step")):
        if f.stem in REMOVED or f.stem in REPLACED:
            continue
        kept.append(L.load(f))
    asm = cq.Compound.makeCompound(list(new.values()) + kept)
    cq.exporters.export(cq.Workplane().add(asm), str(REVM / "JK_BMS_RevM_Assembly.step"))
    print(f"assembly: {len(new)} new + {len(kept)} kept parts")


if __name__ == "__main__":
    main()
