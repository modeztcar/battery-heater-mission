"""Drawing-sheet primitives for the ISO design documentation (tools/build_kd_iso.py).

ISO 5457 sheet + frame (20 mm filing margin, 10 mm elsewhere, centring marks), ISO 7200 title block
(180 mm wide), ISO 128-20 line types, ISO 128-30 / ISO 5456-2 first-angle views from hidden-line removal,
ISO 129-1 dimensions (reference dimensions in parentheses), ISO 5455 scales.
"""
import math
from pathlib import Path

import cadquery as cq
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
for name, f in (("UA", FONT), ("UAB", FONT.replace("Sans.ttf", "Sans-Bold.ttf")),
                ("UAC", FONT)):
    if name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(name, f))

A3 = (420, 297)
A4P = (210, 297)
THICK, THIN = 0.5, 0.25
SCALES = [10, 5, 2, 1, 1 / 2, 1 / 5, 1 / 10, 1 / 20]

# first-angle views: name -> (eye direction, screen x direction); screen y = eye x xdir
VIEWS = {"front": ((0, -1, 0), (1, 0, 0)), "top": ((0, 0, 1), (1, 0, 0)), "left": ((-1, 0, 0), (0, -1, 0)),
         "bottom": ((0, 0, -1), (1, 0, 0))}


def scale_label(s):
    return f"{int(s)}:1" if s >= 1 else f"1:{round(1 / s)}"


def hlr(shape, view):
    eye, xdir = VIEWS[view]
    algo = HLRBRep_Algo()
    algo.Add(shape.wrapped)
    algo.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*eye), gp_Dir(*xdir))))
    algo.Update()
    algo.Hide()
    h = HLRBRep_HLRToShape(algo)

    def lines(compounds):
        out = []
        for c in compounds:
            if c is None or c.IsNull():
                continue
            for e in cq.Shape.cast(c).Edges():
                try:
                    pts = e.discretize(Deflection=0.05) if e.geomType() != "LINE" else [e.startPoint(), e.endPoint()]
                except Exception:
                    pts = [e.startPoint(), e.endPoint()]
                out.append([(p.x, p.y) for p in pts])
        return out
    vis = lines([h.VCompound(), h.Rg1LineVCompound(), h.OutLineVCompound()])
    hid = lines([h.HCompound(), h.OutLineHCompound()])
    allp = [p for pl in vis for p in pl] or [(0, 0)]
    xs, ys = [p[0] for p in allp], [p[1] for p in allp]
    return {"vis": vis, "hid": hid, "box": (min(xs), min(ys), max(xs), max(ys))}


class Sheet:
    """One PDF; pages share the title-block data. Coordinates in mm from the sheet's lower-left corner."""

    def __init__(self, path, size, tb):
        self.size, self.tb = size, tb
        self.c = canvas.Canvas(str(path), pagesize=(size[0] * mm, size[1] * mm))
        self.c.setTitle(f"{tb['number']} {tb['title']}")
        self.c.setAuthor(tb.get("created", ""))
        self.page_no = 0

    # --- primitives
    def line(self, x1, y1, x2, y2, w=THIN, dash=None):
        c = self.c
        c.setLineWidth(w * mm)
        c.setDash([d * mm for d in dash] if dash else [])
        c.line(x1 * mm, y1 * mm, x2 * mm, y2 * mm)
        c.setDash([])

    def rect(self, x, y, w, h, lw=THIN, fill=None):
        c = self.c
        c.setLineWidth(lw * mm)
        if fill:
            c.setFillColorRGB(*fill)
        c.rect(x * mm, y * mm, w * mm, h * mm, stroke=1, fill=1 if fill else 0)
        c.setFillColorRGB(0, 0, 0)

    def text(self, x, y, s, size=3.5, font="UA", anchor="l", angle=0):
        c = self.c
        c.saveState()
        c.translate(x * mm, y * mm)
        c.rotate(angle)
        c.setFont(font, size * mm * 0.9)
        f = {"l": c.drawString, "c": c.drawCentredString, "r": c.drawRightString}[anchor]
        f(0, 0, str(s))
        c.restoreState()

    def wrap(self, x, y, s, width, size=3.0, lead=1.35, font="UA"):
        """Draw wrapped text downward from (x, y); returns the y after the last line."""
        words, line, lines = str(s).split(), "", []
        for w in words:
            t = (line + " " + w).strip()
            if pdfmetrics.stringWidth(t, font, size * mm * 0.9) / mm > width and line:
                lines.append(line)
                line = w
            else:
                line = t
        if line:
            lines.append(line)
        for ln in lines:
            self.text(x, y, ln, size, font)
            y -= size * lead
        return y

    def image(self, path, x, y, w, h):
        from reportlab.lib.utils import ImageReader
        im = ImageReader(str(path))
        iw, ih = im.getSize()
        k = min(w / iw, h / ih)
        self.c.drawImage(im, (x + (w - iw * k) / 2) * mm, (y + (h - ih * k) / 2) * mm, iw * k * mm, ih * k * mm)

    # --- ISO 5457 frame and ISO 7200 title block
    def new_page(self, sheet_title=None):
        if self.page_no:
            self.c.showPage()
        self.page_no += 1
        W, H = self.size
        self.rect(0, 0, W, H, 0.1)
        self.rect(20, 10, W - 30, H - 20, 0.7)
        for x, y, dx, dy in ((W / 2, 10, 0, -5), (W / 2, H - 10, 0, 5), (20, H / 2, -5, 0), (W - 10, H / 2, 5, 0)):
            self.line(x, y, x + dx, y + dy, 0.7)
        self.title_block(sheet_title)
        return self

    def title_block(self, sheet_title):
        tb, W = self.tb, self.size[0]
        x0, y0, w = W - 10 - 180, 10, 180
        rows = [9, 9, 9, 9]
        h = sum(rows)
        self.rect(x0, y0, w, h, 0.5)
        y = y0
        for r in rows[:-1]:
            y += r
            self.line(x0, y, x0 + w, y, THIN)
        # row 1 (bottom): identification | revision | date | language | sheet
        cols = [(0, 88, "Позначення / Identification number", tb["number"], "UAB", 4.2),
                (88, 14, "Ревізія", tb["revision"], "UAB", 4.2), (102, 30, "Дата випуску", tb["date"], "UA", 3.4),
                (132, 14, "Мова", tb.get("lang", "uk"), "UA", 3.4),
                (146, 34, "Аркуш", f"{self.page_no}/{tb.get('sheets', '')}".rstrip("/"), "UA", 3.4)]
        self._cells(x0, y0, 9, cols)
        # row 2: title (spans) | document type
        self._cells(x0, y0 + 9, 9, [(0, 120, "Назва / Title", sheet_title or tb["title"], "UAB", 3.6),
                                    (120, 60, "Тип документа", tb["doctype"], "UA", 3.0)])
        # row 3: owner | status | material / scale
        self._cells(x0, y0 + 18, 9, [(0, 60, "Власник / Legal owner", tb.get("owner", ""), "UA", 3.0),
                                     (60, 60, "Статус документа", tb.get("status", ""), "UA", 3.0),
                                     (120, 30, "Масштаб", tb.get("scale", "—"), "UA", 3.4),
                                     (150, 30, "Проєкція", "", "UA", 3.0)])
        if tb.get("scale", "—") != "—":
            self.projection_symbol(x0 + 160, y0 + 19.2)
        # row 4: created | approved | technical reference
        self._cells(x0, y0 + 27, 9, [(0, 60, "Створив / Created by", tb.get("created", ""), "UA", 3.0),
                                     (60, 50, "Затвердив / Approved by", tb.get("approved", ""), "UA", 3.0),
                                     (110, 70, "Технічна довідка", tb.get("reference", ""), "UA", 2.8)])

    def _cells(self, x0, y0, h, cols):
        for dx, w, label, value, font, size in cols:
            if dx:
                self.line(x0 + dx, y0, x0 + dx, y0 + h, THIN)
            self.text(x0 + dx + 1, y0 + h - 2.3, label, 1.8, "UAC")
            v, s = str(value), size
            while s > 1.8 and pdfmetrics.stringWidth(v, font, s * mm * 0.9) / mm > w - 2:
                s -= 0.2
            self.text(x0 + dx + 1, y0 + 1.6, v, s, font)

    def projection_symbol(self, x, y):
        """ISO 128-30 / ISO 5456-2 first-angle method symbol (truncated cone)."""
        d1, d2, L = 5.0, 2.5, 5.0
        cy = y + 3.0
        self.line(x - L, cy - d1 / 2 * 0 - d2 / 2, x - L, cy + d2 / 2, 0.35)
        self.line(x, cy - d1 / 2, x, cy + d1 / 2, 0.35)
        self.line(x - L, cy + d2 / 2, x, cy + d1 / 2, 0.35)
        self.line(x - L, cy - d2 / 2, x, cy - d1 / 2, 0.35)
        cx = x + 6
        self.c.setLineWidth(0.35 * mm)
        self.c.circle(cx * mm, cy * mm, d1 / 2 * mm)
        self.c.circle(cx * mm, cy * mm, d2 / 2 * mm)
        self.line(x - L - 1, cy, cx + d1 / 2 + 1, cy, 0.18, dash=(2, 0.6, 0.3, 0.6))

    # --- views and dimensions
    def view(self, proj, ox, oy, s, label=None):
        """Draw a projected view with its (min x, min y) at (ox, oy) mm, scale s."""
        bx, by = proj["box"][0], proj["box"][1]
        tx = lambda p: (ox + (p[0] - bx) * s, oy + (p[1] - by) * s)
        for pl in proj["hid"]:
            for a, b in zip(pl, pl[1:]):
                (x1, y1), (x2, y2) = tx(a), tx(b)
                self.line(x1, y1, x2, y2, THIN, dash=(2.0, 1.0))
        for pl in proj["vis"]:
            for a, b in zip(pl, pl[1:]):
                (x1, y1), (x2, y2) = tx(a), tx(b)
                self.line(x1, y1, x2, y2, THICK)
        w = (proj["box"][2] - bx) * s
        h = (proj["box"][3] - by) * s
        if label:
            self.text(ox + w / 2, oy + h + 3, label, 3.0, "UA", "c")
        return w, h

    def dim(self, x1, y1, x2, y2, offset, value, horizontal=True, ref=True):
        """ISO 129-1 linear dimension between two points; offset > 0 = above/right."""
        t = f"({value:.1f})".replace(".", ",") if ref else f"{value:.1f}".replace(".", ",")
        a = 2.5
        if horizontal:
            yd = max(y1, y2) + offset if offset > 0 else min(y1, y2) + offset
            self.line(x1, y1, x1, yd + (1.5 if offset > 0 else -1.5), THIN)
            self.line(x2, y2, x2, yd + (1.5 if offset > 0 else -1.5), THIN)
            self.line(x1, yd, x2, yd, THIN)
            for x, s in ((x1, 1), (x2, -1)):
                self.arrow(x, yd, s, 0, a)
            self.text((x1 + x2) / 2, yd + 0.8, t, 3.0, "UA", "c")
        else:
            xd = max(x1, x2) + offset if offset > 0 else min(x1, x2) + offset
            self.line(x1, y1, xd + (1.5 if offset > 0 else -1.5), y1, THIN)
            self.line(x2, y2, xd + (1.5 if offset > 0 else -1.5), y2, THIN)
            self.line(xd, y1, xd, y2, THIN)
            for y, s in ((y1, 1), (y2, -1)):
                self.arrow(xd, y, 0, s, a)
            self.text(xd - 0.8, (y1 + y2) / 2, t, 3.0, "UA", "c", angle=90)

    def arrow(self, x, y, dx, dy, a):
        c = self.c
        p = c.beginPath()
        if dx:
            p.moveTo(x * mm, y * mm)
            p.lineTo((x + dx * a) * mm, (y + a / 6) * mm)
            p.lineTo((x + dx * a) * mm, (y - a / 6) * mm)
        else:
            p.moveTo(x * mm, y * mm)
            p.lineTo((x + a / 6) * mm, (y + dy * a) * mm)
            p.lineTo((x - a / 6) * mm, (y + dy * a) * mm)
        p.close()
        c.drawPath(p, stroke=0, fill=1)

    def table(self, x, y_top, cols, rows, size=2.6, row_h=5.0, header_fill=(0.9, 0.93, 0.95), max_y=None):
        """cols = [(title, width_mm, align)]; rows = list of tuples. Returns (y_bottom, rows_drawn)."""
        tw = sum(c[1] for c in cols)
        y = y_top - row_h
        self.rect(x, y, tw, row_h, THIN, header_fill)
        cx = x
        for title, w, al in cols:
            self.text(cx + 1, y + 1.5, title, size, "UAB")
            cx += w
        n = 0
        for r in rows:
            lines = []
            for (title, w, al), v in zip(cols, r):
                lines.append(self._fit_lines(str(v), w - 2, size))
            rh = max(row_h, max(len(l) for l in lines) * size * 1.3 + 1.6)
            if max_y is not None and y - rh < max_y:
                break
            y -= rh
            self.rect(x, y, tw, rh, THIN)
            cx = x
            for (title, w, al), ls in zip(cols, lines):
                for i, ln in enumerate(ls):
                    yy = y + rh - 1.0 - size * 1.0 - i * size * 1.3
                    if al == "r":
                        self.text(cx + w - 1, yy, ln, size, "UA", "r")
                    elif al == "c":
                        self.text(cx + w / 2, yy, ln, size, "UA", "c")
                    else:
                        self.text(cx + 1, yy, ln, size, "UA")
                cx += w
            n += 1
        cx = x
        for title, w, al in cols[:-1]:
            cx += w
            self.line(cx, y, cx, y_top, THIN)
        return y, n

    def _fit_lines(self, s, width, size):
        out = []
        for para in s.split("\n"):
            words, line = para.split(" "), ""
            for w in words:
                t = (line + " " + w).strip()
                if pdfmetrics.stringWidth(t, "UA", size * mm * 0.9) / mm > width and line:
                    out.append(line)
                    line = w
                else:
                    line = t
            out.append(line)
        return out or [""]

    def save(self):
        self.c.save()


def pick_scale(sizes_mm, avail_mm):
    for s in SCALES:
        if all(a * s <= b for a, b in zip(sizes_mm, avail_mm)):
            return s
    return SCALES[-1]
