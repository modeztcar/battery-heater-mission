"""Route carrier RevF with Freerouting: DSN export -> freerouting-cli -> SES import -> zone fill.

Run with KiCad's python after tools/carrier_revf_build.py:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 -I tools/carrier_revf_route.py
"""
import subprocess
import sys
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[1]
PCB = ROOT / "design/Carrier_RevF/2d-layouts/JK_BMS_Carrier_RevF.kicad_pcb"
WORK = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "design/Carrier_RevF/route"
FREEROUTING = Path.home() / "Applications/freerouting-cli/freerouting-cli"
PASSES = 40

WORK.mkdir(parents=True, exist_ok=True)
dsn, ses = WORK / "carrier_revf.dsn", WORK / "carrier_revf.ses"

b = pcbnew.LoadBoard(str(PCB))
assert pcbnew.ExportSpecctraDSN(b, str(dsn)), "DSN export failed"
subprocess.run([str(FREEROUTING), "-de", str(dsn), "-do", str(ses), "-mp", str(PASSES)], check=True)
assert pcbnew.ImportSpecctraSES(b, str(ses)), "SES import failed"
for z in b.Zones():   # drop isolated copper islands (THT GND pads reach the other layer's pour)
    if z.GetNetname() == "/GND":
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(str(PCB))
n_tr = sum(1 for t in b.GetTracks() if t.GetClass() == "PCB_TRACK")
n_via = sum(1 for t in b.GetTracks() if t.GetClass() == "PCB_VIA")
print(f"routed: {n_tr} segments, {n_via} vias -> {PCB}")
