#!/usr/bin/env python3
"""Generate KdSwx job files for the editable SOLIDWORKS design package (RevO).

Output folder on the PC: <RevO package>/13_КД_SOLIDWORKS_RevO
  00_Моделі            copies of the RevO parts (part numbers, descriptions, a Z-up 3D view written into the copies)
  01_Друковані_деталі  drawings of the printed parts
  02_Друкована_плата   drawing of the carrier PCB
  03_Вузли             unit assemblies (SLDASM) and their drawings
  04_Загальна_збірка   top assembly, general arrangement drawing, protective glass
  05_Розрізи           sections of the whole product
  PDF                  PDF copies of every drawing

Usage: build_jobs.py <revo package dir> <jobs out dir (Windows temp, via /mnt/c)> --created "<name>"
"""
import argparse, csv, json, os, re
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("pkg")
ap.add_argument("out")
ap.add_argument("--created", default="Конструктор без освіти")
ap.add_argument("--date", default="02.12.2026")
ap.add_argument("--only", default="", help="comma list of job names to write")
A = ap.parse_args()

PKG = Path(A.pkg)
OUT = Path(A.out)
OUT.mkdir(parents=True, exist_ok=True)
WROOT = "C:\\Users\\Admin\\Documents\\loko_3.0\\bms_tester_heater\\JK_BMS_Complete_RevO_20261201"
K = WROOT + "\\13_КД_SOLIDWORKS_RevO"
MOD = K + "\\00_Моделі"
SF = "C:\\ProgramData\\SolidWorks\\SOLIDWORKS 2022\\lang\\english\\sheetformat"
BOMT = "C:\\Program Files\\SOLIDWORKS Corp\\SOLIDWORKS\\lang\\english\\bom-standard.sldbomtbt"
PRODUCT = "Підігрів акумулятора з JK BMS"

viewer = json.load(open(PKG / "00_Viewer/viewer_data.json"))
VI = {x["id"]: x for x in viewer["items"]}
cat = {r["name"]: r for r in csv.DictReader(open(PKG / "05_SOLIDWORKS/Native_models_catalogue_RevO.csv", encoding="utf-8-sig"))}
plan = json.load(open(Path(__file__).with_name("revo_plan.json")))
FILES = sorted({Path(c["filePath"].replace("\\", "/")).stem for c in plan["components"]})

# ---------------------------------------------------------------- part metadata
def lcp(a, b):
    n = 0
    for x, y in zip(a, b):
        if x != y: break
        n += 1
    return n

def vid_for(stem):
    if stem.startswith("WIRE_"):
        key = stem[5:].rsplit("_Rev", 1)[0]
        return [i for i in VI if i.startswith(key + "-")]
    key = re.sub(r"^(P\d+|N|J)_", "", stem)
    best = max(VI, key=lambda i: lcp(i, key))
    assert lcp(best, key) >= 8, (stem, best)
    return [best]

def bounds(ids):
    bs = [VI[i]["bounds"] for i in ids]
    return [min(b[k] for b in bs) for k in range(3)] + [max(b[k + 3] for b in bs) for k in range(3)]

def clean(name):
    name = re.sub(r"\s*(/\s*\d+|#\d+|/\s*screw|/\s*M2p5x6)$", "", name).strip()
    name = name.replace("Конденсатор100", "Конденсатор 100")
    return name

PRINTED = {
    "N_01_Upper_case_RevO": ("JKBH-100-001", "Корпус верхній", "PETG (допускається ASA)",
                             "лицьовою поверхнею (вікно дисплея) на стіл, підтримки не потрібні"),
    "N_02_Lower_cover_RevO": ("JKBH-100-002", "Кришка нижня", "PETG (допускається ASA)",
                              "зовнішньою площиною на стіл, підтримки не потрібні"),
    "P08_09_Button_cradle_RevD": ("JKBH-100-003", "Опора модуля кнопок", "PETG", "найбільшою плоскою гранню на стіл"),
    "N_32_ESP32_retainer_RevM": ("JKBH-100-004", "Утримувач ESP32 U-подібний", "PETG", "плоскою гранню на стіл"),
}
OVERRIDE = {
    "P49_30_Protective_glass_52x36x2_RevI_RevI": ("JKBH-010-001", "Скло захисне 52×36×2", "Скло листове 2 мм"),
    "N_03_Carrier_RevF": ("JKBH-200-001", "Плата друкована RevF 70×54", "FR-4, 1,6 мм, 2 шари"),
    "P13_12_Cable_1_D5_RevI": ("Кабель Ø5", "Кабель зовнішній Ø5 мм (вхід АКБ+)", ""),
    "P14_12_Cable_2_D5_RevI": ("Кабель Ø5", "Кабель зовнішній Ø5 мм (вхід АКБ−)", ""),
    "P15_12_Cable_3_D5_RevI": ("Кабель Ø5", "Кабель зовнішній Ø5 мм (зонд TS1)", ""),
    "P06_06_TFT_active_area_RevI_RevI": ("GMT020-02-7P", "Активна область TFT (довідково, частина дисплея)", ""),
    "P19_14_XT60E_M_male_contacts_RevI_RevI": ("XT60E-M", "Контакти XT60E-M (частина роз'єму)", ""),
}
WIRE_PN = {"H01": 1, "H02": 2, "H03": 3, "H04": 4, "H05": 5, "H06": 6, "H07": 7, "H08": 8, "H09": 9,
           "EXT01": 11, "EXT02": 12, "EXT03": 13}

META = {}
for st in FILES:
    ids = vid_for(st)
    b = bounds(ids)
    if st in PRINTED:
        pn, desc, mat, _ = PRINTED[st]
    elif st in OVERRIDE:
        pn, desc, mat = OVERRIDE[st]
    elif st.startswith("WIRE_"):
        h = st[5:].split("_")[0]
        pn = "JKBH-300-%03d" % WIRE_PN[h]
        desc = "Джгут " + st[5:].rsplit("_Rev", 1)[0].replace("_", " ", 1).replace("_", " ")
        mat = ""
    else:
        v = VI[ids[0]]
        pn, desc, mat = v.get("mpn") or "", clean(v["name"]), ""
    weight = ""
    if st in PRINTED:
        r = cat.get(st)
        if r and r.get("expected_volume_mm3"):
            weight = "≈ %s г" % (("%.1f" % (float(r["expected_volume_mm3"]) / 1000 * 1.27)).replace(".", ","))
    pn = re.sub(r"\s*/\s*", ", ", pn)   # SOLIDWORKS refuses "/" in a BOM part number
    META[st] = dict(ids=ids, b=b, pn=pn, desc=desc, mat=mat, weight=weight)

GLASS_SPACER_STEP = WROOT + "\\11_КД_ISO_RevO\\01_Друковані_деталі\\STEP\\JKBH-100-005_Glass_spacer_52x36x1_RevI.step"
GS = "JKBH-100-005_Glass_spacer_52x36x1_RevI"
META[GS] = dict(ids=[], b=[-26, -18, 0, 26, 18, 1], pn="JKBH-100-005", desc="Рамка скла 1 мм",
                mat="TPU 95A", weight="")

# ---------------------------------------------------------------- units
def off(st, ref_st):
    """translation that moves file `ref_st` onto the place of `st` (identical parts, same orientation)"""
    a, r = META[st]["b"], META[ref_st]["b"]
    return [round(a[k] - r[k], 3) for k in range(3)]

def P(st, o=(0, 0, 0)):
    return (st, list(o))

def same(ref, others):
    return [P(ref)] + [P(ref, off(o, ref)) for o in others]

N37 = [c for c in plan["components"] if "N_37_" in c["filePath"]]
N38 = [c for c in plan["components"] if "N_38_" in c["filePath"]]
WIRES = [s for s in FILES if s.startswith("WIRE_")]

UNITS = [
    dict(no="JKBH-110-000", file="JKBH-110-000_Вузол_дисплея", title="Вузол дисплея",
         comps=[P("P05_05_TFT_GMT02002_58x28_RevI_RevI_PinRow2p8"), P("P06_06_TFT_active_area_RevI_RevI"),
                P("P49_30_Protective_glass_52x36x2_RevI_RevI")]
               + same("P50_31_TFT_M2x5_1_RevI_RevI", ["P51_31_TFT_M2x5_2_RevI_RevI", "P52_31_TFT_M2x5_3_RevI_RevI",
                                                      "P53_31_TFT_M2x5_4_RevI_RevI"]),
         secA=("y", 22.5), secB=("x", 38),
         notes=["Дисплей кріпиться до корпусу JKBH-100-001 чотирма гвинтами M2×5 DIN 7985 зсередини;",
                "скло JKBH-010-001 вкладається у вікно корпусу до встановлення дисплея."]),
    dict(no="JKBH-120-000", file="JKBH-120-000_Вузол_кнопок", title="Вузол кнопок",
         comps=[P("P07_07_Tact_3bit_35x14"), P("P08_09_Button_cradle_RevD")]
               + same("P35_20_Button_screw_M2_1", ["P36_20_Button_screw_M2_2"]),
         secA=("y", 53.5), secB=("x", 20),
         notes=["Модуль кнопок кладеться в опору JKBH-100-003, опора кріпиться до корпусу",
                "двома саморізами PA2×6; кнопки мають виходити в отвори корпусу без затискання."]),
    dict(no="JKBH-130-000", file="JKBH-130-000_Вузол_реле", title="Вузол реле",
         comps=[P("N_10_Relay_FC65_RevO")] + [P("N_38_Relay_M3x6_1_RevO", (c["xMm"], c["yMm"], c["zMm"])) for c in N38],
         secA=("y", 32.5), secB=("x", 79.6),
         notes=["Модуль реле кріпиться до бобишок корпусу JKBH-100-001 чотирма гвинтами M3×6 DIN 912;",
                "різьба нарізається гвинтом у пілотних отворах Ø2,5, затягувати без зусилля."]),
    dict(no="JKBH-140-000", file="JKBH-140-000_Вузол_живлення", title="Вузол живлення і силових роз'ємів",
         comps=[P(s) for s in ["N_22_TPS54560_RevK", "P16_13_KLS5-254-2_Holder_RevI", "P17_13a_Hollyland_Fuse_5x20_RevI",
                               "P18_14_XT60E_M_Inside_RevI_RevI", "P19_14_XT60E_M_male_contacts_RevI_RevI",
                               "P20_15_XT60_M2p5x6_24.75_RevI_RevI", "P21_15_XT60_M2p5x6_4.25_RevI_RevI",
                               "P44_25_RT1_MF72_5D13_5ohm_5A", "P45_26_SP58_heatshrink_reference_RevI",
                               "P46_27_SPGND_heatshrink_reference_RevI"]],
         secA=("y", 35), secB=None,
         notes=["Положення складових — у монтажних координатах корпусу JKBH-100-001.",
                "TPS54560 встановлюється в кишеню корпусу на герметик; NTC RT1 і вузли SP_58V/SP_GND",
                "ізолюються термоусадкою; XT60E-M кріпиться двома гвинтами M2,5×6 ззовні."]),
    dict(no="JKBH-150-000", file="JKBH-150-000_Кабельні_вводи", title="Кабельні вводи",
         comps=[P(s) for s in ["P10_11_PG7_1_Standard12p5_RevJ", "P11_11_PG7_2_Standard12p5_RevJ",
                               "P12_11_PG7_3_Standard12p5_RevJ", "P13_12_Cable_1_D5_RevI",
                               "P14_12_Cable_2_D5_RevI", "P15_12_Cable_3_D5_RevI"]],
         secA=("y", 29), secB=None,
         notes=["Гермовводи PG7 у отворах Ø12,5 торців корпусу; гайку затягувати до обтиску кабелю Ø5 мм."]),
    dict(no="JKBH-200-000", file="JKBH-200-000_Плата-носій_у_зборі", title="Плата-носій у зборі",
         comps=[P(s) for s in ["N_03_Carrier_RevF", "N_03a_Carrier_RevF_sockets_J1_J2", "N_03b_Carrier_RevF_XH_J3_J7",
                               "N_04_WeAct_envelope_RevM", "N_32_ESP32_retainer_RevM"]]
               + same("J_33_Upper_retainer_M2x5_3_RevJ_RevJ_FinalFit", ["J_33_Upper_retainer_M2x5_4_RevJ_RevJ_FinalFit"])
               + [P(s) for s in ["N_21_J3_Mating_XHP_2_RevO", "N_21_J4_Mating_XHP_8_RevO", "N_21_J5_Mating_XHP_3_RevO",
                                 "N_21_J6_Mating_XHP_3_RevO", "N_21_J7_Mating_XHP_4_RevO"]],
         secA=("y", 19.5), secB=("x", 57.5),
         notes=["Роз'єми JST XH J3–J7 паяються на нижній бік плати; вилки XHP показано вставленими.",
                "Модуль WeAct ESP32-C5-A — у гнізда J1/J2, притискається утримувачем JKBH-100-004",
                "(2 гвинти M2×5 DIN 912 у корпус)."]),
    dict(no="JKBH-300-000", file="JKBH-300-000_Джгути_і_датчики", title="Джгути та зовнішні датчики",
         comps=[P(s) for s in WIRES] + [P(s) for s in ["P42_23_TS1_DS18B20_probe_RevI", "P43_24_SK1_KSD9700_NC_external_RevI",
                                                       "P47_28_CS1_100nF_near_probe_RevI", "P22_16_XT90_pair_Detailed_RevH"]],
         secA=None, secB=None,
         notes=["Траси дротів — у монтажних координатах виробу; довжини, перерізи й кінцівки —",
                "документ JKBH-300-000-WH (пакет 11_КД_ISO_RevO) і таблиця нарізки дротів."]),
]
for u in UNITS:
    bb = []
    for st, o in u["comps"]:
        b = META[st]["b"]
        bb.append([b[k] + o[k % 3] for k in range(6)])
    u["b"] = [min(x[k] for x in bb) for k in range(3)] + [max(x[k] for x in bb) for k in range(3, 6)]
    u["rows"] = len({st for st, _ in u["comps"]})

GA = dict(no="JKBH-000-000", file="JKBH-000-000_Загальна_збірка", title=PRODUCT,
          comps=[P("N_01_Upper_case_RevO"), P("N_02_Lower_cover_RevO")]
                + [("U:" + u["file"], [0, 0, 0]) for u in UNITS]
                + [P("N_37_Lower_cover_M2p5x8_1_RevM", (c["xMm"], c["yMm"], c["zMm"])) for c in N37])
allb = [META[s]["b"] for s in META if s != GS]
GA["b"] = [min(b[k] for b in allb) for k in range(3)] + [max(b[k] for b in allb) for k in range(3, 6)]
GA["rows"] = 2 + len(UNITS) + 1

# ---------------------------------------------------------------- layout
SHEETS = {  # paper, sheet format, W, H, title block rect (x0, y0, x1, y1)
    "A3": ("swDwgPaperA3size", "a3 - iso.slddrt", 420, 297, (227, 9, 406, 66)),
    "A2": ("swDwgPaperA2size", "a2 - iso.slddrt", 594, 420, (401, 9, 580, 66)),
    "A1": ("swDwgPaperA1size", "a1 - iso.slddrt", 841, 594, (648, 9, 827, 66)),
}
SCALES = [(5, 1), (2, 1), (1, 1), (1, 2), (1, 5), (1, 10)]
G = 28          # gap between views (dimensions + section arrows + labels)
LBL = 9         # label height under section views
ROWH = 8.5      # BOM row height (mm), header included as one row
BOMW = 190


def fmt(x):
    return ("%.2f" % x).rstrip("0").rstrip(".")


def iso_size(W, D, H, s):
    return (W + D) * 0.82 * s, ((W + D) * 0.42 + H * 0.82) * s


def overlap(r1, r2):
    return not (r1[2] <= r2[0] or r2[2] <= r1[0] or r1[3] <= r2[1] or r2[3] <= r1[1])


DEBUG = os.environ.get("KD_DEBUG")


def layout(b, secA, secB, bom_rows=0, notes=(), sheets=("A3", "A2", "A1"), scales=SCALES, under=False):
    W, D, H = b[3] - b[0], b[4] - b[1], b[5] - b[2]
    for sh in sheets:
        paper, fmtname, SW, SH, TB = SHEETS[sh]
        xl, xr, yb, yt = 26, SW - 16, 12, SH - 12
        for sn, sd in scales:
            s = sn / sd
            w, d, h = W * s, D * s, H * s
            x0, top = xl + 14, yt - 16
            pos = {}
            pos["F"] = (x0 + w / 2, top - h / 2, w, h)
            pos["S"] = (x0 + w + G + d / 2, top - h / 2, d, h)
            pos["P"] = (x0 + w / 2, top - h - G - d / 2, w, d)
            ybot = top - h - G - d
            if secA:
                pos["A"] = (x0 + w / 2, ybot - G - h / 2, w, h)
                ybot = ybot - G - h
            rects = {k: (cx - ww / 2, cy - hh / 2 - (LBL if k in "AB" else 0), cx + ww / 2, cy + hh / 2) for k, (cx, cy, ww, hh) in pos.items()}
            # B-B in row 1 if room, else in the right column
            colx = x0 + max(w + G + d, w) + G
            stack = []
            if under:
                stack.append(("U", w, d + LBL, 1))
            if secB:
                bx = x0 + w + G + d + G + d / 2
                if bx + d / 2 <= xr:
                    pos["B"] = (bx, top - h / 2, d, h)
                    rects["B"] = (bx - d / 2, top - h - LBL, bx + d / 2, top)
                    colx = max(colx, bx + d / 2 + G) if False else colx
                else:
                    stack.append(("B", d, h + LBL, 1))
            # right column: under row 1, right of the left column
            cx0 = x0 + w + G
            cyt = top - h - G
            bomh = (bom_rows + 1) * ROWH if bom_rows else 0
            noteh = len(notes) * 3.9 + (4 if notes else 0)
            nlen = max([len(n) for n in notes] + [0]) * 1.7
            ok = True
            # iso scale: largest standard scale <= s that fits the column width
            iso = None
            colw = xr - cx0
            for isn, isd in SCALES:
                si = isn / isd
                if si > s + 1e-9: continue
                iw, ih = iso_size(W, D, H, si)
                if iw <= colw:
                    iso = (si, isn, isd, iw, ih); break
            if not iso: ok = False; continue
            y = cyt
            for name, ww, hh, _ in stack:
                if ww > colw: ok = False
                rects[name] = (cx0, y - hh, cx0 + ww, y)
                pos[name] = (cx0 + ww / 2, y - (hh - LBL) / 2, ww, hh - LBL)
                y -= hh + G * 0.6
            si, isn, isd, iw, ih = iso
            rects["I"] = (cx0 + (colw - iw) / 2, y - ih, cx0 + (colw + iw) / 2, y)
            pos["I"] = (cx0 + colw / 2, y - ih / 2, iw, ih)
            y -= ih + 6
            # BOM above the title block, notes bottom left (or right column if no room)
            if bom_rows:
                rects["BOM"] = (xr - BOMW, TB[3] + 3, xr, TB[3] + 3 + bomh)
            rects["TB"] = TB
            nrect = (xl + 2, yb + 2, xl + 2 + nlen, yb + 2 + noteh) if notes else None
            if nrect:
                rects["N"] = nrect
            # checks: inside the frame and no overlaps
            why = []
            for k, r in rects.items():
                if k != "TB" and (r[0] < xl - 1 or r[2] > xr + 1 or r[1] < yb - 1 or r[3] > yt + 1):
                    ok = False; why.append("out " + k)
            ks = list(rects)
            for i in range(len(ks)):
                for j in range(i + 1, len(ks)):
                    if overlap(rects[ks[i]], rects[ks[j]]):
                        ok = False; why.append(ks[i] + "x" + ks[j])
            if DEBUG: print(sh, sn, sd, ok, why, {k: [round(v) for v in r] for k, r in rects.items()})
            if ok and W * s < 60 and sh != sheets[-1]:
                ok = False   # too small on this sheet: try a bigger sheet
            if ok:
                return dict(sheet=sh, paper=paper, fmt=fmtname, SW=SW, SH=SH, s=(sn, sd), iso=(isn, isd), pos=pos, rects=rects, W=W, D=D, H=H)
    raise SystemExit("no layout fits for %s" % (b,))


# ---------------------------------------------------------------- job writing
JOBS = {}
DEBUG = os.environ.get("KD_DEBUG")


def job(name, lines):
    if A.only and name not in A.only.split(","):
        return
    JOBS[name] = lines


def tb_props(lines, no, rev="O", sheet_w=420):
    # the NAME cell of the ISO title block is ~19.5 mm wide; its centre lies 158.6 mm left of the block's right edge
    x = sheet_w - 14 - 158.6
    lines += [f"prop\tDrawnBy\t{A.created}", f"prop\tDrawnDate\t{A.date}", f"prop\tRevision\t{rev}",
              f"tbfont\tDrawnBy\t1.8\t0.7\t{fmt(x)}\t43"]


def wrap(notes, n=100):
    out = []
    for t in notes:
        ind = "    " if re.match(r"^\d+\. ", t) else ""
        while len(t) > n:
            k = t.rfind(" ", 0, n)
            out.append(t[:k]); t = ind + t[k + 1:]
        out.append(t)
    return out


def drawing(lines, model_path, b, secA, secB, out_drw, out_pdf, no, notes, bom_rows=0, paren=False,
            sheets=("A3", "A2", "A1"), scales=SCALES, balloons=False, featdims=False, under=False):
    notes = wrap(notes)
    L = layout(b, secA, secB, bom_rows, notes, sheets, scales, under)
    bb = " ".join(fmt(v) for v in b)
    p = L["pos"]
    sn, sd = L["s"]
    lines += [f"open\t{model_path}",
              f"newdrw\t{SF}\\{L['fmt']}\t{L['paper']}\t{sn}\t{sd}",
              f"view\tF\t*Bottom\t{fmt(p['F'][0])}\t{fmt(p['F'][1])}\t{sn}\t{sd}\tsheetscale",
              f"proj\tP\tF\t{fmt(p['P'][0])}\t{fmt(p['P'][1])}",
              f"proj\tS\tF\t{fmt(p['S'][0])}\t{fmt(p['S'][1])}",
              f"view\tI\tISO_Z\t{fmt(p['I'][0])}\t{fmt(p['I'][1])}\t{L['iso'][0]}\t{L['iso'][1]}",
              "display\tI\tshadededges"]
    if secA:
        lines.append(f"try\tmsection\tA\tS\t{secA[0]}\t{fmt(secA[1])}\t{bb}\tA\t{fmt(p['A'][0])}\t{fmt(p['A'][1])}\tfree")
    if secB:
        free = "" if p["B"][1] == p["F"][1] else "\tfree"
        lines.append(f"try\tmsection\tB\tF\t{secB[0]}\t{fmt(secB[1])}\t{bb}\tB\t{fmt(p['B'][0])}\t{fmt(p['B'][1])}{free}")
    if under:
        u = p["U"]
        lines += [f"view\tU\t*Back\t{fmt(u[0])}\t{fmt(u[1])}",
                  f"note\t{fmt(u[0] - 12)}\t{fmt(u[1] - u[3] / 2 - 3)}\t3.5\tВигляд знизу"]
    pr = "\tparen" if paren else ""
    lines += [f"try\toverall\tF\thv{pr}", f"try\toverall\tP\tv{pr}", f"try\toverall\tS\th{pr}"]
    if featdims:
        pmode = "circles" if "Lower_cover" in model_path else "all"   # the cover lip gives dozens of edges
        lines += [f"try\tautoordsel\tP\t{pmode}", "try\tdeldia\tP", "try\tfeatdims\tP\t-\tabove\t0\tdia"]
        if under:
            lines += ["try\tautoordsel\tU\tcircles", "try\tdeldia\tU", "try\tfeatdims\tU\t-\tabove\t0\tdia"]
    if bom_rows:
        r = L["rects"]["BOM"]
        lines.append(f"bomt\tF\t{fmt(r[2])}\t{fmt(r[1])}\t{BOMT}\tПоз.|Позначення|Найменування|К-сть")
    if balloons:
        lines.append("try\tballoons\tI")
    if notes:
        r = L["rects"]["N"]
        lines.append(f"note\t{fmt(r[0])}\t{fmt(r[3])}\t2.5\t" + "\\n".join(notes))
    tb_props(lines, no, sheet_w=L["SW"])
    lines += [f"save\t{out_drw}", f"pdf\t{out_pdf}", "closeall", "mem"]
    return L


LOG = []

# 01: part numbers, descriptions and a Z-up 3D view in every model copy
lines = ["mem", f"importstep\t{GLASS_SPACER_STEP}\t{MOD}\\{GS}.SLDPRT"]
for st in list(PRINTED) + [GS, "P49_30_Protective_glass_52x36x2_RevI_RevI", "N_03_Carrier_RevF"]:
    m = META[st]
    lines += [f"open\t{MOD}\\{st}.SLDPRT", "zview\tISO_Z\t-35\t30",
              f"mprop\tPartNo\t{m['pn']}", f"mprop\tDescription\t{m['desc']}", f"altname\t{m['pn']}"]
    if m["mat"]: lines.append(f"mprop\tMaterial\t{m['mat']}")
    if m["weight"]: lines.append(f"mprop\tWeight\t{m['weight']}")
    lines += ["savemodelinplace", "closemodel"]
lines.append("mem")
job("01_models", lines)
job("01b_spacer", [f"open\t{MOD}\\{GS}.SLDPRT", f"mprop\tDescription\t{META[GS]['desc']}", "savemodelinplace", "closemodel"])

# 02: unit assemblies (one job each) and the top assembly
for u in UNITS:
    lines = ["mem", "newasm"]
    for st, o in u["comps"]:
        m = META[st]
        lines.append(f"add\t{MOD}\\{st}.SLDPRT\t{fmt(o[0])}\t{fmt(o[1])}\t{fmt(o[2])}\t{m['pn']}\t{m['desc']}\t{m['mat']}\t{m['weight']}")
    lines += ["fixall", f"mprop\tDescription\t{u['title']}", f"mprop\tPartNo\t{u['no']}", f"altname\t{u['no']}",
              "zview\tISO_Z\t-35\t30", f"savemodel\t{K}\\03_Вузли\\{u['file']}.SLDASM", "closeall", "mem"]
    job("02_" + u["no"][5:8], lines)
lines = ["mem", "newasm"]
for st, o in GA["comps"]:
    if st.startswith("U:"):
        u = next(x for x in UNITS if x["file"] == st[2:])
        lines.append(f"add\t{K}\\03_Вузли\\{st[2:]}.SLDASM\t{fmt(o[0])}\t{fmt(o[1])}\t{fmt(o[2])}\t{u['no']}\t{u['title']}")
    else:
        m = META[st]
        lines.append(f"add\t{MOD}\\{st}.SLDPRT\t{fmt(o[0])}\t{fmt(o[1])}\t{fmt(o[2])}\t{m['pn']}\t{m['desc']}\t{m['mat']}\t{m['weight']}")
lines += ["fixall", f"mprop\tDescription\t{GA['title']}", f"mprop\tPartNo\t{GA['no']}", f"altname\t{GA['no']}",
          "zview\tISO_Z\t-35\t30", f"savemodel\t{K}\\04_Загальна_збірка\\{GA['file']}.SLDASM", "closeall", "mem"]
job("02_ga", lines)

# 03: printed parts
PRINT_NOTES = {
    "N_01_Upper_case_RevO": ["Паз і засувки під плату-носій JKBH-200-000; 4 бобишки Ø6 під реле з пілотними отворами Ø2,5",
                             "під гвинти M3×6; 3 отвори Ø12,5 під PG7, вікна USB і дисплея, отвори кнопок, кишеня DC/DC."],
    "N_02_Lower_cover_RevO": ["6 отворів під гвинти M2,5×8 у бобишки корпусу JKBH-100-001; губа по периметру."],
    "P08_09_Button_cradle_RevD": ["Тримає модуль кнопок SW1–SW3 (35×14 мм) під отворами корпусу; 2 саморізи PA2×6."],
    "N_32_ESP32_retainer_RevM": ["Притискає модуль WeAct ESP32-C5-A у гніздах J1/J2; 2 гвинти M2×5 DIN 912 у корпус."],
}
SEC_PRINTED = {
    "N_01_Upper_case_RevO": (("y", 35), ("x", 40)),
    "N_02_Lower_cover_RevO": (("y", 35), ("x", 78)),
    "P08_09_Button_cradle_RevD": (("y", 53.5), ("x", 34)),
    "N_32_ESP32_retainer_RevM": (("y", 60), ("x", 56.8)),
}
lines = ["mem"]
for st, (no, title, mat, orient) in PRINTED.items():
    m = META[st]
    notes = ["Технічні вимоги",
             f"1. Матеріал: {mat}. Друк FDM за вимогами JKBH-100-000-SPEC (пакет 11_КД_ISO_RevO).",
             f"2. Орієнтація друку: {orient}.",
             "3. Розміри, не вказані на кресленні, — за 3D-моделлю (ISO 16792); граничні відхилення ISO 2768-m.",
             "4. " + PRINT_NOTES[st][0]] + ["    " + x for x in PRINT_NOTES[st][1:]]
    sa, sb = SEC_PRINTED[st]
    L = drawing(lines, f"{MOD}\\{st}.SLDPRT", m["b"], sa, sb, f"{K}\\01_Друковані_деталі\\{no}.SLDDRW",
                f"{K}\\PDF\\{no} {title}.pdf", no, notes, featdims=True, under=st in ("N_01_Upper_case_RevO", "N_02_Lower_cover_RevO"),
                scales=[(5, 1), (2, 1), (1, 1)])
    LOG.append((no, title, L["sheet"], L["s"], "01_Друковані_деталі"))
m = META[GS]
notes = ["Технічні вимоги", "1. Матеріал: TPU 95A. Друк плоско на стіл, без підтримок.",
         "2. Прокладка між склом JKBH-010-001 і корпусом; ставиться лише за потреби вирівняти скло.",
         "3. Розміри, не вказані на кресленні, — за 3D-моделлю (ISO 16792); граничні відхилення ISO 2768-m."]
L = drawing(lines, f"{MOD}\\{GS}.SLDPRT", m["b"], ("y", 0), None, f"{K}\\01_Друковані_деталі\\JKBH-100-005.SLDDRW",
            f"{K}\\PDF\\JKBH-100-005 Рамка захисного скла 1 мм.pdf", "JKBH-100-005", notes, featdims=True)
LOG.append(("JKBH-100-005", "Рамка скла 1 мм (опційна)", L["sheet"], L["s"], "01_Друковані_деталі"))
job("03_printed", lines)

# 04: PCB and glass
lines = ["mem"]
m = META["N_03_Carrier_RevF"]
notes = ["Технічні вимоги",
         "1. FR-4, 2 шари, товщина 1,6 мм, мідь 35 мкм, маска, маркування з обох боків, металізація отворів.",
         "2. Виготовлення — за Gerber-файлами JK_BMS_Carrier_RevF (06_KiCad_Gerber); креслення довідкове.",
         "3. Приймання плат — IPC-A-600, клас 2; монтаж — IPC-A-610, клас 2.",
         "4. Роз'єми JST XH J3–J7 паяються на нижній бік плати."]
L = drawing(lines, f"{MOD}\\N_03_Carrier_RevF.SLDPRT", m["b"], ("y", 19.5), None, f"{K}\\02_Друкована_плата\\JKBH-200-001.SLDDRW",
            f"{K}\\PDF\\JKBH-200-001 Плата друкована RevF.pdf", "JKBH-200-001", notes)
LOG.append(("JKBH-200-001", "Плата друкована RevF 70×54", L["sheet"], L["s"], "02_Друкована_плата"))
m = META["P49_30_Protective_glass_52x36x2_RevI_RevI"]
notes = ["Технічні вимоги", "1. Матеріал: скло прозоре листове 2 мм. Різка за розміром, гострі кромки притупити.",
         "2. Граничні відхилення ISO 2768-m. Встановлюється у вікно дисплея корпусу JKBH-100-001."]
L = drawing(lines, f"{MOD}\\P49_30_Protective_glass_52x36x2_RevI_RevI.SLDPRT", m["b"], None, None,
            f"{K}\\04_Загальна_збірка\\JKBH-010-001.SLDDRW", f"{K}\\PDF\\JKBH-010-001 Скло захисне.pdf", "JKBH-010-001", notes)
LOG.append(("JKBH-010-001", "Скло захисне 52×36×2", L["sheet"], L["s"], "04_Загальна_збірка"))
job("04_pcb_glass", lines)

# 05: unit drawings (one job each)
for u in UNITS:
    lines = ["mem"]
    notes = ["Технічні вимоги", "1. Склад вузла — таблиця на кресленні; складові в монтажних координатах виробу.",
             "2. Розміри довідкові. " + u["notes"][0]] + ["    " + x for x in u["notes"][1:]]
    L = drawing(lines, f"{K}\\03_Вузли\\{u['file']}.SLDASM", u["b"], u["secA"], u["secB"],
                f"{K}\\03_Вузли\\{u['no']}.SLDDRW", f"{K}\\PDF\\{u['no']} {u['title']}.pdf", u["no"], notes,
                bom_rows=u["rows"], paren=True, balloons=True)
    LOG.append((u["no"], u["title"], L["sheet"], L["s"], "03_Вузли"))
    job("05_" + u["no"][5:8], lines)

# 06: general arrangement
lines = ["mem"]
notes = ["Технічні вимоги",
         "1. Склад виробу — таблиця на кресленні; вузли — креслення в папці 03_Вузли.",
         "2. Розміри довідкові; на видах показано зовнішні кабелі, зонд DS18B20, термозахист і XT90.",
         "3. Нижня кришка JKBH-100-002 — 6 гвинтів M2,5×8 ISO 4762, затягувати без зусилля.",
         "4. Розрізи всього виробу — креслення JKBH-000-000-SEC (папка 05_Розрізи).",
         "5. Порядок складання — JKBH-000-000-AI; електричні з'єднання — JKBH-000-000-SCH."]
L = drawing(lines, f"{K}\\04_Загальна_збірка\\{GA['file']}.SLDASM", GA["b"], ("y", 19.5), ("x", 40),
            f"{K}\\04_Загальна_збірка\\JKBH-000-000.SLDDRW", f"{K}\\PDF\\JKBH-000-000 Загальний вид.pdf", "JKBH-000-000",
            notes, bom_rows=GA["rows"], paren=True, balloons=True, sheets=("A1",), scales=[(1, 1), (1, 2)])
LOG.append(("JKBH-000-000", "Загальний вид — " + PRODUCT, L["sheet"], L["s"], "04_Загальна_збірка"))
job("06_ga", lines)

# 07: sections of the product (A1, 1:1)
b = GA["b"]
W, D, H = b[3] - b[0], b[4] - b[1], b[5] - b[2]
bb = " ".join(fmt(v) for v in b)
x0, top = 54, 594 - 40
Fx, Fy = x0 + W / 2, top - H / 2
Sx = x0 + W + G + D / 2
Px, Py = Fx, Fy - H / 2 - G - D / 2
lines = ["mem", f"open\t{K}\\04_Загальна_збірка\\{GA['file']}.SLDASM",
         f"newdrw\t{SF}\\a1 - iso.slddrt\tswDwgPaperA1size\t1\t1",
         f"view\tF\t*Bottom\t{fmt(Fx)}\t{fmt(Fy)}",
         f"proj\tP\tF\t{fmt(Px)}\t{fmt(Py)}",
         f"proj\tS\tF\t{fmt(Sx)}\t{fmt(Fy)}",
         # longitudinal sections from the end view, transverse from the front view, horizontal from the front view
         f"msection\tA\tS\ty\t19.5\t{bb}\tA\t{fmt(Fx)}\t{fmt(Py - D / 2 - G - H / 2)}\tfree",
         f"msection\tE\tS\ty\t55\t{bb}\tE\t{fmt(Fx)}\t{fmt(Py - D / 2 - 2 * G - 1.5 * H - LBL)}\tfree",
         f"msection\tB\tF\tx\t40\t{bb}\tB\t{fmt(Sx + D + G)}\t{fmt(Fy)}",
         f"msection\tC\tF\tx\t100\t{bb}\tC\t{fmt(Sx + 2 * D + 2 * G)}\t{fmt(Fy)}",
         f"msection\tD\tF\tz\t10\t{bb}\tD\t{fmt(Fx)}\t{fmt(Py - D / 2 - 3 * G - 2 * H - 2 * LBL - D / 2)}\tfree\tflip",
         "keepin\tD\t30\t75\t600\t560",
         f"view\tI\tISO_Z\t{fmt(841 - 16 - 110)}\t{fmt(Py - 120)}\t1\t2",
         "display\tI\tshadededges",
         "try\toverall\tF\thv\tparen", "try\toverall\tS\th\tparen"]
notes = ["Розрізи виробу (довідкове креслення до JKBH-000-000)",
         "A-A — поздовжній через дисплей, роз'єми J3/J4 з вилками XHP, TPS54560 і тримач запобіжника (Y = 19,5 мм);",
         "E-E — поздовжній через кнопки, утримувач ESP32, вилки J5/J7, реле і XT60E-M (Y = 55 мм);",
         "B-B — поперечний через дисплей, плату-носій і кнопки (X = 40 мм); C-C — поперечний через реле і DC/DC (X = 100 мм);",
         "D-D — горизонтальний на рівні плати-носія (Z = 10 мм). Розміри довідкові; координати — монтажні координати виробу."]
lines.append(f"note\t30\t{fmt(12 + len(notes) * 5.2 + 6)}\t3.5\t" + "\\n".join(notes))
tb_props(lines, "JKBH-000-000-SEC", sheet_w=841)
lines += [f"save\t{K}\\05_Розрізи\\JKBH-000-000-SEC.SLDDRW", f"pdf\t{K}\\PDF\\JKBH-000-000-SEC Розрізи виробу.pdf", "closeall", "mem"]
job("07_sections", lines)
LOG.append(("JKBH-000-000-SEC", "Розрізи виробу", "A1", (1, 1), "05_Розрізи"))

for name, lines in JOBS.items():
    (OUT / f"{name}.job").write_text("\n".join(lines) + "\n", encoding="utf-8")
json.dump(dict(log=LOG, units=[{k: u[k] for k in ("no", "file", "title", "rows")} for u in UNITS],
               meta={k: {kk: v[kk] for kk in ("pn", "desc", "mat", "weight")} for k, v in META.items()}),
          open(OUT / "index.json", "w"), ensure_ascii=False, indent=1)
for r in LOG:
    print(r)
print("jobs:", list(JOBS))
