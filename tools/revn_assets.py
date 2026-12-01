"""RevN assets: full STEP assembly with harnesses, SOLIDWORKS STEP sources + conversion queue, XH library STEPs, renders.

Run after harness_revn.py [REV]: ~/Workspace/patyx/.venv/bin/python -I tools/revn_assets.py [RevN|RevO]
Outputs under design/<REV>/.
"""
import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

import cadquery as cq

sys.path.insert(0, str(Path(__file__).resolve().parent))
import revl_upper_case as L  # noqa: E402

ROOT = L.ROOT
REV = sys.argv[1] if len(sys.argv) > 1 else "RevN"
RN = ROOT / f"design/{REV}"
# placed parts, base assembly (no harness), upper case and relay for the renders
GEO = {"RevN": (ROOT / "design/RevM/parts_STEP", ROOT / "design/RevM/JK_BMS_RevM_Assembly.step",
                ROOT / "design/RevM/01_Upper_case_RevM.step", ROOT / "design/RevM/parts_STEP/10_Relay_FC65_RevK.step"),
       "RevO": (ROOT / "design/RevO/parts_STEP", ROOT / "design/RevO/JK_BMS_RevO_Assembly.step",
                ROOT / "design/RevO/01_Upper_case_RevO.step", ROOT / "design/RevO/parts_STEP/10_Relay_FC65_RevO.step")}[REV]
SW = RN / "solidworks"
SRC = SW / "STEP_Sources"
OLD_SW = ROOT / "release/RevJ/05_SOLIDWORKS"
SCR = Path("/private/tmp/claude-501/-Users-patyx/ff156e7f-e0d1-4052-875d-73d63496c3fd/scratchpad") / f"{REV.lower()}_render"

DROP = {"P01_01_Upper_case_RevJ", "P02_02_Lower_cover_RevJ", "P03_03_Carrier_RevD_JST_XA", "P04_04_WeAct_envelope_USB_two_ports",
        "P09_10_Relay_FC65_cooler", "P37_21_J4_Mating_XAP_8", "P38_21_J5_Mating_XAP_3", "P39_21_J6_Mating_XAP_3",
        "P40_21_J7_Mating_XAP_4", "P41_22_TPS54560_58V_to_5V", "LIB_JST_SXA-001T-P0p6", "LIB_JST_XAP-03V-1", "LIB_JST_XAP-04V-1",
        "LIB_JST_XAP-08V-1", "LIB_JST_XA_B03B-XASK-1", "LIB_JST_XA_B04B-XASK-1", "LIB_JST_XA_B08B-XASK-1", "LIB_Nut_M3",
        "LIB_Screw_M3x12", "LIB_Spacer_M3_5mm", "LIB_TerminalBlock_Phoenix_MKDS-1_5-2-5.08_1x02_P5.08mm_Horizontal",
        "J_32_ESP32_removable_retainer_RevJ", "J_33_Upper_retainer_M2x5_1_RevJ", "J_33_Upper_retainer_M2x5_2_RevJ"} | \
       {f"WIRE_H0{i}_{n}" for i, n in ((1, "POWER_IN"), (2, "58V_BRANCH"), (3, "DCDC_INPUT"), (4, "5V_CARRIER"), (5, "HEATER_OUT"),
                                       (6, "TFT"), (7, "SENSOR"), (8, "KEYS"), (9, "RELAY_CTRL"))} | \
       {f"J_18_Upper_mount_M3x12_{i}_RevJ" for i in range(1, 5)} | {f"J_34_DCDC_washer_M2_{i}_RevJ" for i in range(1, 3)} | \
       {f"J_35_Relay_edge_washer_M2_{i}_RevJ" for i in range(1, 5)} | {f"J_36_Relay_edge_screw_M2x5_{i}_RevJ" for i in range(1, 5)} | \
       {f"J_37_Lower_cover_M2p5x6_{i}_RevJ" for i in range(1, 5)}


def metrics(shape):
    b = shape.BoundingBox()
    return [b.xmin, b.ymin, b.zmin, b.xmax, b.ymax, b.zmax], shape.Volume(), len(shape.Solids())


def main():
    for d in (SRC, RN / "images"):
        d.mkdir(parents=True, exist_ok=True)
    # 1. SOLIDWORKS catalogue: keep unchanged RevJ entries, add RevM/RevF/RevN ones
    rows = []
    with open(OLD_SW / "Native_models_catalogue.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["name"] in DROP:
                continue
            shutil.copy2(ROOT / "release/RevJ" / r["source"], SRC / Path(r["source"]).name)
            r["status"] = "native SLDPRT from RevJ (unchanged geometry)"
            rows.append(r)
    PS = GEO[0]
    new = [(f"N_{p.stem}", p, "placed_part", True) for p in sorted(PS.glob("*.step"))]
    new += [(f"WIRE_{p.stem.replace('WIRE_', '')}", p, "harness", True) for p in sorted((RN / "harness/step").glob("*.step"))]
    for n in (2, 3, 4, 8):
        name = f"JST_XH_S{n}B-XH-A_1x{n:02d}_P2.50mm_Horizontal"
        new.append((f"LIB_{name}", ROOT / "design/Carrier_RevF/3d-models" / f"{name}.step", "library_part", False))
    for name, src, cat, asm in new:
        dst = SRC / f"{name}.step"
        shutil.copy2(src, dst)
        bounds, vol, solids = metrics(L.load(dst) if cat != "harness" else cq.importers.importStep(str(dst)).val())
        rows.append({"assembly": str(asm), "assembly_translation_mm": "", "category": cat, "expected_bounds_mm": json.dumps(bounds),
                     "expected_solids": str(solids), "expected_volume_mm3": str(vol), "name": name,
                     "native": f"05_SOLIDWORKS/Parts/{name}.SLDPRT", "source": f"05_SOLIDWORKS/STEP_Sources/{name}.step",
                     "status": "NEW: convert STEP -> SLDPRT on Windows"})
    for r in rows:
        r["source"] = f"05_SOLIDWORKS/STEP_Sources/{Path(r['source']).name}"
    keys = ["assembly", "assembly_translation_mm", "category", "expected_bounds_mm", "expected_solids", "expected_volume_mm3",
            "name", "native", "source", "status"]
    with open(SW / f"Native_models_catalogue_{REV}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    queue = [{"name": r["name"], "source": r["source"], "native": r["native"], "category": r["category"],
              "assembly": r["assembly"] == "True", "expected_volume_mm3": float(r["expected_volume_mm3"]),
              "expected_bounds_mm": json.loads(r["expected_bounds_mm"]), "expected_solids": int(r["expected_solids"]),
              "existing_native_RevJ": r["status"].startswith("native")} for r in rows]
    (SW / f"solidworks_conversion_queue_{REV}.json").write_text(json.dumps(queue, ensure_ascii=False, indent=1), encoding="utf-8")
    keep_native = [r["native"] for r in rows if r["status"].startswith("native")]
    (SW / "keep_native_RevJ.json").write_text(json.dumps(keep_native, indent=1), encoding="utf-8")
    print(f"solidworks: {len(rows)} entries, {sum(1 for r in rows if r['assembly'] == 'True')} in assembly, "
          f"{len(keep_native)} existing SLDPRT kept, {len(rows) - len(keep_native)} to convert")

    # 2. full assembly STEP with harnesses
    asm = [cq.importers.importStep(str(GEO[1])).val()]
    asm += [cq.importers.importStep(str(p)).val() for p in sorted((RN / "harness/step").glob("*.step"))]
    cq.exporters.export(cq.Workplane().add(cq.Compound.makeCompound(asm)), str(RN / f"JK_BMS_{REV}_Assembly.step"))
    print("assembly STEP written")

    # 3. renders (Blender workbench) of the harness in the case
    SCR.mkdir(parents=True, exist_ok=True)
    for name, p in (("case", GEO[2]), ("carrier", PS / "03_Carrier_RevF.step"),
                    ("xh", PS / "03b_Carrier_RevF_XH_J3_J7.step"), ("relay", GEO[3]),
                    ("dcdc", PS / "22_TPS54560_RevK.step"), ("tft", L.PARTS / "05_TFT_GMT02002_58x28_RevI.step")):
        cq.exporters.export(cq.importers.importStep(str(p)), str(SCR / f"{name}.stl"), tolerance=0.05, angularTolerance=0.25)
    for p in (RN / "harness/stl").glob("*.stl"):
        shutil.copy2(p, SCR / p.name)
    routes = json.loads((RN / f"harness/wire_routes_{REV}.json").read_text())
    (SCR / "colors.json").write_text(json.dumps({r["id"]: r["color"] for r in routes}))
    for view in ("open_side", "relay_dcdc", "tft_keys"):
        subprocess.run(["blender", "-b", "-P", str(ROOT / "tools/revn_render_scene.py"), "--", str(SCR),
                        str(RN / "images" / f"harness_{view}.png"), view], check=True, capture_output=True)
    print("renders:", sorted(p.name for p in (RN / "images").glob("*.png")))


if __name__ == "__main__":
    main()
