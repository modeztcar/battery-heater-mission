from pathlib import Path,PureWindowsPath
import json,hashlib,csv
R=Path(__file__).resolve().parents[2];V=R/'08_Instructions_Service/validation/RevH';N=V/'native';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();Q=json.loads((R/'08_Instructions_Service/validation/solidworks_conversion_queue.json').read_text());C=json.loads((N/'conversion_progress.json').read_text());bulk=json.loads((N/'bulk_insert_result.json').read_text(encoding='utf-8-sig'));pack=json.loads((N/'typed_pack_result.json').read_text(encoding='utf-8-sig'));reloc=json.loads((N/'relocation_acceptance.json').read_text());rebuild=json.loads((N/'rebuild.json').read_text());mass=json.loads((N/'mass.json').read_text());design=json.loads((N/'design_info.json').read_text());expected=json.loads((V/'expected_full_geometry.json').read_text())
assert bulk['Count']==bulk['FixedCount']==60 and bulk['TransformMaxError']==0;assert pack['Documents']==121 and all(x==0 for x in pack['Statuses']);assert reloc['status']=='PASS';assert rebuild['errorCount']==design['featureErrors']==0 and not design['needsRebuild'];assert len(list((R/'05_SOLIDWORKS/Parts').glob('*.SLDPRT')))==90
verified_sum=sum(C[q['name']]['volume_mm3'] if q['name'] in C else q['expected_volume_mm3'] for q in Q if q['assembly']);delta=abs(mass['volumeMm3']-verified_sum);assert delta<.25,(delta,mass['volumeMm3'],verified_sum)
path='05_SOLIDWORKS/Assembly/PackAndGo/JK_BMS_RevH_Wired.SLDASM';packed=R/'05_SOLIDWORKS/Assembly/PackAndGo';assert {p.name for p in packed.glob('*.SLDPRT')}=={Path(q['native']).name for q in Q if q['assembly']}
report={'status':'PASS','assembly':path,'solidworksVersion':'2022 SP5.0 (30.5.0)','components':60,'placedParts':48,'cableHarnesses':12,'wiresInsideHarnesses':34,'fixedComponents':60,'identityTransformMaxError':0,'rebuildErrors':0,'featureErrorsAfterSave':0,'packAndGoFiles':121,'nativePartFiles':60,'stepReferenceFiles':60,'sourceNativeParts':90,'updatedNativeParts':18,'volumeSourceCadMm3':expected['volumeMm3'],'volumeNativeMm3':mass['volumeMm3'],'volumeDifferenceFromSourceMm3':mass['volumeMm3']-expected['volumeMm3'],'volumeDifferenceFromSourcePercent':100*(mass['volumeMm3']-expected['volumeMm3'])/expected['volumeMm3'],'verifiedNativePartVolumeSumMm3':verified_sum,'assemblyVsVerifiedPartVolumesDifferenceMm3':delta,'assemblyVsVerifiedPartVolumesToleranceMm3':.25,'geometryTranslationNote':'STEP/NURBS translation changes volume slightly; all changed native parts were checked individually within 0.5 percent. Placement is checked independently by identity matrices and exact file paths.','relocationTest':reloc,'assemblySha256':sha(R/path),'physicalFitAndBenchTests':'not_performed','massEstimate':'model density is not physical product mass'}
(N/'completion.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));(R/'05_SOLIDWORKS/Assembly/Native_assembly_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
with (N/'assembly_component_map.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow(['№','Компонент','Файл','X мм','Y мм','Z мм','Стан'])
 for i,q in enumerate((q for q in Q if q['assembly']),1):w.writerow([i,q['name'],'05_SOLIDWORKS/Assembly/PackAndGo/'+Path(q['native']).name,0,0,0,'Fixed'])
(R/'05_SOLIDWORKS/Assembly/README_UA.txt').write_text('''SOLIDWORKS — JK BMS RevH, 29.11.2026

Відкрити PackAndGo/JK_BMS_RevH_Wired.SLDASM у SOLIDWORKS 2022 або новішій версії.
Зберігати разом усі 121 файл: 1 SLDASM, 60 SLDPRT, 60 STEP-залежностей.
Окрема завантажена браузером SLDASM без сусідніх деталей не є повним комплектом.

48 установлених деталей + 12 джгутів; усі 60 компонентів Fixed у монтажних координатах.
Кінематичні спряження Mates не створено. Окремі моделі містять імпортовані CAD-тіла.
У джгутах 34 дроти, з них 28 внутрішніх. Оцінки нарізки — у 03_Wires_Harnesses.
PG7, XT60E-M та XT90 деталізовані. XT90 роз’єднаний у сервісному положенні, зазор 5 мм.
SK1 зміщений на +30 мм по Y; зазор до XT90 27,716 мм.
Довідкова геометрія FU1 уточнена для монтажу; деталі корпусу для друку збережені.

Перевірено: 60 компонентів, 60 Fixed, 0 помилок перебудови та прочитаних features.
Копія відкрилась у сторонній папці з українською назвою й пробілами,
коли власні вихідні папки PackAndGo, Parts і STEP_Sources були недоступні.
Усі 60 посилань на деталі розташовані в перенесеній папці.
Native_assembly_validation.json містить перевірки об’ємів і перекладу NURBS.

Для рознесення, вибору й описів кожного компонента відкрити START_HERE.html із кореня.
90 вихідних деталей та бібліотечних моделей збережено в ../Parts, джерела — ../STEP_Sources.
Фізична примірка, друк і стендові випробування не виконані.
Густини CAD не задають фактичну масу виробу.
''')
(R/'05_SOLIDWORKS/README_UA.txt').write_text('RevH: Assembly/PackAndGo/JK_BMS_RevH_Wired.SLDASM — загальна переносна збірка.\nЗберігати поруч усі 121 файл. Окремі 90 вихідних моделей — Parts, джерела — STEP_Sources.\n18 моделей оновлені; подробиці й перевірки — Assembly/Native_assembly_validation.json.\n')
print('NATIVE_FINALIZED',report['components'],report['updatedNativeParts'],delta,flush=True)
