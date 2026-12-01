"""Carrier RevF from RevE: connectors on the bottom side (JST XH side entry), free long edges.

1. 2 mm free strips along both long edges (y=50 groove side, y=104 hook side): J1/J2 sockets +1.5 mm in y.
2. J3..J7 -> JST XH S#B-XH-A side entry on B.Cu, reachable from the open side of the case;
   entries point where the harness leaves the board:
     J4 TFT    -> groove edge, through the rail gap (case X 10.5..25)
     J5 probe  -> top edge next to the probe gland corner
     J7 keys   -> top edge between the two snap hooks
     J3 5 V    -> towards the DC/DC short edge (x=50), plug zone between the J1/J2 pin rows
     J6 relay  -> towards the relay short edge (x=50), same
3. J3 near the DC/DC edge.
4. M3 holes H1..H4 removed (schematic symbols too).
All tracks/vias are removed; routing is done afterwards by Freerouting (see carrier_revf_route.sh).

Run with KiCad's python:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 -I tools/carrier_revf_build.py
"""
import json
import re
import shutil
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[1]
PRJ = ROOT / "design/Carrier_RevF/2d-layouts"
PCB = PRJ / "JK_BMS_Carrier_RevF.kicad_pcb"
SCH = PRJ / "JK_BMS_Carrier_RevF.kicad_sch"
PRO = PRJ / "JK_BMS_Carrier_RevF.kicad_pro"
KICAD = Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport")
mm = pcbnew.FromMM
tomm = pcbnew.ToMM

# reference: (pins, value, MPN, entry direction, courtyard box x0, x1, y0, y1 in board mm)
CONNECTORS = {
    "J3": (2, "5V IN / JST XH S2B", "S2B-XH-A", "-x", 64.5, 77.09, 56.0, 64.5),
    "J4": (8, "JST XH S8B-XH-A / TFT", "S8B-XH-A", "-y", 95.0, 118.5, 56.0, 68.59),
    "J5": (3, "JST XH S3B-XH-A / DS18B20", "S3B-XH-A", "+y", 107.0, 118.0, 84.41, 97.0),
    "J6": (3, "JST XH S3B-XH-A / FC65 H", "S3B-XH-A", "-x", 64.5, 77.09, 82.0, 93.0),
    "J7": (4, "JST XH S4B-XH-A / 3 KEYS", "S4B-XH-A", "+y", 93.0, 106.5, 84.41, 97.0),
}
SOCKET_SHIFT_Y = 1.5
R2_AT = (88.5, 86.0, 90)


def fp_name(n):
    return f"JST_XH_S{n}B-XH-A_1x{n:02d}_P2.50mm_Horizontal"


def vendor_footprints():
    """Copy the XH footprints and 3D models into the project so it stays self-contained."""
    for n in sorted({c[0] for c in CONNECTORS.values()}):
        name = fp_name(n)
        dst = PRJ / "Carrier.pretty" / f"{name}.kicad_mod"
        txt = (KICAD / "footprints/Connector_JST.pretty" / f"{name}.kicad_mod").read_text()
        txt = txt.replace("${KICAD10_3DMODEL_DIR}/Connector_JST.3dshapes/", "${KIPRJMOD}/../3d-models/")
        dst.write_text(txt)
        shutil.copy(KICAD / "3dmodels/Connector_JST.3dshapes" / f"{name}.step", PRJ.parent / "3d-models" / f"{name}.step")


def add_power_netclass():
    d = json.loads(PRO.read_text())
    ns = d["net_settings"]
    base = next(c for c in ns["classes"] if c["name"] == "Default")
    # project .kicad_dru (carrier-*): track >= 0.25, clearance >= 0.2, via >= 0.8 / 0.4
    base.update(track_width=0.3, clearance=0.25, via_diameter=0.8, via_drill=0.4)
    ns["classes"] = [c for c in ns["classes"] if c["name"] != "Power"]
    power = dict(base, name="Power", track_width=0.8, clearance=0.25, via_diameter=0.8, via_drill=0.4, priority=0)
    ns["classes"].append(power)
    ns["netclass_patterns"] = [{"netclass": "Power", "pattern": p} for p in ("/+5V_IN", "/+5V_WEACT", "/+3V3", "/GND")]
    PRO.write_text(json.dumps(d, indent=2))


def courtyard(fp):
    layer = pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd
    bb = fp.GetCourtyard(layer).BBox()
    return tomm(bb.GetLeft()), tomm(bb.GetRight()), tomm(bb.GetTop()), tomm(bb.GetBottom())


def entry_of(fp):
    """Entry side = side of the courtyard farthest from the pin row."""
    x0, x1, y0, y1 = courtyard(fp)
    px = [tomm(p.GetPosition().x) for p in fp.Pads()]
    py = [tomm(p.GetPosition().y) for p in fp.Pads()]
    d = {"-x": min(px) - x0, "+x": x1 - max(px), "-y": min(py) - y0, "+y": y1 - max(py)}
    return max(d, key=d.get)


def place_connector(board, old, n, value, mpn, entry, box):
    lib = str(PRJ / "Carrier.pretty")
    fp = pcbnew.FootprintLoad(lib, fp_name(n))
    fp.SetFPID(pcbnew.LIB_ID("Carrier", fp_name(n)))
    fp.SetReference(old.GetReference())
    fp.SetValue(value)
    fp.SetPath(old.GetPath())
    board.Add(fp)
    fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
    for rot in (0, 90, 180, 270):
        fp.SetOrientationDegrees(rot)
        if entry_of(fp) == entry:
            break
    else:
        raise RuntimeError(f"{old.GetReference()}: no orientation gives entry {entry}")
    x0, x1, y0, y1 = courtyard(fp)
    bx0, bx1, by0, by1 = box
    fp.Move(pcbnew.VECTOR2I(mm(bx0 - x0), mm(by0 - y0)))
    nets = {p.GetNumber(): p.GetNet() for p in old.Pads()}
    for p in fp.Pads():
        if p.GetNumber() in nets:
            p.SetNet(nets[p.GetNumber()])
    extra = {"MPN": mpn}
    for f in old.GetFields():
        if f.GetName() == "Description" and f.GetText():
            extra["Description"] = f.GetText()
    extra["Manufacturer"] = "JST"
    for k, (name, text) in enumerate(extra.items()):
        f = pcbnew.PCB_FIELD(fp, 100 + k, name)
        f.SetText(text)
        f.SetVisible(False)
        f.SetLayer(pcbnew.B_Fab)
        fp.Add(f)
    c = courtyard(fp)
    ref = fp.Reference()
    ref.SetPosition(pcbnew.VECTOR2I(mm((c[0] + c[1]) / 2), mm((c[2] + c[3]) / 2)))
    ref.SetTextAngleDegrees(0)
    ref.SetVisible(False)   # the J# is part of the bottom silk labels
    assert abs(c[0] - bx0) < 0.01 and abs(c[2] - by0) < 0.01, (old.GetReference(), c, box)
    return fp


def silk(board, text, x, y, layer=pcbnew.B_SilkS, size=0.9, rot=0):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text)
    t.SetLayer(layer)
    t.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(0.15))
    t.SetTextAngleDegrees(rot)
    if layer == pcbnew.B_SilkS:
        t.SetMirrored(True)
    board.Add(t)


def build_board():
    b = pcbnew.LoadBoard(str(PCB))
    for t in list(b.GetTracks()):
        b.Delete(t)
    for ref in ("H1", "H2", "H3", "H4"):
        b.Delete(b.FindFootprintByReference(ref))
    for ref in ("J1", "J2"):
        b.FindFootprintByReference(ref).Move(pcbnew.VECTOR2I(0, mm(SOCKET_SHIFT_Y)))
    r2 = b.FindFootprintByReference("R2")
    r2.SetPosition(pcbnew.VECTOR2I(mm(R2_AT[0]), mm(R2_AT[1])))
    r2.SetOrientationDegrees(R2_AT[2])

    for ref, (n, value, mpn, entry, *box) in CONNECTORS.items():
        old = b.FindFootprintByReference(ref)
        place_connector(b, old, n, value, mpn, entry, box)
        b.Delete(old)

    keep = {"JK BMS / C5", "70 x 54 / JLCPCB 2L", "ANTENNA OUTSIDE PCB", "USB / UART", "WeAct ESP32-C5-A"}
    for d in list(b.GetDrawings()):
        if d.GetClass() != "PCB_TEXT":
            continue
        txt = d.GetText()
        if txt.startswith("REV "):
            d.SetText("REV F - 5V ONLY")
        elif txt in ("3V3", "GND", "J1 / H1", "J2 / H3") and tomm(d.GetPosition().y) < 56:
            d.Move(pcbnew.VECTOR2I(0, mm(SOCKET_SHIFT_Y)))
        elif txt not in keep:
            b.Delete(d)

    # pin labels on the bottom silkscreen (read from the open side of the case)
    silk(b, "J4 TFT: GND 3V3 SCK MOSI", 106.75, 70.4, size=1.0)
    silk(b, "RST DC CS NC", 106.75, 72.0, size=1.0)
    silk(b, "J5 PROBE", 112.5, 81.0, size=1.0)
    silk(b, "GND DAT 3V3", 112.5, 82.6, size=1.0)
    silk(b, "J7 KEYS", 99.75, 81.0, size=1.0)
    silk(b, "GND UP DN OK", 99.75, 82.6, size=1.0)
    silk(b, "J3 5V IN", 69.5, 66.2, size=1.0)
    silk(b, "1=5V 2=GND", 69.5, 67.8, size=1.0)
    silk(b, "J6 RELAY", 69.5, 78.8, size=1.0)
    silk(b, "5V GND IN", 69.5, 80.4, size=1.0)
    silk(b, "REV F", 69.5, 73.5, size=1.0)

    # no top-side GND pour between the J4 pins: it only left a 1 mm^2 sliver (GND reaches J4 from B.Cu)
    ra = pcbnew.ZONE(b)
    ra.SetIsRuleArea(True)
    ra.SetDoNotAllowZoneFills(True)
    ra.SetDoNotAllowTracks(False)
    ra.SetDoNotAllowVias(False)
    ra.SetDoNotAllowPads(False)
    ra.SetDoNotAllowFootprints(False)
    ra.SetLayer(pcbnew.F_Cu)
    ol = ra.Outline()
    ol.NewOutline()
    for x, y in ((96.0, 63.8), (118.0, 63.8), (118.0, 67.7), (96.0, 67.7)):
        ol.Append(mm(x), mm(y))
    ra.SetZoneName("no F.Cu pour at J4 pins")
    b.Add(ra)

    b.Save(str(PCB))


def update_schematic():
    s = SCH.read_text()
    for ref, (n, value, mpn, *_rest) in CONNECTORS.items():
        i = s.find(f'(property "Reference" "{ref}"')
        st = s.rfind("(symbol (lib_id", 0, i)
        en = s.find("(symbol (lib_id", i)
        blk = s[st:en]
        blk = re.sub(r'\(property "Footprint" "[^"]*"', f'(property "Footprint" "Carrier:{fp_name(n)}"', blk, count=1)
        blk = re.sub(r'\(property "Value" "[^"]*"', f'(property "Value" "{value}"', blk, count=1)
        blk = re.sub(r'\(property "MPN" "[^"]*"', f'(property "MPN" "{mpn}"', blk, count=1)
        s = s[:st] + blk + s[en:]
    # drop the four MountingHole symbols (balanced s-expressions)
    while True:
        st = s.find('(symbol (lib_id "Carrier:MountingHole")')
        if st < 0:
            break
        depth = 0
        for k in range(st, len(s)):
            depth += {"(": 1, ")": -1}.get(s[k], 0)
            if depth == 0:
                break
        s = s[:st] + s[k + 1:]
    SCH.write_text(s)


if __name__ == "__main__":
    vendor_footprints()
    add_power_netclass()
    update_schematic()
    build_board()
    print("RevF placement written:", PCB)
