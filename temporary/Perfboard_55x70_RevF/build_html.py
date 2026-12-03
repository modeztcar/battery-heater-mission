#!/usr/bin/env python3
"""Interactive HTML of the 55x70 perfboard: click a wire, a net or a hole to highlight it and see which
ESP32 (Arduino) GPIO and which connector pin it goes to. Geometry comes from build_perfboard.py (same routing),
which is executed here without its PDF part, so reportlab is not needed.

    python build_html.py            -> Perfboard_55x70_interactive.html
"""
import json, sys, types
from pathlib import Path

HERE = Path(__file__).resolve().parent
# build_perfboard.py imports reportlab at the top; only its geometry is needed here
for m in ["reportlab", "reportlab.lib", "reportlab.lib.pagesizes", "reportlab.pdfgen", "reportlab.pdfgen.canvas",
          "reportlab.lib.colors", "reportlab.pdfbase", "reportlab.pdfbase.pdfmetrics", "reportlab.pdfbase.ttfonts"]:
    sys.modules.setdefault(m, types.ModuleType(m))
M = sys.modules
M["reportlab.lib.pagesizes"].A3 = (0, 0); M["reportlab.lib.pagesizes"].landscape = lambda x: x
M["reportlab.pdfgen"].canvas = M["reportlab.pdfgen.canvas"]
for n in ("HexColor", "black", "white"):
    setattr(M["reportlab.lib.colors"], n, None)
M["reportlab.pdfbase"].pdfmetrics = M["reportlab.pdfbase.pdfmetrics"]
M["reportlab.pdfbase.pdfmetrics"].registerFont = lambda *a: None
M["reportlab.pdfbase.ttfonts"].TTFont = lambda *a: None
src_path = HERE / "build_perfboard.py"
src = src_path.read_text(encoding="utf-8")
src = src[:src.index("def page_pad")]
g = {"__file__": str(src_path), "__name__": "perfboard"}
exec(compile(src, str(src_path), "exec"), g)
g["route_all"]()

# firmware hardware_config.h (RevO, WeAct ESP32-C5-A): numbers are GPIO = Arduino pin numbers
GPIO = {"TFT_SCK": 6, "TFT_MOSI": 8, "TFT_CS": 10, "TFT_DC": 4, "TFT_RST": 5, "BTN_UP": 0, "BTN_DOWN": 9,
        "BTN_OK": 23, "ONEWIRE": 1, "RELAY_IN": 24}
POWER = {"GND": "GND", "+3V3": "3V3", "+5V_WEACT": "5V (VIN модуля)"}
ARDUINO = {"TFT_SCK": "SPI SCK (TFT_SCK)", "TFT_MOSI": "SPI MOSI (TFT_MOSI)", "TFT_CS": "TFT_CS", "TFT_DC": "TFT_DC",
           "TFT_RST": "TFT_RST", "BTN_UP": "BUTTON_UP (INPUT_PULLUP)", "BTN_DOWN": "BUTTON_DOWN (INPUT_PULLUP)",
           "BTN_OK": "BUTTON_OK (INPUT_PULLUP)", "ONEWIRE": "DS18B20_GPIO (OneWire)", "RELAY_IN": "RELAY_GPIO (OUTPUT)"}
# what the outside device calls each connector pin (harnesses H04..H09, RevO)
DEV = {
    "J3": ("DC/DC 5 В", ["+5V", "GND"]),
    "J4": ("дисплей GMT020-02-7P", ["GND", "VCC", "SCL", "SDA", "RES", "DC", "CS", "— (вільний)"]),
    "J5": ("датчик DS18B20", ["GND", "DQ (дані)", "VDD"]),
    "J6": ("модуль реле", ["VCC +5V", "GND", "IN"]),
    "J7": ("кнопки", ["GND (спільний)", "ВГОРУ", "ВНИЗ", "OK"]),
}
NOTE = {
    "TFT_SCK": "На дисплеї підписано SCL, але це тактування SPI, не I²C.",
    "TFT_MOSI": "На дисплеї підписано SDA, але це дані SPI (MOSI), не I²C.",
    "ONEWIRE": "R1 4,7 кОм підтягує лінію до +3V3.",
    "RELAY_IN": "R2 10 кОм притягує вхід реле до GND, щоб реле було вимкнене під час скидання.",
    "+5V_IN": "Від DC/DC через діод D1 (анод H9) — на модуль не йде напряму.",
    "+5V_WEACT": "Після діода D1 (катод H5) на вивід 5V модуля.",
    "BTN_UP": "Кнопка замикає на GND; підтяжка внутрішня.",
    "BTN_DOWN": "Кнопка замикає на GND; підтяжка внутрішня.",
    "BTN_OK": "Кнопка замикає на GND; підтяжка внутрішня.",
}

data = dict(
    BW=g["BW"], BH=g["BH"], NC=g["NC"], NR=g["NR"], P=g["P"], MX=g["MX"], MY=g["MY"], ROWS=g["ROWS"],
    conn={k: dict(pins=v[0], label=v[3]) for k, v in g["CONN"].items()},
    tht={k: list(v) for k, v in g["THT"].items()},
    nets=g["NETS"], col=g["COL"], net_ua=g["NET_UA"], gpio=GPIO, power=POWER, arduino=ARDUINO, dev=DEV, note=NOTE,
    wires=[dict(n=i + 1, net=w[0], a=w[1], b=w[2], pts=[[round(x, 3), round(y, 3)] for x, y in g["ROUTES"][i]])
           for i, w in enumerate(g["WIRES"])],
)
html = (HERE / "perfboard_template.html").read_text(encoding="utf-8").replace("/*DATA*/null", json.dumps(data, ensure_ascii=False))
out = HERE / "Perfboard_55x70_interactive.html"
out.write_text(html, encoding="utf-8")
print("written", out)
