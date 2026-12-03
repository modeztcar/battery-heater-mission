import json, numpy as np, register as r
V = "/mnt/c/Users/Admin/AppData/Local/Temp/kd_swx/verts/"
S = "/mnt/c/Users/Admin/Documents/loko_3.0/bms_tester_heater/JK_BMS_Complete_RevO_20261201/05_SOLIDWORKS/STEP_Sources/"
def sw(n): return np.unique(np.round(np.loadtxt(V + n + ".txt")[:, 1:], 4), axis=0)
def st(n): return r.vertices(S + n + ".step")
JOBS = [
 ("LIB_PG7_cable_gland_RevJ", sw("LIB_PG7_cable_gland_RevJ"), ["P10_11_PG7_1_Standard12p5_RevJ", "P11_11_PG7_2_Standard12p5_RevJ", "P12_11_PG7_3_Standard12p5_RevJ"]),
 ("LIB_XT60E_M_RevI", sw("LIB_XT60E_M_RevI"), ["P18_14_XT60E_M_Inside_RevI_RevI", "P19_14_XT60E_M_male_contacts_RevI_RevI"]),
 ("LIB_XT90_pair_REFERENCE_RevI", sw("LIB_XT90_pair_REFERENCE_RevI"), ["P22_16_XT90_pair_Detailed_RevH"]),
 ("LIB_PinSocket_1x16_P2.54mm_Vertical_RevI", st("LIB_PinSocket_1x16_P2.54mm_Vertical_RevI"), ["N_03a_Carrier_RevF_sockets_J1_J2"]),
 ("LIB_JST_XH_S2B-XH-A_1x02_P2.50mm_Horizontal", st("LIB_JST_XH_S2B-XH-A_1x02_P2.50mm_Horizontal"), ["N_03b_Carrier_RevF_XH_J3_J7"]),
 ("LIB_JST_XH_S3B-XH-A_1x03_P2.50mm_Horizontal", st("LIB_JST_XH_S3B-XH-A_1x03_P2.50mm_Horizontal"), ["N_03b_Carrier_RevF_XH_J3_J7"]),
 ("LIB_JST_XH_S4B-XH-A_1x04_P2.50mm_Horizontal", st("LIB_JST_XH_S4B-XH-A_1x04_P2.50mm_Horizontal"), ["N_03b_Carrier_RevF_XH_J3_J7"]),
 ("LIB_JST_XH_S8B-XH-A_1x08_P2.50mm_Horizontal", st("LIB_JST_XH_S8B-XH-A_1x08_P2.50mm_Horizontal"), ["N_03b_Carrier_RevF_XH_J3_J7"]),
 ("LIB_C_0805_2012Metric_RevI", st("LIB_C_0805_2012Metric_RevI"), ["N_03_Carrier_RevF"]),
 ("LIB_R_0805_2012Metric_RevI", st("LIB_R_0805_2012Metric_RevI"), ["N_03_Carrier_RevF"]),
 ("LIB_D_SMA_RevI", st("LIB_D_SMA_RevI"), ["N_03_Carrier_RevF"]),
]
res = []
for lib, L, placed in JOBS:
    P = np.vstack([sw(p) for p in placed])
    hits = r.find_all(None, None, L=L, P=P)
    print(f"{lib[:45]:45s} {len(L):5d}v -> {len(hits)} hit(s)", [h['centre'] for h in hits], flush=True)
    res.append(dict(lib=lib, placed=placed, hits=hits))
json.dump(res, open("placements2.json", "w"), indent=1)
