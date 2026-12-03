#!/usr/bin/env python3
"""TEMPORARY perfboard version of the JK BMS carrier RevF.

Board: 55 x 70 mm, 20 x 27 isolated pads on ONE side, 2.54 mm pitch.
  Pad side  : ESP32 module in raised 1x16 sockets J1/J2, all wires (soldered to the pads).
  Bare side : JST XH side-entry J3..J7 at the RevF positions, D1 1N5819, R1 4.7k, R2 10k (through-hole).
Simplified against RevF: no 33-ohm series resistors (SCK and MOSI go straight to the TFT), no capacitors.

Writes Perfboard_55x70_RevF.pdf (pad side, bare side, wire list) and wires_55x70.csv, and checks the wiring
against the RevF netlist (with the simplifications above): every net joined, no shorts, no hole used twice.
Hole names: row letter A..T (top to bottom) + column 1..27 (left to right, seen from the PAD side).
"""
import csv, re, sys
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


# ------------------------------------------------------------------ placement
CONN = {  # ref: (pins 1..n, body rectangle in RevF board coordinates, opening side, label)
    "J1": ([f"{ROWS[i]}3" for i in range(16)], None, None, "гніздо 1×16 — ESP32, лівий ряд"),
    "J2": ([f"{ROWS[i]}12" for i in range(16)], None, None, "гніздо 1×16 — ESP32, правий ряд"),
    "J3": (["D10", "C10"], (65.14, 55.04, 77.65, 63.44), "←", "S2B-XH-A: 1=+5V 2=GND"),
    "J4": ([f"F{c}" for c in range(19, 27)], (94.75, 55.87, 118.15, 68.38), "↑", "S8B-XH-A: TFT"),
    "J5": (["O26", "O25", "O24"], (107.53, 85.61, 118.43, 98.13), "↓", "S3B-XH-A: DS18B20"),
    "J6": (["P10", "O10", "N10"], (65.14, 83.02, 77.65, 93.92), "←", "S3B-XH-A: реле"),
    "J7": (["O21", "O20", "O19", "O18"], (92.33, 85.61, 105.73, 98.13), "↓", "S4B-XH-A: кнопки"),
}
# through-hole parts on the bare side, leads 4 holes apart (10.16 mm): ref -> (lead 1, lead 2, description)
THT = {
    "D1": ("H5", "H9", "1N5819 (DO-41): катод (смужка) H5 → +5V модуля, анод H9 ← +5V"),
    "R2": ("K9", "K5", "10 кОм 0,25 Вт: K9 вхід реле, K5 GND"),
    "R1": ("K21", "K25", "4,7 кОм 0,25 Вт: K21 +3V3, K25 лінія DS18B20"),
}
PIN_HOLE = {}
for ref, (pins, *_) in CONN.items():
    for i, h in enumerate(pins):
        PIN_HOLE[f"{ref}.{i + 1}"] = h
for ref, (a, b, _) in THT.items():
    PIN_HOLE[f"{ref}.1"], PIN_HOLE[f"{ref}.2"] = a, b
# RevF pin numbers: D1.1 = cathode (+5V_WEACT), D1.2 = anode (+5V_IN); R1.1 = +3V3, R1.2 = ONEWIRE;
# R2.1 = RELAY_IN, R2.2 = GND


# ------------------------------------------------------------------ netlist of RevF, simplified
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
REMOVED = ("C1.", "C2.", "C3.", "R4.", "R5.")
NETS = {n: [p for p in v if not p.startswith(REMOVED)] for n, v in NETS.items()}
NETS["TFT_SCK"] += NETS.pop("SCK_MCU")      # R4 (33 ohm) replaced by a wire
NETS["TFT_MOSI"] += NETS.pop("MOSI_MCU")    # R5 (33 ohm) replaced by a wire
NETS = {n: v for n, v in NETS.items() if len(v) > 1}

COL = {"GND": "#111111", "+3V3": "#e02020", "+5V_IN": "#ff8c00", "+5V_WEACT": "#d63fa0", "ONEWIRE": "#1e9e3a",
       "RELAY_IN": "#8b4513", "BTN_UP": "#1f5fd0", "BTN_DOWN": "#00a6c8", "BTN_OK": "#7b3fc4",
       "TFT_CS": "#9a9a00", "TFT_DC": "#5a5a5a", "TFT_RST": "#4f8fd8", "TFT_MOSI": "#55b04a", "TFT_SCK": "#e0a000"}
NET_UA = {"GND": "загальний", "+3V3": "3,3 В", "+5V_IN": "5 В від DC/DC (до діода)", "+5V_WEACT": "5 В модуля (після діода)",
          "ONEWIRE": "лінія DS18B20", "RELAY_IN": "керування реле", "BTN_UP": "кнопка ВГОРУ", "BTN_DOWN": "кнопка ВНИЗ",
          "BTN_OK": "кнопка OK", "TFT_CS": "TFT CS", "TFT_DC": "TFT DC", "TFT_RST": "TFT RST", "TFT_MOSI": "TFT MOSI",
          "TFT_SCK": "TFT SCK"}


def manhattan(a, b):
    (x1, y1), (x2, y2) = hole(a), hole(b)
    return abs(x1 - x2) + abs(y1 - y2)


# wires: per net, a short chain (nearest neighbour) through the holes of its pins
WIRES = []
for net in sorted(NETS, key=lambda n: list(COL).index(n)):
    left = sorted({PIN_HOLE[p] for p in NETS[net]})
    chain = [left.pop(0)]
    while left:
        a, b = min(((a, b) for a in chain for b in left), key=lambda t: manhattan(*t))
        WIRES.append((net, a, b))
        chain.append(b); left.remove(b)

# ------------------------------------------------------------------ check
parent = {}


def find(x):
    while parent.setdefault(x, x) != x:
        x = parent[x]
    return x


for _, a, b in WIRES:
    parent[find(a)] = find(b)
errors, owner, used = [], {}, {}
for net, pins in NETS.items():
    if len({find(PIN_HOLE[p]) for p in pins}) != 1:
        errors.append(f"{net} is split")
    for p in pins:
        r = find(PIN_HOLE[p])
        if owner.setdefault(r, net) != net:
            errors.append(f"short between {owner[r]} and {net}")
for p, h in PIN_HOLE.items():
    if used.setdefault(h, p) != p:
        errors.append(f"hole {h} used by {used[h]} and {p}")
for ref, (a, b, _) in THT.items():      # a body must not lie over another lead
    r = a[0]; c0, c1 = sorted((int(a[1:]), int(b[1:])))
    for c in range(c0 + 1, c1):
        if f"{r}{c}" in used:
            errors.append(f"{ref} body covers {r}{c}")
if errors:
    print("\n".join(errors)); sys.exit("check FAILED")
print(f"check OK: {len(NETS)} nets, {len(WIRES)} wires, no shorts")

# ------------------------------------------------------------------ drawing
S = 3.4 * 72 / 25.4


def board(c, ox, oy, mirror, title, copper):
    def X(x): return ox + ((BW - x) if mirror else x) * S
    def Y(y): return oy - y * S
    c.setFillColor(HexColor("#2f6f3e") if copper else HexColor("#d9c79a")); c.setStrokeColor(black); c.setLineWidth(1)
    c.rect(X(BW) if mirror else X(0), Y(BH), BW * S, BH * S, fill=1)
    c.setFillColor(black); c.setFont("UAB", 13); c.drawString(ox, oy + 16, title)
    c.setFont("UAB", 7)
    for i in range(NC):
        x, _ = hole(f"A{i + 1}")
        c.drawCentredString(X(x), Y(0) + 4, str(i + 1)); c.drawCentredString(X(x), Y(BH) - 10, str(i + 1))
    for j in range(NR):
        _, y = hole(f"{ROWS[j]}1")
        for xx in (-1.8, BW + 1.8):
            c.drawCentredString(X(xx), Y(y) - 2.5, ROWS[j])
    for j in range(NR):
        for i in range(NC):
            x, y = hole(f"{ROWS[j]}{i + 1}")
            if copper:
                c.setFillColor(HexColor("#b8964a")); c.circle(X(x), Y(y), 0.85 * S, fill=1, stroke=0)
            c.setFillColor(HexColor("#1b1b1b")); c.circle(X(x), Y(y), 0.4 * S, fill=1, stroke=0)
    return X, Y


def text(c, x, y, t, size=8, bold=False, color=black, centre=False):
    c.setFillColor(color); c.setFont("UAB" if bold else "UA", size)
    (c.drawCentredString if centre else c.drawString)(x, y, t)


def body_rect(ref):
    b = CONN[ref][1]
    return b[0] - 50, b[1] - 49.5, b[2] - 50, b[3] - 49.5


LANES = (-0.42, 0.0, 0.42)      # three lanes inside each channel between two rows / columns of holes
_htrack, _vtrack, ROUTES = {}, {}, {}


def _free(tracks, key, lo, hi):
    return all(hi < a - 0.6 or lo > b + 0.6 for a, b in tracks.get(key, []))


def route_all():
    """orthogonal routes: a -> along a's column to a row channel -> along it -> down a column channel next to b -> b.
    Each horizontal and vertical run gets its own channel lane so that no two wires lie on top of each other."""
    order = sorted(range(len(WIRES)), key=lambda i: -manhattan(WIRES[i][1], WIRES[i][2]))
    for i in order:
        net, a, b = WIRES[i]
        (x1, y1), (x2, y2) = hole(a), hole(b)
        if abs(y1 - y2) < 1e-6 or abs(x1 - x2) < 1e-6:
            ROUTES[i] = [(x1, y1), (x2, y2)]
            continue
        r1, r2 = sorted((ROWS.index(a[0]), ROWS.index(b[0])))
        side = 1 if x1 > x2 else -1
        best = None
        # candidate row channels between the two rows, nearest to a first
        chans = sorted(range(max(0, r1 - 1), min(NR - 1, r2 + 1)), key=lambda k: abs(k + 0.5 - ROWS.index(a[0])))
        for k in chans:
            for ln in LANES:
                yh = MY + (k + 0.5) * P + ln
                xv0 = x2 + side * P / 2
                for vl in LANES:
                    xv = xv0 + vl
                    lo, hi = sorted((x1, xv))
                    vlo, vhi = sorted((yh, y2))
                    if _free(_htrack, round(yh, 3), lo, hi) and _free(_vtrack, round(xv, 3), vlo, vhi):
                        best = (yh, xv); break
                if best: break
            if best: break
        if not best:
            best = (MY + (r1 + 0.5) * P, x2 + side * P / 2)
        yh, xv = best
        _htrack.setdefault(round(yh, 3), []).append(tuple(sorted((x1, xv))))
        _vtrack.setdefault(round(xv, 3), []).append(tuple(sorted((yh, y2))))
        ROUTES[i] = [(x1, y1), (x1, yh), (xv, yh), (xv, y2), (x2, y2)]


def wire_path(i, a, b):
    if not ROUTES:
        route_all()
    pts = ROUTES[i]
    # number badge: on the longest segment, shifted along it by the wire index so badges do not collide
    segs = list(zip(pts, pts[1:]))
    s0, s1 = max(segs, key=lambda s: abs(s[0][0] - s[1][0]) + abs(s[0][1] - s[1][1]))
    t = 0.3 + 0.4 * ((i * 0.618) % 1)
    return pts, (s0[0] + (s1[0] - s0[0]) * t, s0[1] + (s1[1] - s0[1]) * t)


def page_pad(c):
    W, H = landscape(A3)
    X, Y = board(c, 40, H - 60, False, "1. Бік П'ЯТАЧКІВ — модуль ESP32 (гнізда J1/J2) і всі дроти", True)
    for ref in ("J1", "J2"):
        pins = CONN[ref][0]
        (x0, y0), (x1, y1) = hole(pins[0]), hole(pins[-1])
        c.setStrokeColor(white); c.setLineWidth(1.4)
        c.roundRect(X(x0) - 1.35 * S, Y(y1) - 1.35 * S, 2.7 * S, (y1 - y0 + 2.7) * S, 3, fill=0)
        text(c, X(x0), Y(y0 - 2.6), ref, 9, True, white, True)
        c.setFillColor(HexColor("#ff4040")); c.rect(X(x0) - 0.55 * S, Y(y0) - 0.55 * S, 1.1 * S, 1.1 * S, fill=1, stroke=0)
    (xa, ya), (xb, yb) = hole("A3"), hole("P12")
    c.setDash(5, 3); c.setStrokeColor(HexColor("#a9d6ff")); c.setLineWidth(1.1)
    c.rect(X(xa - 2.4), Y(yb + 2.4), (xb - xa + 4.8) * S, (yb - ya + 4.8) * S); c.setDash()
    text(c, X(xa - 2.2), Y(yb + 4.0), "контур модуля WeAct ESP32-C5-A", 7, False, HexColor("#a9d6ff"))
    for ref, (pins, body, opening, _) in CONN.items():      # leads coming through from the bare side
        if not body:
            continue
        for i, h in enumerate(pins):
            x, y = hole(h)
            c.setStrokeColor(HexColor("#ff4040") if i == 0 else HexColor("#ffe08a")); c.setLineWidth(1.4)
            c.rect(X(x) - 0.8 * S, Y(y) - 0.8 * S, 1.6 * S, 1.6 * S, fill=0)
        hx, hy = hole(pins[0]); hx2, _ = hole(pins[-1])
        ty = hy + (2.3 if opening != "↓" else -1.6)
        text(c, X((hx + hx2) / 2) + (0 if opening in "↑↓" else -26), Y(ty) - 2, f"виводи {ref}", 7, True, HexColor("#ffe08a"), True)
    for ref, (a, b, _) in THT.items():
        for h in (a, b):
            x, y = hole(h)
            c.setStrokeColor(HexColor("#7fffd4")); c.setLineWidth(1.4)
            c.circle(X(x), Y(y), 1.0 * S, fill=0)
        (x1, y1), (x2, y2) = hole(a), hole(b)
        text(c, X((x1 + x2) / 2), Y(y1 - 1.5), f"виводи {ref}", 7, True, HexColor("#7fffd4"), True)
    for i, (net, a, b) in enumerate(WIRES):      # wires: orthogonal, coloured, numbered
        pts, mid = wire_path(i, a, b)
        col = HexColor(COL[net])
        p = c.beginPath(); p.moveTo(X(pts[0][0]), Y(pts[0][1]))
        for q in pts[1:]:
            p.lineTo(X(q[0]), Y(q[1]))
        c.setLineJoin(1); c.setLineCap(1)
        c.setStrokeColor(white); c.setLineWidth(3.8); c.drawPath(p, stroke=1, fill=0)
        c.setStrokeColor(col); c.setLineWidth(2.3); c.drawPath(p, stroke=1, fill=0)
        for q in (pts[0], pts[-1]):
            c.setFillColor(col); c.circle(X(q[0]), Y(q[1]), 0.62 * S, fill=1, stroke=0)
        c.setFillColor(white); c.setStrokeColor(col); c.setLineWidth(1.3)
        c.circle(X(mid[0]), Y(mid[1]), 5.4, fill=1, stroke=1)
        text(c, X(mid[0]), Y(mid[1]) - 2.4, str(i + 1), 6.5, True, black, True)
    lx, ly = 40 + BW * S + 28, H - 70
    text(c, lx, ly, "Дроти за колами (номер — у кружечку на дроті)", 11, True); ly -= 16
    for net in sorted(NETS, key=lambda n: list(COL).index(n)):
        nums = [str(i + 1) for i, w in enumerate(WIRES) if w[0] == net]
        c.setFillColor(HexColor(COL[net])); c.rect(lx, ly - 2, 18, 8, fill=1, stroke=0)
        text(c, lx + 24, ly, f"{net} — {NET_UA[net]}: № {', '.join(nums)}", 8.5)
        ly -= 12.5
    ly -= 8
    for n in ["Плата одностороння; цей бік — з п'ятачками (мідь).",
              "Гнізда J1/J2 підняти на ~1,5 мм над платою, щоб пропаяти виводи;",
              "дріт паяти на той самий п'ятачок, що й вивід гнізда.",
              "Дроти — МГТФ 0,12–0,35 мм², лежать між рядами отворів;",
              "номер у кружечку збігається зі списком на аркуші 3.",
              "Червоний квадрат — вивід 1. Жовті квадрати — виводи роз'ємів J3–J7,",
              "бірюзові кола — виводи D1, R1, R2 (усі вони стоять з іншого боку).",
              "Порядок: роз'єми, D1, R1, R2 → гнізда → дроти → модуль ESP32."]:
        text(c, lx, ly, n, 8.5); ly -= 12


def page_bare(c):
    W, H = landscape(A3)
    X, Y = board(c, 40, H - 60, True, "2. Бік БЕЗ МІДІ (дзеркально) — роз'єми JST XH J3–J7, D1, R1, R2", False)
    for ref, (pins, body, opening, txt) in CONN.items():
        if body:
            x0, y0, x1, y1 = body_rect(ref)
            c.setFillColor(HexColor("#f4f4f4")); c.setStrokeColor(black); c.setLineWidth(1)
            c.rect(X(x1), Y(y1), (x1 - x0) * S, (y1 - y0) * S, fill=1)
            dy = 2.8 if opening == "↑" else -2.8 if opening == "↓" else 0
            text(c, X((x0 + x1) / 2), Y((y0 + y1) / 2 + dy) - 3, f"{ref} {opening}", 10, True, black, True)
        for i, h in enumerate(pins):
            x, y = hole(h)
            col = (HexColor("#d62728") if i == 0 else HexColor("#555555")) if body else HexColor("#9a9a9a")
            c.setFillColor(col); c.rect(X(x) - 0.6 * S, Y(y) - 0.6 * S, 1.2 * S, 1.2 * S, fill=1, stroke=0)
    for ref, (a, b, val) in THT.items():
        (x1, y1), (x2, y2) = hole(a), hole(b)
        c.setStrokeColor(HexColor("#8a8a8a")); c.setLineWidth(1.6)
        c.line(X(x1), Y(y1), X(x2), Y(y2))
        bl = 5.2 if ref == "D1" else 6.3
        xm = (x1 + x2) / 2
        c.setFillColor(HexColor("#222222") if ref == "D1" else HexColor("#c9a777")); c.setStrokeColor(black); c.setLineWidth(0.8)
        c.roundRect(X(xm + bl / 2), Y(y1) - 1.2 * S, bl * S, 2.4 * S, 4, fill=1)
        if ref == "D1":      # cathode band at the end towards lead 1
            xc = xm + (bl / 2 - 0.8) * (1 if x1 > x2 else -1)
            c.setFillColor(HexColor("#d0d0d0")); c.rect(X(xc) - 0.35 * S, Y(y1) - 1.2 * S, 0.7 * S, 2.4 * S, fill=1, stroke=0)
        for h in (a, b):
            x, y = hole(h)
            c.setFillColor(HexColor("#555555")); c.circle(X(x), Y(y), 0.55 * S, fill=1, stroke=0)
        text(c, X(xm), Y(y1 - 2.0), ref, 10, True, black, True)
    lx, ly = 40 + BW * S + 28, H - 70
    text(c, lx, ly, "Бік без міді", 11, True); ly -= 16
    for ref, (pins, body, opening, txt) in CONN.items():
        if body:
            text(c, lx, ly, f"{ref}: {txt}; вивід 1 = {pins[0]} (червоний)", 8.5); ly -= 12
    ly -= 4
    for ref, (a, b, val) in THT.items():
        text(c, lx, ly, f"{ref}: {val}", 8.5); ly -= 12
    ly -= 6
    for n in ["Роз'єми — бокові S*B-XH-A, на тих самих місцях і в тому самому напрямку,",
              "що й на RevF; стрілка — бік, з якого вставляється вилка XHP.",
              "Усі виводи проходять наскрізь і паяються з боку п'ятачків (аркуш 1).",
              "D1, R1, R2 — вивідні, лежать на платі, виводи з кроком 10,16 мм (4 отвори).",
              "D1: смужка катода — до H5 (бік гнізда J1).",
              "У 8-контактного J4 крок 2,5 мм у сітці 2,54 мм — злегка розвести виводи.",
              "Сірі квадрати в колонках 3 і 12 — кінці виводів гнізд J1/J2.",
              "Вигляд дзеркальний: колонка 1 праворуч."]:
        text(c, lx, ly, n, 8.5); ly -= 12


def page_list(c, shift):
    W, H = landscape(A3)
    text(c, 40, H - 50, "3. Монтажна плата 55×70 (20×27, крок 2,54, п'ятачки з одного боку) — список дротів", 14, True)
    text(c, 40, H - 72, f"Перевірка за нетлістом RevF (без 33 Ом і без конденсаторів): {len(NETS)} кіл з'єднано, "
                        f"замикань немає, {len(WIRES)} дротів. Отвір: ряд A–T + колонка 1–27, вигляд з боку п'ятачків.", 9)
    y = H - 100
    cols = [40, 70, 160, 330, 380, 430]
    for x, t in zip(cols, ["№", "Коло", "Призначення", "Від", "До", "Довжина, мм"]):
        text(c, x, y, t, 9.5, True)
    y -= 16
    for i, (net, a, b) in enumerate(WIRES):
        c.setFillColor(HexColor(COL[net])); c.rect(cols[0] - 14, y - 1, 9, 9, fill=1, stroke=0)
        for x, t in zip(cols, [str(i + 1), net, NET_UA[net], a, b, f"{manhattan(a, b) + 10:.0f}"]):
            text(c, x, y, t, 9.5)
        y -= 15
    x0, yy = 600, H - 100
    text(c, x0, yy, "Виводи → отвори", 10.5, True); yy -= 15
    for net in sorted(NETS, key=lambda n: list(COL).index(n)):
        line = f"{net}: " + ", ".join(f"{p}={PIN_HOLE[p]}" for p in NETS[net])
        while line:
            text(c, x0, yy, line[:95], 8.5); line = line[95:]; yy -= 11.5
        yy -= 2
    yy -= 10
    text(c, x0, yy, "Відмінності від плати RevF", 10.5, True); yy -= 14
    for n in ["• Без R4, R5 (33 Ом): SCK і MOSI модуля з'єднані з TFT напряму.",
              "• Без C1, C2, C3: живлення модуля — від його власних конденсаторів.",
              "• D1 — вивідний 1N5819 замість SS14; R1, R2 — вивідні 0,25 Вт.",
              "• Плата 55 мм проти 54 мм: паз корпусу підпиляти ~1 мм (ряди A і T вільні).",
              "• Гнізда підняті на ~1,5 мм: модуль ESP32 вищий на стільки ж.",
              "• Зсув виводів від RevF (прив'язка до сітки, сітка відцентрована), мм:"]:
        text(c, x0, yy, n, 9); yy -= 12.5
    for k, v in shift.items():
        text(c, x0 + 14, yy, f"{k}: ΔX {v[0]:+.2f}, ΔY {v[1]:+.2f}", 8.5); yy -= 11
    yy -= 8
    text(c, x0, yy, "Перед увімкненням прозвонити на GND: +5V_IN, +5V_WEACT, +3V3 — без короткого.", 9)


REVF_PIN1 = {"J1": (56.00, 53.00), "J2": (78.86, 53.00), "J3": (74.25, 61.49), "J4": (98.00, 65.75),
             "J5": (115.00, 87.27), "J6": (74.25, 90.00), "J7": (103.50, 87.27)}
shift = {}
for ref, (x, y) in REVF_PIN1.items():
    hx, hy = hole(CONN[ref][0][0])
    shift[ref] = (hx + 50 - x, hy + 49.5 - y)

out = HERE / "Perfboard_55x70_RevF.pdf"
c = canvas.Canvas(str(out), pagesize=landscape(A3))
c.setTitle("ТИМЧАСОВО: монтажна плата 55×70 — плата-носій RevF")
page_pad(c); c.showPage()
page_bare(c); c.showPage()
page_list(c, shift); c.showPage()
c.save()
with open(HERE / "wires_55x70.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["№", "коло", "від", "до", "довжина_мм"])
    for i, (net, a, b) in enumerate(WIRES):
        w.writerow([i + 1, net, a, b, round(manhattan(a, b) + 10)])
print("written", out)
