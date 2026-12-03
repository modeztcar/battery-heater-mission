import json, sys
import register as r
S = "/mnt/c/Users/Admin/Documents/loko_3.0/bms_tester_heater/JK_BMS_Complete_RevO_20261201/05_SOLIDWORKS/STEP_Sources/"
PS = "/mnt/c/Users/Admin/Documents/loko_3.0/bms_tester_heater/JK_BMS_Complete_RevO_20261201/04_3D_Assembly_STEP/parts_STEP/"
JOBS = [  # library STEP, [placed STEPs]
 ("LIB_TFT_GMT020_02_7P_RevI_PinRow2p8", ["P05_05_TFT_GMT02002_58x28_RevI_RevI_PinRow2p8"]),
 ("LIB_Tact_Switch_Module_3bit_35x14_RevI", ["P07_07_Tact_3bit_35x14_RevI"]),
 ("LIB_Button_Cradle_RevD_RevI", ["P08_09_Button_cradle_RevD_RevI"]),
 ("LIB_PG7_cable_gland_RevJ", [PS + "11_PG7_1_Standard12p5_RevJ", PS + "11_PG7_2_Standard12p5_RevJ", PS + "11_PG7_3_Standard12p5_RevJ"]),
 ("LIB_KLS5-254-2_Holder_RevI", ["P16_13_KLS5-254-2_Holder_RevI"]),
 ("LIB_Hollyland_GT1-4602A_10A_5x20_RevI", ["P17_13a_Hollyland_Fuse_5x20_RevI"]),
 ("LIB_XT60E_M_RevI", ["P18_14_XT60E_M_Inside_RevI_RevI", "P19_14_XT60E_M_male_contacts_RevI_RevI"]),
 ("LIB_Screw_M2p5_XT60_RevI", ["P20_15_XT60_M2p5x6_24.75_RevI_RevI", "P21_15_XT60_M2p5x6_4.25_RevI_RevI"]),
 ("LIB_XT90_pair_REFERENCE_RevI", ["P22_16_XT90_pair_Detailed_RevH_RevI"]),
 ("LIB_DS18B20_Probe_6x50_REFERENCE_RevI", ["P42_23_TS1_DS18B20_probe_RevI"]),
 ("LIB_KLS5_KSD9700_60C_NC_RevI", ["P43_24_SK1_KSD9700_NC_external_RevI"]),
 ("LIB_KLS6_MF72_5D13_5ohm_5A_RevI", ["P44_25_RT1_MF72_5D13_5ohm_5A_RevI"]),
 ("LIB_C_0805_2012Metric_RevI", ["P47_28_CS1_100nF_near_probe_RevI"]),
 ("LIB_PinSocket_1x16_P2.54mm_Vertical_RevI", ["N_03a_Carrier_RevF_sockets_J1_J2"]),
 ("LIB_JST_XH_S2B-XH-A_1x02_P2.50mm_Horizontal", ["N_03b_Carrier_RevF_XH_J3_J7"]),
 ("LIB_JST_XH_S3B-XH-A_1x03_P2.50mm_Horizontal", ["N_03b_Carrier_RevF_XH_J3_J7"]),
 ("LIB_JST_XH_S4B-XH-A_1x04_P2.50mm_Horizontal", ["N_03b_Carrier_RevF_XH_J3_J7"]),
 ("LIB_JST_XH_S8B-XH-A_1x08_P2.50mm_Horizontal", ["N_03b_Carrier_RevF_XH_J3_J7"]),
 ("LIB_WeAct_ESP32_C5_A_RevI", ["N_04_WeAct_envelope_RevM"]),
 ("LIB_Relay_FC65_5V_30A_Detailed_RevI", ["N_10_Relay_FC65_RevO"]),
 ("LIB_TPS54560_40x20_5V_RevI", ["N_22_TPS54560_RevK"]),
 ("LIB_JST_XHP-02", ["N_21_J3_Mating_XHP_2_RevO"]),
 ("LIB_JST_XHP-08", ["N_21_J4_Mating_XHP_8_RevO"]),
 ("LIB_JST_XHP-03", ["N_21_J5_Mating_XHP_3_RevO", "N_21_J6_Mating_XHP_3_RevO"]),
 ("LIB_JST_XHP-04", ["N_21_J7_Mating_XHP_4_RevO"]),
 ("LIB_C_0805_2012Metric_RevI", ["N_03_Carrier_RevF"]),
 ("LIB_R_0805_2012Metric_RevI", ["N_03_Carrier_RevF"]),
 ("LIB_D_SMA_RevI", ["N_03_Carrier_RevF"]),
 # same part used several times: first instance as the reference
 ("P50_31_TFT_M2x5_1_RevI_RevI", ["P50_31_TFT_M2x5_1_RevI_RevI", "P51_31_TFT_M2x5_2_RevI_RevI", "P52_31_TFT_M2x5_3_RevI_RevI", "P53_31_TFT_M2x5_4_RevI_RevI"]),
 ("P35_20_Button_screw_M2_1_RevI", ["P35_20_Button_screw_M2_1_RevI", "P36_20_Button_screw_M2_2_RevI"]),
 ("J_33_Upper_retainer_M2x5_3_RevJ_RevJ_FinalFit", ["J_33_Upper_retainer_M2x5_3_RevJ_RevJ_FinalFit", "J_33_Upper_retainer_M2x5_4_RevJ_RevJ_FinalFit"]),
 ("N_37_Lower_cover_M2p5x8_1_RevO", [f"N_37_Lower_cover_M2p5x8_{i}_RevO" for i in range(1, 7)]),
 ("N_38_Relay_M3x6_1_RevO", [f"N_38_Relay_M3x6_{i}_RevO" for i in range(1, 5)]),
]
p = lambda n: (n if n.startswith("/") else S + n) + ".step"
res = []
for lib, placed in JOBS:
    hits = r.find_all(p(lib), [p(x) for x in placed])
    print(f"{lib[:45]:45s} -> {len(hits)} hit(s)", [h['centre'] for h in hits][:8], flush=True)
    res.append(dict(lib=lib, placed=placed, hits=hits))
json.dump(res, open("placements.json", "w"), indent=1)
