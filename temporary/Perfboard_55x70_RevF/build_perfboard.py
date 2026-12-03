#!/usr/bin/env python3
"""Perfboard (55 x 70 mm, 20 x 27 isolated pads on ONE side, 2.54 mm) layout of the JK BMS carrier RevF.

Writes: Perfboard_55x70_RevF.pdf (top side, bottom side, wire list), wires_55x70.csv, and checks that the wiring
reproduces every net of design/Carrier_RevF exactly (no missing and no extra connections).
Hole names: row letter A..T (top to bottom, 20 rows) + column number 1..27 (left to right, seen from the TOP side).
"""
import csv, re, math, sys
from pathlib import Path
from reportlab.lib.pagesizes import A3, landscape
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, black, white
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

HERE = Path(__file__).parent
PCB = HERE.parents[1] / "design/Carrier_RevF/2d-layouts/JK_BMS_Carrier_RevF.kicad_pcb"
pdfmetrics.registerFont(TTFont("UA", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("UAB", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))

BW, BH, NC, NR, P = 70.0, 55.0, 27, 20, 2.54
MX, MY = (BW - (NC - 1) * P) / 2, (BH - (NR - 1) * P) / 2      # hole field centred on the board
ROWS = "ABCDEFGHIJKLMNOPQRST"


def hole(name):
    r, c = ROWS.index(name[0]), int(name[1:]) - 1
    return MX + c * P, MY + r * P


# ------------------------------------------------------------------ placement (top view coordinates)
# connectors on the BOTTOM side, as on RevF; pins snapped to the nearest hole (offset from RevF < 1.2 mm)
CONN = {  # ref: (pins in order 1..n, body rectangle [x0,y0,x1,y1] in holes' frame mm, opening side, label)
    "J1": ([f"{ROWS[i]}3" for i in range(16)], None, None, "гніздо 1×16 (верх) — ESP32 лівий ряд"),
    "J2": ([f"{ROWS[i]}12" for i in range(16)], None, None, "гніздо 1×16 (верх) — ESP32 правий ряд"),
    "J3": (["D10", "C10"], (65.14, 55.04, 77.65, 63.44), "←", "S2B-XH-A (низ): 1=+5V 2=GND"),
    "J4": ([f"F{c}" for c in range(19, 27)], (94.75, 55.87, 118.15, 68.38), "↑", "S8B-XH-A (низ): TFT"),
    "J5": (["O26", "O25", "O24"], (107.53, 85.61, 118.43, 98.13), "↓", "S3B-XH-A (низ): DS18B20"),
    "J6": (["P10", "O10", "N10"], (65.14, 83.02, 77.65, 93.92), "←", "S3B-XH-A (низ): реле"),
    "J7": (["O21", "O20", "O19", "O18"], (92.33, 85.61, 105.73, 98.13), "↓", "S4B-XH-A (низ): кнопки"),
}
# SMD parts on the BOTTOM side, each soldered across two pads: (pad1, pad2, value)
SMD = {
    "C3": ("B4", "B5", "10 мкФ 10 В X7R 0805"),
    "R1": ("F5", "F4", "4,7 кОм 0805 (вивід 1 = +3V3 на F5)"),
    "R4": ("G4", "G5", "33 Ом 0805"),
    "R5": ("I4", "I5", "33 Ом 0805"),
    "C1": ("M4", "M5", "10 мкФ 16 В X7R 0805"),
    "D1": ("I7", "I9", "SS14 (SMA): катод I7, анод I9; I8 вільний"),
    "R2": ("D13", "D14", "10 кОм 0805"),
    "C2": ("L24", "L25", "100 нФ X7R 0805"),
}
# pad nets of each part (from the RevF netlist): ref.pin -> hole
PIN_HOLE = {}
for ref, (pins, *_ ) in CONN.items():
    for i, h in enumerate(pins):
        PIN_HOLE[f"{ref}.{i + 1}"] = h
for ref, (a, b, _) in SMD.items():
    PIN_HOLE[f"{ref}.1"], PIN_HOLE[f"{ref}.2"] = a, b
# SS14: pad 1 = cathode (+5V_WEACT), pad 2 = anode (+5V_IN) — as in RevF

# solder bridges on the bottom side between adjacent pads, and wires on the top side
BRIDGES = [("F3", "F4"), ("G3", "G4"), ("I3", "I4"), ("D12", "D13")]


# ------------------------------------------------------------------ netlist of RevF
def revf_nets():
    s = PCB.read_text()

    def block(i):
        d = 0
        for j in range(i, len(s)):
            if s[j] == "(":
                d += 1
            elif s[j] == ")":
                d -= 1
                if d == 0:
                    return s[i:j + 1]
    nets = {}
    for m in re.finditer(r'\(footprint "', s):
        b = block(m.start())
        ref = re.search(r'\(property "Reference" "([^"]+)"', b).group(1)
        for p in re.finditer(r'\(pad "([^"]*)"', b):
            pb = b[p.start():]
            pb = pb[:pb.find("(pad ", 5) if pb.find("(pad ", 5) > 0 else len(pb)]
            n = re.search(r'\(net (?:\d+ )?"([^"]*)"\)', pb)
            if n and not n.group(1).startswith("unconnected"):
                nets.setdefault(n.group(1).strip("/"), []).append(f"{ref}.{p.group(1)}")
    return nets


NETS = revf_nets()
COL = {"GND": "#202020", "+3V3": "#d62728", "+5V_IN": "#ff7f0e", "+5V_WEACT": "#e377c2", "ONEWIRE": "#2ca02c",
       "RELAY_IN": "#8c564b", "BTN_UP": "#1f77b4", "BTN_DOWN": "#17becf", "BTN_OK": "#9467bd",
       "TFT_CS": "#bcbd22", "TFT_DC": "#7f7f7f", "TFT_RST": "#aec7e8", "TFT_MOSI": "#98df8a", "TFT_SCK": "#ffbb78",
       "MOSI_MCU": "#98df8a", "SCK_MCU": "#ffbb78"}


def dist(a, b):
    (x1, y1), (x2, y2) = hole(a), hole(b)
    return math.hypot(x1 - x2, y1 - y2)


# the top pads of the J1/J2 columns are under the socket bodies: a wire reaches such a pin through a neighbouring
# "tap" hole (column 2 for J1, column 13 for J2) joined to the pin by a solder bridge on the bottom side
TAP_COL = {"J1": 2, "J2": 13}
bridged = {h for br in BRIDGES for h in br}
for net, pins in NETS.items():
    for p in pins:
        ref = p.split(".")[0]
        if ref in TAP_COL and len(pins) > 1:
            h = PIN_HOLE[p]
            if h in bridged:
                continue
            tap = f"{h[0]}{TAP_COL[ref]}"
            assert tap not in PIN_HOLE.values() and tap not in bridged, tap
            BRIDGES.append((h, tap)); bridged |= {h, tap}
# wires: per net, connect the holes of its pins in a short chain (nearest neighbour), bridges already joined
bridge_of = {}
for a, b in BRIDGES:
    bridge_of[a], bridge_of[b] = b, a
WIRES = []
for net, pins in NETS.items():
    # a J1/J2 pin is reached only through its bridged partner (tap or SMD pad)
    holes = sorted({bridge_of.get(PIN_HOLE[p], PIN_HOLE[p]) if p.split(".")[0] in TAP_COL else PIN_HOLE[p] for p in pins})
    # groups already joined by bridges count as one node
    groups = []
    for h in holes:
        g = next((g for g in groups if h in g or bridge_of.get(h) in g), None)
        if g is None:
            groups.append({h})
        else:
            g.add(h)
    if len(groups) < 2:
        continue
    left = [sorted(g) for g in groups]
    chain = [left.pop(0)]
    while left:
        best = min(((i, a, b) for i, g in enumerate(left) for a in chain[-1] for b in g), key=lambda t: dist(t[1], t[2]))
        i, a, b = best
        WIRES.append((net, a, b))
        chain.append(left.pop(i))

# ------------------------------------------------------------------ check against the RevF netlist
parent = {}


def find(x):
    while parent.setdefault(x, x) != x:
        x = parent[x]
    return x


def union(a, b):
    parent[find(a)] = find(b)


for a, b in BRIDGES:
    union(a, b)
for _, a, b in WIRES:
    union(a, b)
errors = []
for net, pins in NETS.items():
    roots = {find(PIN_HOLE[p]) for p in pins}
    if len(roots) != 1:
        errors.append(f"{net} is split: {pins}")
owner = {}
for net, pins in NETS.items():
    for p in pins:
        r = find(PIN_HOLE[p])
        if owner.setdefault(r, net) != net:
            errors.append(f"short between {owner[r]} and {net}")
used = {}
for p, h in PIN_HOLE.items():
    if h in used and used[h] != p:
        errors.append(f"hole {h} used by {used[h]} and {p}")
    used[h] = p
for net, pins in NETS.items():
    for p in pins:
        if p not in PIN_HOLE:
            errors.append(f"{p} ({net}) has no hole")
if errors:
    print("\n".join(errors))
    sys.exit("netlist check FAILED")
print(f"netlist check OK: {len(NETS)} nets, {len(WIRES)} wires, {len(BRIDGES)} solder bridges")

# ------------------------------------------------------------------ drawing
S = 3.4 * 72 / 25.4      # 3.4 : 1


def board(c, ox, oy, mirror, title, copper=True):
    def X(x): return ox + ((BW - x) if mirror else x) * S
    def Y(y): return oy - y * S
    c.setFillColor(HexColor("#2f6f3e") if copper else HexColor("#d9c79a")); c.setStrokeColor(black)
    c.rect(X(0) if not mirror else X(BW), Y(BH), BW * S, BH * S, fill=1)
    c.setFillColor(black); c.setFont("UAB", 13)
    c.drawString(ox, oy + 16, title)
    c.setFont("UA", 6.5)
    for i in range(NC):
        x, _ = hole(f"A{i + 1}")
        c.drawCentredString(X(x), Y(0) + 4, str(i + 1)); c.drawCentredString(X(x), Y(BH) - 9, str(i + 1))
    for j in range(NR):
        _, y = hole(f"{ROWS[j]}1")
        c.drawCentredString(X(-1.6) if not mirror else X(-1.6), Y(y) - 2, ROWS[j])
        c.drawCentredString(X(BW + 1.6), Y(y) - 2, ROWS[j])
    for j in range(NR):
        for i in range(NC):
            x, y = hole(f"{ROWS[j]}{i + 1}")
            if copper:
                c.setFillColor(HexColor("#c8a24a")); c.circle(X(x), Y(y), 0.9 * S, fill=1, stroke=0)
            c.setFillColor(HexColor("#1b1b1b")); c.circle(X(x), Y(y), 0.45 * S, fill=1, stroke=0)
    return X, Y


def label(c, X, Y, x, y, text, size=7, color=white):
    c.setFillColor(color); c.setFont("UAB", size); c.drawCentredString(X(x), Y(y) - size / 3, text)


def draw_smd_and_bridges(c, X, Y):
    for a, b in BRIDGES:
        (x1, y1), (x2, y2) = hole(a), hole(b)
        c.setStrokeColor(HexColor("#d0d0d0")); c.setLineWidth(5)
        c.line(X(x1), Y(y1), X(x2), Y(y2))
    for ref, (a, b, val) in SMD.items():
        (x1, y1), (x2, y2) = hole(a), hole(b)
        ext = 0.8 if ref[0] != "D" else 0.6
        c.setFillColor(HexColor("#3a3a3a")); c.setStrokeColor(white); c.setLineWidth(0.6)
        c.rect(X(min(x1, x2) - ext), Y(y1) - 0.75 * S, (abs(x2 - x1) + 2 * ext) * S, 1.5 * S, fill=1)
        label(c, X, Y, (x1 + x2) / 2, y1 - 1.7, ref, 7.5, HexColor("#ffffff"))
        if ref == "D1":   # cathode band at pad 1
            c.setFillColor(white); c.rect(X(x1) - 0.3 * S, Y(y1) - 0.75 * S, 0.6 * S, 1.5 * S, fill=1, stroke=0)


def page_top(c):
    W, H = landscape(A3)
    X, Y = board(c, 40, H - 60, False,
                 "Бік П'ЯТАЧКІВ (мідь) — модуль ESP32 у гніздах J1/J2, SMD, перемички, усі дроти")
    for ref in ("J1", "J2"):
        pins = CONN[ref][0]
        (x0, y0), (x1, y1) = hole(pins[0]), hole(pins[-1])
        c.setStrokeColor(white); c.setLineWidth(1.2)
        c.rect(X(x0) - 1.4 * S, Y(y1) - 1.4 * S, 2.8 * S, (y1 - y0 + 2.8) * S, fill=0)
        label(c, X, Y, x0, y0 - 2.4, ref, 8)
        c.setFont("UA", 5.5); c.setFillColor(white)
        c.drawCentredString(X(x0), Y(y0) + 0.9 * S + 1, "1")
    (xa, ya), (xb, yb) = hole("A3"), hole("P12")
    c.setDash(4, 3); c.setStrokeColor(HexColor("#9ad0ff")); c.setLineWidth(1)
    c.rect(X(xa - 2.2), Y(yb + 2), (xb - xa + 4.4) * S, (yb - ya + 4) * S)
    c.setDash()
    c.setFont("UA", 7); c.setFillColor(HexColor("#9ad0ff"))
    c.drawString(X(xa - 2), Y(yb + 3.6), "модуль WeAct ESP32-C5-A над гніздами (USB до верхнього краю, як на RevF)")
    # J3..J7 sit on the other side; their pins come through and are soldered here
    for ref, (pins, body, opening, txt) in CONN.items():
        if not body:
            continue
        x0, y0, x1, y1 = body[0] - 50, body[1] - 49.5, body[2] - 50, body[3] - 49.5
        c.setDash(2, 2); c.setStrokeColor(HexColor("#ffe08a")); c.setLineWidth(0.8)
        c.rect(X(x0), Y(y1), (x1 - x0) * S, (y1 - y0) * S); c.setDash()
        label(c, X, Y, (x0 + x1) / 2, y0 + 1.6 if opening != "↑" else y1 - 1.2, f"{ref} (з іншого боку) {opening}", 6.5, HexColor("#ffe08a"))
        for i, h in enumerate(pins):
            x, y = hole(h)
            c.setStrokeColor(HexColor("#ff4040") if i == 0 else HexColor("#ffe08a")); c.setLineWidth(1.2)
            c.rect(X(x) - 0.75 * S, Y(y) - 0.75 * S, 1.5 * S, 1.5 * S, fill=0)
    draw_smd_and_bridges(c, X, Y)
    for net, a, b in WIRES:
        (x1, y1), (x2, y2) = hole(a), hole(b)
        c.setStrokeColor(HexColor(COL.get(net, "#ffffff"))); c.setLineWidth(2.2)
        c.line(X(x1), Y(y1), X(x2), Y(y2))
        c.setFillColor(HexColor(COL.get(net, "#ffffff")))
        c.circle(X(x1), Y(y1), 0.66 * S, fill=1, stroke=0); c.circle(X(x2), Y(y2), 0.66 * S, fill=1, stroke=0)
    lx, ly = 40 + BW * S + 30, H - 70
    c.setFillColor(black); c.setFont("UAB", 11); c.drawString(lx, ly, "Кола (колір дроту)")
    ly -= 16
    for net in sorted(NETS):
        c.setFillColor(HexColor(COL.get(net, "#ffffff"))); c.rect(lx, ly - 2, 18, 8, fill=1, stroke=0)
        c.setFillColor(black); c.setFont("UA", 9); c.drawString(lx + 24, ly, net)
        ly -= 13
    ly -= 8
    c.setFont("UAB", 10); c.drawString(lx, ly, "SMD (на п'ятачках, між двома сусідніми)"); ly -= 13
    c.setFont("UA", 8.5)
    for ref, (a, b, val) in SMD.items():
        c.drawString(lx, ly, f"{ref}: {val} — {a} / {b}"); ly -= 12
    ly -= 6
    c.setFont("UAB", 10); c.drawString(lx, ly, "Перемички (сірі) між сусідніми п'ятачками"); ly -= 13
    c.setFont("UA", 8.5)
    br = [f"{a}—{b}" for a, b in BRIDGES]
    for i in range(0, len(br), 6):
        c.drawString(lx, ly, ",  ".join(br[i:i + 6])); ly -= 12
    ly -= 6
    for n in ["Плата одностороння: мідь — на боці модуля ESP32 (цей вигляд).",
              "Гнізда J1/J2 — на боці п'ятачків, підняти на ~1,5 мм над платою і",
              "пропаяти кожен вивід на його п'ятачку (або гнізда з довгими виводами).",
              "Дроти до виводів гнізд — через відвід (кол. 2 для J1, кол. 13 для J2),",
              "відвід з'єднаний з виводом гнізда перемичкою.",
              "Дроти — ізольований МГТФ 0,2–0,35 мм², під модулем (зазор ~8 мм).",
              "Квадрати — виводи J3–J7, що виходять з іншого боку (червоний — вивід 1);",
              "паяти їх на цих п'ятачках до встановлення модуля ESP32.",
              "D1: смужка катода — до I7; I8 під корпусом D1 не паяти.",
              "Список дротів — аркуш 3."]:
        c.drawString(lx, ly, n); ly -= 12


def page_bottom(c):
    W, H = landscape(A3)
    X, Y = board(c, 40, H - 60, True, "Бік БЕЗ МІДІ (дзеркально) — бокові роз'єми JST XH J3–J7", copper=False)
    for ref, (pins, body, opening, txt) in CONN.items():
        if body:
            x0, y0, x1, y1 = body[0] - 50, body[1] - 49.5, body[2] - 50, body[3] - 49.5
            c.setFillColor(HexColor("#f2f2f2")); c.setStrokeColor(black); c.setLineWidth(0.8)
            c.rect(X(x1), Y(y1), (x1 - x0) * S, (y1 - y0) * S, fill=1)
            label(c, X, Y, (x0 + x1) / 2, (y0 + y1) / 2 + (2.6 if opening == "↑" else -2.6 if opening == "↓" else 0), f"{ref} {opening}", 9, black)
        for i, h in enumerate(pins):
            x, y = hole(h)
            c.setFillColor(HexColor("#d62728") if i == 0 else HexColor("#555555"))
            c.rect(X(x) - 0.6 * S, Y(y) - 0.6 * S, 1.2 * S, 1.2 * S, fill=1, stroke=0)
    lx, ly = 40 + BW * S + 30, H - 70
    c.setFillColor(black); c.setFont("UAB", 11); c.drawString(lx, ly, "Бік без міді"); ly -= 16
    c.setFont("UA", 8.5)
    for ref, (pins, body, opening, txt) in CONN.items():
        if body:
            c.drawString(lx, ly, f"{ref}: {txt}, вивід 1 = {pins[0]} (червоний)"); ly -= 12
    ly -= 6
    for n in ["Роз'єми J3–J7 — бокові S*B-XH-A, на тих самих місцях і в тому самому",
              "напрямку, що й на RevF (стрілка — бік, з якого вставляється вилка XHP).",
              "Виводи проходять наскрізь і паяються з боку п'ятачків.",
              "Крок XH 2,5 мм у сітці 2,54 мм: у 8-контактного J4 злегка розвести виводи.",
              "Вигляд дзеркальний: колонка 1 праворуч.",
              "Сірі квадрати в колонках 3 і 12 — кінці виводів гнізд J1/J2 (не паяти тут)."]:
        c.drawString(lx, ly, n); ly -= 12


def page_list(c, revf_shift):
    W, H = landscape(A3)
    c.setFillColor(black); c.setFont("UAB", 14)
    c.drawString(40, H - 50, "Монтажна плата 55×70 мм (20×27 отворів, крок 2,54) — плата-носій RevF: список дротів і перевірка")
    c.setFont("UA", 9)
    y = H - 75
    c.drawString(40, y, f"Перевірка: усі {len(NETS)} кіл RevF відтворено, коротких замикань між колами немає "
                        f"({len(WIRES)} дротів, {len(BRIDGES)} перемички). Розмітка: ряд A–T + колонка 1–27, вигляд зверху.")
    y -= 22
    c.setFont("UAB", 9)
    cols = [40, 75, 200, 260, 320]
    for x, t in zip(cols, ["№", "Коло", "Від", "До", "Довжина, мм"]):
        c.drawString(x, y, t)
    c.setFont("UA", 9)
    y -= 14
    for i, (net, a, b) in enumerate(sorted(WIRES, key=lambda w: (w[0], w[1]))):
        if y < 60:
            y = H - 97; cols = [x + 400 for x in cols]
            c.setFont("UAB", 9)
            for x, t in zip(cols, ["№", "Коло", "Від", "До", "Довжина, мм"]):
                c.drawString(x, y + 14, t)
            c.setFont("UA", 9)
        c.setFillColor(HexColor(COL.get(net, "#000000"))); c.rect(cols[0] - 12, y - 1, 8, 8, fill=1, stroke=0)
        c.setFillColor(black)
        for x, t in zip(cols, [str(i + 1), net, a, b, f"{dist(a, b) + 8:.0f}"]):
            c.drawString(x, y, t)
        y -= 13
    # pin map
    x0 = 700
    yy = H - 115
    c.setFont("UAB", 10); c.drawString(x0, yy + 14, "Виводи → отвори")
    c.setFont("UA", 8)
    for net in sorted(NETS):
        line = f"{net}: " + ", ".join(f"{p}={PIN_HOLE[p]}" for p in NETS[net])
        while line:
            c.drawString(x0, yy, line[:88]); line = line[88:]; yy -= 11
        yy -= 2
    yy -= 10
    c.setFont("UAB", 10); c.drawString(x0, yy, "Відхилення від RevF (зсув виводів при прив'язці до сітки), мм"); yy -= 13
    c.setFont("UA", 8)
    for k, v in revf_shift.items():
        c.drawString(x0, yy, f"{k}: ΔX {v[0]:+.2f}, ΔY {v[1]:+.2f}"); yy -= 11
    yy -= 8
    for n in ["Сітка отворів вважається відцентрованою на платі; якщо поля на вашій платі",
              "інші, роз'єми й модуль зсунуться на ту саму величину.",
              "Гнізда J1/J2 підняті ~1,5 мм: модуль ESP32 вищий на стільки ж (до TFT лишається ~1 мм).",
              "Плата 55 мм проти 54 мм у RevF: паз корпусу JKBH-100-001 — підпиляти ~1 мм",
              "по довгих сторонах або сточити край монтажки до 54 мм (рядки A і T — без деталей).",
              "Перед увімкненням: прозвонити +5V_IN, +5V_WEACT, +3V3 на GND — без короткого.",
              "D1 (SS14): смужка катода — до I7 (живлення модуля, +5V_WEACT)."]:
        c.drawString(x0, yy, n); yy -= 11


# RevF -> perfboard pin shifts (RevF board origin (50, 50); perfboard centred, origin (50, 49.5))
REVF_PIN1 = {"J1": (56.00, 53.00), "J2": (78.86, 53.00), "J3": (74.25, 61.49), "J4": (98.00, 65.75),
             "J5": (115.00, 87.27), "J6": (74.25, 90.00), "J7": (103.50, 87.27)}
shift = {}
for ref, (x, y) in REVF_PIN1.items():
    hx, hy = hole(CONN[ref][0][0])
    shift[ref] = (hx + 50 - x, hy + 49.5 - y)

out = HERE / "Perfboard_55x70_RevF.pdf"
c = canvas.Canvas(str(out), pagesize=landscape(A3))
c.setTitle("Монтажна плата 55×70 — плата-носій RevF")
page_top(c); c.showPage()
page_bottom(c); c.showPage()
page_list(c, shift); c.showPage()
c.save()
with open(HERE / "wires_55x70.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["№", "коло", "від", "до", "довжина_мм"])
    for i, (net, a, b) in enumerate(sorted(WIRES, key=lambda w: (w[0], w[1]))):
        w.writerow([i + 1, net, a, b, round(dist(a, b) + 8)])
print("written", out)
for k, v in shift.items():
    print(k, "shift %.2f %.2f" % v)
