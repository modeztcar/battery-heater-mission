"""Друкований макет плати-носія RevF: плата + суцільні габаритні блоки JST XH J3-J7 (низ) із вставленими вилками XHP.
Без гнізд ESP32, SMD і виводів; блоки без порожнин і нависань, друк без підтримок.
Запуск: build_carrier_print_mock.py [RevN|RevO]. Джерела: release/JK_BMS_Complete_<REV>_20261201/04_3D_Assembly_STEP/parts_STEP/03_*.step"""
import sys, pathlib, cadquery as cq

root = pathlib.Path(__file__).resolve().parents[1]
REV = sys.argv[1] if len(sys.argv) > 1 else "RevN"
pkg = root / f"release/JK_BMS_Complete_{REV}_20261201"
src = pkg / "04_3D_Assembly_STEP/parts_STEP"
out = pkg / "05_Print_STL/Carrier_RevF_Print_Mock"
out.mkdir(parents=True, exist_ok=True)

carrier = cq.importers.importStep(str(src / "03_Carrier_RevF.step"))
board = max(carrier.solids().vals(), key=lambda s: s.Volume())   # FR-4, решта = SMD
bb = board.BoundingBox()
z_bot, z_top = bb.zmin, bb.zmax

# FR-4 без отворів: суцільний контур плати
outline = cq.Workplane().add(board).faces(">Z").wires().vals()
outer = max(outline, key=lambda w: cq.Face.makeFromWires(w).Area())
model = cq.Workplane().add(cq.Solid.extrudeLinear(cq.Face.makeFromWires(outer), cq.Vector(0, 0, -(z_top - z_bot))))

xh = cq.importers.importStep(str(src / "03b_Carrier_RevF_XH_J3_J7.step"))
blocks = []
for s in xh.solids().vals():
    b = s.BoundingBox()   # виводи не виходять за корпус у плані, тож габарит XY = корпус
    blk = cq.Solid.makeBox(b.xlen, b.ylen, z_bot - b.zmin, cq.Vector(b.xmin, b.ymin, b.zmin))
    blocks.append((b.xlen, b.ylen, z_bot - b.zmin))
    model = model.union(cq.Workplane().add(blk))
# вставлені вилки XHP (revn_xhp_plugs.py): габарит від площини плати до низу вилки, без нависань
for p in sorted(src.glob(f"21_J*_Mating_XHP_*_{REV}.step")):
    b = cq.importers.importStep(str(p)).val().BoundingBox()
    blk = cq.Solid.makeBox(b.xlen, b.ylen, z_bot - b.zmin, cq.Vector(b.xmin, b.ymin, b.zmin))
    blocks.append((b.xlen, b.ylen, z_bot - b.zmin))
    model = model.union(cq.Workplane().add(blk))
model = model.combine().clean()

# орієнтація для друку: верх плати на столі, блоки вгору, кут у (0,0,0)
m = model.rotate((0, 0, 0), (1, 0, 0), 180)
b = m.val().BoundingBox()
m = m.translate((-b.xmin, -b.ymin, -b.zmin))
b = m.val().BoundingBox()
cq.exporters.export(m, str(out / "Carrier_RevF_print_mock.stl"), tolerance=0.02, angularTolerance=0.1)
cq.exporters.export(m, str(out / "Carrier_RevF_print_mock.step"))
print("size", round(b.xlen, 2), round(b.ylen, 2), round(b.zlen, 2), "solids", len(m.solids().vals()),
      "blocks", [tuple(round(v, 2) for v in x) for x in blocks])

fmt = lambda v: f"{v:.1f}".replace(".", ",")
rows = []
for p in sorted(src.glob(f"21_J*_Mating_XHP_*_{REV}.step")):
    ref = p.stem.split("_")[1]
    hb = cq.importers.importStep(str(p)).val().BoundingBox()
    rows.append(f"| {ref}, {p.stem.split('_')[4]} pin | {fmt(hb.xlen)} × {fmt(hb.ylen)} × {fmt(z_bot - hb.zmin)} |")
(out / "README_UA.md").write_text(
    f"# Друкований макет плати-носія RevF ({REV})\n\n"
    "Об'ємний макет для примірки в корпусі: суцільна плата 70×54×1,51 мм без отворів, прямокутні блоки за габаритами "
    "бокових роз'ємів JST XH J3–J7 на нижньому боці і блоки вставлених вилок XHP (з відкритого боку роз'єму, протилежного виводам). "
    "Виводів, гнізд ESP32 (J1/J2) і SMD-компонентів немає. Блоки суцільні, без порожнин і нависань.\n\n"
    "| Вилка | Блок вилки, мм (X × Y × висота від плати) |\n|---|---|\n" + "\n".join(rows) + "\n\n"
    "Вилка заходить у роз'єм на 4,7 мм і виступає з нього на 2,8 мм (каталог JST XH: 14,3 мм у зборі). Дроти не показано.\n\n"
    f"- `Carrier_RevF_print_mock.stl`: для друку, одне тіло, {fmt(b.xlen)}×{fmt(b.ylen)}×{fmt(b.zlen)} мм.\n"
    "- `Carrier_RevF_print_mock.step`: те саме тіло для CAD.\n\n"
    "Друкувати верхнім боком плати на стіл, блоками вгору (так модель і повернута). Підтримки не потрібні. "
    "Кріпильних отворів на платі RevF немає.\n\n"
    "Згенеровано `scripts/rev*/build_carrier_print_mock.py` з `04_3D_Assembly_STEP/parts_STEP/03_*.step` і `21_J*_Mating_XHP_*.step`.\n",
    encoding="utf-8")
