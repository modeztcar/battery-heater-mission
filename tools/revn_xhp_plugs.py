"""RevN/RevO: JST XH mating plugs XHP-2/3/4/8 in J3-J7, XH-only Component_Library, procurement models.

Simplified XHP housing from the JST XH catalogue (eXH.pdf, p.4 "Housing"): width B = 2.5*(n-1) + 4.8,
thickness 5.7, length 7.5; side-entry assembly (p.2): header depth 11.5 + plug = 14.3 mated, i.e. the
plug sticks 2.8 mm out of the header opening. Contact cavities/wire holes are indicative, no lock rib.

Updates release/JK_BMS_Complete_<REV>_20261201 in place (REV = argv[1], default RevN):
  04_3D_Assembly_STEP/Component_Library/JST_XHP-0n/JST_XHP-0n.step   (n = 2, 3, 4, 8; XA folders removed)
  04_3D_Assembly_STEP/parts_STEP/21_J#_Mating_XHP_n_<REV>.step         (placed in assembly coordinates)
  04_3D_Assembly_STEP/JK_BMS_<REV>_Assembly.step                       (+5 plugs)
  05_SOLIDWORKS/STEP_Sources + catalogue/queue/macro                  (+5 placed plugs, +4 library parts)
  procurement (P17-P19 model), viewer items, START_HERE.html, SHA256SUMS.txt
Run: <venv with cadquery, openpyxl, reportlab, Pillow> tools/revn_xhp_plugs.py [RevN|RevO]
"""
import csv
import json
import shutil
import sys
from pathlib import Path

import cadquery as cq

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_revn_release as N  # noqa: E402
import fix_revn_xh_procurement as F  # noqa: E402

OUT = N.OUT
ASM = OUT / "04_3D_Assembly_STEP"
LIB = ASM / "Component_Library"
PS = ASM / "parts_STEP"
SW = OUT / "05_SOLIDWORKS"
PITCH, THICK, LENGTH, STICK_OUT = 2.5, 5.7, 7.5, 2.8
BOARD_BOTTOM_Z, HEADER_H = 5.0, 6.1
# ref -> (circuits, purchase id, approx. header centre in assembly XY, role)
REFS = {"J3": (2, "P17a", (53.2, 19.7), "5 В від DC/DC"), "J4": (8, "P17", (17.3, 21.8), "TFT"),
        "J5": (3, "P18", (11.5, 50.2), "DS18B20"), "J6": (3, "P18", (53.2, 47.0), "реле"),
        "J7": (4, "P19", (24.3, 50.2), "кнопки")}
XA_DIRS = ["JST_SXA-001T-P0p6", "JST_XAP-03V-1", "JST_XAP-04V-1", "JST_XAP-08V-1",
           "JST_XA_B03B-XASK-1", "JST_XA_B04B-XASK-1", "JST_XA_B08B-XASK-1"]


def lib_name(n):
    return f"JST_XHP-{n:02d}"


def xhp(n):
    """Local frame: X along the contact row (centred), Y = mating axis (0 = mating face, +7.5 = wire end), Z centred."""
    w = PITCH * (n - 1) + 4.8
    body = cq.Workplane("XY").box(w, LENGTH, THICK).translate((0, LENGTH / 2, 0))
    xs = [PITCH * (i - (n - 1) / 2) for i in range(n)]
    cav = cq.Workplane("XZ").pushPoints([(x, 0) for x in xs]).rect(1.0, 1.0).extrude(-3.0)          # contact entries
    hole = cq.Workplane("XZ").workplane(offset=-LENGTH).pushPoints([(x, 0) for x in xs]).rect(1.6, 1.6).extrude(2.0)  # wire/contact
    return body.cut(cav).cut(hole).val()


def header_frames():
    """For each J: (n, frame) where frame places the local plug into the assembly."""
    xh = cq.importers.importStep(str(PS / "03b_Carrier_RevF_XH_J3_J7.step"))
    frames = {}
    for s in xh.solids().vals():
        b = s.BoundingBox()
        c = ((b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2)
        ref = min(REFS, key=lambda r: (REFS[r][2][0] - c[0]) ** 2 + (REFS[r][2][1] - c[1]) ** 2)
        n = REFS[ref][0]
        ax = 0 if abs(b.xlen - 11.5) < 0.1 else 1
        lo, hi = (b.xmin, b.xmax) if ax == 0 else (b.ymin, b.ymax)

        # side entry: the posts go through the board 2.3 mm from the closed back; the opening is the far end (9.2 mm)
        pb = s.intersect(cq.Solid.makeBox(300, 300, 2, cq.Vector(-100, -100, BOARD_BOTTOM_Z + 1.6))).BoundingBox()
        pins = (pb.xmin + pb.xmax) / 2 if ax == 0 else (pb.ymin + pb.ymax) / 2
        sign = 1 if pins - lo < hi - pins else -1
        assert abs(min(pins - lo, hi - pins) - 2.3) < 0.3, (ref, pins, lo, hi)
        face = lo if sign < 0 else hi
        tip = face + sign * STICK_OUT                                  # wire end of the plug
        mate = tip - sign * LENGTH                                     # mating face inside the header
        zc = BOARD_BOTTOM_Z - HEADER_H / 2
        width_c = c[1] if ax == 0 else c[0]
        # local +Y (mating face -> wire end) must point along `sign` on axis `ax`
        loc = xhp(n)
        if ax == 1:
            loc = loc if sign > 0 else loc.rotate((0, 0, 0), (0, 0, 1), 180)
            pos = (width_c, mate, zc)
        else:
            loc = loc.rotate((0, 0, 0), (0, 0, 1), -90 if sign > 0 else 90)
            pos = (mate, width_c, zc)
        placed = loc.translate(cq.Vector(*pos))
        assert abs((PITCH * (n - 1) + 4.8) - (b.ylen if ax == 0 else b.xlen) + 0.1) < 0.05, (ref, n)
        # the real housing has slots/holes for the header walls and posts: cut the header out of the plug
        placed = placed.cut(s).clean()
        if len(placed.Solids()) > 1:
            placed = max(placed.Solids(), key=lambda x: x.Volume())
        # back to the local frame for the library part
        local = placed.translate(cq.Vector(*pos) * -1)
        if ax == 1 and sign < 0:
            local = local.rotate((0, 0, 0), (0, 0, 1), 180)
        elif ax == 0:
            local = local.rotate((0, 0, 0), (0, 0, 1), 90 if sign > 0 else -90)
        frames[ref] = (n, placed, s, local)
    assert sorted(frames) == sorted(REFS), frames.keys()
    return frames


def metrics(shape):
    b = shape.BoundingBox()
    return [b.xmin, b.ymin, b.zmin, b.xmax, b.ymax, b.zmax], shape.Volume(), len(shape.Solids())


def mesh(shape):
    v, t = shape.tessellate(0.02, 0.3)
    return {"p": [round(c, 4) for p in v for c in p.toTuple()], "i": [k for tri in t for k in tri], "c": [0.96, 0.95, 0.9]}, len(t)


def main():
    frames = header_frames()
    # 1. library: XHP STEPs (local frame, from the cut plugs), XA folders out
    for ref in ("J3", "J4", "J5", "J7"):
        n, local = frames[ref][0], frames[ref][3]
        d = LIB / lib_name(n)
        d.mkdir(exist_ok=True)
        cq.exporters.export(cq.Workplane().add(local), str(d / f"{lib_name(n)}.step"))
        (d / "README_UA.md").write_text(
            f"# {lib_name(n)}\n\nКабельний корпус JST XH XHP-{n} (вилка до S{n}B-XH-A): ширина B = {PITCH * (n - 1) + 4.8:.1f} мм, "
            f"товщина {THICK} мм, довжина {LENGTH} мм. Спрощена модель: пази й отвори вирізано за моделлю бокового роз’єму S#B-XH-A, "
            "замок умовний. Із роз’ємом S#B-XH-A сумарна довжина 14,3 мм, тобто вилка виступає з роз’єму на 2,8 мм.\n"
            "Початок координат: центр торця, що входить у роз’єм; +Y — до дротів.\n\n"
            "Джерело: https://www.jst-mfg.com/product/pdf/eng/eXH.pdf (Housing; PC board layout and Assembly layout, Side entry type)\n",
            encoding="utf-8")
    for name in XA_DIRS:
        if (LIB / name).is_dir():
            shutil.rmtree(LIB / name)

    # 2. placed plugs
    placed = {}
    for ref, (n, shape, header, _) in sorted(frames.items()):
        name = f"21_{ref}_Mating_XHP_{n}_{N.REV}"
        cq.exporters.export(cq.Workplane().add(shape), str(PS / f"{name}.step"))
        clash = shape.intersect(header).Volume()
        placed[ref] = (name, n, shape)
        print(f"{ref} XHP-{n}: bounds {[round(x, 2) for x in metrics(shape)[0]]}, overlap with header {clash:.2f} mm3")

    # 3. assembly STEP
    asm = cq.importers.importStep(str(OUT / N.STEP_ASM)).val()
    def same(a, b):
        return abs(a.Volume() - b.Volume()) < 1e-3 and all(abs(x - y) < 1e-3 for x, y in zip(metrics(a)[0], metrics(b)[0]))
    old = [s for s in asm.Solids() if not any(same(s, p[2]) for p in placed.values())]   # rerun-safe
    cq.exporters.export(cq.Workplane().add(cq.Compound.makeCompound(old + [p[2] for p in placed.values()])),
                        str(OUT / N.STEP_ASM))
    print(f"assembly: {len(old)} -> {len(old) + len(placed)} solids")

    # 4. SOLIDWORKS sources + catalogue/queue/macro
    cat_p = SW / f"Native_models_catalogue_{N.REV}.csv"
    with open(cat_p, encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if "XHP" not in r["name"]]
    keys = list(rows[0].keys())
    new = [(f"N_{nm}", PS / f"{nm}.step", "placed_part", True) for nm, _, _ in placed.values()]
    new += [(f"LIB_{lib_name(n)}", LIB / lib_name(n) / f"{lib_name(n)}.step", "library_part", False) for n in (2, 3, 4, 8)]
    for name, src, cat, asm_flag in new:
        shutil.copy2(src, SW / "STEP_Sources" / f"{name}.step")
        bounds, vol, solids = metrics(cq.importers.importStep(str(src)).val())
        rows.append({"assembly": str(asm_flag), "assembly_translation_mm": "", "category": cat, "expected_bounds_mm": json.dumps(bounds),
                     "expected_solids": str(solids), "expected_volume_mm3": str(vol), "name": name,
                     "native": f"05_SOLIDWORKS/Parts/{name}.SLDPRT", "source": f"05_SOLIDWORKS/STEP_Sources/{name}.step",
                     "status": "NEW: convert STEP -> SLDPRT on Windows"})
    with open(cat_p, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    queue = [{"name": r["name"], "source": r["source"], "native": r["native"], "category": r["category"],
              "assembly": r["assembly"] == "True", "expected_volume_mm3": float(r["expected_volume_mm3"]),
              "expected_bounds_mm": json.loads(r["expected_bounds_mm"]), "expected_solids": int(r["expected_solids"]),
              "existing_native_RevJ": r["status"].startswith("native")} for r in rows]
    (SW / f"solidworks_conversion_queue_{N.REV}.json").write_text(json.dumps(queue, ensure_ascii=False, indent=1), encoding="utf-8")
    N.write_sw_macro(queue, SW / f"JK_BMS_{N.REV}_build.bas")

    # 5. viewer items (plugs) in viewer_data.json; START_HERE/procurement/SHA via fix script
    pv = OUT / "00_Viewer/viewer_data.json"
    d = json.loads(pv.read_text())
    gone = [i for i in d["items"] if "_Mating_XHP_" in i["id"]]                 # rerun-safe
    d["stats"]["triangles"] -= sum(len(g["i"]) // 3 for i in gone for g in i["geometry"])
    d["items"] = [i for i in d["items"] if "_Mating_XHP_" not in i["id"]]
    tris = 0
    for ref, (name, n, shape) in sorted(placed.items()):
        g, t = mesh(shape)
        tris += t
        bnd = metrics(shape)[0]
        d["items"].append({
            "id": name, "name": f"Вилка JST XHP-{n} у {ref}", "group": "Плата та компоненти", "ref": ref, "mpn": f"XHP-{n}",
            "description": f"{ref} ({REFS[ref][3]}): корпус вилки XHP-{n} з контактами SXH-001T-P0.6, вставлений у S{n}B-XH-A. "
                           "Спрощена модель за каталогом JST (B×5,7×7,5 мм), виступає з роз’єму на 2,8 мм.",
            "dimensions": [round(bnd[3] - bnd[0], 2), round(bnd[4] - bnd[1], 2), round(bnd[5] - bnd[2], 2)],
            "bounds": [round(x, 3) for x in bnd], "center": [round((bnd[k] + bnd[k + 3]) / 2, 3) for k in range(3)],
            "explode": [0, 0, 18],
            "documents": [{"path": f"04_3D_Assembly_STEP/parts_STEP/{name}.step", "label": "STEP: деталь у встановленому положенні", "kind": "model"},
                          {"path": f"04_3D_Assembly_STEP/Component_Library/{lib_name(n)}/{lib_name(n)}.step", "label": f"STEP: XHP-{n} (бібліотека)", "kind": "model"},
                          {"path": N.PDF_HARNESS, "label": f"Джгути {N.REV}: роз’єми й нарізка", "kind": "document"},
                          {"path": N.XLSX, "label": f"Закупівля: Excel {N.REV}", "kind": "purchase"}],
            "purchaseId": REFS[ref][1], "source": f"04_3D_Assembly_STEP/parts_STEP/{name}.step", "geometry": [g],
            "role": "part", "cover": False, "isGlass": False})
    d["stats"]["placedParts"] = sum(1 for i in d["items"] if i["role"] == "part")
    d["stats"]["viewerElements"] = len(d["items"])
    d["stats"]["triangles"] += tris
    d["nativeAssembly"]["components"] = d["nativeAssembly"]["fixed"] = len(d["items"])
    pv.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"viewer: +{len(placed)} plugs, {tris} triangles")

    # 6. procurement + START_HERE + SHA256SUMS
    F.main(viewer_items=True)


if __name__ == "__main__":
    main()
