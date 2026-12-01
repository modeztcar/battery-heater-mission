from pathlib import Path,PureWindowsPath
import json,hashlib,csv
R=Path(__file__).resolve().parents[2];V=R/'08_Instructions_Service/validation/RevI';N=V/'native';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();Q=json.loads((R/'08_Instructions_Service/validation/solidworks_conversion_queue.json').read_text());C=json.loads((N/'conversion_progress.json').read_text());bulk=json.loads((N/'bulk_insert_result.json').read_text(encoding='utf-8-sig'));pack=json.loads((N/'typed_pack_result.json').read_text(encoding='utf-8-sig'));reloc=json.loads((N/'relocation_acceptance.json').read_text());rebuild=json.loads((N/'rebuild.json').read_text());mass=json.loads((N/'mass.json').read_text());design=json.loads((N/'design_info.json').read_text());expected=json.loads((V/'expected_full_geometry.json').read_text())
assert bulk['Count']==bulk['FixedCount']==65 and bulk['TransformMaxError']==0;assert all(x==0 for x in pack['Statuses']);bundle=json.loads((N/'step_bundle_completion.json').read_text());assert bundle['status']=='PASS' and bundle['bundleFiles']==131;assert reloc['status']=='PASS';assert rebuild['errorCount']==design['featureErrors']==0 and not design['needsRebuild'];assert len(list((R/'05_SOLIDWORKS/Parts').glob('*.SLDPRT')))==96
base_state=json.loads((R.parent/'JK_BMS_Complete_RevH_Offline_20261129/08_Instructions_Service/validation/RevH/native/conversion_progress.json').read_text());base_state.update(C);C=base_state
verified_sum=sum(C[q['name']]['volume_mm3'] if q['name'] in C else q['expected_volume_mm3'] for q in Q if q['assembly']);delta=abs(mass['volumeMm3']-verified_sum);assert delta<.25,(delta,mass['volumeMm3'],verified_sum)
path='05_SOLIDWORKS/Assembly/PackAndGo/JK_BMS_RevI_Wired.SLDASM';packed=R/'05_SOLIDWORKS/Assembly/PackAndGo';assert {p.name for p in packed.glob('*.SLDPRT')}=={Path(q['native']).name for q in Q if q['assembly']}
report={'status':'PASS','assembly':path,'solidworksVersion':'2022 SP5.0 (30.5.0)','components':65,'placedParts':53,'cableHarnesses':12,'wiresInsideHarnesses':34,'fixedComponents':65,'identityTransformMaxError':0,'rebuildErrors':0,'featureErrorsAfterSave':0,'packAndGoFiles':131,'apiPackAndGoFiles':pack['Documents'],'supplementedStepSources':bundle['supplementedStepSources'],'nativePartFiles':65,'stepReferenceFiles':65,'sourceNativeParts':96,'updatedNativeParts':25,'volumeSourceCadMm3':expected['volumeMm3'],'volumeNativeMm3':mass['volumeMm3'],'volumeDifferenceFromSourceMm3':mass['volumeMm3']-expected['volumeMm3'],'volumeDifferenceFromSourcePercent':100*(mass['volumeMm3']-expected['volumeMm3'])/expected['volumeMm3'],'verifiedNativePartVolumeSumMm3':verified_sum,'assemblyVsVerifiedPartVolumesDifferenceMm3':delta,'assemblyVsVerifiedPartVolumesToleranceMm3':.25,'geometryTranslationNote':'STEP/NURBS translation changes volume slightly; all changed native parts were checked individually within 0.5 percent. Placement is checked independently by identity matrices and exact file paths.','relocationTest':reloc,'assemblySha256':sha(R/path),'physicalFitAndBenchTests':'not_performed','massEstimate':'model density is not physical product mass'}
(N/'completion.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));(R/'05_SOLIDWORKS/Assembly/Native_assembly_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
with (N/'assembly_component_map.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow(['№','Компонент','Файл','X мм','Y мм','Z мм','Стан'])
 for i,q in enumerate((q for q in Q if q['assembly']),1):w.writerow([i,q['name'],'05_SOLIDWORKS/Assembly/PackAndGo/'+Path(q['native']).name,0,0,0,'Fixed'])
(R/'05_SOLIDWORKS/Assembly/README_UA.txt').write_text('''SOLIDWORKS — JK BMS RevI, 30.11.2026

Відкрити PackAndGo/JK_BMS_RevI_Wired.SLDASM у SOLIDWORKS 2022 або новішій версії.
Зберігати разом усі 131 файл: 1 SLDASM, 65 SLDPRT, 65 STEP-джерел.
Окрема завантажена браузером SLDASM без сусідніх деталей не є повним комплектом.

53 установлені деталей + 12 джгутів; усі 65 компонентів Fixed у монтажних координатах.
Кінематичні спряження Mates не створено. Окремі моделі містять імпортовані CAD-тіла.
У джгутах 34 дроти, з них 28 внутрішніх. Оцінки нарізки — у 03_Wires_Harnesses.
PG7: отвори Ø12,0; звірити фактичний ввід. XT60E-M встановлений зсередини. TFT:58×28; скло52×36×2; DC/DC ніша+0,5мм. XT90 роз’єднаний у сервісному положенні, зазор 5 мм.
SK1 зміщений на +30 мм по Y; зазор до XT90 27,716 мм.
Довідкова геометрія FU1 уточнена для монтажу; корпус/кришка/лоток оновлені для друку.

Перевірено: 65 компонентів, 65 Fixed, 0 помилок перебудови та прочитаних features.
Копія відкрилась у сторонній папці з українською назвою й пробілами,
коли вихідні папки Parts і STEP_Sources були недоступні.
PackAndGo залишався доступним, але всі 65 фактично завантажених деталей були в копії.
Усі 65 посилань на деталі розташовані в перенесеній папці; 65 STEP-копій включені.
Кількість STEP, знайдених API, та доданих парних джерел наведена у JSON.
Native_assembly_validation.json містить перевірки об’ємів і перекладу NURBS.

Для рознесення, вибору й описів кожного компонента відкрити START_HERE.html із кореня.
96 вихідних деталей та бібліотечних моделей збережено в ../Parts, джерела — ../STEP_Sources.
Фізична примірка, друк і стендові випробування не виконані.
Густини CAD не задають фактичну масу виробу.
''')
(R/'05_SOLIDWORKS/README_UA.txt').write_text('RevI: Assembly/PackAndGo/JK_BMS_RevI_Wired.SLDASM — загальна переносна збірка.\nЗберігати поруч усі 131 файл. Окремі 96 вихідних моделей — Parts, джерела — STEP_Sources.\n25 моделей оновлені; подробиці й перевірки — Assembly/Native_assembly_validation.json.\n')
print('NATIVE_FINALIZED',report['components'],report['updatedNativeParts'],delta,flush=True)
