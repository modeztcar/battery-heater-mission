"""Apply build_revn_release.fix_xh_rows to the built RevN package without a full rebuild (REV = argv[1], default RevN).

Rewrites document_rows.json, the procurement XLSX/PDF (+ kit copies), the shopping rows and file list in
00_Viewer/viewer_data.json, the same data in START_HERE.html, and SHA256SUMS.txt.
Also called by revn_xhp_plugs.py after it adds the plug items to viewer_data.json.
Run: <venv with openpyxl/reportlab/Pillow> tools/fix_revn_xh_procurement.py [RevN|RevO]
"""
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_revn_release as N  # noqa: E402

OUT = N.OUT
if not Path(N.B.FONT).exists():   # the release was built on macOS
    N.B.FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
TAG = '<script id="projectData" type="application/json">'


def main(viewer_items=False):
    p_rows = OUT / "09_Procurement_UA/document_rows.json"
    rows = N.fix_xh_rows(json.loads(p_rows.read_text()))
    missing = [r["model"] for r in rows if r["id"] in N.XH_FIX and r.get("model") and not (OUT / r["model"]).exists()]
    assert not missing, missing
    p_rows.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    N.write_xlsx(rows, OUT / N.XLSX)
    N.write_proc_pdf(rows, OUT / N.PDF_PROC)
    kit = OUT / N.KIT
    N.B.put(OUT / N.XLSX, kit / f"4_Закупівля_{N.REV}.xlsx")
    N.B.put(OUT / N.PDF_PROC, kit / f"4_Закупівля_{N.REV}.pdf")
    by_id = {r["id"]: r for r in rows}

    pv = OUT / "00_Viewer/viewer_data.json"
    d = json.loads(pv.read_text())
    for s in d["shopping"]:
        r = by_id.get(s["id"])
        if r and s["id"] in N.XH_FIX:
            for k in ("item", "model", "vendor_title", "image", "image_kind", "image_source_url", "note"):
                s[k] = r.get(k, "")
            img = OUT / r["image"] if r.get("image") else None
            s["imageData"] = N.B.data_url(img) if img and img.exists() else ""   # old fallbacks were XA pictures
    # file list as the build writes it: every file except START_HERE.html, viewer_data.json at its final size
    for _ in range(2):
        files = sorted(p for p in OUT.rglob("*") if p.is_file() and p.name != "START_HERE.html")
        d["files"] = [{"path": str(p.relative_to(OUT)), "name": p.name, "ext": p.suffix.lstrip(".").lower(), "bytes": p.stat().st_size}
                      for p in files]
        pv.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    ph = OUT / "START_HERE.html"
    s = ph.read_text(encoding="utf-8")
    a = s.index(TAG) + len(TAG)
    b = s.index("</script>", a)
    old = json.loads(s[a:b].replace("<\\/", "</"))
    if not viewer_items:
        assert [k for k in d if d[k] != old.get(k)] in ([], ["files"], ["shopping", "files"], ["files", "shopping"]), "unexpected viewer drift"
    s = s[:a] + json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + s[b:]
    for o, n in ((f"<b>{old['stats']['placedParts']}</b><span>розміщених деталей", f"<b>{d['stats']['placedParts']}</b><span>розміщених деталей"),):
        s = s.replace(o, n)
    ph.write_text(s, encoding="utf-8")

    sums = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(OUT)}"
            for p in sorted(p for p in OUT.rglob("*") if p.is_file() and p.name != "SHA256SUMS.txt")]
    (OUT / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    for i in N.XH_FIX:
        r = by_id[i]
        print(i, r["mpn"], "|", r["vendor_title"], "|", r["model"] or "—")


if __name__ == "__main__":
    main()
