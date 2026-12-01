"""Preview renders of RevO (case with relay bosses, relay on M3, 6-screw lower cover) -> design/RevO/images.

Run after revo_case_cover.py and harness_revn.py RevO: python3 tools/revo_previews.py
"""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
O, M = ROOT / "design/RevO", ROOT / "design/RevM"
IMG = O / "images"
CASE, COVER, RELAY = "0.62,0.64,0.68,1", "0.45,0.47,0.52,1", "0.2,0.45,0.85,1"
SCREW, DCDC, PCB, XH = "0.85,0.6,0.15,1", "0.15,0.25,0.55,1", "0.1,0.45,0.2,1", "0.95,0.93,0.86,1"
WIRE = {"red": "0.85,0.1,0.08,1", "black": "0.06,0.06,0.07,1", "yellow": "0.95,0.78,0.1,1", "green": "0.1,0.6,0.25,1",
        "blue": "0.1,0.35,0.9,1", "white": "0.92,0.92,0.9,1", "orange": "0.95,0.5,0.1,1"}


def v(name):
    return O / "viewer" / f"{name}.stl"


def render(out, target, cam, lens, parts):
    args = ["blender", "-b", "-P", str(ROOT / "tools/revo_render_scene.py"), "--", str(IMG / out),
            ",".join(map(str, target)), ",".join(map(str, cam)), str(lens)] + [f"{p}={c}" for p, c in parts]
    subprocess.run(args, check=True, capture_output=True)


def main():
    IMG.mkdir(parents=True, exist_ok=True)
    m3 = [(v(f"38_Relay_M3x6_{i}_RevO"), SCREW) for i in range(1, 5)]
    m25 = [(v(f"37_Lower_cover_M2p5x8_{i}_RevO"), SCREW) for i in range(1, 7)]
    routes = json.loads((O / "harness/wire_routes_RevO.json").read_text())
    wires = [(O / "harness/stl" / f"{w['id']}.stl", WIRE[w["color"]]) for w in routes]
    inside = [(M / "viewer/03_Carrier_RevF.stl", PCB), (M / "viewer/03b_Carrier_RevF_XH_J3_J7.stl", XH),
              (M / "viewer/22_TPS54560_RevK.stl", DCDC), (v("10_Relay_FC65_RevO"), RELAY)] + m3
    # 1. bare case from the open side: filled pocket, four relay bosses, two new cover bosses
    render("revo_case_bosses.png", (95, 40, 22), (60, -95, -120), 42, [(v("01_Upper_case_RevO"), CASE)])
    # 2. relay on the bosses with four M3 x 6
    render("revo_relay_m3.png", (101, 46, 18), (150, -30, -70), 45, [(v("01_Upper_case_RevO"), CASE)] + inside[2:])
    # 3. everything inside, with harness
    render("revo_inside.png", (78, 35, 12), (40, -80, -150), 42, [(v("01_Upper_case_RevO"), CASE)] + inside + wires)
    # 4. lower cover, inner side: lip notches at the two new bosses
    render("revo_cover_inside.png", (78, 35, 0), (78, -70, 140), 40, [(v("02_Lower_cover_RevO"), COVER)])
    # 5. lower cover, outer side, six M2.5 x 8
    render("revo_cover_outside.png", (78, 35, -4), (78, -120, -250), 40, [(v("02_Lower_cover_RevO"), COVER)] + m25)
    # 6. closed: case + cover from below
    render("revo_closed.png", (78, 35, 10), (190, -90, -110), 38, [(v("01_Upper_case_RevO"), CASE), (v("02_Lower_cover_RevO"), COVER)] + m25)
    print(sorted(p.name for p in IMG.glob("revo_*.png")))


if __name__ == "__main__":
    main()
