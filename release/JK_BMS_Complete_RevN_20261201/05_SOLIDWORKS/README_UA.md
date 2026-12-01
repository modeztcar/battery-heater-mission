# SOLIDWORKS RevN

- `STEP_Sources/` — усі 82 деталей останньої версії (корпус RevM, плата RevF, джгути RevN тощо) у монтажних координатах.
- `Parts/` — 56 SLDPRT з RevJ для деталей, геометрія яких не змінилась. Для решти (26) SLDPRT ще немає.
- `Native_models_catalogue_RevN.csv`, `solidworks_conversion_queue_RevN.json` — черга у форматі RevJ (name, source, native, expected_volume_mm3, expected_bounds_mm, expected_solids, assembly) для вашого конвеєра.
- `JK_BMS_RevN_build.bas` — макрос VBA (Tools → Macro → New, вставити модуль): імпортує кожен STEP без SLDPRT, зберігає SLDPRT, створює збірку `Assembly/JK_BMS_RevN.SLDASM` з усіма деталями в нулі й фіксує їх. Макрос не запускався — перевірте на Windows.
- Збірка RevJ (PackAndGo) прибрана: вона застаріла. Історія — релізи RevJ/RevM у репозиторії.
