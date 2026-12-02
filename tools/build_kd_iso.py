"""Design documentation set (ISO) for the RevO package: release/JK_BMS_Complete_RevO_20261201/11_КД_ISO_RevO.

Groups: 00 register, 01 printed parts, 02 printed circuit board, 03 general product, 04 software, 05 purchased items.
Drawings: ISO 128 / ISO 5456-2 first angle / ISO 5457 / ISO 7200 / ISO 129-1 (reference dimensions) / ISO 16792 (model
is the master). Parts lists: ISO 7573 table, sections as in ДСТУ ГОСТ 2.106. Software: ISO/IEC/IEEE 15289 description.
Run: <venv with cadquery, vtk, reportlab, pymupdf, openpyxl> tools/build_kd_iso.py [--out FOLDER] [--created "NAME"]
  --out      folder name inside the RevO package (default 11_КД_ISO_RevO)
  --created  the "Створив / Created by" field on every title block (default: the generator)
"""
import argparse
import csv
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

import cadquery as cq

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kd_iso_lib as K  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "release/JK_BMS_Complete_RevO_20261201"
_ap = argparse.ArgumentParser()
_ap.add_argument("--out", default="11_КД_ISO_RevO")
_ap.add_argument("--created", default="Claude (AI) за моделлю RevO")
ARGS = _ap.parse_args()
OUT = PKG / ARGS.out
PS = PKG / "04_3D_Assembly_STEP/parts_STEP"
LIB = PKG / "04_3D_Assembly_STEP/Component_Library"
PCB = PKG / "06_KiCad_Gerber/Carrier_RevF"
DATE = "2026-12-02"
G = {"00": "00_Перелік_документів", "01": "01_Друковані_деталі", "02": "02_Друкована_плата",
     "03": "03_Загальний_виріб", "04": "04_Програмне_забезпечення", "05": "05_Покупні_вироби"}
TB0 = dict(revision="O", date=DATE, lang="uk", owner="battery-heater-mission",
           status="Попередній: примірку не виконано", created=ARGS.created, approved="—")
REGISTER = []
PRODUCT = "Підігрів акумулятора з JK BMS"


def tb(number, title, doctype, **kw):
    d = dict(TB0, number=number, title=title, doctype=doctype)
    d.update(kw)
    return d


def reg(group, number, title, doctype, path, sheets="", standard="", note=""):
    REGISTER.append(dict(group=G[group], number=number, title=title, doctype=doctype,
                         file=str(Path(path).relative_to(OUT)) if str(path).startswith(str(OUT)) else "../" + str(Path(path).relative_to(PKG)),
                         sheets=sheets, standard=standard, note=note))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fmt(v, d=1):
    return f"{v:.{d}f}".replace(".", ",")


# ------------------------------------------------------------------ rendering (VTK, offscreen)
def render(shapes, out, eye=(-1.0, -1.4, 1.0), size=(900, 650), up=(0, 0, 1)):
    import vtk
    ren = vtk.vtkRenderer()
    ren.SetBackground(1, 1, 1)
    for shape, color in shapes:
        verts, tris = shape.tessellate(0.05, 0.3)
        pts = vtk.vtkPoints()
        for v in verts:
            pts.InsertNextPoint(*v.toTuple())
        cells = vtk.vtkCellArray()
        for t in tris:
            cells.InsertNextCell(3)
            for k in t:
                cells.InsertCellPoint(k)
        pd = vtk.vtkPolyData()
        pd.SetPoints(pts)
        pd.SetPolys(cells)
        nrm = vtk.vtkPolyDataNormals()
        nrm.SetInputData(pd)
        nrm.SetFeatureAngle(30)
        nrm.Update()
        m = vtk.vtkPolyDataMapper()
        m.SetInputData(nrm.GetOutput())
        a = vtk.vtkActor()
        a.SetMapper(m)
        a.GetProperty().SetColor(*color)
        a.GetProperty().SetAmbient(0.3)
        a.GetProperty().SetDiffuse(0.7)
        ren.AddActor(a)
        fe = vtk.vtkFeatureEdges()
        fe.SetInputData(nrm.GetOutput())
        fe.BoundaryEdgesOn()
        fe.FeatureEdgesOn()
        fe.SetFeatureAngle(35)
        fe.ManifoldEdgesOff()
        fe.NonManifoldEdgesOff()
        em = vtk.vtkPolyDataMapper()
        em.SetInputConnection(fe.GetOutputPort())
        em.ScalarVisibilityOff()
        ea = vtk.vtkActor()
        ea.SetMapper(em)
        ea.GetProperty().SetColor(0.15, 0.15, 0.15)
        ren.AddActor(ea)
    cam = ren.GetActiveCamera()
    ren.ResetCamera()
    fp = cam.GetFocalPoint()
    cam.SetPosition(fp[0] + eye[0] * 500, fp[1] + eye[1] * 500, fp[2] + eye[2] * 500)
    cam.SetViewUp(*up)
    ren.ResetCamera()
    cam.Zoom(1.3)
    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.SetMultiSamples(8)
    win.AddRenderer(ren)
    win.SetSize(*size)
    win.Render()
    g = vtk.vtkWindowToImageFilter()
    g.SetInput(win)
    g.Update()
    w = vtk.vtkPNGWriter()
    w.SetFileName(str(out))
    w.SetInputConnection(g.GetOutputPort())
    w.Write()
    return out


# ------------------------------------------------------------------ paginated table sheets
def table_pages(sh, cols, rows, title, x=25, top=282, bottom=52, size=2.6, first_page_note=None):
    """rows: tuples, or str for a section header row. Adds pages as needed."""
    i, page = 0, 0
    while i < len(rows) or page == 0:
        sh.new_page(title)
        page += 1
        y = top
        if first_page_note and page == 1:
            y = sh.wrap(x, y, first_page_note, 370, 3.0) - 2
        tw = sum(c[1] for c in cols)
        hdr_y = y
        y -= 6
        sh.rect(x, y, tw, 6, K.THIN, (0.9, 0.93, 0.95))
        cx = x
        for t, w, _ in cols:
            sh.text(cx + 1, y + 1.8, t, size, "UAB")
            cx += w
        while i < len(rows):
            r = rows[i]
            if isinstance(r, str):
                rh = 6.0
                if y - rh < bottom:
                    break
                y -= rh
                sh.rect(x, y, tw, rh, K.THIN, (0.97, 0.97, 0.97))
                sh.text(x + tw / 2, y + 1.8, r, size + 0.2, "UAB", "c")
            else:
                ls = [sh._fit_lines(str(v), w - 2, size) for (t, w, _), v in zip(cols, r)]
                rh = max(5.0, max(len(l) for l in ls) * size * 1.3 + 1.6)
                if y - rh < bottom:
                    break
                y -= rh
                sh.rect(x, y, tw, rh, K.THIN)
                cx = x
                for (t, w, al), lines in zip(cols, ls):
                    for k, ln in enumerate(lines):
                        yy = y + rh - 1.0 - size - k * size * 1.3
                        if al == "r":
                            sh.text(cx + w - 1, yy, ln, size, "UA", "r")
                        elif al == "c":
                            sh.text(cx + w / 2, yy, ln, size, "UA", "c")
                        else:
                            sh.text(cx + 1, yy, ln, size, "UA")
                    if cx > x:
                        sh.line(cx, y, cx, y + rh, K.THIN)
                    cx += w
            i += 1
        if i >= len(rows):
            break
    return page


def table_doc(path, tbd, cols, rows, title, note=None):
    """A3 multi-sheet table document (parts lists, registers), two passes for the sheet count."""
    n = 0
    for sheets in ("", None):
        sh = K.Sheet(path, K.A3, dict(tbd, sheets=sheets if sheets is not None else n))
        n = table_pages(sh, cols, rows, title, first_page_note=note)
        sh.save()
    return n


def text_doc(path, tbd, blocks, size=K.A4P):
    """Simple paginated text document on A4 portrait with the ISO 5457 frame and ISO 7200 block on every page.
    Two passes: the first counts the sheets for the title block's "k/N"."""
    n = _text_doc(path, dict(tbd, sheets=""), blocks, size)
    return _text_doc(path, dict(tbd, sheets=n), blocks, size)


def _text_doc(path, tbd, blocks, size):
    sh = K.Sheet(path, size, tbd)
    W = size[0]
    x, width, top, bottom = 25, W - 40, size[1] - 16, 52
    sh.new_page()
    y = top
    for b in blocks:
        kind = b[0]
        if kind == "h":
            if y - 10 < bottom:
                sh.new_page()
                y = top
            y -= 2
            sh.text(x, y - 4, b[1], 4.2, "UAB")
            y -= 9
        elif kind == "p":
            for para in b[1].split("\n"):
                need = 4.2 * (1 + len(para) // 95)
                if y - need < bottom:
                    sh.new_page()
                    y = top
                y = sh.wrap(x, y - 3, para, width, 3.0) - 0.8
        elif kind == "table":
            cols, rows = b[1], b[2]
            k = 0
            while k < len(rows):
                if y - 12 < bottom:
                    sh.new_page()
                    y = top
                yb, n = sh.table(x, y - 1, cols, rows[k:], 2.5, 5.0, max_y=bottom)
                k += max(n, 1)
                y = yb - 3
                if k < len(rows):
                    sh.new_page()
                    y = top
    pages = sh.page_no
    sh.save()
    return pages


def fix_sheet_count(path, pages):
    """Second pass: re-render is cheap, so callers pass sheets= to tb; this helper only reports."""
    return pages


# ====================================================================== 01 printed parts
PRINTED = [
    dict(no="JKBH-100-001", title="Корпус верхній", step=PS / "01_Upper_case_RevO.step", stl="01_Upper_case_RevO.stl",
         mat="PETG (допускається ASA)", qty="1", bottom=True,
         orient="лицьовою поверхнею (вікно дисплея) на стіл, підтримки не потрібні",
         feat=["Паз і засувки під плату-носій RevF (JKBH-200-000); розрив паза навпроти J4 для дротів TFT.",
               "4 бобишки Ø6 × 2,5 мм під реле (отвори модуля 44 × 28 мм), пілотні отвори Ø2,5 глибиною 5,5 мм "
               "під гвинти M3×6 ISO 4762 (різьба нарізається в пластику).",
               "Бобишки під 6 гвинтів кришки M2,5×8; дві середні (X = 78 мм) з конусом 45° для друку без підтримок.",
               "3 отвори Ø12,5 під гермовводи PG7, вікно USB, вікно дисплея й отвори кнопок; кишеня DC/DC 40,0 × 20,5 мм."]),
    dict(no="JKBH-100-002", title="Кришка нижня", step=PS / "02_Lower_cover_RevO.step", stl="02_Lower_cover_RevO.stl",
         mat="PETG (допускається ASA)", qty="1", bottom=True, orient="зовнішньою площиною на стіл, підтримки не потрібні",
         feat=["6 отворів під гвинти M2,5×8 (циліндрична головка) у бобишки корпусу JKBH-100-001.",
               "Губа по периметру з вирізами навколо середніх бобишок; під платою 7 мм вільного простору "
               "для бокових роз'ємів XH (6,1 мм)."]),
    dict(no="JKBH-100-003", title="Опора модуля кнопок", step=PS / "09_Button_cradle_RevD.step", stl="09_Button_cradle_RevD.stl",
         mat="PETG", qty="1", bottom=False, orient="найбільшою плоскою гранню на стіл",
         feat=["Тримає готовий модуль кнопок SW1–SW3 (35 × 14 мм) під отворами корпусу; 2 саморізи 2×6 DIN 9051."]),
    dict(no="JKBH-100-004", title="Утримувач ESP32 U-подібний", step=PS / "32_ESP32_retainer_RevM.step",
         stl="ESP32_retainer_RevM.stl", mat="PETG", qty="1", bottom=False, orient="плоскою гранню на стіл",
         feat=["Притискає модуль WeAct ESP32-C5-A у гніздах J1/J2; кріплення 2 гвинтами M2×5 ISO 4762 у корпус.",
               "Обрізаний на 1,5 мм з боку гнізд відносно RevL (RevM)."]),
    dict(no="JKBH-100-005", title="Рамка захисного скла 1 мм (опційна)", step=LIB / "Glass_spacer_52x36x1_RevI/Glass_spacer_52x36x1_RevI.step",
         stl="Glass_spacer_52x36x1_RevI.stl", mat="TPU 95A", qty="0 (за потреби 1)", bottom=False, orient="плоско на стіл",
         feat=["Прокладка 52 × 36 × 1 мм між склом JKBH-010-001 і корпусом; ставиться лише за потреби вирівняти скло."]),
]


def part_drawing(p, folder):
    s = cq.importers.importStep(str(p["step"])).val()
    b = s.BoundingBox()
    views = ["front", "top", "left"] + (["bottom"] if p.get("bottom") else [])
    P = {v: K.hlr(s, v) for v in views}
    ext = lambda v: (P[v]["box"][2] - P[v]["box"][0], P[v]["box"][3] - P[v]["box"][1])
    fw, fh = ext("front")
    tw, th = ext("top")
    lw, lh = ext("left")
    bh = ext("bottom")[1] if "bottom" in P else 0
    gap = 14
    nv = 3 if bh else 2
    scale = next((s for s in K.SCALES if (fw + lw) * s + gap <= 250 and (th + fh + bh) * s + (nv - 1) * gap + 5 * nv <= 214),
                 K.SCALES[-1])
    x0, ybase = 36, 62
    yT = ybase
    yF = yT + th * scale + gap
    sh = K.Sheet(folder / f"{p['no']}-DWG_{p['title'].replace(' ', '_')}.pdf", K.A3,
                 tb(p["no"] + "-DWG", p["title"], "Креслення деталі / Part drawing", scale=K.scale_label(scale),
                    reference="STEP: " + p["step"].name, sheets=1))
    sh.new_page()
    sh.view(P["front"], x0, yF, scale, "Вид спереду")
    sh.view(P["top"], x0, yT, scale, "Вид зверху")
    sh.view(P["left"], x0 + fw * scale + gap, yF, scale, "Вид зліва")
    if "bottom" in P:
        sh.view(P["bottom"], x0, yF + fh * scale + gap, scale, "Вид знизу")
    # reference overall dimensions (ISO 129-1, in parentheses: the 3D model defines the geometry)
    sh.dim(x0, yT, x0 + fw * scale, yT, -7, b.xlen)
    sh.dim(x0 + tw * scale, yT, x0 + tw * scale, yT + th * scale, 7, b.ylen, horizontal=False)
    sh.dim(x0, yF, x0, yF + fh * scale, -7, b.zlen, horizontal=False)
    # isometric reference view (shaded)
    img = render([(s, (0.86, 0.86, 0.82))], folder / f"_{p['no']}_iso.png")
    sh.rect(290, 205, 115, 77, K.THIN)
    sh.image(img, 291, 206, 113, 75)
    sh.text(347.5, 200, "Аксонометрія (довідково)", 2.8, "UA", "c")
    vol = s.Volume()
    notes = [
        f"1. Визначальна геометрія — 3D-модель {p['step'].name} (ISO 16792, ISO 10303-21). Розміри на кресленні довідкові; "
        "решту розмірів брати з моделі.",
        f"2. Матеріал: {p['mat']}. Спосіб: екструзія матеріалу (MEX/FFF) за ISO/ASTM 52900; вимоги до друку — JKBH-100-000-SPEC.",
        f"3. Орієнтація на столі: {p['orient']}.",
        "4. Неуказані граничні відхилення розмірів — ISO 2768-c. Гострі кромки притупити, нитки й напливи прибрати.",
        f"5. Об'єм {fmt(vol / 1000, 2)} см³; маса ≈ {fmt(vol / 1000 * 1.27, 1)} г (PETG 1,27 г/см³, суцільне тіло; фактична менша за заповнення).",
        f"6. Файл для друку: {p['stl']} (05_Print_STL). Кількість на виріб: {p['qty']}.",
    ]
    feats = ["Конструктивні елементи:"] + ["– " + f for f in p["feat"]]
    y = 192
    sh.text(290, y, "Технічні вимоги", 3.5, "UAB")
    y -= 5
    for n in notes + feats:
        y = sh.wrap(290, y, n, 114, 2.5, 1.3) - 1.0
    assert y > 50, ("notes overflow", p["no"], y)
    sh.save()
    (folder / f"_{p['no']}_iso.png").unlink()
    return scale, vol


def print_spec(folder):
    path = folder / "JKBH-100-000-SPEC_Технічні_вимоги_до_3D-друку.pdf"
    blocks = [
        ("h", "1. Призначення"),
        ("p", "Документ задає загальні вимоги до виготовлення друкованих деталей виробу «" + PRODUCT + "», ревізія O. "
              "Креслення окремих деталей (JKBH-100-001…005-DWG) посилаються на цей документ."),
        ("h", "2. Визначальні дані"),
        ("p", "Геометрію задає 3D-модель STEP (ISO 10303-21) у монтажних координатах виробу; креслення містять довідкові розміри "
              "(ISO 16792, ISO 129-1). Файли STL у 05_Print_STL отримано з тих самих моделей."),
        ("h", "3. Технологія і матеріал"),
        ("p", "Спосіб: екструзія матеріалу (MEX, ISO/ASTM 52900), FFF-принтер із соплом 0,4 мм.\n"
              "Матеріал корпусних деталей: PETG; допускається ASA для вищої температури експлуатації. Рамка скла: TPU 95A.\n"
              "Рекомендовані параметри (уточнити пробним зразком): шар 0,2 мм; периметрів не менше 3 (4 для бобишок); "
              "заповнення 25–40 %; без підтримок; без «прасування» поверхонь посадки."),
        ("h", "4. Орієнтація"),
        ("p", "Корпус верхній — лицем (вікном дисплея) на стіл; кришка нижня — зовнішньою площиною на стіл. "
              "Середні бобишки корпусу мають конус 45°, тому підтримки не потрібні (ISO/ASTM 52910: нависання ≤ 45°)."),
        ("h", "5. Точність і контроль"),
        ("p", "Неуказані граничні відхилення — ISO 2768-c. Перед друком серії надрукувати пробний зразок 00_Fit_test_slice_RevO.stl "
              "(05_Print_STL) і перевірити: посадку плати-носія в паз, засувки, отвори Ø12,5 під PG7, пілотні отвори Ø2,5 під M3 "
              "і бобишки M2,5. За потреби скоригувати компенсацію розміру у слайсері, не модель.\n"
              "Візуальний контроль: без розшарувань, без пропусків периметрів у бобишках, різьбові пілоти прохідні до глибини."),
        ("h", "6. Перелік друкованих деталей"),
        ("table", [("Позначення", 32, "l"), ("Назва", 62, "l"), ("Матеріал", 30, "l"), ("Файл STL", 46, "l")],
         [(p["no"], p["title"], p["mat"].split(" (")[0], p["stl"]) for p in PRINTED] +
         [("—", "Пробний зразок посадок", "PETG", "00_Fit_test_slice_RevO.stl")]),
        ("h", "7. Застереження"),
        ("p", "Пробний друк і примірка ревізії O не виконувались. Параметри друку в п. 3 є рекомендацією й підлягають підтвердженню."),
    ]
    n = text_doc(path, tb("JKBH-100-000-SPEC", "Технічні вимоги до 3D-друку", "Технічні вимоги / Specification",
                          reference="ISO/ASTM 52900, 52910; ISO 2768"), blocks)
    return path, n


def build_printed():
    f = OUT / G["01"]
    (f / "STL").mkdir(parents=True, exist_ok=True)
    (f / "STEP").mkdir(exist_ok=True)
    path, n = print_spec(f)
    reg("01", "JKBH-100-000-SPEC", "Технічні вимоги до 3D-друку", "Технічні вимоги", path, n, "ISO/ASTM 52900, 52910; ISO 2768")
    for p in PRINTED:
        scale, vol = part_drawing(p, f)
        shutil.copy2(PKG / "05_Print_STL" / p["stl"], f / "STL" / p["stl"])
        shutil.copy2(p["step"], f / "STEP" / f"{p['no']}_{p['step'].name}")
        reg("01", p["no"] + "-DWG", p["title"], "Креслення деталі", next(f.glob(p["no"] + "-DWG_*.pdf")), 1,
            "ISO 128, 5456-2, 5457, 7200, 129-1, 16792, 2768-c", f"масштаб {K.scale_label(scale)}; STEP і STL у підпапках")
    shutil.copy2(PKG / "05_Print_STL/00_Fit_test_slice_RevO.stl", f / "STL/00_Fit_test_slice_RevO.stl")
    print("01 printed parts:", len(PRINTED), "drawings", flush=True)


# ====================================================================== 02 printed circuit board
def gerber_outline(path):
    """Edge.Cuts gerber -> list of polylines (mm). Supports G01 lines and G02/G03 arcs (I/J), %FSLAX46Y46% / %MOMM%."""
    txt = Path(path).read_text()
    m = re.search(r"%FSLAX(\d)(\d)Y(\d)(\d)\*%", txt)
    dec = int(m.group(2)) if m else 6
    k = 10 ** dec
    x = y = 0.0
    mode, polys, cur = "G01", [], []
    import math
    for cmd in re.findall(r"([^*%]+)\*", txt):
        for g in re.findall(r"G0?([123])", cmd):
            mode = "G0" + g
        mx, my = re.search(r"X(-?\d+)", cmd), re.search(r"Y(-?\d+)", cmd)
        mi, mj = re.search(r"I(-?\d+)", cmd), re.search(r"J(-?\d+)", cmd)
        d = re.search(r"D0?([123])$", cmd)
        if not d:
            continue
        nx = int(mx.group(1)) / k if mx else x
        ny = int(my.group(1)) / k if my else y
        if d.group(1) == "2":
            if len(cur) > 1:
                polys.append(cur)
            cur = [(nx, ny)]
        elif d.group(1) == "1":
            if not cur:
                cur = [(x, y)]
            if mode in ("G02", "G03") and (mi or mj):
                cx, cy = x + (int(mi.group(1)) / k if mi else 0), y + (int(mj.group(1)) / k if mj else 0)
                a0, a1 = math.atan2(y - cy, x - cx), math.atan2(ny - cy, nx - cx)
                r = math.hypot(x - cx, y - cy)
                if mode == "G03" and a1 <= a0:
                    a1 += 2 * math.pi
                if mode == "G02" and a1 >= a0:
                    a1 -= 2 * math.pi
                for i in range(1, 17):
                    a = a0 + (a1 - a0) * i / 16
                    cur.append((cx + r * math.cos(a), cy + r * math.sin(a)))
            else:
                cur.append((nx, ny))
        x, y = nx, ny
    if len(cur) > 1:
        polys.append(cur)
    return polys


def drills(path):
    tools, holes, cur = {}, [], None
    unit_k = 1.0
    for ln in Path(path).read_text().splitlines():
        ln = ln.strip()
        m = re.match(r"T(\d+)C([\d.]+)", ln)
        if m:
            tools[m.group(1)] = float(m.group(2))
            continue
        m = re.match(r"^T(\d+)$", ln)
        if m:
            cur = m.group(1)
            continue
        m = re.match(r"X(-?[\d.]+)Y(-?[\d.]+)", ln)
        if m and cur:
            holes.append((float(m.group(1)), float(m.group(2)), tools[cur]))
    return tools, holes


def kicad_parts():
    s = (PCB / "2d-layouts/JK_BMS_Carrier_RevF.kicad_pcb").read_text()
    out = []
    for m in re.finditer(r'\(footprint "([^"]+)"(.*?)\n\t\)', s, re.S):
        body = m.group(2)
        ref = re.search(r'\(property "Reference" "([^"]+)"', body)
        val = re.search(r'\(property "Value" "([^"]+)"', body)
        at = re.search(r"\(at ([\d.\-]+) ([\d.\-]+)(?: ([\d.\-]+))?\)", body)
        layer = re.search(r'\(layer "([^"]+)"\)', body)
        if ref and not ref.group(1).startswith("#"):
            out.append(dict(ref=ref.group(1), value=val.group(1) if val else "", fp=m.group(1).split(":")[-1],
                            side="верх" if layer.group(1) == "F.Cu" else "низ", x=float(at.group(1)), y=float(at.group(2)),
                            rot=float(at.group(3) or 0)))
    return sorted(out, key=lambda r: (re.sub(r"\d", "", r["ref"]), int(re.sub(r"\D", "", r["ref"]) or 0)))


def cover_copy(src, dst, number, title, doctype, reference, note=""):
    """Copy a PDF and prepend an A4 cover sheet carrying the ISO 7200 title block."""
    import pymupdf
    tmp = dst.with_suffix(".cover.pdf")
    sh = K.Sheet(tmp, K.A4P, tb(number, title, doctype, reference=reference, sheets=1 + len(pymupdf.open(src))))
    sh.new_page()
    sh.text(105, 220, title, 6, "UAB", "c")
    sh.text(105, 208, number, 5, "UA", "c")
    sh.text(105, 196, PRODUCT + ", ревізія O", 3.6, "UA", "c")
    y = 175
    for ln in [f"Документ-джерело: {src.relative_to(PKG)}", note] if note else [f"Документ-джерело: {src.relative_to(PKG)}"]:
        y = sh.wrap(30, y, ln, 150, 3.0) - 2
    sh.save()
    doc = pymupdf.open(tmp)
    doc.insert_pdf(pymupdf.open(src))
    doc.save(dst)
    n = len(doc)
    doc.close()
    tmp.unlink()
    return n


def build_pcb():
    f = OUT / G["02"]
    f.mkdir(parents=True, exist_ok=True)
    outline = gerber_outline(PCB / "gerbers/JK_BMS_Carrier_RevF-Edge_Cuts.gm1")
    tools, holes = drills(PCB / "gerbers/JK_BMS_Carrier_RevF-PTH.drl")
    _, npth = drills(PCB / "gerbers/JK_BMS_Carrier_RevF-NPTH.drl")
    xs = [p[0] for pl in outline for p in pl]
    ys = [p[1] for pl in outline for p in pl]
    bx0, by0, bw, bh = min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
    # --- fabrication drawing
    scale = 2.0
    sh = K.Sheet(f / "JKBH-200-001-FAB_Плата_друкована_креслення.pdf", K.A3,
                 tb("JKBH-200-001-FAB", "Плата друкована RevF", "Креслення друкованої плати / Fabrication drawing",
                    scale="2:1", reference="Gerber RS-274X, Excellon; IPC-6012 кл. 2", sheets=1))
    sh.new_page()
    ox, oy = 40, 100
    T = lambda x, y: (ox + (x - bx0) * scale, oy + (y - by0) * scale)
    for pl in outline:
        for a, b in zip(pl, pl[1:]):
            (x1, y1), (x2, y2) = T(*a), T(*b)
            sh.line(x1, y1, x2, y2, K.THICK)
    sym = {}
    for i, d in enumerate(sorted(set(h[2] for h in holes))):
        sym[d] = "ABCDEFG"[i]
    sh.c.setLineWidth(0.18 * K.mm)
    for x, y, d in holes:
        px, py = T(x, y)
        sh.c.circle(px * K.mm, py * K.mm, max(d * scale / 2, 0.35) * K.mm)
    sh.dim(ox, oy, ox + bw * scale, oy, -9, bw, ref=False)
    sh.dim(ox + bw * scale, oy, ox + bw * scale, oy + bh * scale, 9, bh, horizontal=False, ref=False)
    sh.text(ox, oy + bh * scale + 5, "Вид з боку компонентів (верхній шар F.Cu). Отвори показано за файлом свердління.", 2.8)
    rows = [(sym[d], fmt(d, 2), str(sum(1 for h in holes if h[2] == d)), "так") for d in sorted(sym)]
    if npth:
        rows.append(("—", "—", str(len(npth)), "ні (NPTH)"))
    sh.text(232, 282, "Таблиця отворів", 3.5, "UAB")
    sh.table(232, 279, [("Позн.", 14, "c"), ("Ø, мм", 22, "r"), ("Кількість", 22, "r"), ("Металізований", 30, "l")], rows, 2.8)
    stack = [("1", "Маска, зелена", "—"), ("2", "F.Cu, мідь 35 мкм (1 oz)", "сигнали, полігони"),
             ("3", "FR-4, Tg ≥ 130 °C", "1,6 мм (загальна ±10 %)"), ("4", "B.Cu, мідь 35 мкм (1 oz)", "сигнали, GND"),
             ("5", "Маска, зелена", "—")]
    sh.text(232, 238, "Структура (2 шари)", 3.5, "UAB")
    sh.table(232, 235, [("№", 10, "c"), ("Шар / матеріал", 70, "l"), ("Примітка", 60, "l")], stack, 2.8)
    notes = [
        "1. Виготовляти за файлами Gerber RS-274X і Excellon з архіву JK_BMS_Carrier_RevF_JLCPCB_Gerbers.zip; креслення має "
        "довідковий характер, у разі розбіжності чинні файли.",
        f"2. Габарит {fmt(bw)} × {fmt(bh)} мм; товщина 1,6 мм; FR-4; 2 шари; мідь 1 oz зовнішніх шарів.",
        "3. Покриття, колір маски й маркування — стандартні виробника (HASL безсвинцеве, маска зелена, маркування біле); ENIG допускається.",
        "4. Мінімальна ширина провідника / зазор за проєктом: 0,1 / 0,1 мм (правила JK_BMS_Carrier_RevF.kicad_dru).",
        "5. Якість і приймання: IPC-6012 клас 2, зовнішній вигляд за IPC-A-600 клас 2; 100 % електричний контроль (flying probe).",
        "6. Допуски контуру й діаметрів отворів — стандартні виробника (для JLCPCB: контур ±0,2 мм, металізовані отвори ±0,08 мм).",
        "7. DRC 0 помилок, unconnected 0, відповідність схемі 0 розбіжностей (DRC_RevF.rpt).",
    ]
    y = 196
    sh.text(232, y, "Технічні вимоги", 3.5, "UAB")
    y -= 5
    for n in notes:
        y = sh.wrap(232, y, n, 172, 2.6, 1.3) - 1.2
    sh.save()
    reg("02", "JKBH-200-001-FAB", "Плата друкована RevF", "Креслення друкованої плати", f / "JKBH-200-001-FAB_Плата_друкована_креслення.pdf",
        1, "ISO 128, 5457, 7200; IPC-6012/IPC-A-600 кл. 2", "масштаб 2:1")
    # --- assembly drawing (PCB assembly)
    parts = kicad_parts()
    sh = K.Sheet(f / "JKBH-200-000-ASM_Плата-носій_у_зборі.pdf", K.A3,
                 tb("JKBH-200-000-ASM", "Плата-носій RevF у зборі", "Складальне креслення / Assembly drawing",
                    reference="IPC-A-610 кл. 2; J-STD-001", sheets=1))
    sh.new_page()
    sh.rect(25, 150, 130, 100, K.THIN)
    sh.image(PCB / "render_top_RevF.png", 26, 151, 128, 98)
    sh.text(90, 252, "Верхній бік (F): гнізда J1, J2, SMD R/C/D", 2.8, "UA", "c")
    sh.rect(160, 150, 130, 100, K.THIN)
    sh.image(PCB / "render_bottom_RevF.png", 161, 151, 128, 98)
    sh.text(225, 252, "Нижній бік (B): бокові JST XH J3–J7", 2.8, "UA", "c")
    rows = [(p["ref"], p["value"], p["fp"], p["side"], fmt(p["x"], 2), fmt(p["y"], 2), fmt(p["rot"], 0)) for p in parts]
    sh.text(25, 143, "Координати встановлення (KiCad, мм; Y вниз)", 3.2, "UAB")
    sh.table(25, 140, [("Поз.", 14, "l"), ("Номінал", 40, "l"), ("Корпус", 72, "l"), ("Бік", 12, "c"),
                       ("X", 18, "r"), ("Y", 18, "r"), ("Кут", 12, "r")], rows, 2.3, 4.2)
    notes = [
        "1. Склад — за переліком елементів JKBH-200-000-PL; плата — JKBH-200-001-FAB; схема — JKBH-200-000-SCH.",
        "2. SMD-елементи (R1, R2, R4, R5, C1–C3, D1) монтувати на верхній бік; паяння за J-STD-001, якість IPC-A-610 клас 2.",
        "3. Бокові роз'єми JST XH J3–J7 (S#B-XH-A) встановити на НИЖНІЙ бік плати, отвором до краю за шовкографією; "
        "паяти з верхнього боку. Гнізда J1, J2 (1×16, крок 2,54) — на верхній бік, перпендикулярно платі.",
        "4. Після монтажу відмити флюс; перевірити відсутність замикань 5V–GND і 3V3–GND омметром.",
        "5. Ключ D1 (катод) — за маркуванням на шовкографії.",
    ]
    y = 250
    sh.text(298, y, "Технічні вимоги", 3.5, "UAB")
    y -= 5
    for n in notes:
        y = sh.wrap(298, y, n, 107, 2.6, 1.3) - 1.2
    sh.save()
    reg("02", "JKBH-200-000-ASM", "Плата-носій RevF у зборі", "Складальне креслення", f / "JKBH-200-000-ASM_Плата-носій_у_зборі.pdf", 1,
        "ISO 128, 5457, 7200; IPC-A-610 кл. 2")
    # --- parts list (ISO 7573)
    bom = list(csv.DictReader(open(PCB / "BOM_RevF.csv", encoding="utf-8-sig")))
    rows = ["Документація",
            ("", "", "JKBH-200-000-ASM", "Складальне креслення", ""), ("", "", "JKBH-200-001-FAB", "Креслення друкованої плати", ""),
            ("", "", "JKBH-200-000-SCH", "Схема електрична принципова", ""), "Деталі",
            ("1", "1", "JKBH-200-001", "Плата друкована RevF, 70 × 54 × 1,6 мм", "FR-4, 2 шари; виготовлення за JKBH-200-001-FAB"),
            "Інші вироби"]
    pos = 2
    for r in bom:
        if r["Reference"] in ("—", "") or "XH" not in r["Name"] and r["Side"] == "джгут":
            continue
        if r["Side"] == "джгут":
            continue
        rows.append((str(pos), r["Quantity"], r["MPN"], r["Name"], f"{r['Reference']}; {r['Side']} бік" + (f"; {r['Note']}" if r["Note"] else "")))
        pos += 1
    n = table_doc(f / "JKBH-200-000-PL_Перелік_елементів.pdf",
                  tb("JKBH-200-000-PL", "Плата-носій RevF у зборі", "Перелік складових / Parts list", reference="ISO 7573"),
                  [("Поз.", 14, "c"), ("К-сть", 16, "c"), ("Позначення / MPN", 80, "l"), ("Найменування", 120, "l"),
                   ("Примітка (позиційні позначення)", 150, "l")], rows, "Плата-носій RevF у зборі — перелік складових")
    reg("02", "JKBH-200-000-PL", "Плата-носій RevF у зборі", "Перелік складових (ISO 7573)", f / "JKBH-200-000-PL_Перелік_елементів.pdf", n, "ISO 7573")
    # --- schematic with cover, production files
    n = cover_copy(PCB / "JK_BMS_Carrier_RevF_schematic.pdf", f / "JKBH-200-000-SCH_Схема_електрична_принципова.pdf",
                   "JKBH-200-000-SCH", "Плата-носій RevF. Схема електрична принципова", "Схема / Circuit diagram",
                   "IEC 60617; KiCad 10", "Схему виконано в KiCad 10 (основний напис KiCad); ERC/відповідність платі — DRC_RevF.rpt.")
    reg("02", "JKBH-200-000-SCH", "Плата-носій RevF. Схема електрична принципова", "Схема", f / "JKBH-200-000-SCH_Схема_електрична_принципова.pdf", n, "IEC 60617")
    prod = f / "Файли_виготовлення"
    prod.mkdir(exist_ok=True)
    for name in ("JK_BMS_Carrier_RevF_JLCPCB_Gerbers.zip", "BOM_RevF.csv", "DRC_RevF.rpt", "JK_BMS_Carrier_RevF.step", "README_UA.md"):
        shutil.copy2(PCB / name, prod / name)
    for sub in ("gerbers", "2d-layouts", "3d-models"):
        if (prod / sub).exists():
            shutil.rmtree(prod / sub)
        shutil.copytree(PCB / sub, prod / sub)
    with open(prod / "pick_and_place_RevF.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["Designator", "Value", "Footprint", "Side", "X_mm", "Y_mm", "Rotation"])
        for p in parts:
            w.writerow([p["ref"], p["value"], p["fp"], "Top" if p["side"] == "верх" else "Bottom", p["x"], p["y"], p["rot"]])
    reg("02", "JKBH-200-001-GBR", "Файли виготовлення плати (Gerber, Excellon, KiCad, STEP, координати)", "Цифрові дані виготовлення",
        prod, "", "RS-274X; Excellon; ISO 10303-21", "pick_and_place_RevF.csv згенеровано з .kicad_pcb")
    print("02 PCB:", len(parts), "footprints,", len(holes), "PTH holes", flush=True)
    return parts


# ====================================================================== 03 general product
def assembly_items():
    d = json.load(open(PKG / "00_Viewer/viewer_data.json"))
    return [i for i in d["items"] if i["role"] == "part"]


ISO_STD = {"P38": "ISO 4762 M2,5×6", "P38a": "ISO 4762 M2,5×8", "P40": "ISO 7045 M2×5 (DIN 7985)", "P43": "ISO 4762 M2×5",
           "P45": "ISO 4762 M3×6", "P39": "DIN 9051 2×6 (саморіз)"}


def build_general(proc):
    f = OUT / G["03"]
    f.mkdir(parents=True, exist_ok=True)
    items = assembly_items()
    by = {r["id"]: r for r in proc}
    # --- glass drawing (detail of the general product, cut by supplier)
    g = cq.importers.importStep(str(PS / "30_Protective_glass_52x36x2_RevI.step")).val()
    gb = g.BoundingBox()
    sh = K.Sheet(f / "JKBH-010-001-DWG_Скло_захисне.pdf", K.A4P,
                 tb("JKBH-010-001-DWG", "Скло захисне 52×36×2", "Креслення деталі / Part drawing", scale="2:1",
                    reference="ISO 2768-m", sheets=1))
    sh.new_page()
    P = {v: K.hlr(g, v) for v in ("top", "front")}
    sh.view(P["front"], 50, 230, 2, "Вид спереду")
    sh.view(P["top"], 50, 140, 2, "Вид зверху")
    sh.dim(50, 140, 50 + gb.xlen * 2, 140, -8, gb.xlen, ref=False)
    sh.dim(50 + gb.xlen * 2, 140, 50 + gb.xlen * 2, 140 + gb.ylen * 2, 8, gb.ylen, horizontal=False, ref=False)
    sh.dim(50, 230, 50, 230 + gb.zlen * 2, -8, gb.zlen, horizontal=False, ref=False)
    y = 112
    for n in ["Технічні вимоги", "1. Матеріал: скло прозоре листове 2 мм.",
              "2. Різка за розміром; гострі кромки притупити.",
              "3. Граничні відхилення: ISO 2768-m; площинність за товщиною листа.",
              "4. Встановлюється у вікно дисплея корпусу JKBH-100-001 (за потреби з рамкою JKBH-100-005).",
              "5. Постачальник/виконавець різки — відомість JKBH-500-000-PUR, розділ «Кооперація»."]:
        y = sh.wrap(28, y, n, 160, 3.0 if not n[0].isdigit() else 2.8) - 1.5
    sh.save()
    reg("03", "JKBH-010-001-DWG", "Скло захисне 52×36×2", "Креслення деталі", f / "JKBH-010-001-DWG_Скло_захисне.pdf", 1, "ISO 128, 7200, 2768-m")
    # --- assembly drawing: shaded views + overall dimensions + item table
    shapes, cols = [], {"Корпус і друк": (0.85, 0.85, 0.8), "Плата та компоненти": (0.2, 0.5, 0.3), "Готові модулі": (0.25, 0.35, 0.6),
                        "Кріплення": (0.6, 0.6, 0.62), "Роз’єми й монтаж": (0.75, 0.6, 0.2), "Датчики та захист": (0.6, 0.25, 0.25)}
    solids = {}
    for it in items:
        p = PKG / it["source"] if it.get("source") else None
        if p and p.exists():
            solids[it["id"]] = (cq.importers.importStep(str(p)).val(), cols.get(it["group"], (0.7, 0.7, 0.7)))
    hb = solids["01_Upper_case_RevO"][0].BoundingBox()
    near = {k: v for k, v in solids.items()
            if (lambda b: b.xmin > hb.xmin - 25 and b.xmax < hb.xmax + 25 and b.ymin > hb.ymin - 25 and b.ymax < hb.ymax + 25)(v[0].BoundingBox())}
    closed = list(near.values())
    opened = [v for k, v in near.items() if not k.startswith(("02_Lower_cover", "37_Lower_cover"))]
    i1 = render(closed, f / "_asm_closed.png", eye=(-1.0, -1.3, 0.9), size=(1100, 760))
    i2 = render(opened, f / "_asm_open.png", eye=(-0.8, -1.1, -1.2), size=(1100, 760), up=(0, 0, -1))
    case = solids["01_Upper_case_RevO"][0].BoundingBox()
    cover = solids["02_Lower_cover_RevO"][0].BoundingBox()
    H = max(case.zmax, cover.zmax) - min(case.zmin, cover.zmin)
    sh = K.Sheet(f / "JKBH-000-000-ASM_Загальний_вид.pdf", K.A3,
                 tb("JKBH-000-000-ASM", PRODUCT, "Складальне креслення / Assembly drawing", reference="ISO 128, ISO 7573, ISO 16792",
                    sheets=1))
    sh.new_page()
    sh.rect(25, 120, 185, 160, K.THIN)
    sh.image(i1, 26, 121, 183, 158)
    sh.text(117, 115, "Вид загальний (кришка встановлена)", 3.0, "UA", "c")
    sh.rect(215, 120, 190, 160, K.THIN)
    sh.image(i2, 216, 121, 188, 158)
    sh.text(310, 115, "Вид знизу без нижньої кришки JKBH-100-002 (внутрішній монтаж)", 3.0, "UA", "c")
    notes = [
        f"1. Габарит корпусу (довідково): {fmt(case.xlen)} × {fmt(case.ylen)} × {fmt(H)} мм (без кабелів, вводів і роз'ємів назовні).",
        "2. На видах не показано зовнішні кабелі, зонд DS18B20, термозахист і кабельний XT90. Склад виробу — специфікація JKBH-000-000-PL; положення кожної складової — 3D-модель JK_BMS_RevO_Assembly.step "
        "(04_3D_Assembly_STEP) у монтажних координатах; модель є визначальною (ISO 16792).",
        "3. Порядок складання, моменти й контроль — інструкція зі складання JKBH-000-000-AI; джгути — JKBH-300-000-WH.",
        "4. Плата-носій, модулі й реле кріпляться у верхній корпус; нижня кришка — 6 гвинтів M2,5×8 ISO 4762, затягувати без зусилля (різьба в пластику).",
        "5. Гермовводи PG7 затягнути до ущільнення кабелю; герметик — нейтральний силікон, лише в місцях за інструкцією.",
        "6. Електричні перевірки після складання — сервісна інструкція JKBH-000-000-SM.",
    ]
    y = 104
    sh.text(25, y, "Технічні вимоги", 3.5, "UAB")
    y -= 5
    for n in notes:
        y = sh.wrap(25, y, n, 205, 2.7, 1.3) - 1.0
    sh.save()
    for p in (i1, i2):
        p.unlink()
    reg("03", "JKBH-000-000-ASM", PRODUCT, "Складальне креслення", f / "JKBH-000-000-ASM_Загальний_вид.pdf", 1, "ISO 128, 5457, 7200, 16792")
    # --- specification / parts list (ISO 7573, sections per ДСТУ ГОСТ 2.106)
    def qty(pid):
        return sum(1 for i in items if i.get("purchaseId") == pid)
    std, other, mats = [], [], []
    for r in proc:
        if r["section"] == "Друкована плата" or r["id"] in ("P29", "P30", "P31", "M06", "M07", "M08"):
            continue
        q = r["need"]
        if r["id"] in ISO_STD:
            std.append((ISO_STD[r["id"]], r["item"], q, r["unit"], r["ref"]))
        elif r["id"].startswith("W") or r["id"] in ("C01", "P44", "P42"):
            mats.append((r["mpn"], r["item"], q, r["unit"], r["ref"]))
        else:
            other.append((r["mpn"], r["item"], q, r["unit"], r["ref"]))
    rows, pos = ["Документація"], 0
    docs = [("JKBH-000-000-ASM", "Складальне креслення"), ("JKBH-000-000-PL", "Специфікація"), ("JKBH-000-000-SCH", "Схема електрична з'єднань (живлення)"),
            ("JKBH-300-000-WH", "Джгути: таблиці з'єднань і нарізка"), ("JKBH-000-000-AI", "Інструкція зі складання"),
            ("JKBH-000-000-UM", "Інструкція з експлуатації"), ("JKBH-000-000-SM", "Сервісна інструкція"),
            ("JKBH-500-000-PUR", "Відомість покупних виробів"), ("JKBH-400-001-SDD", "Опис програми: прошивка"),
            ("JKBH-400-002-SDD", "Опис програми: утиліта USB")]
    rows += [("", "", n, t, "") for n, t in docs]
    rows.append("Складальні одиниці")
    pos += 1
    rows.append((str(pos), "1", "JKBH-200-000", "Плата-носій RevF у зборі", "PL: JKBH-200-000-PL"))
    harn = sorted({w["harness"] for w in json.load(open(PKG / "03_Wires_Harnesses/wire_routes_RevO.json"))})
    for i, h in enumerate(harn, 1):
        pos += 1
        rows.append((str(pos), "1", f"JKBH-300-{i:03d}", f"Джгут {h}", "JKBH-300-000-WH"))
    rows.append("Деталі")
    for p in PRINTED:
        pos += 1
        rows.append((str(pos), p["qty"].split(" ")[0], p["no"], p["title"], "друк, " + p["mat"].split(" (")[0]))
    pos += 1
    rows.append((str(pos), "1", "JKBH-010-001", "Скло захисне 52×36×2", "різка за кресленням"))
    rows.append("Стандартні вироби")
    for d, name, q, u, ref in sorted(std):
        pos += 1
        rows.append((str(pos), f"{q} {u}".replace(" шт.", ""), d, name, ref))
    rows.append("Інші вироби")
    for d, name, q, u, ref in other:
        pos += 1
        rows.append((str(pos), f"{q} {u}".replace(" шт.", ""), d, name, ref))
    rows.append("Матеріали")
    for d, name, q, u, ref in mats:
        pos += 1
        rows.append((str(pos), f"{q} {u}".replace(" шт.", ""), d, name, ref))
    n = table_doc(f / "JKBH-000-000-PL_Специфікація.pdf",
                  tb("JKBH-000-000-PL", PRODUCT, "Специфікація / Parts list", reference="ISO 7573; ДСТУ ГОСТ 2.106 (розділи)"),
                  [("Поз.", 14, "c"), ("К-сть", 22, "c"), ("Позначення / стандарт / MPN", 95, "l"), ("Найменування", 140, "l"),
                   ("Примітка", 109, "l")], rows, PRODUCT + " — специфікація")
    reg("03", "JKBH-000-000-PL", PRODUCT, "Специфікація (ISO 7573)", f / "JKBH-000-000-PL_Специфікація.pdf", n, "ISO 7573; ДСТУ ГОСТ 2.106")
    spec_rows = rows
    # --- copies with ISO cover sheets
    copies = [
        (PKG / "01_Principle_Schematic/JK_BMS_Power_RevE.pdf", "JKBH-000-000-SCH", "Схема електрична з'єднань (живлення, 58 В)", "Схема / Circuit diagram",
         "IEC 60617", "Схема силової частини: батарея, XT90/XT60, запобіжник, NTC, реле, DC/DC; виконано в KiCad (ревізія схеми E)."),
        (PKG / "03_Wires_Harnesses/Джгути_RevO_UA.pdf", "JKBH-300-000-WH", "Джгути H01–H09: роз'єми, з'єднання, нарізка", "Таблиці з'єднань / Wiring",
         "IEC 62491", "Нарізка дротів — 03_Wires_Harnesses/Wire_lengths_RevO.csv (скопійовано поруч)."),
        (PKG / "08_Instructions_Service/Складання_RevO_UA.pdf", "JKBH-000-000-AI", "Інструкція зі складання", "Інструкція / Instructions",
         "IEC/IEEE 82079-1", ""),
        (PKG / "08_Instructions_Service/Інструкція_з_користування_RevO_UA.pdf", "JKBH-000-000-UM", "Інструкція з експлуатації", "Інструкція / Instructions for use",
         "IEC/IEEE 82079-1", ""),
        (PKG / "08_Instructions_Service/Сервісна_інструкція_RevO_UA.pdf", "JKBH-000-000-SM", "Сервісна інструкція", "Інструкція / Service manual",
         "IEC/IEEE 82079-1", ""),
    ]
    for src, num, title, dt, std_, note in copies:
        dst = f / f"{num}_{title.split(':')[0].split(' (')[0].replace(' ', '_').replace(chr(39), '')}.pdf"
        n = cover_copy(src, dst, num, title, dt, std_, note)
        reg("03", num, title, dt.split(" /")[0], dst, n, std_, "титульний аркуш ISO 7200 + документ пакета")
    shutil.copy2(PKG / "03_Wires_Harnesses/Wire_lengths_RevO.csv", f / "JKBH-300-000-WH_Нарізка_дротів.csv")
    reg("03", "JKBH-000-000-3D", "3D-модель виробу у зборі (STEP)", "Цифрова модель", PKG / "04_3D_Assembly_STEP/JK_BMS_RevO_Assembly.step",
        "", "ISO 10303-21; ISO 16792", "не копіюється: 04_3D_Assembly_STEP/JK_BMS_RevO_Assembly.step")
    print("03 general product:", len(items), "placed parts,", pos, "spec positions", flush=True)
    return spec_rows


# ====================================================================== 04 software
def build_software():
    f = OUT / G["04"]
    f.mkdir(parents=True, exist_ok=True)
    sw = PKG / "07_Software"
    fw_dst, bin_dst, win_dst = f / "JKBH-400-001_Прошивка/Вихідний_код", f / "JKBH-400-001_Прошивка/BIN_C5", f / "JKBH-400-002_Утиліта_USB/Windows_USB"
    for src, dst in ((sw / "Firmware/Arduino_IDE/JK_BMS_BLE_WiFi", fw_dst), (sw / "Firmware/BIN_C5", bin_dst), (sw / "Windows/Windows_USB", win_dst)):
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
    shutil.copy2(sw / "BUILD_VALIDATION.txt", f / "JKBH-400-001_Прошивка/BUILD_VALIDATION.txt")
    shutil.copy2(sw / "USB_README_UA.md", f / "JKBH-400-002_Утиліта_USB/USB_README_UA.md")
    man = json.load(open(sw / "Firmware/BIN_C5/manifest.json"))
    files = sorted(p for p in fw_dst.rglob("*") if p.is_file())
    blocks = [
        ("h", "1. Ідентифікація"),
        ("table", [("Параметр", 50, "l"), ("Значення", 120, "l")],
         [("Позначення", "JKBH-400-001"), ("Назва", "Прошивка контролера підігріву JK_BMS_BLE_WiFi"), ("Версія", man["firmware"]),
          ("Цільова платформа", "WeAct ESP32-C5-A (ESP32-C5-WROOM-1-N8R4)"), ("Ядро", f"Arduino-ESP32 {man['core']}"),
          ("FQBN", man["fqbn"]), ("Мова", "C++ (Arduino)")]),
        ("h", "2. Призначення та функції"),
        ("p", "Прошивка читає дані JK BMS по BLE (GATT FFE0/FFE1, без спарювання) і температуру сумки датчиком DS18B20, "
              "керує реле нагрівача за порогами температур BMS і DS18B20 з обмеженням циклу до 360 хв; режими LIGHT/MEDIUM/BOOST; "
              "показує стан на TFT 2,0″ ST7789 і RGB-світлодіоді; має меню на трьох кнопках, веб-інтерфейс через точку доступу Wi-Fi "
              "(2,4 ГГц, http://192.168.4.1), USB-консоль (115200, JSON-відповіді), статистику використання батареї з експортом CSV "
              "та дві ігри. Охолодження не реалізоване."),
        ("h", "3. Апаратні інтерфейси (GPIO)"),
        ("table", [("Сигнал", 50, "l"), ("GPIO", 25, "c"), ("Примітка", 95, "l")],
         [("TFT SCK / MOSI / CS / DC / RST", "6 / 8 / 10 / 4 / 5", "SPI 16 МГц; підсвічування з модуля"),
          ("Кнопки UP / DOWN / OK", "0 / 9 / 23", "другий контакт кнопки — GND"), ("DS18B20 DQ", "1", "4,7 кОм до 3V3 (R1 на платі)"),
          ("Реле IN", "24", "активний HIGH; вхід реле має приймати 3,3 В; для вимкненого реле під час reset потрібна підтяжка 10 кОм до GND"), ("RGB статус", "27", "штатний на модулі"),
          ("USB D− / D+", "13 / 14", "native USB, зарезервовано"), ("UART", "11 / 12", "зарезервовано")]),
        ("h", "4. Середовище збирання"),
        ("p", "Arduino IDE або arduino-cli; пакет esp32 by Espressif 3.3.3+; плата ESP32C5 Dev Module; USB CDC On Boot: Enabled; "
              "Flash 8 MB; PSRAM Disabled; Partition Scheme: No OTA (2MB APP/2MB SPIFFS). Бібліотеки: NimBLE-Arduino 2.5.1, "
              "Adafruit GFX 1.12.6, Adafruit ST7735/ST7789 1.11.0, Adafruit BusIO 1.17.4; OneWire (сумісна з C5) — у src/.\n"
              "Результат збирання 14.10.2026: програма 1 521 998 / 2 097 152 байт (72 %), статична RAM 70 828 байт "
              "(BUILD_VALIDATION.txt). Перевірено компіляцію, а не роботу на фізичній платі."),
        ("h", "5. Бінарні файли та адреси запису"),
        ("table", [("Файл", 40, "l"), ("Адреса", 20, "c"), ("SHA-256", 110, "l")],
         [(k, man["offsets"][k], man["sha256"][k]) for k in man["offsets"]]),
        ("p", "Запис: BIN_C5/flash_windows.bat або esptool з адресами вище; для ручного режиму завантажувача утримувати BOOT, натиснути RESET."),
        ("h", "6. Конфігурація та безпека"),
        ("p", "Пароль точки доступу Wi-Fi задано у вихідному коді (константа AP_PASSWORD) — перед експлуатацією замінити власним "
              "і не публікувати. Налаштування підігріву зберігаються в енергонезалежній пам'яті; збереження конфігурації зупиняє підігрів."),
        ("h", "7. Склад вихідного коду"),
        ("table", [("Файл", 65, "l"), ("Байт", 20, "r"), ("SHA-256 (перші 16)", 85, "l")],
         [(str(p.relative_to(fw_dst)), str(p.stat().st_size), sha(p)[:16]) for p in files]),
        ("h", "8. Пов'язані документи"),
        ("p", "JKBH-400-002-SDD (утиліта USB), JKBH-200-000-SCH (схема плати-носія), JKBH-000-000-UM (експлуатація)."),
    ]
    p1 = f / "JKBH-400-001-SDD_Опис_програми_прошивка.pdf"
    n1 = text_doc(p1, tb("JKBH-400-001-SDD", "Прошивка контролера " + man["firmware"], "Опис програми / Software description",
                         reference="ISO/IEC/IEEE 15289; 12207"), blocks)
    reg("04", "JKBH-400-001-SDD", "Прошивка контролера v" + man["firmware"], "Опис програми", p1, n1, "ISO/IEC/IEEE 15289, 12207",
        "вихідний код і BIN у JKBH-400-001_Прошивка")
    wfiles = sorted(p for p in win_dst.rglob("*") if p.is_file())
    blocks = [
        ("h", "1. Ідентифікація"),
        ("table", [("Параметр", 50, "l"), ("Значення", 120, "l")],
         [("Позначення", "JKBH-400-002"), ("Назва", "Утиліта USB для Windows (jk_usb.py)"), ("Сумісна прошивка", "JKBH-400-001 v" + man["firmware"]),
          ("Середовище", "Windows 10/11, Python 3.10+ з Tcl/Tk; pyserial 3.5"), ("Форма постачання", "вихідний код Python (не EXE)")]),
        ("h", "2. Призначення"),
        ("p", "Графічна програма для підключення до контролера по USB COM-порту: стан і температури щосекунди, пошук і вибір JK BMS, "
              "перевірка й збереження налаштувань підігріву, запуск і зупинка підігріву. Працює незалежно від Wi-Fi."),
        ("h", "3. Встановлення та запуск"),
        ("p", "install.bat — встановлює pyserial; start.bat — запуск. Перед підключенням закрити Serial Monitor. "
              "Протокол: текстові команди (help, status, heat start/stop, config …, bms scan/list/connect/disconnect), "
              "відповідь — один рядок JSON; деталі в USB_README_UA.md."),
        ("h", "4. Склад"),
        ("table", [("Файл", 60, "l"), ("Байт", 20, "r"), ("SHA-256 (перші 16)", 90, "l")],
         [(str(p.relative_to(win_dst)), str(p.stat().st_size), sha(p)[:16]) for p in wfiles]),
    ]
    p2 = f / "JKBH-400-002-SDD_Опис_програми_утиліта_USB.pdf"
    n2 = text_doc(p2, tb("JKBH-400-002-SDD", "Утиліта USB для Windows", "Опис програми / Software description",
                         reference="ISO/IEC/IEEE 15289"), blocks)
    reg("04", "JKBH-400-002-SDD", "Утиліта USB для Windows", "Опис програми", p2, n2, "ISO/IEC/IEEE 15289", "файли в JKBH-400-002_Утиліта_USB")
    print("04 software: firmware", man["firmware"], len(files), "source files", flush=True)


# ====================================================================== 05 purchased items
GROUPS = [
    ("1. Стандартні вироби (кріплення)", lambda r: r["id"] in ISO_STD),
    ("2.1. Інші вироби — електронні модулі", lambda r: r["id"] in ("P02", "P03", "P04", "P05", "P06")),
    ("2.2. Інші вироби — електронні компоненти (ЕРЕ)", lambda r: r["id"] in ("P21", "P22", "P23", "P24", "P25", "P26", "P27", "P28")),
    ("2.3. Інші вироби — роз'єми та з'єднувачі", lambda r: r["id"] in ("P12", "P13", "P14", "P15", "P16", "P17", "P17a", "P18", "P19", "P20", "P33", "P34")),
    ("2.4. Інші вироби — датчики та захист", lambda r: r["id"] in ("P07", "P08", "P09", "P10", "P11")),
    ("2.5. Інші вироби — механічні", lambda r: r["id"] in ("P32",)),
    ("3. Матеріали", lambda r: r["id"].startswith("W") or r["id"] in ("C01", "P44", "P42")),
    ("4. Вироби за кооперацією (виготовлення за документацією)", lambda r: r["id"] in ("P01", "P29", "P30", "P31", "M06", "M07", "M08")),
]
COOP_DOC = {"P01": "JKBH-200-001-FAB", "P29": "JKBH-100-001-DWG", "P30": "JKBH-100-002-DWG", "P31": "JKBH-100-003-DWG",
            "M08": "JKBH-100-004-DWG", "M07": "JKBH-100-005-DWG", "M06": "JKBH-010-001-DWG"}


def build_purchased(proc):
    f = OUT / G["05"]
    f.mkdir(parents=True, exist_ok=True)
    used = set()
    rows, xl = [], []
    pos = 0
    for gname, pred in GROUPS:
        grp = [r for r in proc if pred(r) and r["id"] not in used]
        if not grp:
            continue
        rows.append(gname)
        xl.append([gname])
        for r in grp:
            used.add(r["id"])
            pos += 1
            where = "JKBH-200-000" if r["section"] == "Друкована плата" else "JKBH-000-000"
            desig = COOP_DOC.get(r["id"], ISO_STD.get(r["id"], r["mpn"]))
            q = r["need"]
            unit = r["unit"]
            note = (r.get("ref") or "")
            rows.append((str(pos), r["item"], desig, r.get("shop") or "—", where, f"{q}", unit, f"{r['id']}; {note}"))
            xl.append([pos, r["item"], desig, r.get("shop") or "", r.get("url") or "", where, q, unit, r["id"], note,
                       r.get("price"), r.get("availability") or ""])
    missing = [r["id"] for r in proc if r["id"] not in used]
    assert not missing, missing
    tbd = tb("JKBH-500-000-PUR", "Відомість покупних виробів", "Відомість / List of purchased items",
             reference="ISO 7573 (форма); ДСТУ ГОСТ 2.106 (розділи)")
    note = ("Кількість — на один виріб. Ціни, мінімальні партії й наявність — у закупівлі пакета (09_Procurement_UA); у відомості не наводяться. "
            "Розділи: стандартні вироби, інші вироби, матеріали (ДСТУ ГОСТ 2.106); вироби, що виготовляються за документацією, — окремим розділом.")
    n = table_doc(f / "JKBH-500-000-PUR_Відомість_покупних_виробів.pdf", tbd,
                  [("Поз.", 12, "c"), ("Найменування", 115, "l"), ("Позначення / стандарт / MPN", 78, "l"), ("Постачальник", 48, "l"),
                   ("Куди входить", 30, "l"), ("К-сть", 18, "r"), ("Од.", 14, "c"), ("Примітка", 75, "l")], rows,
                  "Відомість покупних виробів", note)
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Покупні вироби"
    head = ["Поз.", "Найменування", "Позначення / стандарт / MPN", "Постачальник", "Посилання", "Куди входить", "К-сть", "Од.",
            "ID закупівлі", "Позиційні позначення", "Ціна, грн", "Наявність"]
    ws.append([f"JKBH-500-000-PUR — Відомість покупних виробів, {PRODUCT}, ревізія O, {DATE}"])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append(head)
    for c in ws[2]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="0B3B4A")
    for r in xl:
        ws.append(r)
        if len(r) == 1:
            ws.cell(ws.max_row, 1).font = Font(bold=True)
    for i, w in enumerate([6, 50, 34, 22, 40, 16, 8, 8, 10, 22, 10, 22], 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=3):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A3"
    wb.save(f / "JKBH-500-000-PUR_Відомість_покупних_виробів.xlsx")
    reg("05", "JKBH-500-000-PUR", "Відомість покупних виробів", "Відомість", f / "JKBH-500-000-PUR_Відомість_покупних_виробів.pdf", n,
        "ISO 7573; ДСТУ ГОСТ 2.106", "також .xlsx з посиланнями й цінами")
    print("05 purchased:", pos, "positions in", sum(1 for r in rows if isinstance(r, str)), "groups", flush=True)


# ====================================================================== 00 register
def build_register():
    f = OUT / G["00"]
    f.mkdir(parents=True, exist_ok=True)
    order = list(G.values())
    REGISTER.sort(key=lambda r: (order.index(r["group"]), r["number"]))
    rows, cur = [], None
    for r in REGISTER:
        if r["group"] != cur:
            cur = r["group"]
            rows.append(cur.replace("_", " "))
        rows.append((r["number"], r["title"], r["doctype"], str(r["sheets"]), r["standard"], r["file"] + (f"  ({r['note']})" if r["note"] else "")))
    tbd = tb("JKBH-000-000-REG", "Перелік конструкторських документів", "Перелік документів / Document register", reference="ISO 7200")
    intro = ("Комплект конструкторської документації виробу «" + PRODUCT + "», ревізія O (корпус RevO, плата-носій RevF, джгути RevO). "
             "Позначення: JKBH-ГГГ-ННН-ТИП; ГГГ — група (000/010 виріб і його деталі, 100 друковані деталі, 200 плата, 300 джгути, "
             "400 ПЗ, 500 покупні); ТИП: DWG креслення деталі, ASM складальне креслення, PL перелік складових (ISO 7573), FAB креслення плати, "
             "SCH схема, SPEC технічні вимоги, WH джгути, AI/UM/SM інструкції, SDD опис програми, PUR відомість покупних, GBR/3D цифрові дані. "
             "Статус усіх документів — попередній: друк, примірка й стендові випробування ревізії O не виконані.")
    n = table_doc(f / "JKBH-000-000-REG_Перелік_документів.pdf", tbd,
                  [("Позначення", 44, "l"), ("Назва", 92, "l"), ("Тип документа", 52, "l"), ("Арк.", 12, "c"),
                   ("Стандарти", 66, "l"), ("Файл", 114, "l")], rows, "Перелік конструкторських документів", intro)
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Перелік"
    ws.append(["Група", "Позначення", "Назва", "Тип документа", "Аркушів", "Стандарти", "Файл", "Примітка", "Ревізія", "Дата", "Статус"])
    for r in REGISTER:
        ws.append([r["group"], r["number"], r["title"], r["doctype"], r["sheets"], r["standard"], r["file"], r["note"], "O", DATE, "попередній"])
    for i, w in enumerate([24, 22, 46, 30, 8, 34, 70, 40, 8, 12, 12], 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    wb.save(f / "JKBH-000-000-REG_Перелік_документів.xlsx")
    stds = [("ISO 128 (частини 1, 2x, 30)", "Креслення: лінії, види, перша система кутів"), ("ISO 5456-2", "Ортогональні проєкції; знак методу"),
            ("ISO 5455", "Масштаби"), ("ISO 5457", "Формати аркушів і рамка"), ("ISO 7200", "Основний напис (поля даних)"),
            ("ISO 129-1", "Нанесення розмірів; довідкові розміри в дужках"), ("ISO 16792", "Цифрове визначення виробу (модель визначальна)"),
            ("ISO 10303-21", "STEP — формат 3D-моделей"), ("ISO 2768-1", "Загальні допуски (c — друк, m — скло)"),
            ("ISO 7573", "Перелік складових (специфікація)"), ("ISO/ASTM 52900, 52910", "Адитивне виробництво: терміни, правила проєктування"),
            ("ISO 4762, ISO 7045, DIN 9051", "Кріпильні вироби"), ("IPC-6012, IPC-A-600 клас 2", "Друкована плата: виготовлення й приймання"),
            ("IPC-A-610 клас 2, J-STD-001", "Монтаж плати"), ("IEC 60617", "Умовні графічні позначення на схемах"),
            ("IEC/IEEE 82079-1", "Інструкції"), ("ISO/IEC/IEEE 15289, 12207", "Документація програмного забезпечення"),
            ("ДСТУ ГОСТ 2.106", "Розділи специфікації й відомості покупних (застосовано як правило групування)")]
    lines = ["# Конструкторська документація RevO (ISO)", "", f"{PRODUCT}, ревізія O, {DATE}. Статус: **попередній** — друк, "
             "примірка й стендові випробування ревізії O не виконані; документи не затверджені.", "",
             "Почати з `00_Перелік_документів/JKBH-000-000-REG_Перелік_документів.pdf`.", "", "## Групи", "",
             "| Папка | Що всередині |", "|---|---|",
             "| `01_Друковані_деталі` | креслення 5 друкованих деталей (A3, ISO 128/7200), технічні вимоги до 3D-друку, STEP і STL |",
             "| `02_Друкована_плата` | креслення плати, складальне креслення й перелік елементів плати-носія, схема, файли виготовлення (Gerber, KiCad, координати) |",
             "| `03_Загальний_виріб` | складальне креслення, специфікація, скло захисне, схема живлення, джгути, інструкції |",
             "| `04_Програмне_забезпечення` | опис прошивки й утиліти USB, вихідний код, BIN із SHA-256 |",
             "| `05_Покупні_вироби` | відомість покупних виробів за розділами (PDF і XLSX) |", "",
             "## Позначення", "", "`JKBH-ГГГ-ННН-ТИП`: 000 виріб, 010 його деталі, 100 друковані деталі, 200 плата, 300 джгути, 400 ПЗ, 500 покупні. "
             "Типи: DWG, ASM, PL, FAB, SCH, SPEC, WH, AI, UM, SM, SDD, PUR, GBR, 3D, REG.", "",
             "## Застосовані стандарти", "", "| Стандарт | Застосування |", "|---|---|"] + [f"| {a} | {b} |" for a, b in stds] + [
             "", "## Обмеження", "",
             "- Креслення деталей містять довідкові габаритні розміри; визначальна геометрія — 3D-модель (ISO 16792).",
             "- Документи, перенесені з пакета (схеми, джгути, інструкції), мають титульний аркуш з основним написом ISO 7200; "
             "їхні внутрішні аркуші залишено без змін.",
             "- Параметри друку — рекомендація до підтвердження пробним зразком.",
             "- Згенеровано скриптом `scripts/revo/build_kd_iso.py` (бібліотека `kd_iso_lib.py`)."]
    (OUT / "README_UA.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    reg_n = len(REGISTER)
    print("00 register:", reg_n, "documents,", n, "sheets", flush=True)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    proc = json.load(open(PKG / "09_Procurement_UA/document_rows.json"))
    build_printed()
    build_pcb()
    build_general(proc)
    build_software()
    build_purchased(proc)
    build_register()


if __name__ == "__main__":
    main()
