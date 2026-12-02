' JK BMS RevO: STEP -> SLDPRT for parts without native files, then a fixed-in-place assembly.
' Put this macro in the 05_SOLIDWORKS folder. Not run by the author - check on your SOLIDWORKS version.
Option Explicit
Dim swApp As Object

Sub main()
    Set swApp = Application.SldWorks
    Dim base As String: base = swApp.GetCurrentMacroPathFolder() & "\"
    Dim q(96) As String
    q(0) = "P05_05_TFT_GMT02002_58x28_RevI_RevI_PinRow2p8|1"
    q(1) = "P06_06_TFT_active_area_RevI_RevI|1"
    q(2) = "P07_07_Tact_3bit_35x14_RevI|1"
    q(3) = "P08_09_Button_cradle_RevD_RevI|1"
    q(4) = "P10_11_PG7_1_D12_reference_RevI_RevJ|1"
    q(5) = "P11_11_PG7_2_D12_reference_RevI_RevJ|1"
    q(6) = "P12_11_PG7_3_D12_reference_RevI_RevJ|1"
    q(7) = "P13_12_Cable_1_D5_RevI|1"
    q(8) = "P14_12_Cable_2_D5_RevI|1"
    q(9) = "P15_12_Cable_3_D5_RevI|1"
    q(10) = "P16_13_KLS5-254-2_Holder_RevI|1"
    q(11) = "P17_13a_Hollyland_Fuse_5x20_RevI|1"
    q(12) = "P18_14_XT60E_M_Inside_RevI_RevI|1"
    q(13) = "P19_14_XT60E_M_male_contacts_RevI_RevI|1"
    q(14) = "P20_15_XT60_M2p5x6_24.75_RevI_RevI|1"
    q(15) = "P21_15_XT60_M2p5x6_4.25_RevI_RevI|1"
    q(16) = "P22_16_XT90_pair_Detailed_RevH_RevI|1"
    q(17) = "P35_20_Button_screw_M2_1_RevI|1"
    q(18) = "P36_20_Button_screw_M2_2_RevI|1"
    q(19) = "P42_23_TS1_DS18B20_probe_RevI|1"
    q(20) = "P43_24_SK1_KSD9700_NC_external_RevI|1"
    q(21) = "P44_25_RT1_MF72_5D13_5ohm_5A_RevI|1"
    q(22) = "P45_26_SP58_heatshrink_reference_RevI|1"
    q(23) = "P46_27_SPGND_heatshrink_reference_RevI|1"
    q(24) = "P47_28_CS1_100nF_near_probe_RevI|1"
    q(25) = "LIB_Button_Cradle_RevD_RevI|0"
    q(26) = "LIB_C_0805_2012Metric_RevI|0"
    q(27) = "LIB_DS18B20_Probe_6x50_REFERENCE_RevI|0"
    q(28) = "LIB_D_SMA_RevI|0"
    q(29) = "LIB_Hollyland_GT1-4602A_10A_5x20_RevI|0"
    q(30) = "LIB_KLS5-254-2_Holder_RevI|0"
    q(31) = "LIB_KLS5_KSD9700_60C_NC_RevI|0"
    q(32) = "LIB_KLS6_MF72_5D13_5ohm_5A_RevI|0"
    q(33) = "LIB_PG7_cable_gland_RevJ|0"
    q(34) = "LIB_PinSocket_1x16_P2.54mm_Vertical_RevI|0"
    q(35) = "LIB_R_0805_2012Metric_RevI|0"
    q(36) = "LIB_Relay_FC65_5V_30A_Detailed_RevI|0"
    q(37) = "LIB_Screw_M2p5_XT60_RevI|0"
    q(38) = "LIB_TFT_GMT020_02_7P_RevI_PinRow2p8|0"
    q(39) = "LIB_TPS54560_40x20_5V_RevI|0"
    q(40) = "LIB_Tact_Switch_Module_3bit_35x14_RevI|0"
    q(41) = "LIB_WeAct_ESP32_C5_A_RevI|0"
    q(42) = "LIB_XT60E_M_RevI|0"
    q(43) = "LIB_XT90_pair_REFERENCE_RevI|0"
    q(44) = "WIRE_EXT01_PROBE_RevI|1"
    q(45) = "WIRE_EXT02_THERMAL_RevI|1"
    q(46) = "WIRE_EXT03_HEATER_RETURN_RevI|1"
    q(47) = "P49_30_Protective_glass_52x36x2_RevI_RevI|1"
    q(48) = "P50_31_TFT_M2x5_1_RevI_RevI|1"
    q(49) = "P51_31_TFT_M2x5_2_RevI_RevI|1"
    q(50) = "P52_31_TFT_M2x5_3_RevI_RevI|1"
    q(51) = "P53_31_TFT_M2x5_4_RevI_RevI|1"
    q(52) = "LIB_Glass_spacer_52x36x1_RevI_RevI|0"
    q(53) = "J_33_Upper_retainer_M2x5_3_RevJ_RevJ_FinalFit|1"
    q(54) = "J_33_Upper_retainer_M2x5_4_RevJ_RevJ_FinalFit|1"
    q(55) = "LIB_Cable_tie_100x2p5_REFERENCE_RevJ_RevJ_FinalFit|0"
    q(56) = "N_01_Upper_case_RevO|1"
    q(57) = "N_02_Lower_cover_RevO|1"
    q(58) = "N_03_Carrier_RevF|1"
    q(59) = "N_03a_Carrier_RevF_sockets_J1_J2|1"
    q(60) = "N_03b_Carrier_RevF_XH_J3_J7|1"
    q(61) = "N_04_WeAct_envelope_RevM|1"
    q(62) = "N_10_Relay_FC65_RevO|1"
    q(63) = "N_22_TPS54560_RevK|1"
    q(64) = "N_32_ESP32_retainer_RevM|1"
    q(65) = "N_37_Lower_cover_M2p5x8_1_RevO|1"
    q(66) = "N_37_Lower_cover_M2p5x8_2_RevO|1"
    q(67) = "N_37_Lower_cover_M2p5x8_3_RevO|1"
    q(68) = "N_37_Lower_cover_M2p5x8_4_RevO|1"
    q(69) = "N_37_Lower_cover_M2p5x8_5_RevO|1"
    q(70) = "N_37_Lower_cover_M2p5x8_6_RevO|1"
    q(71) = "N_38_Relay_M3x6_1_RevO|1"
    q(72) = "N_38_Relay_M3x6_2_RevO|1"
    q(73) = "N_38_Relay_M3x6_3_RevO|1"
    q(74) = "N_38_Relay_M3x6_4_RevO|1"
    q(75) = "WIRE_H01_POWER_IN_RevO|1"
    q(76) = "WIRE_H02_58V_BRANCH_RevO|1"
    q(77) = "WIRE_H03_DCDC_INPUT_RevO|1"
    q(78) = "WIRE_H04_5V_CARRIER_RevO|1"
    q(79) = "WIRE_H05_HEATER_OUT_RevO|1"
    q(80) = "WIRE_H06_TFT_RevO|1"
    q(81) = "WIRE_H07_SENSOR_RevO|1"
    q(82) = "WIRE_H08_KEYS_RevO|1"
    q(83) = "WIRE_H09_RELAY_CTRL_RevO|1"
    q(84) = "LIB_JST_XH_S2B-XH-A_1x02_P2.50mm_Horizontal|0"
    q(85) = "LIB_JST_XH_S3B-XH-A_1x03_P2.50mm_Horizontal|0"
    q(86) = "LIB_JST_XH_S4B-XH-A_1x04_P2.50mm_Horizontal|0"
    q(87) = "LIB_JST_XH_S8B-XH-A_1x08_P2.50mm_Horizontal|0"
    q(88) = "N_21_J3_Mating_XHP_2_RevO|1"
    q(89) = "N_21_J4_Mating_XHP_8_RevO|1"
    q(90) = "N_21_J5_Mating_XHP_3_RevO|1"
    q(91) = "N_21_J6_Mating_XHP_3_RevO|1"
    q(92) = "N_21_J7_Mating_XHP_4_RevO|1"
    q(93) = "LIB_JST_XHP-02|0"
    q(94) = "LIB_JST_XHP-03|0"
    q(95) = "LIB_JST_XHP-04|0"
    q(96) = "LIB_JST_XHP-08|0"
    Dim i As Integer, parts() As String, nm As String, errs As Long, warns As Long
    Dim doc As Object, imp As Object
    For i = 0 To UBound(q)
        parts = Split(q(i), "|"): nm = parts(0)
        If Dir(base & "Parts\" & nm & ".SLDPRT") = "" Then
            Set imp = swApp.GetImportFileData(base & "STEP_Sources\" & nm & ".step")
            Set doc = swApp.LoadFile4(base & "STEP_Sources\" & nm & ".step", "r", imp, errs)
            If Not doc Is Nothing Then
                doc.Extension.SaveAs base & "Parts\" & nm & ".SLDPRT", 0, 1, Nothing, errs, warns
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
            p = base & "Parts\" & parts(0) & ".SLDPRT"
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
    asm.Extension.SaveAs base & "Assembly\JK_BMS_RevO.SLDASM", 0, 1, Nothing, errs, warns
End Sub

Sub MkDir_Safe(p As String)
    If Dir(p, vbDirectory) = "" Then MkDir p
End Sub
