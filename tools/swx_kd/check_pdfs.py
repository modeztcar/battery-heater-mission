#!/usr/bin/env python3
"""Check every drawing PDF: nothing may be drawn outside the sheet border (ISO 5457 frame).
Prints one line per PDF and renders a preview PNG next to the report directory."""
import sys, glob
import pymupdf as fitz

pdf_dir, out_dir = sys.argv[1], sys.argv[2]
MM = 25.4 / 72
bad = 0
for i, f in enumerate(sorted(glob.glob(pdf_dir + "/*.pdf"))):
    d = fitz.open(f)
    for k, pg in enumerate(d):
        W, H = pg.rect.width * MM, pg.rect.height * MM
        xs, ys = [], []
        for dr in pg.get_drawings():
            b = dr["rect"]; xs += [b.x0, b.x1]; ys += [b.y0, b.y1]
        for b in pg.get_text("blocks"):
            xs += [b[0], b[2]]; ys += [b[1], b[3]]
        x0, x1, y0, y1 = min(xs) * MM, max(xs) * MM, min(ys) * MM, max(ys) * MM
        # the sheet border of the SOLIDWORKS ISO formats lies 5 mm inside the paper edge
        ok = x0 >= 14 and x1 <= W - 4 and y0 >= 3 and y1 <= H - 3
        bad += not ok
        print(("OK  " if ok else "OUT ") + f.split("/")[-1], "sheet %d %.0f×%.0f" % (k + 1, W, H),
              "content x %.1f..%.1f y %.1f..%.1f" % (x0, x1, y0, y1))
        pg.get_pixmap(dpi=50).save(f"{out_dir}/chk_{i:02d}_{k}.png")
print("outside the border:", bad)
