"""Build the complete RevM release folder from the RevJ package + RevM/RevF design outputs.

Output: release/JK_BMS_Complete_RevM_20261201/ (same top-level structure as RevJ) with
  - START_HERE.html + 00_Viewer/viewer_data.json updated (3D, parts, purchases, files, documents)
  - RevM print STLs, placed STEPs, full STEP assembly, carrier RevF KiCad project + Gerbers + BOM
  - new user manual, service manual, assembly guide (PDF + MD), procurement XLSX + PDF
  - 10_Комплект_RevM/: print models, KiCad board, user manual, procurement, service manual.

Prerequisites: revm_case_cover.py, revm_viewer_parts.py, carrier_revf_build/route.py already run.
Run with a python that has openpyxl, reportlab, Pillow:
  <docs venv>/bin/python -I tools/build_revm_release.py
"""
import base64
import copy
import hashlib
import io
import json
import re
import shutil
import struct
import subprocess
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REVJ = ROOT / "release/RevJ"
OUT = ROOT / "release/JK_BMS_Complete_RevM_20261201"
DES = ROOT / "design"
REV, DATE, DATE_ISO = "RevM", "01.12.2026", "2026-12-01"
KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
FONT = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"

KIT = "10_Комплект_RevM"
PDF_USER = "08_Instructions_Service/Інструкція_з_користування_RevM_UA.pdf"
PDF_SERVICE = "08_Instructions_Service/Сервісна_інструкція_RevM_UA.pdf"
PDF_ASSEMBLY = "08_Instructions_Service/Складання_RevM_UA.pdf"
XLSX = "09_Procurement_UA/JK_BMS_Закупівля_Україна_RevM.xlsx"
PDF_PROC = "09_Procurement_UA/JK_BMS_Закупівля_Україна_RevM.pdf"
STEP_ASM = "04_3D_Assembly_STEP/JK_BMS_RevM_Assembly.step"
GERBER = "06_KiCad_Gerber/Carrier_RevF/JK_BMS_Carrier_RevF_JLCPCB_Gerbers.zip"
KICAD_PRO = "06_KiCad_Gerber/Carrier_RevF/2d-layouts/JK_BMS_Carrier_RevF.kicad_pro"
PS = "04_3D_Assembly_STEP/parts_STEP"

REMOVED_PARTS = {"03_Carrier_RevD_JST_XA", "21_J4_Mating_XAP_8", "21_J5_Mating_XAP_3", "21_J6_Mating_XAP_3",
                 "21_J7_Mating_XAP_4", "33_Upper_retainer_M2x5_1_RevJ", "33_Upper_retainer_M2x5_2_RevJ",
                 "34_DCDC_washer_M2_1_RevJ", "34_DCDC_washer_M2_2_RevJ"} | \
                {f"18_Upper_mount_M3x12_{i}_RevJ" for i in range(1, 5)} | \
                {f"35_Relay_edge_washer_M2_{i}_RevJ" for i in range(1, 5)} | \
                {f"36_Relay_edge_screw_M2x5_{i}_RevJ" for i in range(1, 5)}
REPLACED = {"01_Upper_case_RevJ": "01_Upper_case_RevM", "02_Lower_cover_RevJ": "02_Lower_cover_RevM",
            "04_WeAct_envelope_USB_two_ports": "04_WeAct_envelope_RevM", "10_Relay_FC65_cooler": "10_Relay_FC65_RevK",
            "22_TPS54560_58V_to_5V": "22_TPS54560_RevK", "32_ESP32_removable_retainer_RevJ": "32_ESP32_retainer_RevM"} | \
           {f"37_Lower_cover_M2p5x6_{i}_RevJ": f"37_Lower_cover_M2p5x8_{i}_RevM" for i in range(1, 5)}
OLD_WIRES = ("H03_", "H04_", "H05_", "H06_", "H07_", "H08_", "H09_")

PRINT_STL = {  # package name -> source
    "00_Fit_test_slice_RevM.stl": DES / "RevM/00_Fit_test_slice_RevM.stl",
    "01_Upper_case_RevM.stl": DES / "RevM/01_Upper_case_RevM.stl",
    "02_Lower_cover_RevM.stl": DES / "RevM/02_Lower_cover_RevM.stl",
    "09_Button_cradle_RevD.stl": REVJ / "05_Print_STL/09_Button_cradle_RevD.stl",
    "ESP32_retainer_RevM.stl": DES / "RevM/ESP32_retainer_RevM.stl",
    "Glass_spacer_52x36x1_RevI.stl": REVJ / "05_Print_STL/Glass_spacer_52x36x1_RevI.stl",
}


# ----------------------------------------------------------------------------------------- docs
def md(blocks):
    out = []
    for b in blocks:
        k = b[0]
        if k == "h1":
            out.append(f"# {b[1]}\n")
        elif k == "h2":
            out.append(f"## {b[1]}\n")
        elif k == "p":
            out.append(b[1] + "\n")
        elif k == "ul":
            out.append("\n".join(f"- {x}" for x in b[1]) + "\n")
        elif k == "ol":
            out.append("\n".join(f"{n}. {x}" for n, x in enumerate(b[1], 1)) + "\n")
        elif k == "table":
            head, rows = b[1], b[2]
            out.append("| " + " | ".join(head) + " |\n|" + "---|" * len(head) + "\n" +
                       "\n".join("| " + " | ".join(str(c) for c in r) + " |" for r in rows) + "\n")
        elif k == "img":
            out.append(f"![]({b[1]})\n")
    return "\n".join(out)


def pdf(blocks, path, title):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Image as RLImage, ListFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    if "UA" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("UA", FONT))
    st = {"h1": ParagraphStyle("h1", fontName="UA", fontSize=17, leading=21, spaceAfter=8, textColor=colors.HexColor("#0b3b4a")),
          "h2": ParagraphStyle("h2", fontName="UA", fontSize=12.5, leading=16, spaceBefore=9, spaceAfter=4, textColor=colors.HexColor("#0b3b4a")),
          "p": ParagraphStyle("p", fontName="UA", fontSize=9.5, leading=13, spaceAfter=4),
          "c": ParagraphStyle("c", fontName="UA", fontSize=8.3, leading=10.5)}
    esc = lambda s: str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    story = []
    for b in blocks:
        k = b[0]
        if k in ("h1", "h2", "p"):
            story.append(Paragraph(esc(b[1]), st[k]))
        elif k in ("ul", "ol"):
            story.append(ListFlowable([Paragraph(esc(x), st["p"]) for x in b[1]],
                                      bulletType="bullet" if k == "ul" else "1", bulletFontName="UA", leftIndent=12))
        elif k == "table":
            data = [[Paragraph(esc(c), st["c"]) for c in b[1]]] + [[Paragraph(esc(c), st["c"]) for c in r] for r in b[2]]
            w = A4[0] - 30 * mm
            widths = b[3] if len(b) > 3 else [w / len(b[1])] * len(b[1])
            t = Table(data, colWidths=[x * w for x in widths] if len(b) > 3 else widths, repeatRows=1)
            t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#9fb3bb")),
                                   ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e3eef1")),
                                   ("VALIGN", (0, 0), (-1, -1), "TOP")]))
            story += [t, Spacer(1, 5)]
        elif k == "img":
            im = Image.open(b[2])
            w = min(170 * mm, im.width)
            story.append(RLImage(str(b[2]), width=w, height=w * im.height / im.width))
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm,
                            bottomMargin=14 * mm, title=title, author="JK BMS project")

    def footer(c, d):
        c.setFont("UA", 7.5)
        c.drawString(15 * mm, 8 * mm, f"{title} · {REV} · {DATE}")
        c.drawRightString(A4[0] - 15 * mm, 8 * mm, str(d.page))
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


CONNECTORS = [
    ["J3", "S2B-XH-A, 2 pin", "1 +5V_IN; 2 GND. Лише стабілізовані 5 В від TPS54560", "до DC/DC (короткий край)"],
    ["J4", "S8B-XH-A, 8 pin", "1 GND; 2 3V3; 3 SCK; 4 MOSI; 5 RST; 6 DC; 7 CS; 8 NC", "до паза; дроти через розрив паза до TFT"],
    ["J5", "S3B-XH-A, 3 pin", "1 GND; 2 DQ (1-Wire, GPIO1); 3 3V3", "до верхнього краю біля вводу зонда"],
    ["J6", "S3B-XH-A, 3 pin", "1 +5V_IN; 2 GND; 3 IN / GPIO24, 3,3 В, active HIGH", "до реле (короткий край)"],
    ["J7", "S4B-XH-A, 4 pin", "1 GND; 2 UP / GPIO0; 3 DOWN / GPIO9; 4 OK / GPIO23", "до верхнього краю між засувками"],
]


def user_manual():
    return [
        ("h1", "Інструкція з користування — JK BMS: контролер підігріву батареї"),
        ("p", f"Редакція {REV} • {DATE} • плата-носій RevF • корпус RevM • прошивка v4.3.0 (C5 GMT020 USB)."),
        ("h2", "1. Призначення"),
        ("p", "Пристрій отримує телеметрію JK BMS через Bluetooth, показує стан батареї на TFT 2,0″ і керує зовнішнім "
              "релейним модулем нагрівача. Окремий зонд DS18B20 контролює температуру в зоні контакту нагрівача з батареєю. "
              "Пристрій не замінює BMS, зарядний пристрій або незалежний термічний захист."),
        ("p", "Максимальна напруга батареї за даними власника — 58 В. Електроніка отримує 5 В від внутрішнього DC/DC TPS54560. "
              "Корпус не має підтвердженого ступеня IP: вікно USB відкрите. Не допускайте потрапляння води й конденсату."),
        ("h2", "2. Органи керування та підключення"),
        ("ul", ["Три кнопки на лицьовій панелі: UP, DOWN, OK. У звичайному режимі OK відкриває меню, UP/DOWN вибирають пункт, OK підтверджує.",
                "TFT показує телеметрію BMS і стан підігріву.",
                "Два гермовводи PG7 на одному торці — кабелі батареї з роз’ємами XT90. Третій PG7 на протилежному торці — кабель зонда DS18B20.",
                "Панельний роз’єм XT60E-M і тримач запобіжника 5×20 мм на корпусі. Призначення XT60 і полярність мають бути підписані монтажником.",
                "USB-C модуля ESP32 доступний через вікно в корпусі — для сервісу, програми на ПК і прошивки. USB не живить нагрівач і реле."]),
        ("h2", "3. Перед увімкненням"),
        ("ol", ["Перевірте відсутність пошкоджень корпусу, кабелів, роз’ємів і зонда.",
                "Переконайтеся, що зонд DS18B20 закріплено в зоні контролю, а не залишено в повітрі поза нагрівачем.",
                "Звірте підписи полярності та призначення роз’ємів з паспортом виробу. Не визначайте полярність за кольором корпусу роз’єму.",
                "Перший запуск після складання або ремонту виконує монтажник без підключеного нагрівача.",
                "При збереженому AUTO HEAT нагрів може автоматично відновитися після запуску, коли виконані умови прошивки."]),
        ("h2", "4. Підключення до BMS і Wi-Fi"),
        ("ol", ["Подайте штатне живлення й дочекайтеся запуску дисплея.",
                "На телефоні або ПК виберіть Wi-Fi JK_BATTERY_V20, пароль JkBattery2026 (значення прошивки; у вашому екземплярі їх могли змінити).",
                "Відкрийте http://192.168.4.1. Відсутність інтернету в цій мережі — нормально.",
                "Запустіть пошук BLE, дочекайтеся завершення й виберіть свою BMS за адресою. Перевірте, що напруга та температури відповідають саме вашій батареї.",
                "Якщо підключення не відбувається: закрийте JK App на інших пристроях, розбудіть BMS, скоротіть відстань.",
                "AUTO BMS — автоматичне підключення; AUTO HEAT — автоматичний запуск підігріву для вибраної BMS. Для першої перевірки залиште AUTO HEAT вимкненим."]),
        ("h2", "5. Налаштування підігріву"),
        ("p", "Виберіть фактично наявні датчики BMS. Пороги встановлюють за вимогами виробника батареї та нагрівача; значення за замовчуванням "
              "(увімкнути нижче 5 °C, вимкнути від 10 °C, межа BMS 35 °C, межа DS18B20 40 °C) не є універсально безпечними."),
        ("table", ["Параметр", "Значення"], [
            ["Увімкнути нижче", "Нагрів запитується, якщо мінімальна температура вибраних датчиків нижча за поріг"],
            ["Вимкнути від", "Запит нагріву скидається, коли мінімум вибраних датчиків досягає порога"],
            ["Верхня межа BMS", "Нагрів блокується за максимумом усіх доступних температур BMS (не вище 50 °C)"],
            ["Межа DS18B20", "Блокує нагрів при досягненні температури зонда (5…50 °C)"],
            ["Охолодження DS18B20", "Різниця температур для дозволу повторного нагріву (1…15 °C)"],
            ["Максимум прогріву", "1–360 хв на один епізод, включно з паузами й тимчасовими несправностями"],
            ["LIGHT", "60 с увімкнено / 120 с вимкнено"],
            ["MEDIUM", "120 с увімкнено / 60 с вимкнено"],
            ["BOOST", "Увімкнено до досягнення порога або іншого обмеження"]], [0.3, 0.7]),
        ("p", "Режим регулює час роботи реле, а не напругу нагрівача. Захисти можуть скоротити будь-який інтервал. Між вимкненням і "
              "повторним увімкненням діє пауза не менше 10 с. Команда «Запустити» дозволяє автоматику, але не обов’язково одразу вмикає реле."),
        ("h2", "6. Зупинка й повідомлення"),
        ("p", "Натисніть «Вимкнути підігрів» у вебі або STOP у USB-програмі й дочекайтеся підтвердження. Закриття браузера, програми "
              "або від’єднання USB не зупиняє нагрів. Збереження конфігурації через USB зупиняє поточний нагрів."),
        ("table", ["Стан", "Що робити"], [
            ["idle / rest / cycle_pause / verify", "Звичайне очікування: перевірте температуру, паузу й готовність датчиків"],
            ["no_data", "Відновіть зв’язок із правильною BMS"],
            ["sensor / ntc_fault", "Зупиніть роботу; перевірку зонда DS18B20 доручіть сервісу"],
            ["ntc_hot / hot", "Дочекайтеся охолодження; з’ясуйте причину перегріву"],
            ["alarm", "Перевірте повідомлення BMS; не обходьте блокування"],
            ["timeout", "Досягнуто ліміту епізоду; перевірте нагрівач і датчики перед повторним дозволом"]], [0.35, 0.65]),
        ("p", "Якщо нагрівач гріє при стані реле OFF — штатно відключіть силове живлення і зверніться до сервісу. Команда USB не є "
              "апаратним аварійним вимикачем. Не розмикайте роз’єми під навантаженням."),
        ("h2", "7. USB, статистика, ігри"),
        ("p", "Windows: встановіть залежності через install.bat, запустіть Windows_USB/start.bat, виберіть COM-порт (Serial Monitor "
              "має бути закритий). Команди консолі: status, heat stop, heat start; 115200 бод, кінець рядка Newline. Після reset номер COM може змінитися."),
        ("p", "Статистику можна переглянути у вебі (192.168.4.1/usage) і експортувати в CSV. Перед заміною ESP32 або перепрошиванням з "
              "очищенням пам’яті збережіть журнали. Для правильних міток часу синхронізуйте час в інтерфейсі."),
        ("p", "Ігри: у тетрісі UP/DOWN пересувають фігуру, OK повертає, утримання DOWN прискорює. У Formula 1 UP/DOWN — напрямок, "
              "OK — постріл. Утримання OK — вихід. Нагрів і захисти працюють і під час гри."),
        ("h2", "8. Догляд"),
        ("p", "Очищайте відключений пристрій сухою тканиною. Перевіряйте стан кабелів, затягування гермовводів і кріплення зонда. "
              "Не відкривайте корпус і не замінюйте запобіжник під напругою. Запобіжник — лише того типу й номіналу, що в паспорті "
              "виробу (у комплекті — 5×20 мм, 10 А), після усунення причини спрацювання."),
    ]


def service_manual():
    return [
        ("h1", "Сервісна інструкція — JK BMS RevM"),
        ("p", f"Редакція {REV} • {DATE} • плата-носій RevF • корпус RevM • прошивка v4.3.0. Замінює сервісну інструкцію RevJ."),
        ("h2", "1. Склад і статус перевірки"),
        ("ul", ["Плата-носій RevF 70×54 мм, 2 шари FR-4 1,6 мм, 1 oz: гнізда для WeAct ESP32-C5-A, роз’єми периферії JST XH, "
                "пасивні компоненти й діод D1. TPS54560 (58→5 В) і релейний модуль — окремі модулі в кишенях корпусу.",
                "KiCad 10.0.8: DRC 0 порушень, 0 непідключених, 0 розбіжностей зі схемою. Трасування — Freerouting 2.6.0. "
                "Це перевірка CAD, не фізична кваліфікація.",
                "CAD-перевірка збірки: перетинів корпусу RevM, кришки RevM, плати RevF, ESP32, утримувача, TFT, кнопок, реле, DC/DC "
                "і зон вилок XH немає (крім посадки DC/DC у натяг).",
                "Власник підтвердив практичну комутацію 58 В наявним реле; опублікована межа для такого модуля — 30 VDC. Для допуску "
                "до навантаження потрібні характеристики саме встановленого реле, струм навантаження й придатність до розриву DC."]),
        ("h2", "2. Схема живлення"),
        ("p", "АКБ+ → FU1 (10 А) → SP_58V. Від SP_58V одна гілка через NTC 5 Ом / 5 А йде на VIN+ TPS54560, друга — на COM реле. "
              "Вихід NO реле через нормально замкнений KSD9700 60 °C йде до нагрівача. Мінуси АКБ, DC/DC і нагрівача спільні. "
              "TPS54560 дає 5 В на J3 плати; контакти реле лише комутують нагрівач. Нагрівач не входить у закупівлю."),
        ("h2", "3. Знеструмлення та підготовка"),
        ("ol", ["Зупиніть нагрів, перевірте OFF, відключіть штатне силове живлення.",
                "Від’єднайте батарею та USB: USB може живити ESP32 навіть при відключеному DC/DC.",
                "Дочекайтеся розряду конденсаторів і перевірте відсутність напруги вимірювачем.",
                "Зафіксуйте версію прошивки, налаштування, MAC BMS, симптом і журнал status; за можливості експортуйте CSV.",
                "Перші електричні перевірки — від лабораторного джерела 5 В з обмеженням струму, без силового навантаження."]),
        ("h2", "4. Роз’єми плати RevF (нижній бік, JST XH 2,50 мм)"),
        ("p", "Роз’єми стоять на нижньому боці плати й доступні з відкритого боку корпусу без зняття плати. Номер контакту — за "
              "квадратною площадкою pin 1 і підписами на нижньому шовкографічному шарі. Вилки XHP-n, контакти SXH-001T-P0.6, "
              "провід AWG 22–28. Вилки XA від попередніх ревізій не підходять."),
        ("table", ["Роз’єм", "Тип", "Контакти", "Вхід дивиться"], CONNECTORS, [0.08, 0.17, 0.45, 0.30]),
        ("table", ["Сигнал", "GPIO", "Гніздо WeAct"], [
            ["UP", "0", "J1.5"], ["DS18B20 DQ", "1", "J1.6"], ["SPI SCK (через R4)", "6", "J1.7"], ["SPI MOSI (через R5)", "8", "J1.9"],
            ["DOWN", "9", "J1.10"], ["TFT CS", "10", "J1.11"], ["Relay IN", "24", "J2.4"], ["OK", "23", "J2.5"],
            ["TFT DC", "4", "J2.8"], ["TFT RST", "5", "J2.9"]], [0.45, 0.2, 0.35]),
        ("p", "J1.1 — 3V3, J1.14 — +5V_WEACT після D1. GPIO13/14 — native USB, GPIO11/12 — UART, GPIO27 — штатний RGB: "
              "навантаження на них не додавати."),
        ("h2", "5. Контрольні вимірювання"),
        ("table", ["Точка", "Очікувано"], [
            ["J3.1 відносно J3.2", "Номінально 5 В; перевірити також під навантаженням"],
            ["D1 катод / J1.14", "Нижче J3.1 на фактичне падіння діода SS14"],
            ["J1.1 / J4.2 / J5.3", "Номінально 3,3 В"],
            ["J6.3", "LOW при OFF; близько 3,3 В при ON. Подача 5 В від модуля на GPIO неприпустима"],
            ["J7.2–4", "Високий рівень при відпущеній кнопці, близько 0 В при натисканні (INPUT_PULLUP)"],
            ["J5.2", "Імпульсний 1-Wire, підтяжка R1 4,7 кОм до 3V3"]], [0.3, 0.7]),
        ("p", "D1 SS14: анод до +5V_IN, катод до +5V_WEACT; не дає USB живити DC/DC у зворотному напрямку. J6 живиться до D1: "
              "одного USB недостатньо для реле."),
        ("h2", "6. Захисти в прошивці"),
        ("ul", ["Без дозволу (armed) реле OFF.",
                "DS18B20 має бути справним і свіжим; 85 °C рівно відкидається як reset/перегрів. Один датчик із зовнішнім живленням.",
                "BMS підключена, телеметрія валідна й молодша 10 с; потрібні три різні свіжі кадри.",
                "cold — мінімум вибраних датчиків BMS; hot — максимум усіх доступних.",
                "Помилки BMS (крім дозволених бітів низької температури 9 і 27) та wireWarnings блокують нагрів.",
                "Пауза OFF перед повторним ON — 10 с. Період LIGHT/MEDIUM — 180 с, вікно ON 60/120 с; BOOST без планової OFF-фази.",
                "Ліміт епізоду 1…360 хв включає паузи; після timeout — перевірка й повторний дозвіл.",
                "Початкові значення: on 5, off 10, limit 35 °C; DS18B20 40 °C, delta 3 °C; 360 хв; LIGHT; датчики T1+T2."]),
        ("h2", "7. Розбирання та заміна вузлів"),
        ("ol", ["Зніміть нижню кришку (4× M2,5×8, ключ 2 мм). На кришці електроніки немає.",
                "Від’єднайте вилки XH знизу плати (J3–J7), не тягнучи за дроти.",
                "Плата-носій: відтисніть плоскою викруткою обидві засувки біля верхньої стінки до стінки, підніміть цей край і виведіть "
                "протилежний край з паза. ESP32 знімається разом із платою; U-утримувач — 2× M2×5.",
                "Реле й DC/DC сидять на герметику в кишенях: зріжте шов пластиковим шпателем, не підважуйте за компоненти. "
                "При встановленні — нейтральний (не оцтовий) силікон тонким шаром по дну кишені.",
                "TFT — 4× M2×5; модуль кнопок — 2× M2."]),
        ("h2", "8. Діагностика"),
        ("table", ["Симптом", "Перевірка"], [
            ["Немає запуску", "Відключити навантаження; J3 і полярність, D1, J1.14, 3V3, гнізда WeAct"],
            ["Працює від USB, не від DC/DC", "Вихід 5 В TPS54560, джгут J3, напрям D1, просідання після D1"],
            ["Реле OFF при дозволеній автоматиці", "Прочитати reason: температури, свіжість BMS/DS18B20, паузи, timeout"],
            ["GPIO ON, реле не спрацьовує", "Живлення J6.1, спільний GND, режим H модуля, контакт IN"],
            ["Нагрівач працює при GPIO OFF", "Негайно відключити силу; перевірити COM/NO/NC, залипання, обхід реле"],
            ["ntc_fault", "Живлення зонда, порядок J5, R1, обриви, CRC, один датчик на шині (ntc = DS18B20)"],
            ["Артефакти TFT", "Порядок J4, довжина джгута (бажано ≤ 100 мм), 3V3, SPI"],
            ["BMS не підключається", "MAC, JK App, живлення BMS, відстань BLE, reason і лічильники кадрів"],
            ["Кнопка постійно натиснута", "Контакти кнопки, коротке на GND, затискання штока"]], [0.3, 0.7]),
        ("h2", "9. Прошивка"),
        ("p", "Arduino IDE: ESP32C5 Dev Module; Flash 8 MB (N8R4); PSRAM Disabled; USB CDC On Boot Enabled; No OTA (2MB APP/2MB SPIFFS); "
              "Core Debug Level None. Бібліотеки: NimBLE-Arduino, Adafruit GFX, Adafruit ST7735 and ST7789, Adafruit BusIO; OneWire — у "
              "проєкті. Готові бінарні файли та flash_windows.bat — 07_Software/Firmware/BIN_C5. Код і конфігурація в RevM не змінювались."),
        ("h2", "10. Після ремонту"),
        ("p", "Без навантаження: OFF при reset; усі кнопки; TFT; три коректні вимірювання зонда; BLE; втрата BMS; від’єднання DS18B20; "
              "зупинка через USB; збереження конфігурації; AUTO HEAT після перезапуску. Під навантаженням — лише після визначення "
              "силових номіналів. Записати серійний номер, версії HW/FW, параметри, замінені деталі, виміри, дату й виконавця."),
        ("p", "Фізичний друк, примірка, теплові, навантажувальні, вібраційні випробування та випробування герметичності для RevM не виконані."),
    ]


def assembly_guide(img):
    return [
        ("h1", "Складання — корпус RevM, плата RevF"),
        ("p", f"{DATE}. Усі плати кріпляться в кришку з дисплеєм (upper case). Нижня кришка порожня й ставиться останньою."),
        ("h2", "1. Друк"),
        ("table", ["Файл (05_Print_STL)", "К-сть", "Орієнтація", "Примітка"], [
            ["00_Fit_test_slice_RevM.stl", "1", "лицем вниз", "Смужка 10 мм: паз + засувка + перемичка. Друкувати першою, приміряти справжню плату"],
            ["01_Upper_case_RevM.stl", "1", "лицем вниз", "Без підтримок"],
            ["02_Lower_cover_RevM.stl", "1", "площиною вниз", "Глибша на 2 мм, ніж RevJ"],
            ["09_Button_cradle_RevD.stl", "1", "пласко", ""],
            ["ESP32_retainer_RevM.stl", "1", "пласко", "Обрізаний на 1,5 мм з боку гнізд"],
            ["Glass_spacer_52x36x1_RevI.stl", "0–1", "пласко", "Лише для скла 1 мм"]], [0.36, 0.08, 0.16, 0.40]),
        ("p", "PETG або ASA (PLA повзе біля 50 °C — лише для пробної смужки). Шар 0,2 мм, 4 периметри, 25–30 % gyroid, без підтримок. "
              "Пробна смужка: плата туга — горизонтальне розширення XY −0,05…−0,1 мм; бовтається — +0,05 мм."),
        ("h2", "2. Кріплення й матеріали"),
        ("table", ["Що", "К-сть", "Куди"], [
            ["M2×5 DIN7985", "4", "TFT"], ["M2 / PA2×6", "2", "модуль кнопок"], ["M2×5 DIN912", "2", "U-утримувач ESP32"],
            ["M2,5×6", "2", "XT60E-M"], ["M2,5×8", "4", "нижня кришка (було ×6)"],
            ["Нейтральний силіконовий герметик", "1", "реле й DC/DC у кишенях"]], [0.45, 0.1, 0.45]),
        ("p", "Прибрано відносно RevJ: 4× M3×12 плати-носія, 4× M2×5 + 4 шайби реле, 2× M2×5 + 2 шайби DC/DC."),
        ("h2", "3. Порядок складання (корпус лицем донизу)"),
        ("ol", ["Скло 52×36×2, TFT (4× M2×5), модуль кнопок із тримачем (2× M2).",
                "Реле й TPS54560: попередньо приєднати силові дроти; герметик тонким шаром на дно кишені; вкласти платою на дно, "
                "деталями до відкритого боку; дати герметику схопитися.",
                "Гермовводи PG7, XT60E-M (2× M2,5×6), тримач запобіжника, NTC, термозахист.",
                "ESP32 вставити в гнізда плати RevF.",
                "Плату RevF повернути деталями до дисплея; край з J4 завести в паз на нижній стінці під кутом ~10°; довернути "
                "протилежний край до клацання обох засувок.",
                "U-утримувач ESP32: 2× M2×5.",
                "Знизу вставити вилки: J4 (TFT, дроти через розрив паза), J5 (зонд, біля кута вводу), J7 (кнопки, між засувками), "
                "J3 (5 В до DC/DC), J6 (реле).",
                "Перевірка: полярність, КЗ; спочатку 5,0 В на виході TPS54560 без ESP32; потім 3,3 В, TFT, зонд, кнопки, реле без силового навантаження.",
                "Укласти джгути під платою (нижче за вилки), не на засувках. Нижня кришка: 4× M2,5×8."]),
        ("h2", "4. Роз’єми плати"),
        ("table", ["Роз’єм", "Тип", "Контакти", "Вхід дивиться"], CONNECTORS, [0.08, 0.17, 0.45, 0.30]),
        ("p", "Довжини джгутів у 03_Wires_Harnesses — з RevJ (роз’єми XA, інші траси). Для RevM вони попередні: приміряти до нарізання."),
        ("img", "images/01_assembly_open_side.png", img / "01_assembly_open_side.png"),
        ("img", "images/05_pcb_RevF_bottom.png", img / "05_pcb_RevF_bottom.png"),
        ("h2", "5. Межі перевірки"),
        ("p", "Перевірено в CAD: перетинів немає, зазор під роз’ємами до дна кришки 0,8 мм, STL замкнені, DRC плати чистий. "
              "Не виконано: друк, примірка, виготовлення плати, стендові випробування."),
    ]


# ------------------------------------------------------------------------------- procurement
def procurement_rows():
    rows = json.loads((REVJ / "09_Procurement_UA/document_rows.json").read_text())
    by = {r["id"]: r for r in rows}
    img = "09_Procurement_UA/images/"

    def upd(i, **kw):
        by[i].update(kw)

    upd("P01", item="Плата-основа Rev F, 70×54 мм", mpn="JK_BMS_Carrier_RevF", model=f"{PS}/03_Carrier_RevF.step", files=GERBER,
        note="Замовити голу плату, без компонентів. FR-4, 2 шари, 70×54 мм, 1,6 мм, мідь 35 мкм, маска, маркування з обох боків, "
             "металізація отворів. Роз’єми J3–J7 паяються на НИЖНІЙ бік. Монтаж — за аркушем «Компоненти плати».",
        image_kind="Вигляд плати з KiCad RevF", image=img + "item_P01_RevF.jpg", image_source_url="KiCad RevF")
    xh = {"P13": ("J3", "JST XH 2 pin, боковий вхід, P2.50 — нижній бік плати", "S2B-XH-A", 1, 2, "xh_S2B"),
          "P14": ("J4", "JST XH 8 pin, боковий вхід, P2.50 — нижній бік плати", "S8B-XH-A", 1, 1, "xh_S8B"),
          "P15": ("J5,J6", "JST XH 3 pin, боковий вхід, P2.50 — нижній бік плати", "S3B-XH-A", 2, 2, "xh_S3B"),
          "P16": ("J7", "JST XH 4 pin, боковий вхід, P2.50 — нижній бік плати", "S4B-XH-A", 1, 1, "xh_S4B")}
    for i, (ref, item, mpn, need, buy, im) in xh.items():
        upd(i, ref=ref, item=item, mpn=mpn, need=need, buy=buy, url="", shop="", http="", checked="",
            status="Підібрати магазин", note=f"JST XH {mpn} (або сумісний клон з тим самим кроком 2,50 мм і висотою 6,1 мм). "
                                             "Монтаж на нижній бік плати, вхід — до краю за шовкографією.",
            image_kind="3D-модель KiCad", image=img + f"item_{i}_{im}.jpg", image_source_url="KiCad 3D library")
    housings = {"P17": ("X4", "Корпус вилки JST XH 8 pin", "XHP-8", 1, 1),
                "P18": ("X5,X6", "Корпус вилки JST XH 3 pin", "XHP-3", 2, 2),
                "P19": ("X7", "Корпус вилки JST XH 4 pin", "XHP-4", 1, 1),
                "P20": ("XT", "Контакт обтискний JST XH", "SXH-001T-P0.6", 20, 30)}
    for i, (ref, item, mpn, need, buy) in housings.items():
        upd(i, ref=ref, item=item, mpn=mpn, need=need, buy=buy, url="", shop="", http="", checked="", image="",
            image_kind="", status="Підібрати магазин",
            note=f"JST XH {mpn}. Провід AWG 22–28. Вилки XA від RevJ не підходять." if i != "P20" else
            "SXH-001T-P0.6 для XHP: 2+8+3+3+4 = 20 контактів, замовити з запасом. Обтискач під JST XH.")
    new = [dict(by["P17"], id="P17a", ref="X3", item="Корпус вилки JST XH 2 pin", mpn="XHP-2", need=1, buy=2,
                note="JST XH XHP-2 для J3 (5 В від DC/DC). Провід AWG 22–24."),
           dict(by["P38"], id="P38a", ref="SC2b", item="Гвинт M2,5×8 для нижньої кришки RevM", mpn="M2.5×8, циліндрична головка",
                need=4, buy=10, note="Нижня кришка RevM глибша на 2 мм: замість M2,5×6. Ключ/викрутка за головкою.", status="Купити"),
           dict(by["P38"], id="P44", section="Покупні компоненти", ref="SEAL", item="Нейтральний силіконовий герметик",
                mpn="нейтральний (не оцтовий) силікон", need=1, buy=1, unit="туба", url="", shop="", http="", checked="",
                image="", image_kind="", status="Підібрати магазин",
                note="Фіксація реле й TPS54560 у кишенях корпусу. Оцтовий силікон роз’їдає мідь — не використовувати.")]
    upd("P29", item="Верхній корпус RevM: паз і засувки під плату, кишені реле й DC/DC", mpn="Upper case RevM",
        model=f"{PS}/01_Upper_case_RevM.step", files="05_Print_STL/01_Upper_case_RevM.stl",
        note="Друк лицем вниз, PETG/ASA, без підтримок. Спершу пробна смужка 05_Print_STL/00_Fit_test_slice_RevM.stl.",
        image=img + "item_P29_RevM.jpg", image_kind="3D-модель RevM")
    upd("P30", item="Нижня кришка RevM, глибша на 2 мм, без електроніки", mpn="Lower cover RevM",
        model=f"{PS}/02_Lower_cover_RevM.step", files="05_Print_STL/02_Lower_cover_RevM.stl",
        note="Друк зовнішньою площиною вниз. Гвинти M2,5×8.", image=img + "item_P30_RevM.jpg", image_kind="3D-модель RevM")
    upd("M08", item="U-утримувач ESP32 RevM (обрізаний на 1,5 мм)", mpn="RevM ESP32 U-retainer",
        model=f"{PS}/32_ESP32_retainer_RevM.step", files="05_Print_STL/ESP32_retainer_RevM.stl",
        image=img + "item_M08_RevM.jpg", image_kind="3D-модель RevM")
    upd("P38", item="Гвинт M2,5×6 для XT60E-M", need=2, buy=10, note="Лише 2 шт. для XT60E-M; нижня кришка — окремо M2,5×8 (P38a).")
    upd("P43", need=2, buy=10, note="Лише U-утримувач ESP32 (2 шт.). Притиски реле й DC/DC у RevM прибрані.")
    for k in rows:
        for f in ("model", "files"):
            v = k.get(f, "")
            if "RevJ" in v and f == "files" and k["id"] not in ("P29", "P30", "M08"):
                k[f] = v.replace("RevJ", "RevM") if "Print_STL" in v else v
    drop = {"P36", "P41"}
    out = []
    for r in rows:
        if r["id"] in drop:
            continue
        out.append(r)
        if r["id"] == "P17":
            out.append(new[0])
        if r["id"] == "P38":
            out.append(new[1])
    out.append(new[2])
    return out


def write_xlsx(rows, path, imgroot):
    import openpyxl
    from openpyxl.drawing.image import Image as XLImage
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Почати тут"
    secs = ["Виготовлення", "Компоненти плати", "Покупні компоненти"]
    cnt = {s: sum(1 for r in rows if r["section"] == s) for s in secs}
    intro = [
        (f"JK BMS — закупівля в Україні / {REV}", ""), ("", ""),
        ("Розрахунок", f"Один контролер. Нагрівач виключено за вказівкою власника. Плата-носій RevF, корпус RevM, {DATE}."),
        ("Що змінилось", "Роз’єми плати — JST XH бокові на нижньому боці (було XA); корпус RevM без стійок M3 і притисків; "
                         "нижня кришка глибша на 2 мм (гвинти M2,5×8); реле й DC/DC на герметику."),
        ("Виготовити", f"{cnt['Виготовлення']} позицій: PCB RevF, друковані деталі RevM, скло, опційна рамка."),
        ("Компоненти плати", f"{cnt['Компоненти плати']} позицій для пайки. J3–J7 — на нижній бік плати."),
        ("Покупні компоненти", f"{cnt['Покупні компоненти']} позицій: модулі, захисти, вилки й контакти JST XH, кріплення, дроти, герметик."),
        ("Кількості", "«Потрібно» — на один виріб. «Замовити» — рекомендовано з запасом/фасуванням."),
        ("Дроти", "Довжини з RevJ, попередні: траси й роз’єми змінились. Приміряти до нарізання."),
        ("Позиції без магазину", "JST XH (P13–P20, P17a) і герметик (P44): магазин не перевірено — підібрати за артикулом."),
        ("Файли", f"Gerber — {GERBER}; STL — 05_Print_STL; STEP — {PS}."),
        ("Перевірки", "Друк, примірка, виготовлення плати й стендові випробування ще не виконані."),
        ("", "")] + [(s, f"{cnt[s]} позицій — аркуш «{s}»") for s in secs]
    for a, b in intro:
        ws.append([a, b])
    ws["A1"].font = Font(size=15, bold=True)
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 30, 110
    for row in ws.iter_rows(min_row=3):
        row[0].font = Font(bold=True)
        row[1].alignment = Alignment(wrap_text=True, vertical="top")
    head = ["ID", "Зображення", "Позначення", "Товар / артикул", "Потрібно", "Одиниця", "Замовити", "Наявність / фасування",
            "Де купити в Україні", "Примітка для замовлення", "Файл проєкту", "Мій статус"]
    widths = [8, 26, 18, 44, 11, 10, 12, 34, 24, 77, 60, 19]
    for s in secs:
        sh = wb.create_sheet(s)
        sh.append([f"JK BMS / {s} / {DATE}"])
        sh.append(["На один виріб • фото вбудовані • магазин за посиланням"])
        sh.append([])
        sh.append(head)
        sh["A1"].font = Font(size=14, bold=True)
        for c in sh[4]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="0B3B4A")
            c.alignment = Alignment(wrap_text=True, vertical="center")
        for i, w in enumerate(widths):
            sh.column_dimensions[openpyxl.utils.get_column_letter(i + 1)].width = w
        n = 5
        for r in rows:
            if r["section"] != s:
                continue
            files = "; ".join(x for x in (r.get("files", ""), r.get("model", "")) if x)
            sh.append([r["id"], r.get("image_kind", ""), r["ref"], f"{r['item']}\n{r['mpn']}", r["need"], r["unit"], r["buy"],
                       r.get("status", ""), r.get("shop", "") or "—", r.get("note", ""), files, "Не замовлено"])
            if r.get("url"):
                sh.cell(n, 9).hyperlink = r["url"]
                sh.cell(n, 9).font = Font(color="1F5FA8", underline="single")
            for c in sh[n]:
                c.alignment = Alignment(wrap_text=True, vertical="top")
            p = imgroot / r["image"] if r.get("image") else None
            if p and p.exists():
                im = Image.open(p).convert("RGB")
                im.thumbnail((180, 130))
                buf = io.BytesIO()
                im.save(buf, "PNG")
                xi = XLImage(buf)
                sh.add_image(xi, f"B{n}")
                sh.row_dimensions[n].height = 105
            else:
                sh.row_dimensions[n].height = 60
            n += 1
        sh.freeze_panes = "A5"
    wb.save(path)


def write_proc_pdf(rows, path, imgroot):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    if "UA" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("UA", FONT))
    h = ParagraphStyle("h", fontName="UA", fontSize=15, leading=19, spaceAfter=6)
    s2 = ParagraphStyle("s2", fontName="UA", fontSize=11.5, leading=15, spaceBefore=8, spaceAfter=4)
    c = ParagraphStyle("c", fontName="UA", fontSize=8, leading=10)
    esc = lambda x: str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    story = [Paragraph(f"JK BMS — закупівля {REV} ({DATE})", h),
             Paragraph("Плата-носій RevF (JST XH на нижньому боці), корпус RevM. Кількості — на один виріб.", c)]
    for sec in ("Виготовлення", "Компоненти плати", "Покупні компоненти"):
        story.append(Paragraph(sec, s2))
        data = [[Paragraph(x, c) for x in ("ID", "Фото", "Позиція", "Потр. / замов.", "Примітка, магазин")]]
        for r in (x for x in rows if x["section"] == sec):
            p = imgroot / r["image"] if r.get("image") else None
            im = ""
            if p and p.exists():
                pi = Image.open(p)
                im = RLImage(str(p), width=24 * mm, height=24 * mm * pi.height / pi.width)
            shop = f'<link href="{esc(r["url"])}" color="#1f5fa8">{esc(r.get("shop") or r["url"])}</link>' if r.get("url") else "магазин не вказано"
            data.append([Paragraph(r["id"], c), im, Paragraph(f"<b>{esc(r['ref'])}</b> {esc(r['item'])}<br/>{esc(r['mpn'])}", c),
                         Paragraph(f"{r['need']} / {r['buy']} {esc(r['unit'])}", c), Paragraph(f"{esc(r.get('note', ''))}<br/>{shop}", c)])
        t = Table(data, colWidths=[12 * mm, 27 * mm, 50 * mm, 20 * mm, 71 * mm], repeatRows=1)
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#9fb3bb")),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e3eef1")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story += [t, Spacer(1, 6)]
    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=12 * mm,
                      title=f"JK BMS закупівля {REV}").build(story)


# -------------------------------------------------------------------------------- viewer data
def read_stl(path):
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 80)[0]
    verts, idx, index = [], [], {}
    off = 84
    for _ in range(n):
        vals = struct.unpack_from("<12f", data, off)
        off += 50
        for k in range(3):
            v = tuple(round(x, 4) for x in vals[3 + 3 * k:6 + 3 * k])
            if v not in index:
                index[v] = len(verts)
                verts.append(v)
            idx.append(index[v])
    return verts, idx


def mesh_item(stl, color):
    verts, idx = read_stl(stl)
    xs, ys, zs = zip(*verts)
    b = [min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)]
    return {"geometry": [{"p": [c for v in verts for c in v], "i": idx, "c": color}],
            "bounds": [round(x, 4) for x in b], "dimensions": [round(b[3] - b[0], 2), round(b[4] - b[1], 2), round(b[5] - b[2], 2)],
            "center": [round((b[0] + b[3]) / 2, 4), round((b[1] + b[4]) / 2, 4), round((b[2] + b[5]) / 2, 4)]}, len(idx) // 3


def data_url(p):
    im = Image.open(p).convert("RGB")
    im.thumbnail((620, 450))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def viewer_data(old, rows):
    d = copy.deepcopy(old)
    by_old = {i["id"]: i for i in d["items"]}
    items = [i for i in d["items"] if i["id"] not in REMOVED_PARTS and i["id"] not in REPLACED
             and not i["id"].startswith("PCB_") and not i["id"].startswith(OLD_WIRES)]
    common_docs = [{"path": PDF_ASSEMBLY, "label": "Складання RevM", "kind": "document"},
                   {"path": XLSX, "label": "Закупівля: Excel RevM", "kind": "purchase"},
                   {"path": PDF_SERVICE, "label": "Сервісна інструкція RevM", "kind": "document"}]
    spec = {
        "01_Upper_case_RevM": ("Верхній корпус RevM: паз і засувки під плату", "BODY", "Upper case RevM", "01_Upper_case_RevJ",
                               "Корпус RevK/RevL/RevM: реле й DC/DC платою на дні кишень (герметик); плата-носій у пазу на нижній стінці "
                               "і у двох засувках; стійки M3 прибрані. Друк лицем вниз без підтримок.", "05_Print_STL/01_Upper_case_RevM.stl"),
        "02_Lower_cover_RevM": ("Нижня кришка RevM, глибша на 2 мм", "LID", "Lower cover RevM", "02_Lower_cover_RevJ",
                                "Без електроніки. Під платою 7 мм для бокових JST XH. 4× M2,5×8.", "05_Print_STL/02_Lower_cover_RevM.stl"),
        "03_Carrier_RevF": ("Плата-носій RevF 70×54 мм", "PCB", "JK_BMS_Carrier_RevF", "03_Carrier_RevD_JST_XA",
                            "JST XH J3–J7 на нижньому боці; гнізда ESP32 +1,5 мм; без M3; смуги 2 мм по довгих краях. DRC 0.", None),
        "03a_Carrier_RevF_sockets_J1_J2": ("Гнізда 1×16 J1, J2 під WeAct ESP32-C5", "J1,J2", "1×16 female P2.54", None, "Верхній бік плати.", None),
        "03b_Carrier_RevF_XH_J3_J7": ("Роз’єми JST XH J3–J7 (нижній бік)", "J3–J7", "S2B/S3B/S4B/S8B-XH-A", None,
                                      "J3 5 В, J4 TFT, J5 DS18B20, J6 реле, J7 кнопки. Доступні з відкритого боку.", None),
        "04_WeAct_envelope_RevM": ("WeAct ESP32-C5-A (габарит, +1,5 мм)", "MCU", "WeAct ESP32-C5-A", "04_WeAct_envelope_USB_two_ports", None, None),
        "10_Relay_FC65_RevK": ("Модуль реле 5 V 30 A (на дні кишені)", "K1", "FC-65 / SLA-05VDC-SL-C", "10_Relay_FC65_cooler",
                               "Платою на дно кишені, деталями до відкритого боку; фіксація герметиком.", None),
        "22_TPS54560_RevK": ("TPS54560 58→5 V (на дні кишені)", "PS1", "AOC474", "22_TPS54560_58V_to_5V",
                             "Платою на дно кишені 40,0 мм (натяг); фіксація герметиком.", None),
        "32_ESP32_retainer_RevM": ("U-утримувач ESP32 RevM", "ESP-R", "RevM ESP32 U-retainer", "32_ESP32_removable_retainer_RevJ",
                                   "Обрізаний на 1,5 мм з боку гнізд; 2× M2×5.", "05_Print_STL/ESP32_retainer_RevM.stl"),
    }
    for i in range(1, 5):
        spec[f"37_Lower_cover_M2p5x8_{i}_RevM"] = (f"Гвинт нижньої кришки M2,5×8 #{i}", "SC2b", "M2.5×8", f"37_Lower_cover_M2p5x6_{i}_RevJ",
                                                   "Нижня кришка RevM глибша на 2 мм.", None)
    colors = {"03_Carrier_RevF": [0.08, 0.37, 0.22], "03a_Carrier_RevF_sockets_J1_J2": [0.09, 0.1, 0.12],
              "03b_Carrier_RevF_XH_J3_J7": [0.93, 0.92, 0.86]}
    purchase = {"03_Carrier_RevF": "P01", "03a_Carrier_RevF_sockets_J1_J2": "P12", "03b_Carrier_RevF_XH_J3_J7": "P14",
                "37_Lower_cover_M2p5x8_1_RevM": "P38a", "37_Lower_cover_M2p5x8_2_RevM": "P38a",
                "37_Lower_cover_M2p5x8_3_RevM": "P38a", "37_Lower_cover_M2p5x8_4_RevM": "P38a"}
    tris = 0
    new_items = []
    for nid, (name, ref, mpn, src, desc, stl) in spec.items():
        base = copy.deepcopy(by_old.get(src) or by_old["03_Carrier_RevD_JST_XA"])
        col = colors.get(nid) or base["geometry"][0]["c"]
        m, t = mesh_item(DES / "RevM/viewer" / f"{nid}.stl", col)
        tris += t
        docs = [{"path": f"{PS}/{nid}.step", "label": "STEP: деталь у встановленому положенні", "kind": "model"}]
        if stl:
            docs.append({"path": stl, "label": "STL для друку", "kind": "print"})
        if nid.startswith("03"):
            docs += [{"path": KICAD_PRO, "label": "KiCad RevF (проєкт плати)", "kind": "model"},
                     {"path": GERBER, "label": "Gerber для виготовлення", "kind": "print"},
                     {"path": "06_KiCad_Gerber/Carrier_RevF/BOM_RevF.csv", "label": "BOM плати RevF", "kind": "purchase"}]
        base.update(m, id=nid, name=name, ref=ref, mpn=mpn, description=desc or base.get("description", ""),
                    documents=docs + common_docs, source=f"{PS}/{nid}.step",
                    purchaseId=purchase.get(nid, base.get("purchaseId")))
        if nid.startswith("03"):
            base.update(group="Плата та компоненти", role="part", cover=False, isGlass=False)
        new_items.append(base)
    for it in d["items"]:
        if it["id"].startswith("PCB_") or it["id"] in REMOVED_PARTS or it["id"] in REPLACED or it["id"].startswith(OLD_WIRES):
            continue
    d["items"] = new_items + items
    shop = []
    old_shop = {r["id"]: r for r in old["shopping"]}
    for r in rows:
        s = dict(r)
        s = {k: (str(v) if k in ("need", "buy", "http") else v) for k, v in s.items()}
        p = OUT / r["image"] if r.get("image") else None
        s["imageData"] = data_url(p) if p and p.exists() else old_shop.get(r["id"], {}).get("imageData", "") if r.get("image") else ""
        shop.append(s)
    d["shopping"] = shop
    d.update(version=REV, date=DATE, packagedDate=DATE_ISO, archiveRoot=OUT.name, archiveFile=OUT.name + ".zip",
             notes=[f"{REV}: плата-носій RevF — JST XH на нижньому боці, доступні з відкритого боку; без стійок M3, у пазу й засувках.",
                    "Реле й DC/DC платою на дно кишень, на герметику. Нижня кришка глибша на 2 мм (M2,5×8).",
                    "Внутрішні джгути H03–H09 не показані: траси й довжини з RevJ застаріли, приміряти. Друк і стендові випробування не виконані."],
             nativeAssembly={"path": STEP_ASM, "components": len(d["items"]), "fixed": len(d["items"]), "packFiles": 0})
    old_tris = sum(len(g["i"]) // 3 for i in items for g in i["geometry"])
    d["stats"] = {"placedParts": sum(1 for i in d["items"] if i["role"] != "wire"), "pcbComponents": 15,
                  "wires": sum(1 for i in d["items"] if i["role"] == "wire"), "internalWires": 0,
                  "viewerElements": len(d["items"]), "triangles": old_tris + tris}
    return d


def fix_docs(d):
    """Drop document links that no longer exist in the package; map RevJ docs to RevM ones."""
    remap = {"08_Instructions_Service/Mechanical_RevJ_UA.pdf": PDF_ASSEMBLY,
             "08_Instructions_Service/Service_manual_RevJ_UA.pdf": PDF_SERVICE,
             "09_Procurement_UA/JK_BMS_Закупівля_Україна_RevJ.xlsx": XLSX,
             "09_Procurement_UA/JK_BMS_Закупівля_Україна_RevJ.pdf": PDF_PROC}
    for it in d["items"]:
        seen, docs = set(), []
        for doc in it["documents"]:
            p = remap.get(doc["path"], doc["path"])
            if p in seen or not (OUT / p).exists():
                continue
            seen.add(p)
            docs.append(dict(doc, path=p, label=doc["label"].replace("RevJ", REV)))
        it["documents"] = docs
        if it.get("source") and not (OUT / it["source"]).exists():
            it["source"] = ""
    for r in d["shopping"]:
        for f in ("model", "files"):
            if r.get(f) and not all((OUT / x.strip()).exists() for x in r[f].split(";") if x.strip()):
                r[f] = ""


def write_html(d):
    s = (REVJ / "START_HERE.html").read_text(encoding="utf-8")
    a = s.index('<script id="projectData" type="application/json">') + len('<script id="projectData" type="application/json">')
    b = s.index("</script>", a)
    payload = json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    head, tail = s[:a], s[b:]
    quick = ("function quickDocuments(){return [" + ",".join(
        "{path:%s,label:%s}" % (json.dumps(p, ensure_ascii=False), json.dumps(l, ensure_ascii=False)) for p, l in [
            (f"{KIT}/README_UA.md", "Комплект RevM: що друкувати, паяти, купувати"),
            (PDF_ASSEMBLY, "Складання RevM"), (PDF_USER, "Інструкція з користування"), (PDF_SERVICE, "Сервісна інструкція"),
            ("01_Principle_Schematic/JK_BMS_Power_RevE.pdf", "Принципова схема (живлення)"),
            (KICAD_PRO, "Плата RevF / KiCad"), (GERBER, "Плата RevF / Gerber"),
            (XLSX, "Закупівля / Excel"), (PDF_PROC, "Закупівля / PDF"),
            ("03_Wires_Harnesses/Wire_lengths_RevJ.pdf", "Довжини дротів (RevJ, попередні)"),
            (STEP_ASM, "Повна STEP-збірка RevM")]) + "]}")
    tail = re.sub(r"function quickDocuments\(\)\{return \[.*?\]\}", lambda m: quick, tail, count=1, flags=re.S)
    for x in (head, tail):
        pass
    rep = [("JK BMS | RevJ |", f"JK BMS | {REV} |"), ("RevJ / 30.11.2026", f"{REV} / {DATE}"),
           ("архіву RevJ", f"архіву {REV}"), ("CAD RevJ", f"CAD {REV}"), ("JK BMS / RevJ", f"JK BMS / {REV}"),
           ("<b>53</b><span>розміщених деталей", f"<b>{d['stats']['placedParts']}</b><span>розміщених деталей"),
           ("<b>15</b><span>компонентів PCB", f"<b>{d['stats']['pcbComponents']}</b><span>компонентів PCB"),
           ("<b>34</b><span>дроти в моделі", f"<b>{d['stats']['wires']}</b><span>дроти в моделі")]
    for o, n in rep:
        head, tail = head.replace(o, n), tail.replace(o, n)
    (OUT / "START_HERE.html").write_text(head + payload + tail, encoding="utf-8")
    left = len(re.findall("RevJ", head + tail))
    print("HTML written; RevJ mentions left outside data:", left)


# ------------------------------------------------------------------------------------ package
def put(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        shutil.copytree(src, dst, dirs_exist_ok=True)
    else:
        shutil.copy2(src, dst)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(REVJ, OUT, ignore=shutil.ignore_patterns(".DS_Store", "~*.lck"))
    img = DES / "RevM/images"
    pkg_img = ROOT / "release/RevM_Print_20261201/images"

    # remove RevJ-only outputs that RevM supersedes
    for rel in ("START_HERE.html", "00_Viewer/viewer_data.json", "04_3D_Assembly_STEP/JK_BMS_RevJ_Wired.step",
                "06_KiCad_Gerber/Carrier_RevD", "08_Instructions_Service/Mechanical_RevJ_UA.md",
                "08_Instructions_Service/Mechanical_RevJ_UA.pdf", "08_Instructions_Service/Service_manual_RevJ_UA.pdf",
                "08_Instructions_Service/Service_manual_RevJ_UA.txt", "08_Instructions_Service/RevJ_Mounting_Requirements_UA.md",
                "08_Instructions_Service/Assumptions_RevJ_UA.txt", "08_Instructions_Service/WORK_PLAN_UA.md",
                "08_Instructions_Service/Archive_status_UA.txt", "09_Procurement_UA/JK_BMS_Закупівля_Україна_RevJ.xlsx",
                "09_Procurement_UA/JK_BMS_Закупівля_Україна_RevJ.pdf", "02_Assembly_Wiring_Images/Assembly_wiring_RevJ_UA.pdf",
                "02_Assembly_Wiring_Images/RevJ_Full_Assembly_Isometric.png", "02_Assembly_Wiring_Images/RevJ_Full_Assembly_Top.png",
                "02_Assembly_Wiring_Images/overview.png", "02_Assembly_Wiring_Images/top.png",
                "02_Assembly_Wiring_Images/Assembly_wire_lengths.png", "02_Assembly_Wiring_Images/signals.png", "SHA256SUMS.txt"):
        p = OUT / rel
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()
    for f in (OUT / "05_Print_STL").glob("*.stl"):
        f.unlink()
    for stem in list(REMOVED_PARTS) + list(REPLACED):
        for f in [OUT / PS / f"{stem}.step", OUT / "08_Instructions_Service/Updated_part_drawings" / f"{stem}.pdf"]:
            if f.exists():
                f.unlink()

    # new content
    for name, src in PRINT_STL.items():
        put(src, OUT / "05_Print_STL" / name)
    put(ROOT / "release/RevM_Print_20261201/README_ДРУК_UA.md", OUT / "05_Print_STL/README_UA.md")
    (OUT / "05_Print_STL/README_UA.txt").write_text(
        f"{REV}: 6 STL — пробна смужка, верхній корпус, нижня кришка (+2 мм), тримач кнопок, U-утримувач ESP32, опційна рамка скла 1 мм.\n"
        "Деталі — README_UA.md. Друк лицем вниз, PETG/ASA, без підтримок. Пробний друк і примірка ще не виконані.\n", encoding="utf-8")
    for f in (DES / "RevM/parts_STEP").glob("*.step"):
        put(f, OUT / PS / f.name)
    put(DES / "RevM/JK_BMS_RevM_Assembly.step", OUT / STEP_ASM)
    cf = DES / "Carrier_RevF"
    kd = OUT / "06_KiCad_Gerber/Carrier_RevF"
    for sub in ("2d-layouts", "3d-models", "gerbers"):
        put(cf / sub, kd / sub)
    for f in ("JK_BMS_Carrier_RevF_JLCPCB_Gerbers.zip", "BOM_RevF.csv", "JK_BMS_Carrier_RevF.step", "render_top_RevF.png", "render_bottom_RevF.png"):
        put(cf / f, kd / f)
    subprocess.run([KICAD_CLI, "pcb", "drc", "--schematic-parity", "-o", str(kd / "DRC_RevF.rpt"),
                    str(kd / "2d-layouts/JK_BMS_Carrier_RevF.kicad_pcb")], check=True, capture_output=True)
    subprocess.run([KICAD_CLI, "sch", "export", "pdf", "-o", str(kd / "JK_BMS_Carrier_RevF_schematic.pdf"),
                    str(kd / "2d-layouts/JK_BMS_Carrier_RevF.kicad_sch")], check=True, capture_output=True)
    for p in kd.rglob("*.kicad_prl"):
        p.unlink()
    (kd / "README_UA.md").write_text(
        "# JK BMS Carrier RevF\n\nВідкрити `2d-layouts/JK_BMS_Carrier_RevF.kicad_pro` у KiCad 10.\n\n"
        "- Плата 70×54 мм, 2 шари, FR-4 1,6 мм, 1 oz; лише 5 В на вході (J3).\n"
        "- J3–J7: JST XH S#B-XH-A бокові, на НИЖНЬОМУ боці (пайка зверху). J1/J2 гнізда WeAct ESP32-C5-A зверху.\n"
        "- Gerber: `JK_BMS_Carrier_RevF_JLCPCB_Gerbers.zip`; BOM: `BOM_RevF.csv`; схема: `JK_BMS_Carrier_RevF_schematic.pdf`.\n"
        "- DRC 0 / unconnected 0 / parity 0 (`DRC_RevF.rpt`). Трасування Freerouting 2.6.0.\n"
        "- Попередні RevD/RevE — в історії репозиторію; Gerber RevD не замовляти для RevM.\n", encoding="utf-8")
    ai = OUT / "02_Assembly_Wiring_Images"
    for f in pkg_img.glob("*.png"):
        put(f, ai / f"RevM_{f.name}")
    (ai / "README_UA.txt").write_text(f"{REV}: рендери складання (RevM_*.png). power58.png — силова схема (без змін). "
                                      "Монтажні картинки джгутів RevJ прибрані: траси змінились.\n", encoding="utf-8")
    (OUT / "03_Wires_Harnesses/README_RevM_UA.txt").write_text(
        "Довжини й траси H01–H09 — з RevJ (роз’єми JST XA, плата на стійках). У RevM роз’єми плати — JST XH на нижньому боці,\n"
        "траси H03–H09 змінились. Використовувати як попередні, остаточно приміряти до нарізання. EXT01–EXT03 і H01/H02 — без змін.\n",
        encoding="utf-8")
    (OUT / "05_SOLIDWORKS/README_RevM_UA.txt").write_text(
        "SOLIDWORKS-native (SLDPRT/SLDASM) — стан RevJ, не оновлювався. Для RevM відкривати STEP з 04_3D_Assembly_STEP\n"
        "(parts_STEP/*RevM*, *RevF*, *RevK* і JK_BMS_RevM_Assembly.step).\n", encoding="utf-8")
    (OUT / "08_Instructions_Service/Updated_part_drawings/README_RevM_UA.txt").write_text(
        "Креслення RevJ для деталей, які в RevM змінені або прибрані, видалено. Геометрія нових деталей — у STEP (04_3D_Assembly_STEP).\n",
        encoding="utf-8")
    put(ROOT / "tools", OUT / "scripts/revm")
    shutil.rmtree(OUT / "scripts/revm/__pycache__", ignore_errors=True)
    (OUT / "scripts/README_RevM_UA.txt").write_text(
        "scripts/revm — генератори RevK…RevM і плати RevE/RevF (cadquery, KiCad python, Freerouting) та цього пакета.\n"
        "Порядок: revk_upper_case → carrier_reve_rotate_j3 → revl_upper_case → carrier_revf_build → carrier_revf_route →\n"
        "revm_case_cover → revm_viewer_parts → build_revm_release. Решта — історичні скрипти RevJ.\n", encoding="utf-8")

    # procurement images
    pi = OUT / "09_Procurement_UA/images"
    Image.open(cf / "render_top_RevF.png").convert("RGB").save(pi / "item_P01_RevF.jpg", quality=88)
    for i, k in (("P13", "xh_S2B"), ("P14", "xh_S8B"), ("P15", "xh_S3B"), ("P16", "xh_S4B")):
        Image.open(img / f"{k}.jpg").save(pi / f"item_{i}_{k}.jpg", quality=88)
    for i, k in (("P29", "case_RevM"), ("P30", "cover_RevM"), ("M08", "retainer_RevM")):
        Image.open(img / f"{k}.jpg").save(pi / f"item_{i}_RevM.jpg", quality=88)
    rows = procurement_rows()
    (OUT / "09_Procurement_UA/document_rows.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    write_xlsx(rows, OUT / XLSX, OUT)
    write_proc_pdf(rows, OUT / PDF_PROC, OUT)
    (OUT / "09_Procurement_UA/README_UA.txt").write_text(
        f"Закупівля {REV}: {XLSX.split('/')[-1]} і PDF, {len(rows)} позицій із зображеннями. JST XH (P13–P20, P17a) і герметик (P44) —\n"
        "магазин не перевірено, підібрати за артикулом. Довжини дротів попередні.\n", encoding="utf-8")
    (OUT / "09_Procurement_UA/validation.json").write_text(json.dumps(
        {"revision": REV, "generatedDate": DATE_ISO, "rows": len(rows),
         "images": sum(1 for r in rows if r.get("image") and (OUT / r["image"]).exists()),
         "sections": {s: sum(1 for r in rows if r["section"] == s) for s in ("Виготовлення", "Покупні компоненти", "Компоненти плати")}},
        ensure_ascii=False, indent=2), encoding="utf-8")

    # manuals
    doc_img = OUT / "08_Instructions_Service/images"
    doc_img.mkdir(exist_ok=True)
    for f in pkg_img.glob("*.png"):
        put(f, doc_img / f.name)
    for blocks, pdfrel, title in ((user_manual(), PDF_USER, "Інструкція з користування"),
                                  (service_manual(), PDF_SERVICE, "Сервісна інструкція"),
                                  (assembly_guide(doc_img), PDF_ASSEMBLY, "Складання RevM")):
        pdf(blocks, OUT / pdfrel, title)
        (OUT / pdfrel).with_suffix(".md").write_text(md(blocks), encoding="utf-8")
    val = OUT / "08_Instructions_Service/validation/RevM"
    val.mkdir(parents=True, exist_ok=True)
    put(kd / "DRC_RevF.rpt", val / "DRC_RevF.rpt")

    # viewer + html
    old = json.loads((REVJ / "00_Viewer/viewer_data.json").read_text())
    d = viewer_data(old, rows)
    (OUT / "00_Viewer/REVISION_UA.txt").write_text(
        f"{REV} {DATE} — плата RevF (JST XH знизу), корпус RevM (паз + засувки, без M3), кришка +2 мм, реле/DC-DC на герметику.\n",
        encoding="utf-8")

    # kit folder
    kit = OUT / KIT
    for name in PRINT_STL:
        put(OUT / "05_Print_STL" / name, kit / "1_Друк_STL" / name)
    put(OUT / "05_Print_STL/README_UA.md", kit / "1_Друк_STL/README_ДРУК_UA.md")
    for sub in ("2d-layouts", "3d-models"):
        put(kd / sub, kit / "2_Плата_KiCad_RevF" / sub)
    for f in ("JK_BMS_Carrier_RevF_JLCPCB_Gerbers.zip", "BOM_RevF.csv", "README_UA.md", "JK_BMS_Carrier_RevF_schematic.pdf", "DRC_RevF.rpt"):
        put(kd / f, kit / "2_Плата_KiCad_RevF" / f)
    put(OUT / PDF_USER, kit / "3_Інструкція_з_користування_RevM.pdf")
    put(OUT / XLSX, kit / "4_Закупівля_RevM.xlsx")
    put(OUT / PDF_PROC, kit / "4_Закупівля_RevM.pdf")
    put(OUT / PDF_SERVICE, kit / "5_Сервісна_інструкція_RevM.pdf")
    put(OUT / PDF_ASSEMBLY, kit / "6_Складання_RevM.pdf")
    (kit / "README_UA.md").write_text(
        f"# Комплект {REV} — усе для виготовлення\n\n"
        "| Що | Де |\n|---|---|\n"
        "| Моделі для друку (STL) + налаштування | `1_Друк_STL/` |\n"
        "| Друкована плата RevF: KiCad, Gerber, BOM, схема | `2_Плата_KiCad_RevF/` |\n"
        "| Інструкція з користування | `3_Інструкція_з_користування_RevM.pdf` |\n"
        "| Закупівля (Excel + PDF з фото) | `4_Закупівля_RevM.xlsx`, `.pdf` |\n"
        "| Сервісна інструкція | `5_Сервісна_інструкція_RevM.pdf` |\n"
        "| Складання | `6_Складання_RevM.pdf` |\n\n"
        "Повний проєкт (3D, STEP, схема, прошивка, джгути) — у батьківській папці; почати з `START_HERE.html`.\n"
        "Друк, примірка, виготовлення плати й стендові випробування ще не виконані.\n", encoding="utf-8")

    (OUT / "README_Почати_тут.txt").write_text(
        f"JK BMS {REV} — {DATE}\n"
        "Розпакувати весь архів і відкрити START_HERE.html у Chrome/Edge. Інтернет для 3D не потрібний.\n"
        f"{KIT}/ — окремо все для виготовлення: STL для друку, плата KiCad RevF, інструкція з користування, закупівля, сервісна інструкція.\n"
        "00 — 3D-переглядач; 01 — схема живлення; 02 — рендери складання; 03 — дроти (попередні, RevJ); 04 — STEP RevM;\n"
        "05_Print_STL — друк; 05_SOLIDWORKS — native RevJ (історія); 06 — плата RevF; 07 — ПЗ; 08 — інструкції; 09 — закупівля.\n"
        f"{REV}: плата RevF (JST XH знизу, без M3) у пазу й засувках; реле й DC/DC на герметику; нижня кришка +2 мм.\n"
        "Фізична примірка і стендові випробування не виконані.\n", encoding="utf-8")

    # files list + documents check need the final tree (html written last)
    fix_docs(d)
    files = sorted(p for p in OUT.rglob("*") if p.is_file())
    d["files"] = [{"path": str(p.relative_to(OUT)), "name": p.name, "ext": p.suffix.lstrip(".").lower(), "bytes": p.stat().st_size}
                  for p in files]
    (OUT / "00_Viewer/viewer_data.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    write_html(d)
    sums = []
    for p in sorted(p for p in OUT.rglob("*") if p.is_file()):
        sums.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(OUT)}")
    (OUT / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    missing = [(it["id"], doc["path"]) for it in d["items"] for doc in it["documents"] if not (OUT / doc["path"]).exists()]
    print(f"items {len(d['items'])}, shopping {len(d['shopping'])}, files {len(d['files'])}, missing doc links {len(missing)}")


if __name__ == "__main__":
    main()
