#!/usr/bin/env python3
"""SOLIDWORKS models of the RevO product, rebuilt as a designer would structure them.

Principles
  * one purchased item = one part file, in its own coordinates (the library model), used as many times as needed;
  * one fastener type = one part file; fasteners sit in the assembly where they join two things;
  * a sub-assembly only for what is put together on the bench before it goes into the product
    (button unit, carrier board with its components, harnesses with their plugs);
  * the upper case is the base part, the product origin is its origin.

Transforms of the library parts come from register.py / run_register*.py (placements*.json): every library part
was matched vertex for vertex onto the placed copy used in RevO.

Writes (Windows, via /mnt/c):
  <RevO>/15_SOLIDWORKS_Структура_RevO/ ... part copies with readable names
  kd_swx/jobs/s02_parts.job  (STEP imports, bare PCB, origins, properties)
  kd_swx/jobs/s03_asm.job    (sub-assemblies, top assembly, component boxes for the check)
  structure.json             (tree for README and check)
"""
import csv, json, re, shutil
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
LW = Path("/mnt/c/Users/Admin/Documents/loko_3.0/bms_tester_heater/JK_BMS_Complete_RevO_20261201")
W = "C:\\Users\\Admin\\Documents\\loko_3.0\\bms_tester_heater\\JK_BMS_Complete_RevO_20261201"
NEW = "15_SOLIDWORKS_Структура_RevO"
F = {"det": "01_Деталі", "buy": "02_Покупні_вироби", "fix": "03_Кріплення", "wire": "04_Джгути_й_кабелі", "asm": "05_Складальні_одиниці"}
SRC_MOD = LW / "13_КД_SOLIDWORKS_RevO/00_Моделі"          # RevO part copies (product coordinates)
SRC_LIB = LW / "05_SOLIDWORKS/Parts"                      # library parts (own coordinates)
SRC_STEP = LW / "05_SOLIDWORKS/STEP_Sources"
JOBS = Path("/mnt/c/Users/Admin/AppData/Local/Temp/kd_swx/jobs")
KDT = "C:\\Users\\Admin\\AppData\\Local\\Temp\\kd_swx"

cat = {r["name"]: json.loads(r["expected_bounds_mm"])
       for r in csv.DictReader(open(LW / "05_SOLIDWORKS/Native_models_catalogue_RevO.csv", encoding="utf-8-sig"))}


def bbox(stem):
    for n in sorted(cat, key=len, reverse=True):
        if stem.startswith(n):
            return np.array(cat[n])
    raise KeyError(stem)


def centre(stem):
    b = bbox(stem)
    return np.round((b[:3] + b[3:]) / 2, 4)


pl = {}
for f in ("placements.json", "placements2.json"):    # the second file (SOLIDWORKS vertices) replaces the first
    seen = set()
    for r in json.load(open(HERE / f)):
        if r["lib"] not in seen:
            pl[r["lib"]] = []
            seen.add(r["lib"])
        for h in r["hits"]:
            T = np.eye(4); T[:3, :3] = h["R"]; T[:3, 3] = h["t"]
            if not any(np.allclose(T, U, atol=0.02) for U in pl[r["lib"]]):
                pl[r["lib"]].append(T)


def hits(lib, n=None, near=None):
    """placements of a library part; `near` picks the one whose placed box centre is closest to that point"""
    Ts = pl[lib]
    if n is not None:
        assert len(Ts) == n, (lib, len(Ts))
    if near is not None:
        return [min(Ts, key=lambda T: np.linalg.norm(T[:3, 3] - near))]
    return Ts


def tr(v):
    T = np.eye(4); T[:3, 3] = v
    return T


# ------------------------------------------------------------------ parts: key -> (folder, file name, source, prep, PN, description, material)
# prep: ("copy",) | ("step",) | ("keep", origin) | ("move", origin)  -- origin: the product point that becomes the part origin
PARTS = {}


def part(key, folder, name, src, prep, pn, desc, mat=""):
    PARTS[key] = dict(folder=F[folder], name=name.replace("'", ""), src=str(src), prep=prep, pn=pn, desc=desc, mat=mat)


# manufactured parts
part("case", "det", "JKBH-100-001_Корпус_верхній", SRC_MOD / "N_01_Upper_case_RevO.SLDPRT", ("copy",),
     "JKBH-100-001", "Корпус верхній", "PETG (допускається ASA)")
part("cover", "det", "JKBH-100-002_Кришка_нижня", SRC_MOD / "N_02_Lower_cover_RevO.SLDPRT", ("copy",),
     "JKBH-100-002", "Кришка нижня", "PETG (допускається ASA)")
part("cradle", "det", "JKBH-100-003_Опора_модуля_кнопок", SRC_LIB / "LIB_Button_Cradle_RevD_RevI.SLDPRT", ("copy",),
     "JKBH-100-003", "Опора модуля кнопок", "PETG")
part("retainer", "det", "JKBH-100-004_Утримувач_ESP32", SRC_MOD / "N_32_ESP32_retainer_RevM.SLDPRT",
     ("move", centre("N_32_ESP32_retainer_RevM")), "JKBH-100-004", "Утримувач ESP32 U-подібний", "PETG")
part("spacer", "det", "JKBH-100-005_Рамка_скла_опційна", SRC_MOD / "JKBH-100-005_Glass_spacer_52x36x1_RevI.SLDPRT", ("copy",),
     "JKBH-100-005", "Рамка скла 1 мм (опційна, у збірку не входить)", "TPU 95A")
part("glass", "det", "JKBH-010-001_Скло_захисне", SRC_MOD / "P49_30_Protective_glass_52x36x2_RevI_RevI.SLDPRT",
     ("move", centre("P49_30_Protective_glass_52x36x2_RevI")), "JKBH-010-001", "Скло захисне 52×36×2", "Скло листове 2 мм")
PCB0 = np.array([4.0, 9.5, 5.0])      # board corner, bottom face: origin of the bare board and of the board assembly
part("pcb", "det", "JKBH-200-001_Плата_друкована_RevF", SRC_MOD / "N_03_Carrier_RevF.SLDPRT", ("keep", PCB0),
     "JKBH-200-001", "Плата друкована RevF 70×54 (без компонентів)", "FR-4 1,6 мм, 2 шари")

# purchased items, each one part in its own coordinates
part("tft", "buy", "GMT020-02-7P_Дисплей_TFT_2.0", SRC_LIB / "LIB_TFT_GMT020_02_7P_RevI_PinRow2p8.SLDPRT", ("copy",),
     "GMT020-02-7P", "Дисплей TFT 2,0\" 240×320 SPI (модуль з платою)")
part("keys", "buy", "SW1_Модуль_кнопок_3кн_35x14", SRC_LIB / "LIB_Tact_Switch_Module_3bit_35x14_RevI.SLDPRT", ("copy",),
     "Модуль кнопок 35×14", "Модуль кнопок, 3 кнопки, 35×14 (SW1)")
part("relay", "buy", "K1_Модуль_реле_FC-65_5V_30A", SRC_LIB / "LIB_Relay_FC65_5V_30A_Detailed_RevI.SLDPRT", ("copy",),
     "FC-65", "Модуль реле 5 В 30 А (K1)")
part("dcdc", "buy", "U2_Модуль_DC-DC_TPS54560_5V", SRC_LIB / "LIB_TPS54560_40x20_5V_RevI.SLDPRT", ("copy",),
     "TPS54560 40×20", "Модуль DC/DC TPS54560, вихід 5 В")
part("esp", "buy", "U1_WeAct_ESP32-C5-A", SRC_LIB / "LIB_WeAct_ESP32_C5_A_RevI.SLDPRT", ("copy",),
     "WeAct ESP32-C5-A", "Модуль ESP32-C5 WeAct (U1)")
part("xt60", "buy", "X1_XT60E-M_роз'єм_нагрівача", SRC_LIB / "LIB_XT60E_M_RevI.SLDPRT", ("copy",),
     "XT60E-M", "Роз'єм XT60E-M на панель (вихід нагрівача)")
part("pg7", "buy", "PG7_Гермоввід", SRC_LIB / "LIB_PG7_cable_gland_RevJ.SLDPRT", ("copy",),
     "PG7", "Гермоввід кабельний PG7 (кабель 3–6,5 мм)")
part("fuseh", "buy", "FU1_Тримач_запобіжника_KLS5-254-2", SRC_LIB / "LIB_KLS5-254-2_Holder_RevI.SLDPRT", ("copy",),
     "KLS5-254-2", "Тримач запобіжника 5×20 (FU1)")
part("fuse", "buy", "FU1_Запобіжник_5x20_10A", SRC_LIB / "LIB_Hollyland_GT1-4602A_10A_5x20_RevI.SLDPRT", ("copy",),
     "GT1-4602A 10A", "Запобіжник 5×20 10 А")
part("xt90", "buy", "XT90_пара_АКБ", SRC_LIB / "LIB_XT90_pair_REFERENCE_RevI.SLDPRT", ("copy",),
     "XT90", "Роз'єм XT90, пара вилка + розетка (до АКБ)")
part("sock", "buy", "J1_J2_Гніздо_1x16_2.54", SRC_LIB / "LIB_PinSocket_1x16_P2.54mm_Vertical_RevI.SLDPRT", ("copy",),
     "PBS-16", "Гніздо штирове 1×16, крок 2,54")
for n, pins in (("2", "J3"), ("3", "J5, J6"), ("4", "J7"), ("8", "J4")):
    part(f"xh{n}", "buy", f"S{n}B-XH-A_Роз'єм_XH_{n}pin", SRC_STEP / f"LIB_JST_XH_S{n}B-XH-A_1x0{n}_P2.50mm_Horizontal.step", ("step",),
         f"S{n}B-XH-A", f"Роз'єм JST XH {n} конт., боковий ({pins})")
    part(f"xhp{n}", "buy", f"XHP-{n}_Вилка_XH_{n}pin", SRC_STEP / f"LIB_JST_XHP-0{n}.step", ("step",),
         f"XHP-{n}", f"Вилка JST XHP-{n} з контактами SXH-001T-P0.6")
part("r0805", "buy", "R_0805", SRC_LIB / "LIB_R_0805_2012Metric_RevI.SLDPRT", ("copy",), "0805", "Резистор 0805 (R1, R2, R4, R5)")
part("c0805", "buy", "C_0805", SRC_LIB / "LIB_C_0805_2012Metric_RevI.SLDPRT", ("copy",), "0805", "Конденсатор 0805 (C1–C3)")
part("dsma", "buy", "D_SMA", SRC_LIB / "LIB_D_SMA_RevI.SLDPRT", ("copy",), "SS14", "Діод SMA (D1)")
part("ntc", "buy", "RT1_NTC_MF72_5D13", SRC_MOD / "P44_25_RT1_MF72_5D13_5ohm_5A.SLDPRT",
     ("move", centre("P44_25_RT1_MF72_5D13_5ohm_5A")), "MF72-5D13", "Термістор NTC 5 Ом 5 А, обмеження пускового струму (RT1)")
part("ts1", "buy", "TS1_Зонд_DS18B20", SRC_MOD / "P42_23_TS1_DS18B20_probe_RevI.SLDPRT",
     ("move", centre("P42_23_TS1_DS18B20_probe")), "DS18B20 6×50", "Зонд температури DS18B20 6×50 (TS1)")
part("sk1", "buy", "SK1_Термовимикач_KSD9700", SRC_MOD / "P43_24_SK1_KSD9700_NC_external_RevI.SLDPRT",
     ("move", centre("P43_24_SK1_KSD9700_NC_external")), "KSD9700 60°C NC", "Термовимикач KSD9700 60 °C, НЗ (SK1)")
part("cs1", "buy", "CS1_Конденсатор_100nF_біля_зонда", SRC_MOD / "P47_28_CS1_100nF_near_probe_RevI.SLDPRT",
     ("move", centre("P47_28_CS1_100nF_near_probe")), "100 нФ", "Конденсатор 100 нФ біля зонда (CS1)")

# fasteners: one file per type, origin at the screw
part("m2x5_7985", "fix", "Гвинт_M2x5_DIN7985", SRC_MOD / "P50_31_TFT_M2x5_1_RevI_RevI.SLDPRT",
     ("move", centre("P50_31_TFT_M2x5_1_RevI")), "M2×5 DIN 7985", "Гвинт M2×5 DIN 7985")
part("m2x5_912", "fix", "Гвинт_M2x5_DIN912", SRC_MOD / "J_33_Upper_retainer_M2x5_3_RevJ_RevJ_FinalFit.SLDPRT",
     ("move", centre("J_33_Upper_retainer_M2x5_3_RevJ")), "M2×5 DIN 912", "Гвинт M2×5 DIN 912")
part("pa2x6", "fix", "Саморіз_2x6", SRC_MOD / "P35_20_Button_screw_M2_1.SLDPRT",
     ("move", centre("P35_20_Button_screw_M2_1")), "PA 2×6", "Саморіз 2×6 для пластику")
part("m3x6", "fix", "Гвинт_M3x6_DIN912", SRC_MOD / "N_38_Relay_M3x6_1_RevO.SLDPRT",
     ("move", centre("N_38_Relay_M3x6_1_RevO")), "M3×6 DIN 912", "Гвинт M3×6 DIN 912")
part("m25x6", "fix", "Гвинт_M2.5x6_XT60", SRC_LIB / "LIB_Screw_M2p5_XT60_RevI.SLDPRT", ("copy",),
     "M2,5×6", "Гвинт M2,5×6 (кріплення XT60E-M)")
part("m25x8", "fix", "Гвинт_M2.5x8", SRC_MOD / "N_37_Lower_cover_M2p5x8_1_RevM.SLDPRT",
     ("move", centre("N_37_Lower_cover_M2p5x8_1_RevO")), "M2,5×8", "Гвинт M2,5×8 (кришка)")

# wires and cables: routed in product coordinates, so they keep the product origin
WIRE_DESC = {"H01": "живлення від АКБ, AWG14", "H02": "гілка 58 В, AWG20", "H03": "вхід DC/DC, AWG20",
             "H04": "5 В на плату, AWG24", "H05": "вихід нагрівача, AWG20", "H06": "дисплей TFT, AWG26",
             "H07": "датчик TS1, AWG26", "H08": "кнопки, AWG26", "H09": "керування реле, AWG26"}
for h, d in WIRE_DESC.items():
    stem = next(p.stem for p in SRC_MOD.glob(f"WIRE_{h}_*.SLDPRT"))
    part(f"w{h}", "wire", f"JKBH-30{h[2]}-001_Дроти_{h}", SRC_MOD / f"{stem}.SLDPRT", ("copy",),
         f"JKBH-30{h[2]}-001", f"Дроти джгута {h} ({d})")
for x, d in (("EXT01", "зонд TS1"), ("EXT02", "термовимикач SK1"), ("EXT03", "повернення нагрівача")):
    stem = next(p.stem for p in SRC_MOD.glob(f"WIRE_{x}_*.SLDPRT"))
    part(f"w{x}", "wire", f"JKBH-40{x[-1]}-001_Дроти_{x}", SRC_MOD / f"{stem}.SLDPRT", ("copy",),
         f"JKBH-40{x[-1]}-001", f"Дроти зовнішні {x} ({d})")
for i, (stem, d) in enumerate((("P13_12_Cable_1_D5_RevI", "АКБ+"), ("P14_12_Cable_2_D5_RevI", "АКБ−"), ("P15_12_Cable_3_D5_RevI", "зонд TS1")), 1):
    part(f"cab{i}", "wire", f"JKBH-410-00{i}_Кабель_D5_{['АКБ_плюс', 'АКБ_мінус', 'зонд'][i - 1]}", SRC_MOD / f"{stem}.SLDPRT", ("copy",),
         f"JKBH-410-00{i}", f"Кабель Ø5 мм, ділянка в гермовводі ({d})")
part("sp58", "wire", "SP_58V_Зрощення_термоусадка", SRC_MOD / "P45_26_SP58_heatshrink_reference_RevI.SLDPRT", ("copy",),
     "SP_58V", "Зрощення SP_58V під термоусадкою")
part("spgnd", "wire", "SP_GND_Зрощення_термоусадка", SRC_MOD / "P46_27_SPGND_heatshrink_reference_RevI.SLDPRT", ("copy",),
     "SP_GND", "Зрощення SP_GND під термоусадкою")

# ------------------------------------------------------------------ assemblies. Each component: (part key or asm key, 4x4 transform in the assembly)
I4 = np.eye(4)


def placed_move(key, stems):
    """instances of a part whose origin was moved to the centre of the first instance: translations to each centre"""
    return [(key, tr(centre(s))) for s in stems]


def T_of(key):
    """transform of a 'move'/'keep' part with a single instance"""
    return tr(PARTS[key]["prep"][1])


ASM = {}
T_cradle = hits("LIB_Button_Cradle_RevD_RevI", 1)[0]
ASM["keys_unit"] = dict(folder=F["asm"], name="JKBH-120-000_Вузол_кнопок", pn="JKBH-120-000", desc="Вузол кнопок",
                        origin="опора JKBH-100-003",
                        comps=[("cradle", I4), ("keys", np.linalg.inv(T_cradle) @ hits("LIB_Tact_Switch_Module_3bit_35x14_RevI", 1)[0])])
Tb_inv = np.linalg.inv(tr(PCB0))
ASM["board"] = dict(folder=F["asm"], name="JKBH-200-000_Плата-носій_у_зборі", pn="JKBH-200-000", desc="Плата-носій у зборі",
                    origin="кут плати, нижня площина",
                    comps=[("pcb", I4)]
                    + [("sock", Tb_inv @ T) for T in hits("LIB_PinSocket_1x16_P2.54mm_Vertical_RevI", 2)]
                    + [("xh2", Tb_inv @ T) for T in hits("LIB_JST_XH_S2B-XH-A_1x02_P2.50mm_Horizontal", 1)]
                    + [("xh3", Tb_inv @ T) for T in hits("LIB_JST_XH_S3B-XH-A_1x03_P2.50mm_Horizontal", 2)]
                    + [("xh4", Tb_inv @ T) for T in hits("LIB_JST_XH_S4B-XH-A_1x04_P2.50mm_Horizontal", 1)]
                    + [("xh8", Tb_inv @ T) for T in hits("LIB_JST_XH_S8B-XH-A_1x08_P2.50mm_Horizontal", 1)]
                    + [("r0805", Tb_inv @ T) for T in hits("LIB_R_0805_2012Metric_RevI")[-4:]]
                    + [("c0805", Tb_inv @ T) for T in hits("LIB_C_0805_2012Metric_RevI")[-3:]]
                    + [("dsma", Tb_inv @ T) for T in hits("LIB_D_SMA_RevI")[-1:]]
                    + [("esp", Tb_inv @ T) for T in hits("LIB_WeAct_ESP32_C5_A_RevI", 1)])
PLUG = {"H04": ("xhp2", "LIB_JST_XHP-02", None), "H06": ("xhp8", "LIB_JST_XHP-08", None),
        "H07": ("xhp3", "LIB_JST_XHP-03", centre("N_21_J5_Mating_XHP_3_RevO")),
        "H08": ("xhp4", "LIB_JST_XHP-04", None), "H09": ("xhp3", "LIB_JST_XHP-03", centre("N_21_J6_Mating_XHP_3_RevO"))}
for h, (k, lib, near) in PLUG.items():
    T = hits(lib, near=near)[0] if near is not None else hits(lib, 1)[0]
    ASM[f"h{h}"] = dict(folder=F["asm"], name=f"JKBH-30{h[2]}-000_Джгут_{h}", pn=f"JKBH-30{h[2]}-000",
                        desc=f"Джгут {h} ({WIRE_DESC[h]}) з вилкою", origin="початок виробу",
                        comps=[(f"w{h}", I4), (k, T)])
ASM["wiring"] = dict(folder=F["asm"], name="JKBH-300-000_Електромонтаж", pn="JKBH-300-000",
                     desc="Електромонтаж внутрішній (джгути, зрощення, NTC)", origin="початок виробу",
                     comps=[("wH01", I4), ("wH02", I4), ("wH03", I4), ("wH05", I4)]
                     + [(f"h{h}", I4) for h in PLUG] + [("sp58", I4), ("spgnd", I4), ("ntc", T_of("ntc"))])
ASM["outside"] = dict(folder=F["asm"], name="JKBH-400-000_Зовнішні_кабелі_й_датчики", pn="JKBH-400-000",
                      desc="Зовнішні кабелі й датчики", origin="початок виробу",
                      comps=[("cab1", I4), ("cab2", I4), ("cab3", I4), ("wEXT01", I4), ("wEXT02", I4), ("wEXT03", I4),
                             ("xt90", hits("LIB_XT90_pair_REFERENCE_RevI", 1)[0]), ("ts1", T_of("ts1")), ("cs1", T_of("cs1")),
                             ("sk1", T_of("sk1"))])
ASM["top"] = dict(folder="", name="JKBH-000-000_Підігрів_АКБ_JK_BMS", pn="JKBH-000-000", desc="Підігрів акумулятора з JK BMS",
                  origin="початок корпусу верхнього",
                  comps=[("case", I4), ("glass", T_of("glass")),
                         ("tft", hits("LIB_TFT_GMT020_02_7P_RevI_PinRow2p8", 1)[0])]
                  + placed_move("m2x5_7985", [f"P5{i}_31_TFT_M2x5_{i + 1}_RevI" for i in range(4)])
                  + [("keys_unit", tr([0, 0, 1.5]) @ T_cradle)]   # RevO raises the button group 1.5 mm (catalogue assembly_translation_mm)
                  + placed_move("pa2x6", ["P35_20_Button_screw_M2_1", "P36_20_Button_screw_M2_2"])
                  + [("relay", hits("LIB_Relay_FC65_5V_30A_Detailed_RevI", 1)[0])]
                  + placed_move("m3x6", [f"N_38_Relay_M3x6_{i}_RevO" for i in range(1, 5)])
                  + [("dcdc", hits("LIB_TPS54560_40x20_5V_RevI", 1)[0]),
                     ("xt60", hits("LIB_XT60E_M_RevI", 1)[0])]
                  + [("m25x6", T) for T in hits("LIB_Screw_M2p5_XT60_RevI", 2)]
                  + [("pg7", T) for T in hits("LIB_PG7_cable_gland_RevJ", 3)]
                  + [("fuseh", hits("LIB_KLS5-254-2_Holder_RevI", 1)[0]), ("fuse", hits("LIB_Hollyland_GT1-4602A_10A_5x20_RevI", 1)[0]),
                     ("board", tr(PCB0)), ("retainer", T_of("retainer"))]
                  + placed_move("m2x5_912", ["J_33_Upper_retainer_M2x5_3_RevJ", "J_33_Upper_retainer_M2x5_4_RevJ"])
                  + [("wiring", I4), ("outside", I4), ("cover", I4)]
                  + placed_move("m25x8", [f"N_37_Lower_cover_M2p5x8_{i}_RevO" for i in range(1, 7)]))
# order matters: an assembly is built after the assemblies it contains
ORDER = ["keys_unit", "board"] + [f"h{h}" for h in PLUG] + ["wiring", "outside", "top"]


def wpath(folder, name, ext):
    return f"{W}\\{NEW}\\" + (folder + "\\" if folder else "") + name + ext


def lpath(folder, name, ext):
    return LW / NEW / folder / (name + ext) if folder else LW / NEW / (name + ext)


def fmt(x):
    return ("%.6f" % x).rstrip("0").rstrip(".") if abs(x) > 1e-9 else "0"


if __name__ == "__main__":
    # folders and file copies (parts have no references, a copy is a valid part)
    for f in F.values():
        (LW / NEW / f).mkdir(parents=True, exist_ok=True)
    import sys
    COPY = "--copy" in sys.argv          # copying again would undo the SOLIDWORKS preparation of s02
    sys.argv = [a for a in sys.argv if a != "--copy"]
    for k, p in PARTS.items():
        if COPY and p["prep"][0] != "step":
            dst = lpath(p["folder"], p["name"], ".SLDPRT")
            shutil.copyfile(p["src"].replace("\\", "/"), dst)
    # s02: prepare parts
    L = ["mem"]
    for k, p in PARTS.items():
        dst = wpath(p["folder"], p["name"], ".SLDPRT")
        kind = p["prep"][0]
        if kind == "step":
            src = W + "\\" + str(Path(p["src"]).relative_to(LW)).replace("/", "\\")
            L.append(f"importstep\t{src}\t{dst}")
        elif kind in ("keep", "move"):
            o = p["prep"][1]
            L += [f"open\t{dst}"] + (["keepbody"] if kind == "keep" else []) + \
                 [f"movebody\t{fmt(-o[0])}\t{fmt(-o[1])}\t{fmt(-o[2])}", "savemodelinplace", "closemodel"]
        L.append(f"pn\t{dst}\t{p['pn']}\t{p['desc']}\t{p['mat']}\t")
    L.append("mem")
    (JOBS / "s02_parts.job").write_text("\n".join(L) + "\n", encoding="utf-8")
    # s03: assemblies
    L = ["mem"]
    only = sys.argv[1].split(",") if len(sys.argv) > 1 else ORDER
    for ak in [k for k in ORDER if k in only]:
        a = ASM[ak]
        L.append("newasm")
        for ck, T in a["comps"]:
            src = wpath(PARTS[ck]["folder"], PARTS[ck]["name"], ".SLDPRT") if ck in PARTS else wpath(ASM[ck]["folder"], ASM[ck]["name"], ".SLDASM")
            R = T[:3, :3].round(6).ravel()
            L.append("addt\t" + src + "\t" + "\t".join(fmt(x) for x in R) + "\t" + "\t".join(fmt(x) for x in T[:3, 3]))
        dst = wpath(a["folder"], a["name"], ".SLDASM")
        L += ["fixall", f"mprop\tDescription\t{a['desc']}", f"mprop\tPartNo\t{a['pn']}", f"altname\t{a['pn']}",
              f"savemodel\t{dst}"]
        if ak == "top":
            L.append(f"compboxes\t{KDT}\\verts\\top_boxes.txt")
        L.append("closeall")
    L.append("mem")
    (JOBS / "s03_asm.job").write_text("\n".join(L) + "\n", encoding="utf-8")
    # tree for README and the check
    tree = {k: dict(a, comps=[(c, T.round(5).tolist()) for c, T in a["comps"]]) for k, a in ASM.items()}
    json.dump(dict(parts=PARTS, asm=tree, order=ORDER, folders=F, new=NEW), open(HERE / "structure.json", "w"),
              ensure_ascii=False, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    print("parts", len(PARTS), "assemblies", len(ASM), "top components", len(ASM["top"]["comps"]))
