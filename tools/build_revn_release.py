"""Build release/JK_BMS_Complete_RevN_20261201 from the RevM package + RevN harness/SOLIDWORKS/pricing.

RevN = case RevM + carrier RevF + harness RevN (JST XH S#B-XH-A side entry on the board, routed and
length-checked wires, AWG14 input power), SOLIDWORKS sources at the latest geometry, procurement
with prices (01.12.2026) and a separate PCB section, START_HERE.html with an assembly tab.

RevO (argument RevO) = RevN + case/cover RevO: relay on 4x M3x6 into bosses instead of the sealant pocket,
lower cover on 6x M2.5x8 without the leftover RevJ holes (tools/revo_case_cover.py, revo_previews.py).

Prerequisites: build_revm_release.py output, harness_revn.py [REV], revn_assets.py [REV].
Run: <docs venv python with openpyxl/reportlab/Pillow> -I tools/build_revn_release.py [RevN|RevO]
"""
import csv
import hashlib
import json
import math
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_revm_release as B  # noqa: E402

ROOT = B.ROOT
REV = sys.argv[1] if len(sys.argv) > 1 else "RevN"
CASE = {"RevN": "RevM", "RevO": "RevO"}[REV]          # case/cover revision inside the package
RELAY = {"RevN": "10_Relay_FC65_RevK", "RevO": "10_Relay_FC65_RevO"}[REV]
SRC = ROOT / "release/JK_BMS_Complete_RevM_20261201"
OUT = ROOT / f"release/JK_BMS_Complete_{REV}_20261201"
RN = ROOT / f"design/{REV}"
DATE, DATE_ISO = "01.12.2026", "2026-12-01"
KIT = f"10_Комплект_{REV}"
B.REV, B.OUT = REV, OUT

HARN = "03_Wires_Harnesses"
PDF_USER = f"08_Instructions_Service/Інструкція_з_користування_{REV}_UA.pdf"
PDF_SERVICE = f"08_Instructions_Service/Сервісна_інструкція_{REV}_UA.pdf"
PDF_ASSEMBLY = f"08_Instructions_Service/Складання_{REV}_UA.pdf"
PDF_HARNESS = f"{HARN}/Джгути_{REV}_UA.pdf"
XLSX = f"09_Procurement_UA/JK_BMS_Закупівля_Україна_{REV}.xlsx"
PDF_PROC = f"09_Procurement_UA/JK_BMS_Закупівля_Україна_{REV}.pdf"
STEP_ASM = f"04_3D_Assembly_STEP/JK_BMS_{REV}_Assembly.step"
SEC_PCB, SEC_PRINT, SEC_BUY = "Друкована плата", "Друк і виготовлення", "Покупні компоненти"
SECTIONS = [SEC_PCB, SEC_PRINT, SEC_BUY]

# ------------------------------------------------------------------------------------------ prices
# id: (price UAH or None, per, min order, shop, url, availability, VAT note, extra note)
RCS = "rcscomponents.kiev.ua"
PRICES = {
    "P01": (None, "плата", 0, "pcb24.com.ua", "https://pcb24.com.ua/", "розрахунок за запитом", "", "Сайт без онлайн-калькулятора: надіслати Gerber і параметри; альтернатива — JLCPCB (ціна + доставка за курсом)."),
    "P02": (599, "шт", 1, "arduino.ua", "https://arduino.ua/prod8597-plata-rozrobnika-weact-esp32-c5-a", "очікується", "з ПДВ", ""),
    "P03": (335, "шт", 1, "5volt.prom.ua", "https://5volt.prom.ua/ua/p1670742184-displej-320x240-spi.html", "готово до відправки", "з ПДВ", ""),
    "P04": (124, "шт", 1, "myproject.com.ua", "https://myproject.com.ua/1-kanalnyi-modul-rele-5v-30a-z-optorazviazkoiu-fc-65.html", "в наявності", "з ПДВ", ""),
    "P05": (127, "шт", 1, "arduino.ua", "https://arduino.ua/prod8383-tps54x60", "очікується", "з ПДВ", ""),
    "P06": (143, "шт", 1, "vseplus.com", "https://vseplus.com/ua/product/knopka-taktova-tact-switch-module-611921", "в наявності", "з ПДВ", ""),
    "P07": (206, "шт", 1, "vseplus.com", "https://vseplus.com/ua/product/vimiruvac-temperaturi-ds18b20-1m-tube-611708", "в наявності", "з ПДВ", "DS18B20-1M-TUBE-IP67: гільза 6×50, кабель 1 м; матеріал гільзи на сторінці не вказано. Попередній продавець — немає в наявності."),
    "P08": (None, "шт", 1, "zapadpribor.com", "https://zapadpribor.com/mf72-5d13-5om-5a-20-ntc-termistor-analog-sck-055/", "в наявності, ціна за запитом", "", "Точного MF72-5D13 в інших магазинах не знайдено (VsePlus має лише 5D-11 на 4 А — не підходить)."),
    "P09": (57, "шт", 1, "vseplus.com", "https://vseplus.com/ua/product/termostat-kls5-ksd9700-5a060-b-424087", "в наявності", "з ПДВ", "KLS5-KSD9700-5A060-B (NC). Попередня картка — розпродано."),
    "P10": (None, "шт", 1, "imrad.com.ua", "https://imrad.com.ua/ru/fh-02", "є у власника", "", "KLS5-254-2 — саме цей тримач (корпус під нього). У власника є в наявності; посилання — для дозамовлення."),
    "P11": (2.50, "шт", 20, RCS, "https://www.rcscomponents.kiev.ua/product/zapobizhnyk-5kh20mm-10a-250v-gt1-4602a-10a-250v_22669.html", "в наявності", "без ПДВ", ""),
    "P12": (8.00, "шт", 1, "radiodetali.com.ua", "https://radiodetali.com.ua/ua/product/razyem-zl262-16sg-pbs-16-razyem-20383", "наявність уточнює власник", "з ПДВ", "PBS-16, THT, прямий, 1×16, 2,54 мм."),
    "P13": (9.72, "шт", 31, RCS, "https://www.rcscomponents.kiev.ua/product/s2b-xh-a-1.html", "на замовлення 21–31 дн.", "без ПДВ", "S2B-XH-A-1 (JST). Мінімальна партія 31 шт."),
    "P14": (29.91, "шт", 10, RCS, "https://www.rcscomponents.kiev.ua/product/s8b-xh-a-1.html", "на замовлення 21–31 дн.", "без ПДВ", "S8B-XH-A-1 (JST). Мінімальна партія 10 шт."),
    "P15": (11.97, "шт", 25, RCS, "https://www.rcscomponents.kiev.ua/product/s3b-xh-a-1_139553.html", "на замовлення 21–31 дн.", "без ПДВ", "S3B-XH-A-1 (JST). Мінімальна партія 25 шт."),
    "P16": (3.00, "шт", 17, RCS, "https://www.rcscomponents.kiev.ua/product/nx2500-04smr-s4b-xh-a-lf-sn_49893.html", "в наявності", "без ПДВ", "NX2500-04SMR (Joint Tech), аналог S4B-XH-A; JST S4B-XH-A-1 — 20,94 грн, на замовлення, від 15 шт."),
    "P17": (6.80, "шт", 108, RCS, "https://www.rcscomponents.kiev.ua/product/xhp-8.html", "на замовлення 3–4 дн.", "без ПДВ", "Мінімальна партія 108 шт."),
    "P17a": (4.65, "шт", 93, RCS, "https://www.rcscomponents.kiev.ua/product/xhp-2_58521.html", "на замовлення", "без ПДВ", "Мінімальна партія 93 шт."),
    "P18": (2.25, "шт", 30, RCS, "https://www.rcscomponents.kiev.ua/search?q=XHP-3", "на замовлення 3–4 дн.", "без ПДВ", "Мінімальна партія 30 шт."),
    "P19": (3.89, "шт", 66, RCS, "https://www.rcscomponents.kiev.ua/product/xhp-4_210236.html", "на замовлення 3–4 дн.", "без ПДВ", "Мінімальна партія 66 шт."),
    "P20": (2.00, "шт", 25, RCS, "https://www.rcscomponents.kiev.ua/product/kontakty-sxh-001t-p0-6-dlia-xhp_58604.html", "в наявності", "без ПДВ", ""),
    "P21": (2.00, "шт", 1, "radiodetali.com.ua", "https://radiodetali.com.ua/ua/product/rezistor-smd-0805-47-kom-1-64533", "тимчасово відсутній", "з ПДВ", ""),
    "P22": (0.30, "шт", 200, RCS, "https://www.rcscomponents.kiev.ua/product/10-kohm-1-0-125w-150v-0805-rc0805fr-0710kl-yageo_82544.html", "в наявності", "без ПДВ", ""),
    "P23": (1.00, "шт", 100, "vseplus.com", "https://vseplus.com/ua/product/rezistor-smd-rc0805fr-0733rl-303828", "в наявності", "з ПДВ", ""),
    "P24": (7.00, "шт", 10, RCS, "https://www.rcscomponents.kiev.ua/product/10uf-16v-x7r-10-0805-3k-reel-0805b106k160n3-hitano-kondensator-keramichnyi-smd_169976.html", "в наявності", "без ПДВ", ""),
    "P25": (6.00, "шт", 50, "vseplus.com", "https://vseplus.com/ua/product/kondensator-keramicnij-smd-100nf-50v-146736", "в наявності", "з ПДВ", ""),
    "P27": (1.25, "шт", 1, "imrad.com.ua", "https://imrad.com.ua/ua/ss14-9", "в наявності", "з ПДВ", ""),
    "P32": (6.30, "шт", 1, "electroelan.dp.ua", "https://electroelan.dp.ua/ua/p2915775082-kabelnyj-germovvod-ip68.html", "під замовлення, відвантаження з 15.12", "з ПДВ", ""),
    "P33": (41.19, "шт", 1, "imrad.com.ua", "https://imrad.com.ua/ua/xt60e-m-7", "в наявності", "з ПДВ", ""),
    "P34": (55, "пара", 1, "arduino.ua", "https://arduino.ua/prod1710-razemi-xt90-papa-i-mama", "очікується", "з ПДВ", "XT90: дріт AWG14 у чашку пайки — з запасом олова."),
    "P38": (1.60, "шт", 10, "mibox.com.ua", "https://mibox.com.ua/ru/vynt-sjh-m26x6-din-912-s-tsylyndrycheskoi-holovkoi-s-vnutrennym-shestyhrannykom-chernyi-ru", "в наявності", "з ПДВ", "У назві М2,6×6, у таблиці — М2,5×6: звірити різьбу. Мінімальне замовлення на сайті 200 грн."),
    "P38a": (None, "шт", 10, "", "", "не знайдено", "", "M2,5×8 DIN912 у перевірених магазинах немає (MiBox — лише M2×8). Підібрати в іншому магазині кріплення."),
    "P39": (1.00, "шт", 20, "mibox.com.ua", "https://mibox.com.ua/ru/samorez-sjh-2kh6-din-9051-s-tsylyndrycheskoi-holovkoi-y-vnutrennym-shestyhrannykom-ru", "в наявності", "з ПДВ", "Саморіз 2×6 DIN 9051 (сталь) замість PA2×6; пілот у пластику Ø1,6."),
    "P40": (0.81, "шт", 100, "smdua.in.ua", "https://smdua.in.ua/m2x5-d7985-a4_id246173", "склад 3400, поставка 20–30 дн.", "без ПДВ", ""),
    "P42": (73, "уп. 100 шт", 1, "vseplus.com", "https://vseplus.com/ua/product/kabelna-stazka-100h25mm-gt-100m-149560", "в наявності", "з ПДВ", "Попередній продавець — немає в наявності."),
    "P43": (1.70, "шт", 10, "mibox.com.ua", "https://mibox.com.ua/ru/vynt-sjh-m2x5-din-912-s-tsylyndrycheskoi-holovkoi-s-vnutrennym-shestyhrannykom-chernyi-ru", "в наявності", "з ПДВ", ""),
    "P45": (1.70, "шт", 10, "mibox.com.ua", "https://mibox.com.ua/hvynt-sjh-m3x6-din-912-z-tsylindrychnoiu-holovkoiu-z-vnutrishnim-shestyhrannykom-chornyi-ua", "в наявності", "з ПДВ", "SJH M3×6 DIN 912, головка Ø5,5×3, сталь 8.8. Мінімальне замовлення на сайті 200 грн — разом з P38/P43."),
    "P44": (313, "туба 100 г", 1, "vseplus.com", "https://vseplus.com/ua/product/klej-germetik-kafuter-k-5931wl-608040", "в наявності", "з ПДВ", "Kafuter K-5931WL: безкислотний силікон, діелектрик."),
    "C01": (119, "набір", 1, "arduino.ua", "https://arduino.ua/prod1480-nabir-termoysadok-korotkih-328-sht", "в наявності", "з ПДВ", ""),
}
for i in ("P29", "P30", "P31", "M07", "M08"):
    PRICES[i] = (None, "шт", 1, "3dforma.com.ua", "https://3dforma.com.ua/", "друк за запитом", "", "Вартість друку — за розрахунком виконавця за STL.")
PRICES["M06"] = (None, "шт", 1, "kzs.com.ua", "https://kzs.com.ua/rezka-stekla-i-zerkal/", "різка за запитом", "", "")
WIRE = {  # (awg, colour) -> (row id, price, per, url)
    ("20", "black"): ("W01", 16, "https://arduino.ua/prod2412-kabel-20awg-v-silikonovoi-izolyacii-50-sm-chernii"),
    ("20", "red"): ("W02", 16, "https://arduino.ua/prod3774-kabel-20awg-v-silikonovoi-izolyacii-50-sm-krasnii"),
    ("24", "black"): ("W03", 13, "https://arduino.ua/prod3609-kabel-24awg-v-silikonovoi-izolyacii-50-sm-chernii"),
    ("24", "red"): ("W04", 13, "https://arduino.ua/prod3608-kabel-24awg-v-silikonovoi-izolyacii-50-sm-krasnii"),
    ("26", "black"): ("W05", 10, "https://arduino.ua/prod2413-kabel-26awg-v-silikonovoi-izolyacii-50-sm-chernii"),
    ("26", "blue"): ("W06", 10, "https://arduino.ua/prod4958-kabel-26awg-v-silikonovoi-izolyacii-50-sm-sinii"),
    ("26", "green"): ("W07", 10, "https://arduino.ua/prod4956-kabel-26awg-v-silikonovoi-izolyacii-50-sm-zelenii"),
    ("26", "orange"): ("W08", 6, "https://voltaris-energy.com.ua/catalog/kabel-26awg-0-15mm-pomaranchevyi-midnyi-v-sylikonovii-izolia-awg11190"),
    ("26", "red"): ("W09", 10, "https://arduino.ua/prod3775-kabel-26awg-v-silikonovoi-izolyacii-50-sm-krasnii"),
    ("26", "white"): ("W10", 10, "https://arduino.ua/prod4955-kabel-26awg-v-silikonovoi-izolyacii-50-sm-belii"),
    ("26", "yellow"): ("W11", 10, "https://arduino.ua/prod4957-kabel-26awg-v-silikonovoi-izolyacii-50-sm-jeltii"),
    ("14", "black"): ("W12", 40, "https://arduino.ua/prod922-kabel-14awg-v-silikonovoi-izolyacii-50-sm-chernii"),
    ("14", "red"): ("W13", 40, "https://arduino.ua/prod3403-kabel-14awg-v-silikonovoi-izolyacii-50-sm-krasnii"),
}
# JST XH rows inherited from RevM carried XA (B0#B-XASK / XAP / SXA) models and vendor titles, P13 even a Phoenix
# terminal block. Board connectors -> the XH STEPs the carrier RevF uses; plug housings -> simplified XHP STEPs
# from tools/revn_xhp_plugs.py (JST catalogue dimensions); the crimp contact has no STEP.
_XH_STEP = "06_KiCad_Gerber/Carrier_RevF/3d-models/JST_XH_S{n}B-XH-A_1x0{n}_P2.50mm_Horizontal.step"
_XHP_STEP = "04_3D_Assembly_STEP/Component_Library/JST_XHP-0{n}/JST_XHP-0{n}.step"
XH_FIX = {  # id: (model, vendor_title)
    "P13": (_XH_STEP.format(n=2), "S2B-XH-A-1 (JST)"),
    "P14": (_XH_STEP.format(n=8), "S8B-XH-A-1 (JST)"),
    "P15": (_XH_STEP.format(n=3), "S3B-XH-A-1 (JST)"),
    "P16": (_XH_STEP.format(n=4), "NX2500-04SMR (Joint Tech), аналог S4B-XH-A"),
    "P17": (_XHP_STEP.format(n=8), "XHP-8 (JST)"),
    "P17a": (_XHP_STEP.format(n=2), "XHP-2 (JST)"),
    "P18": (_XHP_STEP.format(n=3), "XHP-3 (JST)"),
    "P19": (_XHP_STEP.format(n=4), "XHP-4 (JST)"),
    "P20": ("", "SXH-001T-P0.6 (JST)"),
}
XH_NO_MODEL = "3D-моделі цієї деталі в пакеті немає."
XHP_SIMPLE = "3D-модель спрощена за розмірами каталогу JST."
# plug housings: id -> (circuits, where it goes); pictures = renders of the XHP models (tools/render_part_images.py)
XHP_ROWS = {"P17a": (2, "J3 — 5 В від DC/DC (джгут H04)"),
            "P17": (8, "J4 — TFT (джгут H06; 7 контактів, гніздо 8 вільне)"),
            "P18": (3, "J5 — DS18B20 (джгут H07) і J6 — реле (джгут H09)"),
            "P19": (4, "J7 — кнопки (джгут H08)")}


def _pins(n):
    return f"{n} контакти" if n in (2, 3, 4) else f"{n} контактів"


def fix_xh_rows(rows):
    for r in rows:
        fix = XH_FIX.get(r["id"])
        if not fix:
            continue
        r["model"], r["vendor_title"] = fix
        moq = f" Мінімальна партія {r['moq']} шт." if (r.get("moq") or 0) > 1 else ""
        if r["id"] in ("P13", "P14", "P15", "P16"):
            r["image_source_url"] = "KiCad 3D library (JST_XH S#B-XH-A Horizontal)"
        elif r["id"] in XHP_ROWS:
            n, where = XHP_ROWS[r["id"]]
            w = f"{2.5 * (n - 1) + 4.8:.1f}".replace(".", ",")
            r["item"] = f"Корпус вилки JST XH XHP-{n}, {_pins(n)} — до {where.split(' — ')[0] if ' і ' not in where else 'J5, J6'}"
            r["note"] = (f"Вилка до {where}. Вставляється в боковий роз’єм S{n}B-XH-A на нижньому боці плати з відкритого боку "
                         f"(протилежного виводам): заходить на 4,7 мм, виступає з роз’єму на 2,8 мм. Корпус {w} × 5,7 × 7,5 мм, "
                         f"PA66 натуральний (білий). Контакти — SXH-001T-P0.6 (P20). Вилки XA від RevJ не підходять.{moq} "
                         f"Картинка — рендер спрощеної 3D-моделі за каталогом JST XH.")
            r["image"] = f"09_Procurement_UA/images/item_{r['id']}_xhp_{n:02d}.jpg"
            r["image_kind"] = "3D-рендер (спрощена модель за каталогом JST)"
            r["image_source_url"] = ""
        else:   # P20, crimp contact
            r["note"] = ("Обтискні контакти для всіх вилок XHP: 2 (J3) + 7 (J4, гніздо 8 вільне) + 3 (J5) + 3 (J6) + 4 (J7) = 19, "
                         f"замовити 25. Провід AWG 28–22 (0,08–0,33 мм²), ізоляція Ø0,9–1,9 мм; обтискач під JST XH.{moq} {XH_NO_MODEL}")
            r["image_source_url"] = ""
    return rows


COLOR_UA = {"black": "чорний", "red": "червоний", "yellow": "жовтий", "green": "зелений", "blue": "синій", "white": "білий", "orange": "помаранчевий"}


def harness_rows():
    with open(RN / f"harness/Wire_lengths_inside_{REV}.csv", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


# ------------------------------------------------------------------------------------ RevO changes
# RevO: relay on 4x M3x6 into bosses (pocket filled), lower cover on 6x M2.5x8 without the old RevJ holes.
RO = ROOT / "design/RevO"
CASE_SWAP = {"01_Upper_case_RevM": "01_Upper_case_RevO", "02_Lower_cover_RevM": "02_Lower_cover_RevO",
             "00_Fit_test_slice_RevM": "00_Fit_test_slice_RevO", "10_Relay_FC65_RevK": "10_Relay_FC65_RevO"} | \
            {f"37_Lower_cover_M2p5x8_{i}_RevM": f"37_Lower_cover_M2p5x8_{i}_RevO" for i in range(1, 5)}


def swap_names(text):
    for a, b in CASE_SWAP.items():
        text = text.replace(a, b)
    return text


def revo_procurement(out, by):
    for r in out:
        if r["id"] in ("P29", "P30"):
            for k in ("files", "model"):
                if r.get(k):
                    r[k] = swap_names(r[k])
        if r["id"] == "P29":
            r["item"] = "Верхній корпус RevO: паз і засувки під плату, 4 бобишки M3 під реле, кишеня DC/DC"
            r["mpn"] = "Upper case RevO"
        if r["id"] == "P30":
            r["item"] = "Нижня кришка RevO: 6 гвинтів, без зайвих отворів"
            r["mpn"] = "Lower cover RevO"
        if r["id"] == "P04":
            r["note"] = (r.get("note", "") + " RevO: кріпиться 4× M3×6 (P45) у бобишки корпусу, без герметика.").strip()
        if r["id"] == "P38a":
            r["need"], r["buy"] = 6, 10
            r["item"] = "Гвинт M2,5×8 для нижньої кришки RevO (6 шт.)"
        if r["id"] == "P44":
            r["note"] = (r.get("note", "") + " RevO: лише для DC/DC (реле — на гвинтах).").strip()
    m3 = dict(by["P43"], id="P45", ref="K1", item="Гвинт M3×6 DIN912 для реле (4 шт.)", mpn="SJH M3×6 DIN 912",
              need=4, buy=10, unit="шт.", model="04_3D_Assembly_STEP/parts_STEP/38_Relay_M3x6_1_RevO.step", files="",
              note="Вкручується в пілотний отвір Ø2,5 бобишки (нарізає різьбу в пластику). Не перетягувати.")
    out.append(m3)


def revo_files(out):
    """Swap print STLs, placed STEPs and images of the case, cover, relay and screws for RevO."""
    for d in (out / "05_Print_STL", out / KIT / "1_Друк_STL"):
        for old, new in CASE_SWAP.items():
            if (d / f"{old}.stl").exists():
                (d / f"{old}.stl").unlink()
                B.put(RO / f"{new}.stl", d / f"{new}.stl")
        for rd in d.glob("README*"):
            rd.write_text(revo_print_readme(rd.read_text(encoding="utf-8")), encoding="utf-8")
    ps = out / "04_3D_Assembly_STEP/parts_STEP"
    for old in CASE_SWAP:
        if (ps / f"{old}.step").exists():
            (ps / f"{old}.step").unlink()
    for p in (RO / "parts_STEP").glob("*RevO.step"):
        B.put(p, ps / p.name)
    for p in (RO / "images").glob("revo_*.png"):
        B.put(p, out / "02_Assembly_Wiring_Images" / f"RevO_{p.name[5:]}")
        B.put(p, out / "08_Instructions_Service/images" / p.name)


def revo_print_readme(t):
    head = ("# JK BMS підігрів — RevO: корпус і нижня кришка, 01.12.2026\n\n"
            "## Зміни RevO (поверх RevM)\n\n"
            "- **Реле на 4 гвинтах M3** замість ніші під герметик:\n"
            "  - ніша під реле закрита, на її місці 4 бобишки Ø6 × 2,5 мм під власні отвори модуля (44 × 28 мм);\n"
            "  - пілотні отвори Ø2,5 мм глибиною 5,5 мм (1 мм до лицьової поверхні), гвинти M3×6 DIN 912 нарізають різьбу в пластику;\n"
            "  - реле стоїть на 2,5 мм ближче до відкритого боку, виводи пайки не торкаються корпусу (зазор 0,5 мм).\n"
            "- **Нижня кришка на 6 гвинтів M2,5×8** (було 4): дві нові бобишки посередині довгих стінок (X 78 мм) з конусом 45° "
            "для друку без підтримок; у губі кришки — вирізи навколо них.\n"
            "- **Прибрано зайві отвори кришки** від RevJ: 4 отвори старих стійок плати, 2 вирізи під колони реле, кутовий отвір без гвинта.\n"
            "- DC/DC без змін (на герметик у своїй кишені). Джгути перераховані під нове положення реле: перетинів немає.\n\n")
    t = t.split("\n", 1)[1] if t.startswith("# ") else t
    t = swap_names(t).replace("Реле й DC/DC на герметик, платою на дно кишень.",
                              "Реле: 4× M3×6 у бобишки, деталями до відкритого боку. DC/DC — на герметик, платою на дно кишені.")
    t = t.replace("Нижня кришка: 4× **M2,5×8**", "Нижня кришка: 6× **M2,5×8**").replace("Глибша на 2 мм", "Глибша на 2 мм, 6 гвинтів")
    return head + t


def revo_items(d):
    """Viewer: new case/cover/relay meshes, two more cover screws, four relay screws."""
    items, tris = [], 0
    by = {i["id"]: i for i in d["items"]}
    for it in d["items"]:
        new = CASE_SWAP.get(it["id"])
        if not new:
            items.append(it)
            continue
        m, t = B.mesh_item(RO / "viewer" / f"{new}.stl", it["geometry"][0]["c"])
        tris += t - sum(len(g["i"]) // 3 for g in it["geometry"])
        n = dict(it, **m, id=new, source=f"04_3D_Assembly_STEP/parts_STEP/{new}.step")
        n["documents"] = [dict(doc, path=swap_names(doc["path"])) for doc in it["documents"]]
        if new.startswith("01_Upper"):
            n.update(name="Верхній корпус RevO: реле на 4× M3, паз і засувки під плату", mpn="Upper case RevO",
                     description="Ніша під реле закрита; 4 бобишки Ø6×2,5 з пілотом Ø2,5 під M3×6; 2 нові бобишки кришки посередині довгих стінок. "
                                 "DC/DC у кишені на герметик. Друк лицем вниз без підтримок.")
        elif new.startswith("02_Lower"):
            n.update(name="Нижня кришка RevO: 6 гвинтів", mpn="Lower cover RevO",
                     description="Без електроніки. 6× M2,5×8; старі отвори RevJ закриті.")
        elif new.startswith("10_Relay"):
            n.update(name="Модуль реле 5 V 30 A (на 4× M3)", description="Платою на бобишки, деталями до відкритого боку; 4× M3×6.")
        elif new.startswith("37_"):
            n.update(description="Нижня кришка RevO: 6 гвинтів.")
        items.append(n)
    scr = next(i for i in items if i["id"] == "37_Lower_cover_M2p5x8_1_RevO")
    extra = [(f"37_Lower_cover_M2p5x8_{i}_RevO", f"Гвинт нижньої кришки M2,5×8 #{i}", "P38a", "SC2b", "M2.5×8", "Нижня кришка RevO: 6 гвинтів.",
              [0, -15 if i == 5 else 15, 18]) for i in (5, 6)]
    extra += [(f"38_Relay_M3x6_{i}_RevO", f"Гвинт реле M3×6 #{i}", "P45", "SC3", "M3×6 DIN 912", "Реле на бобишках корпусу RevO.", [0, 0, 30])
              for i in range(1, 5)]
    for iid, name, pid, ref, mpn, desc, ex in extra:
        m, t = B.mesh_item(RO / "viewer" / f"{iid}.stl", scr["geometry"][0]["c"])
        tris += t
        items.append(dict(scr, **m, id=iid, name=name, purchaseId=pid, ref=ref, mpn=mpn, description=desc, explode=ex,
                          source=f"04_3D_Assembly_STEP/parts_STEP/{iid}.step",
                          documents=[dict(scr["documents"][0], path=f"04_3D_Assembly_STEP/parts_STEP/{iid}.step")] + scr["documents"][1:]))
    d["items"] = items
    d["stats"]["placedParts"] += len(extra)
    d["stats"]["triangles"] += tris
    return by


def procurement_rows(wires):
    rows = json.loads((SRC / "09_Procurement_UA/document_rows.json").read_text())
    by = {r["id"]: r for r in rows}
    need = {}
    for w in wires:
        need[(w["AWG"], w["color"])] = need.get((w["AWG"], w["color"]), 0) + int(w["cut_length_mm"])
    out = []
    for r in rows:
        if r["id"].startswith("W"):
            continue
        out.append(r)
    tmpl = by["W01"]
    for (awg, col), (wid, price, url) in sorted(WIRE.items(), key=lambda x: x[1][0]):
        mm = need.get((awg, col), 0)
        if awg == "14":
            mm_buy = 1000                      # internal 55–65 mm + external battery leads to XT90 (fit on site)
            note = (f"AWG14 вхідне живлення: усередині {mm} мм (H01); плюс зовнішні дроти через PG7 до XT90 — за місцем. "
                    "Замовлено 1 м. Мідь 2,07 мм².")
        else:
            mm_buy = max(500, int(math.ceil(mm / 500.0) * 500)) if mm else 0
            note = f"Нарізка за {REV}: {mm} мм із сервісним запасом; продається відрізками по 0,5 м."
        if mm == 0 and awg != "14":
            continue
        r = dict(tmpl, id=wid, ref="Дріт", item=f"Монтажний дріт AWG{awg}, {COLOR_UA[col]}", mpn=f"AWG{awg} / {COLOR_UA[col]}",
                 need=round(mm / 1000, 3), buy=mm_buy / 1000, unit="м", url=url, note=note,
                 shop="voltaris-energy.com.ua" if "voltaris" in url else "arduino.ua", image=tmpl.get("image") if awg != "14" else by["W02"].get("image"))
        out.append(r)
        per = "м" if "voltaris" in url else "0,5 м"
        PRICES[wid] = (price, per, 1, r["shop"], url, "в наявності" if "arduino" in url else "наявність підтверджують до оплати", "з ПДВ", "")
    if CASE == "RevO":
        revo_procurement(out, by)
    sec = {}
    for i in ("P01", "P12", "P13", "P14", "P15", "P16", "P21", "P22", "P23", "P24", "P25", "P26", "P27"):
        sec[i] = SEC_PCB
    for i in ("P29", "P30", "P31", "M06", "M07", "M08"):
        sec[i] = SEC_PRINT
    for r in out:
        r["section"] = sec.get(r["id"], SEC_BUY)
        if r["id"] == "P20":
            r["need"], r["buy"] = 19, 25
            r["note"] = "SXH-001T-P0.6: 2 (J3) + 7 (J4, pin 8 NC) + 3 (J5) + 3 (J6) + 4 (J7) = 19. Обтискач під JST XH."
        if r["id"] == "P17":
            r["note"] = "XHP-8 для J4 (TFT): 7 контактів, гніздо 8 вільне."
        if r["id"] == "P10":
            r["buy"] = 0
        if r["id"] == "P39":
            r["buy"], r["item"], r["mpn"] = 20, "Саморіз 2×6 для кнопкового модуля", "SJH 2×6 DIN 9051"
        p = PRICES.get(r["id"])
        if p:
            price, per, moq, shop, url, avail, vat, extra = p
            r.update(price=price, price_per=per, moq=moq, availability=avail, vat=vat, checked=DATE)
            if url:
                r["url"], r["shop"] = url, shop
            if extra and extra not in r.get("note", ""):
                r["note"] = (r.get("note", "") + " " + extra).strip()
            if price is None:
                r["line_total"] = None
            elif per == "0,5 м":
                r["line_total"] = round(price * float(r["buy"]) / 0.5, 2)
            elif per == "м":
                r["line_total"] = round(price * max(1.0, float(r["buy"])), 2)
            elif per.startswith("уп."):             # pack of N pieces, "buy" counts pieces
                n = int(re.search(r"(\d+)", per).group(1))
                r["line_total"] = round(price * math.ceil(float(r["buy"]) / n), 2)
            else:
                r["line_total"] = round(price * max(float(r["buy"] or 0), moq if float(r["buy"] or 0) > 0 else 0), 2)
        else:
            r.update(price=None, price_per="", moq=0, availability=r.get("status", ""), vat="", line_total=None, checked=DATE)
        if r["id"] in ("P26", "P28") or float(r.get("buy") or 0) == 0:
            r["line_total"] = 0.0 if r.get("price") is not None or r["id"] in ("P10", "P26", "P28", "M07") else r["line_total"]
    fix_xh_rows(out)
    order = {s: i for i, s in enumerate(SECTIONS)}
    out.sort(key=lambda r: (order[r["section"]], r["id"]))
    return out


def totals(rows):
    t = {s: 0.0 for s in SECTIONS}
    unknown = {s: [] for s in SECTIONS}
    for r in rows:
        if r.get("line_total") is None:
            unknown[r["section"]].append(r["id"])
        else:
            t[r["section"]] += r["line_total"]
    return t, unknown


def fmt(v):
    return "—" if v is None else f"{v:,.2f}".replace(",", " ").replace(".", ",")


def write_xlsx(rows, path):
    import openpyxl
    from openpyxl.drawing.image import Image as XLImage
    from openpyxl.styles import Alignment, Font, PatternFill
    from PIL import Image
    import io
    t, unk = totals(rows)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Почати тут"
    lines = [(f"JK BMS — закупівля в Україні / {REV} ({DATE})", ""), ("", ""),
             ("Склад", f"Плата-носій RevF, корпус {CASE}, джгути {REV} (JST XH S#B-XH-A, вхідне живлення AWG14). Нагрівач виключено."),
             ("Ціни", f"Перевірено {DATE}. Частина цін — без ПДВ (rcscomponents, smdua): позначено в колонці ПДВ. Сума рядка = ціна × max(замовити, мін. партія)."),
             ("Мінімальні партії", "JST XH у rcscomponents продаються партіями від 10 до 108 шт. — це основна частина суми розділу «Друкована плата» і корпусів вилок."),
             ("Без ціни", "Виготовлення плати, друк, скло, NTC 5D13, тримач запобіжника, M2,5×8 — за запитом (див. рядки)."), ("", "")]
    for s in SECTIONS:
        lines.append((s, f"≈ {fmt(t[s])} грн; без ціни: {', '.join(unk[s]) or '—'}"))
    lines.append(("Разом (відомі ціни)", f"≈ {fmt(sum(t.values()))} грн"))
    for a, b in lines:
        ws.append([a, b])
    ws["A1"].font = Font(size=15, bold=True)
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 26, 120
    for row in ws.iter_rows(min_row=3):
        row[0].font = Font(bold=True)
        row[1].alignment = Alignment(wrap_text=True)
    head = ["ID", "Фото", "Позначення", "Товар / артикул", "Потрібно", "Од.", "Замовити", "Ціна, грн", "За", "Мін. партія",
            "ПДВ", "Сума, грн", "Наявність", "Магазин", "Примітка", "Файл проєкту"]
    widths = [7, 24, 14, 40, 9, 6, 9, 10, 10, 10, 9, 11, 22, 22, 60, 50]
    for s in SECTIONS:
        sh = wb.create_sheet(s)
        sh.append([f"JK BMS / {s} / {DATE}"])
        sh.append([f"Сума розділу (відомі ціни): {fmt(t[s])} грн"])
        sh.append([])
        sh.append(head)
        sh["A1"].font = Font(size=14, bold=True)
        for c in sh[4]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="0B3B4A")
            c.alignment = Alignment(wrap_text=True)
        for i, w in enumerate(widths):
            sh.column_dimensions[openpyxl.utils.get_column_letter(i + 1)].width = w
        n = 5
        for r in (x for x in rows if x["section"] == s):
            files = "; ".join(x for x in (r.get("files", ""), r.get("model", "")) if x)
            sh.append([r["id"], "", r["ref"], f"{r['item']}\n{r['mpn']}", r["need"], r["unit"], r["buy"], r.get("price"), r.get("price_per"),
                       r.get("moq") or "", r.get("vat"), r.get("line_total"), r.get("availability"), r.get("shop") or "—", r.get("note", ""), files])
            if r.get("url"):
                sh.cell(n, 14).hyperlink = r["url"]
                sh.cell(n, 14).font = Font(color="1F5FA8", underline="single")
            for c in sh[n]:
                c.alignment = Alignment(wrap_text=True, vertical="top")
            p = OUT / r["image"] if r.get("image") else None
            if p and p.exists():
                im = Image.open(p).convert("RGB")
                im.thumbnail((170, 120))
                buf = io.BytesIO()
                im.save(buf, "PNG")
                sh.add_image(XLImage(buf), f"B{n}")
                sh.row_dimensions[n].height = 95
            else:
                sh.row_dimensions[n].height = 55
            n += 1
        sh.append(["", "", "", "Разом (відомі ціни)", "", "", "", "", "", "", "", t[s]])
        sh.cell(n, 4).font = sh.cell(n, 12).font = Font(bold=True)
        sh.freeze_panes = "A5"
    wb.save(path)


def write_proc_pdf(rows, path):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from PIL import Image
    if "UA" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("UA", B.FONT))
    t, unk = totals(rows)
    h = ParagraphStyle("h", fontName="UA", fontSize=15, leading=19, spaceAfter=4)
    s2 = ParagraphStyle("s2", fontName="UA", fontSize=11.5, leading=15, spaceBefore=8, spaceAfter=4)
    c = ParagraphStyle("c", fontName="UA", fontSize=7.6, leading=9.6)
    esc = lambda x: str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    story = [Paragraph(f"JK BMS — закупівля {REV} ({DATE})", h),
             Paragraph(f"Ціни перевірено {DATE}. Сума рядка = ціна × max(замовити, мін. партія). Разом за відомими цінами ≈ {fmt(sum(t.values()))} грн "
                       "(частина цін без ПДВ — див. колонку). Позиції «за запитом» не враховані.", c)]
    for sec in SECTIONS:
        story.append(Paragraph(f"{sec} — ≈ {fmt(t[sec])} грн", s2))
        data = [[Paragraph(x, c) for x in ("ID", "Фото", "Позиція", "Потр. / замов.", "Ціна", "Сума", "Магазин, наявність, примітка")]]
        for r in (x for x in rows if x["section"] == sec):
            p = OUT / r["image"] if r.get("image") else None
            im = ""
            if p and p.exists():
                pi = Image.open(p)
                im = RLImage(str(p), width=20 * mm, height=20 * mm * pi.height / pi.width)
            shop = f'<link href="{esc(r["url"])}" color="#1f5fa8">{esc(r.get("shop") or r["url"])}</link>' if r.get("url") else "магазин не знайдено"
            price = f"{fmt(r.get('price'))} / {esc(r.get('price_per', ''))}<br/>{esc(r.get('vat', ''))}" + (f"<br/>мін. {r['moq']}" if (r.get('moq') or 0) > 1 else "")
            data.append([Paragraph(r["id"], c), im, Paragraph(f"<b>{esc(r['ref'])}</b> {esc(r['item'])}<br/>{esc(r['mpn'])}", c),
                         Paragraph(f"{r['need']} / {r['buy']} {esc(r['unit'])}", c), Paragraph(price, c),
                         Paragraph(fmt(r.get("line_total")), c),
                         Paragraph(f"{shop} — {esc(r.get('availability', ''))}<br/>{esc(r.get('note', ''))}", c)])
        tb = Table(data, colWidths=[12 * mm, 23 * mm, 62 * mm, 22 * mm, 24 * mm, 18 * mm, 105 * mm], repeatRows=1)
        tb.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#9fb3bb")),
                                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e3eef1")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story += [tb, Spacer(1, 6)]
    SimpleDocTemplate(str(path), pagesize=landscape(A4), leftMargin=10 * mm, rightMargin=10 * mm, topMargin=10 * mm,
                      bottomMargin=10 * mm, title=f"JK BMS закупівля {REV}").build(story)


# ------------------------------------------------------------------------------------------- docs
def harness_table(wires):
    return [[w["id"], w["from"], w["to"], f"AWG{w['AWG']} {COLOR_UA.get(w['color'], w['color'])}", w["route_mm"], w["cut_length_mm"]] for w in wires]


CONNECTORS_N = [
    ["J3", "S2B-XH-A ↔ XHP-2", "1 +5V_IN; 2 GND", "H04 → вихід TPS54560 (пайка)"],
    ["J4", "S8B-XH-A ↔ XHP-8", "1 GND; 2 3V3; 3 SCK; 4 MOSI; 5 RST; 6 DC; 7 CS; 8 NC", "H06 → піни TFT 1–7 (пайка)"],
    ["J5", "S3B-XH-A ↔ XHP-3", "1 GND; 2 DQ; 3 3V3", "H07 → дроти зонда DS18B20 через PG7-3"],
    ["J6", "S3B-XH-A ↔ XHP-3", "1 +5V_IN; 2 GND; 3 IN", "H09 → гвинтовий клемник керування реле"],
    ["J7", "S4B-XH-A ↔ XHP-4", "1 GND; 2 UP; 3 DOWN; 4 OK", "H08 → площадки модуля кнопок (пайка)"],
]


def harness_blocks(wires, img):
    tot = {}
    for w in wires:
        tot[w["AWG"]] = tot.get(w["AWG"], 0) + int(w["cut_length_mm"])
    return [
        ("h1", f"Джгути {REV} — роз’єми JST XH, траси, довжини"),
        ("p", f"{DATE}. Плата RevF: усі сигнальні роз’єми — JST XH S#B-XH-A з боковим входом на нижньому боці плати; вилки XHP-n, "
              "контакти SXH-001T-P0.6 (AWG 22–28). Траси прокладені в CAD від виходу вилки до клеми модуля й перевірені на "
              "перетини з корпусом, кришкою, платою, ESP32, TFT, тримачем кнопок, реле й DC/DC: перетинів немає."),
        ("p", "Довжина нарізки = траса + сервісний запас + запас на кінцях, округлено вгору до 5 мм. Перед серійною нарізкою — примірка."),
        ("h2", "Роз’єми плати"),
        ("table", ["Роз’єм", "Плата ↔ вилка", "Контакти", "Джгут → куди"], CONNECTORS_N, [0.07, 0.2, 0.4, 0.33]),
        ("h2", "Вхідне живлення AWG14"),
        ("p", "H01 (АКБ+ до FU1, АКБ− до SP_GND) — AWG14 силікон (Ø ізоляції ≈ 3,2 мм), безперервно через PG7-1/PG7-2 до XT90. "
              "PG7 затискає 3–6,5 мм: AWG14 по одному проводу в гермоввід. Решта силового кола (H02, H05) — AWG20: струм нагрівача "
              "обмежений термозахистом KSD9700 5 А."),
        ("h2", "Таблиця нарізки"),
        ("table", ["Дріт", "Звідки", "Куди", "Переріз", "Траса, мм", "Нарізка, мм"], harness_table(wires), [0.19, 0.2, 0.25, 0.14, 0.1, 0.12]),
        ("p", "Разом нарізки: " + "; ".join(f"AWG{k} — {v} мм" for k, v in sorted(tot.items())) + ". Плюс зовнішні дроти AWG14 до XT90 — за місцем."),
        ("img", "harness_open_side.png", img / "harness_open_side.png"),
        ("img", "harness_relay_dcdc.png", img / "harness_relay_dcdc.png"),
    ]


def assembly_steps(wires):
    """Steps for the HTML assembly tab and the PDF guide."""
    P = "05_Print_STL/"
    return [
        {"title": "Друк і пробна смужка", "text": [f"Надрукувати 00_Fit_test_slice_{CASE}.stl, приміряти плату RevF у паз і засувку.",
                                                   "Потім корпус, кришку, тримач кнопок, U-утримувач (PETG/ASA, 0,2 мм, 4 периметри, без підтримок)."],
         "items": [f"01_Upper_case_{CASE}", f"02_Lower_cover_{CASE}"], "buy": ["P29", "P30", "P31", "M08"],
         "files": [P + f"00_Fit_test_slice_{CASE}.stl", P + f"01_Upper_case_{CASE}.stl", P + f"02_Lower_cover_{CASE}.stl", P + "README_UA.md"]},
        {"title": "Плата RevF", "text": ["Замовити плату за Gerber. Запаяти SMD (R1, R2, R4, R5, C1–C3, D1) і гнізда J1/J2 зверху.",
                                         "Роз’єми JST XH J3–J7 — на НИЖНІЙ бік, вхід до краю за шовкографією; паяти зверху."],
         "items": ["03_Carrier_RevF", "03a_Carrier_RevF_sockets_J1_J2", "03b_Carrier_RevF_XH_J3_J7"],
         "buy": ["P01", "P12", "P13", "P14", "P15", "P16", "P21", "P22", "P23", "P24", "P25", "P27"],
         "files": ["06_KiCad_Gerber/Carrier_RevF/JK_BMS_Carrier_RevF_JLCPCB_Gerbers.zip", "06_KiCad_Gerber/Carrier_RevF/BOM_RevF.csv",
                   "06_KiCad_Gerber/Carrier_RevF/2d-layouts/JK_BMS_Carrier_RevF.kicad_pro"]},
        {"title": "Лицьова панель", "text": ["Скло 52×36×2, TFT (4× M2×5), модуль кнопок із тримачем (2 саморізи 2×6)."],
         "items": ["05_TFT_GMT02002_58x28_RevI", "30_Protective_glass_52x36x2_RevI", "07_Tact_3bit_35x14", "09_Button_cradle_RevD"],
         "buy": ["P03", "M06", "P06", "P40", "P39"], "files": []},
        {"title": "Реле й DC/DC на герметик", "text": ["Попередньо приєднати силові дроти (H02-02, H05-01 до реле; H03 до VIN TPS54560; H04 до OUT).",
                                                       "Тонкий шар нейтрального силікону на дно кишені; модуль платою на дно, деталями до відкритого боку."],
         "items": [RELAY, "22_TPS54560_RevK"], "buy": ["P04", "P05", "P44"], "files": []} if CASE != "RevO" else
        {"title": "Реле на 4× M3, DC/DC на герметик", "text": [
            "Попередньо приєднати силові дроти (H02-02, H05-01 до реле; H03 до VIN TPS54560; H04 до OUT).",
            "Реле: платою на 4 бобишки, деталями до відкритого боку; 4× M3×6 у пілотні отвори Ø2,5 — різьба нарізається в пластику, не перетягувати.",
            "DC/DC: тонкий шар нейтрального силікону на дно кишені, платою на дно."],
         "items": [RELAY, "38_Relay_M3x6_1_RevO", "22_TPS54560_RevK"], "buy": ["P04", "P45", "P05", "P44"], "files": []},
        {"title": "Силове коло та вводи", "text": ["PG7 ×3, XT60E-M (2× M2,5×6), тримач запобіжника, NTC, сплайси SP_58V/SP_GND.",
                                                   "H01 — AWG14 через PG7-1/2 до XT90; H02/H05 — AWG20."],
         "items": ["11_PG7_1_Standard12p5_RevJ", "13_KLS5-254-2_Holder", "14_XT60E_M_Inside_RevI", "25_RT1_MF72_5D13_5ohm_5A"],
         "buy": ["P32", "P33", "P34", "P10", "P11", "P08", "P38", "W12", "W13", "C01"], "files": [PDF_HARNESS]},
        {"title": "Плата в корпус", "text": ["ESP32 у гнізда. Край плати з J4 — у паз під кутом ~10°, довернути до клацання обох засувок.",
                                            "U-утримувач ESP32: 2× M2×5."], "items": ["03_Carrier_RevF", "04_WeAct_envelope_RevM", "32_ESP32_retainer_RevM"],
         "buy": ["P02", "P43"], "files": []},
        {"title": "Джгути XH знизу", "text": ["Вилки вставляються з відкритого боку: J4 (TFT, через розрив паза), J5 (зонд, біля кута), "
                                              "J7 (кнопки, між засувками), J3 (5 В до DC/DC), J6 (реле).",
                                              "Довжини — таблиця нарізки нижче; дроти покласти під платою, не на засувки."],
         "items": [w["id"] for w in wires if w["id"].startswith(("H04", "H06", "H07", "H08", "H09"))][:1],
         "buy": ["P17", "P17a", "P18", "P19", "P20", "W05", "W09", "W11"], "files": [PDF_HARNESS, f"{HARN}/Wire_lengths_{REV}.csv"]},
        {"title": "Перевірка й закриття", "text": ["Полярність, КЗ; 5,0 В на J3 без ESP32; потім 3,3 В, TFT, зонд, кнопки, реле без навантаження.",
                                                   f"Нижня кришка: {6 if CASE == 'RevO' else 4}× M2,5×8."], "items": [f"37_Lower_cover_M2p5x8_1_{CASE}"], "buy": ["P38a"],
         "files": [PDF_SERVICE]},
    ]


def assembly_guide(wires, img):
    blocks = [("h1", f"Складання — JK BMS {REV}"),
              ("p", f"{DATE}. Корпус {CASE}, плата RevF, джгути {REV}. Усі плати — у кришці з дисплеєм; нижня кришка порожня, ставиться останньою.")]
    if CASE == "RevO":
        blocks += [("h2", "Зміни RevO"),
                   ("ul", ["Реле кріпиться 4× M3×6 у бобишки корпусу (ніша під герметик закрита); пілот Ø2,5, глибина 5,5 мм.",
                           "Нижня кришка — 6× M2,5×8: дві нові бобишки посередині довгих стінок; старі отвори RevJ у кришці закриті.",
                           "Реле на 2,5 мм ближче до відкритого боку; джгути перераховані, перетинів немає."]),
                   ("img", "revo_relay_m3.png", img / "revo_relay_m3.png"), ("img", "revo_cover_outside.png", img / "revo_cover_outside.png")]
    for n, s in enumerate(assembly_steps(wires), 1):
        blocks.append(("h2", f"{n}. {s['title']}"))
        blocks.append(("ul", s["text"]))
    blocks += [("h2", "Роз’єми й джгути"), ("table", ["Роз’єм", "Плата ↔ вилка", "Контакти", "Джгут → куди"], CONNECTORS_N, [0.07, 0.2, 0.4, 0.33]),
               ("table", ["Дріт", "Звідки", "Куди", "Переріз", "Траса, мм", "Нарізка, мм"], harness_table(wires), [0.19, 0.2, 0.25, 0.14, 0.1, 0.12]),
               ("img", "harness_open_side.png", img / "harness_open_side.png"),
               ("h2", "Межі перевірки"),
               ("p", "Перевірено в CAD: перетинів немає (деталі й дроти), DRC плати 0, STL замкнені. Друк, примірка, виготовлення плати "
                     "й стендові випробування не виконані.")]
    return blocks


def service_manual():
    blocks = B.service_manual()
    out = []
    for b in blocks:
        if b[0] == "h1":
            b = ("h1", f"Сервісна інструкція — JK BMS {REV}")
        if b[0] == "p" and b[1].startswith("Редакція"):
            b = ("p", f"Редакція {REV} • {DATE} • плата RevF • корпус {CASE} • джгути {REV} • прошивка v4.3.0.")
        out.append(b)
        if b[0] == "table" and b[1][0] == "Роз’єм":
            out.append(("p", "Джгути: H01 вхідне живлення — AWG14; H02/H03/H05 — AWG20; H04 — AWG24; H06–H09 — AWG26. Таблиця нарізки — "
                             f"{PDF_HARNESS}. Контакти XH знімаються екстрактором або голкою, не тягнути за дріт."))
    return out


def user_manual():
    return [("p", f"Редакція {REV} • {DATE} • плата RevF • корпус {CASE} • прошивка v4.3.0 (C5 GMT020 USB).") if (b[0] == "p" and b[1].startswith("Редакція")) else b
            for b in B.user_manual()]


# ----------------------------------------------------------------------------------------- viewer
def wire_items(old_items, routes, rows_by_id):
    tmpl = next(i for i in old_items if i["role"] == "wire")
    col = {"red": [0.88, 0.07, 0.05], "black": [0.09, 0.1, 0.12], "yellow": [1, 0.74, 0.08], "green": [0.05, 0.65, 0.25],
           "blue": [0.08, 0.4, 1], "white": [0.83, 0.88, 0.95], "orange": [1, 0.5, 0.1]}
    items, tris = [], 0
    for w in routes:
        m, t = B.mesh_item(RN / "harness/stl" / f"{w['id']}.stl", col[w["color"]])
        tris += t
        h = w["harness"]
        it = dict(tmpl)
        it.update(m)
        it.update(id=w["id"], name=f"{w['from']} → {w['to']}", group="Дроти", ref=h, mpn=f"AWG{w['AWG']} / {COLOR_UA[w['color']]}",
                  description=f"{h}: {w['net']}. AWG{w['AWG']}, {COLOR_UA[w['color']]}. {w['cut_note']}", role="wire", cover=False,
                  isGlass=False, explode=[0, 0, 0], purchaseId=WIRE[(w["AWG"], w["color"])][0],
                  source=f"{HARN}/{h}/WIRE_{h}_{REV}.step",
                  wire={k: w[k] for k in ("AWG", "route_mm", "service_allowance_mm", "termination_allowance_total_mm", "cut_length_mm", "inside_case")},
                  documents=[{"path": f"{HARN}/{h}/WIRE_{h}_{REV}.step", "label": "STEP джгута", "kind": "model"},
                             {"path": f"{HARN}/Wire_lengths_{REV}.csv", "label": f"Довжини нарізки {REV} (CSV)", "kind": "document"},
                             {"path": PDF_HARNESS, "label": f"Джгути {REV} (PDF)", "kind": "document"}])
        items.append(it)
    return items, tris


def html_patch(s, d):
    a = s.index('<script id="projectData" type="application/json">') + len('<script id="projectData" type="application/json">')
    b = s.index("</script>", a)
    payload = json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    head, tail = s[:a], s[b:]
    t, _ = totals(d["shopping"])
    rep = [("RevM / 01.12.2026", f"{REV} / {DATE}"), ("JK BMS | RevM |", f"JK BMS | {REV} |"), ("архіву RevM", f"архіву {REV}"),
           ("CAD RevM", f"CAD {REV}"), ("JK BMS / RevM", f"JK BMS / {REV}"),
           ('<button data-tab="docs">Документи</button>', '<button data-tab="assembly">Складання</button><button data-tab="docs">Документи</button>'),
           ('<section id="docsView" class="view">', '<section id="assemblyView" class="view"><div class="library" id="assemblyBody"></div></section>\n<section id="docsView" class="view">'),
           ("<option>Виготовлення</option><option>Компоненти плати</option><option>Покупні компоненти</option>",
            "".join(f"<option>{x}</option>" for x in SECTIONS)),
           ("<b>45</b><span>розміщених деталей", f"<b>{d['stats']['placedParts']}</b><span>розміщених деталей"),
           ("<b>11</b><span>дроти в моделі", f"<b>{d['stats']['wires']}</b><span>дроти в моделі"),
           ("for(const t of ['model','docs','shopping'])", "for(const t of ['model','assembly','docs','shopping'])"),
           ("if(tab==='shopping')renderShopping()}", "if(tab==='shopping')renderShopping();if(tab==='assembly')renderAssembly()}")]
    for o, n in rep:
        head, tail = head.replace(o, n), tail.replace(o, n)
    head = re.sub(r'<p class="page-note">\d+ позицій із зображеннями[^<]*</p>',
                  f'<p class="page-note">{len(d["shopping"])} позицій з фото, цінами й посиланнями (перевірено {DATE}). Плата — окремий розділ. '
                  f'Разом за відомими цінами ≈ {fmt(sum(t.values()))} грн; позиції «за запитом» не враховані. Частина цін без ПДВ.</p>', head)
    head = re.sub(r"Загальна SLDASM включена в 05_SOLIDWORKS/Assembly/PackAndGo\..*?PackAndGo\.",
                  "SOLIDWORKS: 05_SOLIDWORKS/STEP_Sources — усі деталі останньої версії в монтажних координатах; черга конвертації й макрос "
                  "для Windows — 05_SOLIDWORKS/README_UA.md.", head, flags=re.S)
    css = ("<style>.asm-step{border:1px solid var(--line,#2a3a44);border-radius:12px;padding:14px 16px;margin:12px 0}"
           ".asm-step h3{margin:0 0 6px}.asm-step ul{margin:6px 0 8px 18px}.asm-chips{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0}"
           ".asm-chips button,.asm-chips a{font-size:12px;padding:4px 8px;border-radius:8px}.asm-table{width:100%;border-collapse:collapse;font-size:12.5px}"
           ".asm-table th,.asm-table td{border-bottom:1px solid var(--line,#2a3a44);padding:5px 6px;text-align:left;vertical-align:top}"
           ".asm-img{max-width:100%;border-radius:10px;margin:8px 0}.price{font-weight:600}.sec-total{margin:14px 0 4px;font-weight:600}</style>")
    head = head.replace("</head>", css + "</head>")
    new_shop = r"""function renderShopping(){const query=$('shopSearch').value.toLocaleLowerCase('uk'),group=$('shopGroup').value;const filtered=DATA.shopping.filter(r=>(!group||r.section===group)&&(!query||[r.id,r.ref,r.item,r.mpn,r.note,r.shop].join(' ').toLocaleLowerCase('uk').includes(query)));const money=v=>v==null?'за запитом':v.toLocaleString('uk-UA',{minimumFractionDigits:2,maximumFractionDigits:2})+' грн';const secs=[...new Set(DATA.shopping.map(r=>r.section))];let total=0;const parts=secs.filter(s=>filtered.some(r=>r.section===s)).map(s=>{const rows=filtered.filter(r=>r.section===s);const sum=rows.reduce((a,r)=>a+(r.line_total||0),0);total+=sum;return `<div class="sec-total" style="grid-column:1/-1">${esc(s)} — ${rows.length} поз., ≈ ${money(sum)}</div>`+rows.map(r=>`<article class="shop-card"><div class="shop-id">${esc(r.id+' / '+r.section)}</div><h3>${esc(r.item)}</h3>${r.imageData?`<img src="${r.imageData}" alt="${esc(r.item)}" loading="lazy">`:''}<p class="mono">${esc(r.mpn)}</p><div class="small">Потрібно: ${r.need} ${esc(r.unit)} · Замовити: ${r.buy} ${esc(r.unit)}${r.moq>1?' · мін. партія '+r.moq:''}</div><p class="price">${money(r.price)}${r.price!=null?' / '+esc(r.price_per)+(r.vat?' ('+esc(r.vat)+')':''):''} · сума: ${money(r.line_total)}</p><p class="small">${esc(r.availability||'')} · перевірено ${esc(r.checked||'')}</p><p>${esc(r.note)}</p>${r.files?`<a href="${href(r.files.split(';')[0].trim())}" target="_blank" rel="noopener">Файл для виготовлення<small class="mono" style="display:block;color:var(--muted)">${esc(r.files)}</small></a>`:''}<div class="shop-actions">${r.url?`<a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.shop)} (онлайн)</a>`:'<span class="small muted">магазин не знайдено</span>'}<button data-shop-select="${esc(r.id)}">Знайти на моделі</button></div></article>`).join('')}).join('');$('shopCount').textContent=filtered.length+' / '+DATA.shopping.length+' позицій · ≈ '+money(total);$('shoppingList').innerHTML=parts||'<div class="empty-list">Товарів за цим запитом немає.</div>'}
function renderAssembly(){const A=DATA.assembly;const step=(s,n)=>`<section class="asm-step"><h3>${n}. ${esc(s.title)}</h3>${s.image?`<img class="asm-img" src="${s.image}" alt="">`:''}<ul>${s.text.map(t=>`<li>${esc(t)}</li>`).join('')}</ul>${s.items.length?`<div class="asm-chips">${s.items.filter(i=>byId.has(i)).map(i=>`<button data-asm-select="${esc(i)}">На моделі: ${esc(byId.get(i).name)}</button>`).join('')}</div>`:''}${s.buy.length?`<div class="asm-chips">${s.buy.filter(i=>shopById.has(i)).map(i=>`<button data-asm-shop="${esc(i)}">Купити: ${esc(i)} ${esc(shopById.get(i).item)}</button>`).join('')}</div>`:''}${s.files.length?`<div class="asm-chips">${s.files.map(f=>`<a href="${href(f)}" target="_blank" rel="noopener">${esc(f.split('/').pop())}</a>`).join('')}</div>`:''}</section>`;$('assemblyBody').innerHTML=`<h1>Складання ${esc(DATA.version)}</h1><p class="page-note">${esc(A.intro)}</p><div class="quicklinks">${A.docs.map(d=>`<a href="${href(d.path)}" target="_blank" rel="noopener">${esc(d.label)}</a>`).join('')}</div>${A.steps.map((s,i)=>step(s,i+1)).join('')}<h2>Роз’єми плати (JST XH, нижній бік)</h2><table class="asm-table"><tr><th>Роз’єм</th><th>Плата ↔ вилка</th><th>Контакти</th><th>Джгут → куди</th></tr>${A.connectors.map(r=>`<tr>${r.map(c=>`<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</table><h2>Нарізка дротів</h2><p class="small muted">${esc(A.wireNote)}</p><table class="asm-table"><tr><th>Дріт</th><th>Звідки</th><th>Куди</th><th>Переріз</th><th>Траса, мм</th><th>Нарізка, мм</th><th></th></tr>${A.wires.map(r=>`<tr>${r.map(c=>`<td>${esc(c)}</td>`).join('')}<td><button data-asm-select="${esc(r[0])}">Показати</button></td></tr>`).join('')}</table>`}
$('assemblyBody').onclick=e=>{let b=e.target.closest('[data-asm-select]');if(b){const id=b.dataset.asmSelect;switchTab('model');state.group='';$('groupFilter').value='';state.isolated=null;state.hidden.delete(id);if(byId.get(id)?.role==='wire'){state.wires=true;$('wireToggle').checked=true}select(id);fit(id);return}b=e.target.closest('[data-asm-shop]');if(b){switchTab('shopping');$('shopGroup').value='';$('shopSearch').value=b.dataset.asmShop;renderShopping()}};"""
    tail = re.sub(r"function renderShopping\(\)\{.*?\n", lambda m: new_shop + "\n", tail, count=1, flags=re.S)
    quick = ("function quickDocuments(){return [" + ",".join(
        "{path:%s,label:%s}" % (json.dumps(p, ensure_ascii=False), json.dumps(l, ensure_ascii=False)) for p, l in [
            (f"{KIT}/README_UA.md", f"Комплект {REV}: друк, плата, закупівля, інструкції"),
            (PDF_ASSEMBLY, f"Складання {REV}"), (PDF_HARNESS, f"Джгути {REV}: роз’єми й нарізка"), (PDF_USER, "Інструкція з користування"),
            (PDF_SERVICE, "Сервісна інструкція"), ("01_Principle_Schematic/JK_BMS_Power_RevE.pdf", "Принципова схема (живлення)"),
            (B.KICAD_PRO, "Плата RevF / KiCad"), (B.GERBER, "Плата RevF / Gerber"), (XLSX, "Закупівля / Excel"), (PDF_PROC, "Закупівля / PDF"),
            ("05_SOLIDWORKS/README_UA.md", "SOLIDWORKS: конвертація на Windows"), (STEP_ASM, f"Повна STEP-збірка {REV}")]) + "]}")
    tail = re.sub(r"function quickDocuments\(\)\{return \[.*?\]\}", lambda m: quick, tail, count=1, flags=re.S)
    assert "renderAssembly" in tail and "assemblyView" in head and "data-tab=\"assembly\"" in head, "HTML patch failed"
    return head + payload + tail


# --------------------------------------------------------------------------------------- package
def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(SRC, OUT)
    (OUT / "10_Комплект_RevM").rename(OUT / KIT)
    if CASE == "RevO":
        revo_files(OUT)
    wires = harness_rows()
    routes = json.loads((RN / f"harness/wire_routes_{REV}.json").read_text())
    img = RN / "images"

    # harnesses
    hd = OUT / HARN
    for p in list(hd.iterdir()):
        if p.name.startswith(("H0", "Wire_lengths", "wire_routes", "length_summary", "README")):
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    for name in (f"Wire_lengths_inside_{REV}.csv", f"wire_routes_{REV}.json", f"length_summary_{REV}.json"):
        B.put(RN / "harness" / name, hd / name.replace("_inside", ""))
    by_h = {}
    for w in routes:
        by_h.setdefault(w["harness"], []).append(w)
    for h, ws in by_h.items():
        B.put(RN / "harness/step" / f"WIRE_{h}_{REV}.step", hd / h / f"WIRE_{h}_{REV}.step")
        (hd / h / "wire_list.json").write_text(json.dumps(ws, ensure_ascii=False, indent=1), encoding="utf-8")
        (hd / h / "README_UA.md").write_text(f"# {h} ({REV})\n\n| Дріт | Звідки | Куди | Переріз | Нарізка, мм |\n|---|---|---|---|---|\n" +
                                             "\n".join(f"| {w['id']} | {w['from']} | {w['to']} | AWG{w['AWG']} {COLOR_UA[w['color']]} | {w['cut_length_mm']} |" for w in ws) +
                                             "\n\nДовжини з сервісним запасом; приміряти перед нарізкою.\n", encoding="utf-8")
    hb = harness_blocks(wires, img)
    B.pdf(hb, OUT / PDF_HARNESS, f"Джгути {REV}")
    (OUT / PDF_HARNESS).with_suffix(".md").write_text(B.md(hb), encoding="utf-8")
    (hd / "README_UA.txt").write_text(f"{REV}: джгути під плату RevF (JST XH знизу). Довжини — Wire_lengths_{REV}.csv, Джгути_{REV}_UA.pdf. "
                                      "EXT01–EXT03 (зовнішні) без змін.\n", encoding="utf-8")
    for p in (OUT / "02_Assembly_Wiring_Images").glob("RevM_*"):
        pass
    for p in img.glob("harness_*.png"):
        B.put(p, OUT / "02_Assembly_Wiring_Images" / f"{REV}_{p.name}")

    # STEP assembly
    (OUT / "04_3D_Assembly_STEP/JK_BMS_RevM_Assembly.step").unlink()
    B.put(RN / f"JK_BMS_{REV}_Assembly.step", OUT / STEP_ASM)
    for p in (RN / "harness/step").glob("*.step"):
        B.put(p, OUT / "04_3D_Assembly_STEP/harness_STEP" / p.name)

    # SOLIDWORKS: latest STEP sources + kept RevJ SLDPRT + queue + macro
    sw = OUT / "05_SOLIDWORKS"
    shutil.rmtree(sw)
    sw.mkdir()
    B.put(RN / "solidworks/STEP_Sources", sw / "STEP_Sources")
    keep = json.loads((RN / "solidworks/keep_native_RevJ.json").read_text())
    for n in keep:
        B.put(ROOT / "release/RevJ" / n, OUT / n)
    for f in (f"Native_models_catalogue_{REV}.csv", f"solidworks_conversion_queue_{REV}.json"):
        B.put(RN / "solidworks" / f, sw / f)
    queue = json.loads((RN / f"solidworks/solidworks_conversion_queue_{REV}.json").read_text())
    write_sw_macro(queue, sw / f"JK_BMS_{REV}_build.bas")
    (sw / "README_UA.md").write_text(
        f"# SOLIDWORKS {REV}\n\n"
        f"- `STEP_Sources/` — усі {len(queue)} деталей останньої версії (корпус {CASE}, плата RevF, джгути {REV} тощо) у монтажних координатах.\n"
        f"- `Parts/` — {len(keep)} SLDPRT з RevJ для деталей, геометрія яких не змінилась. Для решти ({len(queue) - len(keep)}) SLDPRT ще немає.\n"
        f"- `Native_models_catalogue_{REV}.csv`, `solidworks_conversion_queue_{REV}.json` — черга у форматі RevJ (name, source, native, "
        "expected_volume_mm3, expected_bounds_mm, expected_solids, assembly) для вашого конвеєра.\n"
        f"- `JK_BMS_{REV}_build.bas` — макрос VBA (Tools → Macro → New, вставити модуль): імпортує кожен STEP без SLDPRT, зберігає SLDPRT, "
        f"створює збірку `Assembly/JK_BMS_{REV}.SLDASM` з усіма деталями в нулі й фіксує їх. Макрос не запускався — перевірте на Windows.\n"
        "- Збірка RevJ (PackAndGo) прибрана: вона застаріла. Історія — релізи RevJ/RevM у репозиторії.\n", encoding="utf-8")

    # procurement
    rows = procurement_rows(wires)
    (OUT / "09_Procurement_UA/document_rows.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    for p in (OUT / "09_Procurement_UA").glob("JK_BMS_Закупівля_Україна_RevM.*"):
        p.unlink()
    write_xlsx(rows, OUT / XLSX)
    write_proc_pdf(rows, OUT / PDF_PROC)
    t, unk = totals(rows)
    (OUT / "09_Procurement_UA/README_UA.txt").write_text(
        f"Закупівля {REV} ({DATE}): {len(rows)} позицій з цінами й посиланнями; розділи: " + ", ".join(f"{s} ≈ {fmt(t[s])} грн" for s in SECTIONS) +
        f". Разом ≈ {fmt(sum(t.values()))} грн за відомими цінами; за запитом: " + ", ".join(sum(unk.values(), [])) + ".\n", encoding="utf-8")
    (OUT / "09_Procurement_UA/validation.json").write_text(json.dumps(
        {"revision": REV, "checkedDate": DATE_ISO, "rows": len(rows), "sections": {s: sum(1 for r in rows if r["section"] == s) for s in SECTIONS},
         "totals_uah_known_prices": t, "price_on_request": unk}, ensure_ascii=False, indent=2), encoding="utf-8")

    # manuals
    for p in (OUT / "08_Instructions_Service").glob("*_RevM_UA.*"):
        p.unlink()
    di = OUT / "08_Instructions_Service/images"
    for p in img.glob("harness_*.png"):
        B.put(p, di / p.name)
    for blocks, rel, title in ((user_manual(), PDF_USER, "Інструкція з користування"), (service_manual(), PDF_SERVICE, "Сервісна інструкція"),
                               (assembly_guide(wires, di), PDF_ASSEMBLY, f"Складання {REV}")):
        B.pdf(blocks, OUT / rel, title)
        (OUT / rel).with_suffix(".md").write_text(B.md(blocks), encoding="utf-8")

    # scripts
    shutil.rmtree(OUT / "scripts/revm", ignore_errors=True)
    B.put(ROOT / "tools", OUT / f"scripts/{REV.lower()}")
    shutil.rmtree(OUT / f"scripts/{REV.lower()}/__pycache__", ignore_errors=True)

    # kit
    kit = OUT / KIT
    for p in kit.glob("*.pdf"):
        p.unlink()
    for p in kit.glob("*.xlsx"):
        p.unlink()
    B.put(OUT / PDF_USER, kit / f"3_Інструкція_з_користування_{REV}.pdf")
    B.put(OUT / XLSX, kit / f"4_Закупівля_{REV}.xlsx")
    B.put(OUT / PDF_PROC, kit / f"4_Закупівля_{REV}.pdf")
    B.put(OUT / PDF_SERVICE, kit / f"5_Сервісна_інструкція_{REV}.pdf")
    B.put(OUT / PDF_ASSEMBLY, kit / f"6_Складання_{REV}.pdf")
    B.put(OUT / PDF_HARNESS, kit / f"7_Джгути_{REV}.pdf")
    B.put(OUT / HARN / f"Wire_lengths_{REV}.csv", kit / f"7_Нарізка_дротів_{REV}.csv")
    (kit / "README_UA.md").write_text(
        f"# Комплект {REV} — усе для виготовлення\n\n| Що | Де |\n|---|---|\n"
        "| Моделі для друку (STL) + налаштування | `1_Друк_STL/` |\n| Друкована плата RevF: KiCad, Gerber, BOM, схема | `2_Плата_KiCad_RevF/` |\n"
        f"| Інструкція з користування | `3_Інструкція_з_користування_{REV}.pdf` |\n| Закупівля з цінами (Excel + PDF) | `4_Закупівля_{REV}.xlsx`, `.pdf` |\n"
        f"| Сервісна інструкція | `5_Сервісна_інструкція_{REV}.pdf` |\n| Складання | `6_Складання_{REV}.pdf` |\n"
        f"| Джгути: роз’єми JST XH, нарізка | `7_Джгути_{REV}.pdf`, `7_Нарізка_дротів_{REV}.csv` |\n\n"
        "3D, STEP, SOLIDWORKS, прошивка — у батьківській папці; почати з `START_HERE.html` (вкладка «Складання»).\n", encoding="utf-8")
    (OUT / "README_Почати_тут.txt").write_text(
        f"JK BMS {REV} — {DATE}\nВідкрити START_HERE.html у Chrome/Edge: 3D, вкладка «Складання», документи, закупівля з цінами.\n"
        f"{KIT}/ — усе для виготовлення: STL, плата KiCad RevF, інструкції, закупівля, джгути.\n"
        f"00 — 3D-переглядач; 01 — схема живлення; 02 — рендери; 03 — джгути {REV}; 04 — STEP {REV}; 05_Print_STL — друк;\n"
        "05_SOLIDWORKS — STEP останньої версії + черга конвертації; 06 — плата RevF; 07 — ПЗ; 08 — інструкції; 09 — закупівля.\n"
        f"{REV}: корпус {CASE}, плата RevF (JST XH S#B-XH-A знизу), джгути {REV} (траси перевірені, вхід AWG14).\n"
        "Фізична примірка і стендові випробування не виконані.\n", encoding="utf-8")
    (OUT / "00_Viewer/REVISION_UA.txt").write_text(f"{REV} {DATE} — джгути {REV}, ціни закупівлі, SOLIDWORKS STEP останньої версії, вкладка «Складання».\n", encoding="utf-8")

    # viewer
    d = json.loads((SRC / "00_Viewer/viewer_data.json").read_text())
    keep_items = [i for i in d["items"] if i["role"] != "wire" or i["id"].startswith("EXT")]
    new_w, tris = wire_items(d["items"], routes, None)
    for i in keep_items:
        if i["id"].startswith("37_Lower_cover"):
            pass
    d["items"] = keep_items + new_w
    if CASE == "RevO":
        revo_items(d)
    d["shopping"] = []
    old_shop = {r["id"]: r for r in json.loads((SRC / "00_Viewer/viewer_data.json").read_text())["shopping"]}
    for r in rows:
        s = {k: (str(v) if k in ("need", "buy", "http") else v) for k, v in r.items()}
        p = OUT / r["image"] if r.get("image") else None
        s["imageData"] = B.data_url(p) if p and p.exists() else old_shop.get(r["id"], {}).get("imageData", "")
        d["shopping"].append(s)
    renders = {n: B.data_url(img / f"harness_{n}.png") for n in ("open_side", "relay_dcdc", "tft_keys")}
    steps = assembly_steps(wires)
    steps[3]["image"] = renders["relay_dcdc"] if CASE != "RevO" else B.data_url(img / "revo_relay_m3.png")
    if CASE == "RevO":
        steps[0]["image"] = B.data_url(img / "revo_case_bosses.png")
        steps[7]["image"] = B.data_url(img / "revo_cover_outside.png")
    steps[6]["image"] = renders["open_side"]
    steps[2]["image"] = renders["tft_keys"]
    tot = {}
    for w in wires:
        tot[w["AWG"]] = tot.get(w["AWG"], 0) + int(w["cut_length_mm"])
    d["assembly"] = {"intro": f"{DATE}. Корпус {CASE}, плата RevF, джгути {REV}. Кнопки «На моделі» підсвічують деталь у 3D, «Купити» — позицію закупівлі.",
                     "docs": [{"path": PDF_ASSEMBLY, "label": "Складання (PDF)"}, {"path": PDF_HARNESS, "label": "Джгути (PDF)"},
                              {"path": f"{HARN}/Wire_lengths_{REV}.csv", "label": "Нарізка (CSV)"}, {"path": "05_Print_STL/README_UA.md", "label": "Друк"},
                              {"path": XLSX, "label": "Закупівля (Excel)"}],
                     "steps": steps, "connectors": CONNECTORS_N, "wires": harness_table(wires),
                     "wireNote": "Нарізка = траса + сервісний запас + кінці, вгору до 5 мм. Разом: " +
                                 "; ".join(f"AWG{k} {v} мм" for k, v in sorted(tot.items())) + ". Зовнішні AWG14 до XT90 — за місцем."}
    d.update(version=REV, date=DATE, packagedDate=DATE_ISO, archiveRoot=OUT.name, archiveFile=OUT.name + ".zip",
             notes=[f"{REV}: корпус {CASE}, плата RevF (JST XH S#B-XH-A знизу), джгути {REV} — траси перевірені на перетини, вхідне живлення AWG14.",
                    "Закупівля з цінами від 01.12.2026; плата — окремий розділ. SOLIDWORKS — STEP останньої версії + черга конвертації.",
                    "Друк, примірка й стендові випробування не виконані."] +
                   (["RevO: реле на 4× M3×6 у бобишки корпусу замість ніші; нижня кришка на 6× M2,5×8, зайві отвори RevJ прибрано."] if CASE == "RevO" else []),
             nativeAssembly={"path": STEP_ASM, "components": len(d["items"]), "fixed": len(d["items"]), "packFiles": 0})
    d["stats"]["wires"] = sum(1 for i in d["items"] if i["role"] == "wire")
    d["stats"]["internalWires"] = len(new_w)
    d["stats"]["viewerElements"] = len(d["items"])
    d["stats"]["triangles"] += tris
    remap = {B.PDF_ASSEMBLY: PDF_ASSEMBLY, B.PDF_SERVICE: PDF_SERVICE, B.PDF_USER: PDF_USER, B.XLSX: XLSX, B.PDF_PROC: PDF_PROC,
             B.STEP_ASM: STEP_ASM}
    for it in d["items"]:
        docs, seen = [], set()
        for doc in it["documents"]:
            p = remap.get(doc["path"], doc["path"])
            if p in seen or not (OUT / p).exists():
                continue
            seen.add(p)
            docs.append(dict(doc, path=p, label=doc["label"].replace("RevM", REV) if "Excel" in doc["label"] or "Складання" in doc["label"] or "Сервісна" in doc["label"] else doc["label"]))
        it["documents"] = docs
        if it.get("source") and not (OUT / it["source"]).exists():
            it["source"] = ""
    for r in d["shopping"]:
        for f in ("model", "files"):
            if r.get(f) and not all((OUT / x.strip()).exists() for x in r[f].split(";") if x.strip()):
                r[f] = ""
    files = sorted(p for p in OUT.rglob("*") if p.is_file() and p.name != "START_HERE.html")
    d["files"] = [{"path": str(p.relative_to(OUT)), "name": p.name, "ext": p.suffix.lstrip(".").lower(), "bytes": p.stat().st_size} for p in files]
    (OUT / "00_Viewer/viewer_data.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (OUT / "START_HERE.html").write_text(html_patch((SRC / "START_HERE.html").read_text(encoding="utf-8"), d), encoding="utf-8")
    sums = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(OUT)}" for p in sorted(p for p in OUT.rglob("*") if p.is_file() and p.name != "SHA256SUMS.txt")]
    (OUT / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    missing = [(it["id"], doc["path"]) for it in d["items"] for doc in it["documents"] if not (OUT / doc["path"]).exists()]
    print(f"items {len(d['items'])} (wires {d['stats']['wires']}), shopping {len(rows)}, files {len(d['files'])}, missing links {len(missing)}")
    print("totals:", {k: round(v, 2) for k, v in t.items()}, "sum", round(sum(t.values()), 2), "on request:", unk)


def write_sw_macro(queue, path):
    lines = [f'    q({i}) = "{q["source"].split("/")[-1][:-5]}|{int(q["assembly"])}"' for i, q in enumerate(queue)]
    vba = f"""' JK BMS {REV}: STEP -> SLDPRT for parts without native files, then a fixed-in-place assembly.
' Put this macro in the 05_SOLIDWORKS folder. Not run by the author - check on your SOLIDWORKS version.
Option Explicit
Dim swApp As Object

Sub main()
    Set swApp = Application.SldWorks
    Dim base As String: base = swApp.GetCurrentMacroPathFolder() & "\\"
    Dim q({len(queue) - 1}) As String
{chr(10).join(lines)}
    Dim i As Integer, parts() As String, nm As String, errs As Long, warns As Long
    Dim doc As Object, imp As Object
    For i = 0 To UBound(q)
        parts = Split(q(i), "|"): nm = parts(0)
        If Dir(base & "Parts\\" & nm & ".SLDPRT") = "" Then
            Set imp = swApp.GetImportFileData(base & "STEP_Sources\\" & nm & ".step")
            Set doc = swApp.LoadFile4(base & "STEP_Sources\\" & nm & ".step", "r", imp, errs)
            If Not doc Is Nothing Then
                doc.Extension.SaveAs base & "Parts\\" & nm & ".SLDPRT", 0, 1, Nothing, errs, warns
                swApp.CloseDoc doc.GetTitle
            Else
                Debug.Print "IMPORT FAILED: " & nm
            End If
        End If
    Next i
    Dim tpl As String: tpl = swApp.GetUserPreferenceStringValue(9)  ' swDefaultTemplateAssembly
    Dim asm As Object: Set asm = swApp.NewDocument(tpl, 0, 0, 0)
    Dim comp As Object, p As String
    For i = 0 To UBound(q)
        parts = Split(q(i), "|")
        If parts(1) = "1" Then
            p = base & "Parts\\" & parts(0) & ".SLDPRT"
            swApp.OpenDoc6 p, 1, 1, "", errs, warns
            Set comp = asm.AddComponent5(p, 0, "", False, "", 0, 0, 0)
            If Not comp Is Nothing Then
                comp.Select4 False, Nothing, False
                asm.FixComponent
            Else
                Debug.Print "ADD FAILED: " & parts(0)
            End If
            asm.ClearSelection2 True
        End If
    Next i
    MkDir_Safe base & "Assembly"
    asm.Extension.SaveAs base & "Assembly\\JK_BMS_{REV}.SLDASM", 0, 1, Nothing, errs, warns
End Sub

Sub MkDir_Safe(p As String)
    If Dir(p, vbDirectory) = "" Then MkDir p
End Sub
"""
    path.write_text(vba, encoding="utf-8")


if __name__ == "__main__":
    main()
