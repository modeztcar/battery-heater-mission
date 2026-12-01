"""Carrier RevE: J3 (5 V terminal block) turned 180 deg so the wire entry faces away from J4.

Rotates J3 about the midpoint of its two pads (holes stay where they are, pins swap),
re-routes +5V_IN from the new pin 1 position, drops the old GND tracks (pin 2 now sits
in the GND pours on both layers) and refills zones.
Run with KiCad's bundled python: .../KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
"""
import sys
import pcbnew

PCB = sys.argv[1]
mm = pcbnew.FromMM
b = pcbnew.LoadBoard(PCB)
j3 = b.FindFootprintByReference("J3")
p1, p2 = (j3.FindPadByNumber(n).GetPosition() for n in ("1", "2"))
centre = pcbnew.VECTOR2I((p1.x + p2.x) // 2, (p1.y + p2.y) // 2)
j3.Rotate(centre, pcbnew.EDA_ANGLE(180, pcbnew.DEGREES_T))
j3.Move(pcbnew.VECTOR2I(0, mm(-1.0)))  # 1 mm towards the board edge: rotated body would overlap J4
pin1 = j3.FindPadByNumber("1").GetPosition()
print("J3 pin1 (+5V_IN) now at", pcbnew.ToMM(pin1.x), pcbnew.ToMM(pin1.y))


def at(v, x, y):
    return abs(pcbnew.ToMM(v.x) - x) < 0.02 and abs(pcbnew.ToMM(v.y) - y) < 0.02


def seg_is(t, a, c):
    s, e = t.GetStart(), t.GetEnd()
    return (at(s, *a) and at(e, *c)) or (at(s, *c) and at(e, *a))


drop = [((109.08, 57.0), (109.1, 57.0)), ((109.1, 57.0), (101.5, 64.6)),
        ((101.5, 64.6), (98.4, 64.6)), ((98.4, 64.6), (97.0, 66.0)),   # old GND to J3 pin 2
        ((104.0, 57.0), (96.8, 64.2))]                                    # old +5V_IN from J3 pin 1
removed = 0
for t in list(b.GetTracks()):
    if t.GetClass() == "PCB_TRACK" and any(seg_is(t, a, c) for a, c in drop):
        b.Remove(t)
        removed += 1
assert removed == len(drop), removed

net = b.FindNet("/+5V_IN")
route = [(109.08, 56.0), (104.96, 60.12), (100.88, 60.12), (96.8, 64.2)]
for (x0, y0), (x1, y1) in zip(route, route[1:]):
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(mm(x0), mm(y0)))
    t.SetEnd(pcbnew.VECTOR2I(mm(x1), mm(y1)))
    t.SetWidth(mm(1.0))
    t.SetLayer(pcbnew.F_Cu)
    t.SetNet(net)
    b.Add(t)

pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(PCB)
print("removed", removed, "segments; added", len(route) - 1)
