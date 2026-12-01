"""Add the verified native assembly to the existing RevG offline package."""
from pathlib import Path
import json,hashlib,csv
R=Path(__file__).resolve().parents[2]
V=R/'08_Instructions_Service/validation/Native_Assembly_RevG'
NATIVE='05_SOLIDWORKS/Assembly/PackAndGo/JK_BMS_RevG_Wired.SLDASM'
packed=R/'05_SOLIDWORKS/Assembly/PackAndGo'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
bulk=json.loads((V/'bulk_insert_result.json').read_text(encoding='utf-8-sig'))
rebuild=json.loads((V/'bulk_60_rebuild.json').read_text())
bom=json.loads((V/'bulk_60_bom.json').read_text())
pack=json.loads((V/'typed_pack_result.json').read_text(encoding='utf-8-sig'))
reloc=json.loads((V/'relocation_acceptance.json').read_text())
expected=json.loads((V/'expected_full_geometry.json').read_text())
mass=json.loads((V/'bulk_60_mass_properties.json').read_text())
assert bulk['Count']==bulk['FixedCount']==60 and bulk['TransformMaxError']==0
assert rebuild['errorCount']==0 and not rebuild['unreadableFeatures']
assert bom['rowCount']==60 and sum(x['quantity'] for x in bom['rows'])==60
assert pack['Documents']==121 and all(s==0 for s in pack['Statuses'])
assert reloc['status']=='PASS' and reloc['allNativePartPathsInsideRelocatedFolder']
assert (R/NATIVE).is_file() and len(list(packed.iterdir()))==121
assert len(list(packed.glob('*.SLDPRT')))==60 and len(list(packed.glob('*.step')))==60
delta=abs(mass['volumeMm3']-expected['volumeMm3']);assert delta<.2
report={'status':'PASS','assembly':NATIVE,'solidworksVersion':'2022 SP5.0 (30.5.0)','components':60,'placedParts':48,'cableHarnesses':12,'wiresInsideHarnesses':34,'fixedComponents':60,'identityTransformMaxError':0,'rebuildErrors':0,'bomRows':60,'packAndGoFiles':121,'nativePartFiles':60,'stepReferenceFiles':60,'packAndGoStatusesAllZero':True,'volumeExpectedMm3':expected['volumeMm3'],'volumeNativeMm3':mass['volumeMm3'],'volumeDifferenceMm3':delta,'volumeDifferencePercent':100*delta/expected['volumeMm3'],'relocationTest':reloc,'assemblyBytes':(R/NATIVE).stat().st_size,'assemblySha256':sha(R/NATIVE),'physicalFitAndBenchTests':'not_performed','massEstimate':'model_density_is_not_physical_product_mass'}
(V/'completion.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
(R/'05_SOLIDWORKS/Assembly/Native_assembly_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
instructions='''SOLIDWORKS — загальна збірка JK BMS RevG, завершена 27.11.2026

Відкрити: PackAndGo/JK_BMS_RevG_Wired.SLDASM
Створено й перевірено в SOLIDWORKS 2022 SP5.0.

Зберігати разом усю папку PackAndGo: 121 файл.
Це 1 SLDASM, 60 SLDPRT і 60 STEP-джерел зовнішніх посилань імпортованих моделей.
Збірку відкривати безпосередньо з розпакованої папки у SOLIDWORKS (File → Open).
Якщо браузер завантажив окрему SLDASM, відкрийте оригінал у папці PackAndGo:
поруч із ним мають бути всі залежні моделі.

Склад: 48 встановлених деталей + 12 кабельних збірок.
У джгутах 34 дроти, з них 28 внутрішніх. Довжини внутрішніх дротів є у назвах
файлів джгутів і в папці 03_Wires_Harnesses.
HTML показує 97 елементів, бо окремо виділяє 34 дроти й 15 компонентів PCB.

Усі 60 компонентів зафіксовані (Fixed) у вихідних монтажних координатах.
Кінематичних спряжень Mates не створено. Деталі містять імпортовані CAD-тіла.
Для огляду всього виробу натисніть F; корпус можна приховати через дерево збірки.
Рознесений огляд із вибором кожного елемента доступний у ../../START_HERE.html
(від кореня проєкту — START_HERE.html).

Перевірено: 60/60 компонентів, 60 Fixed, похибка матриць розміщення 0,
перебудова без помилок, усі 121 статус Pack and Go — успішні.
Перенесена копія відкрилась у папці з українською назвою та пробілами,
коли вихідна папка PackAndGo була недоступна; усі деталі завантажились локально.
Повний звіт: Native_assembly_validation.json.

90 вихідних окремих SLDPRT і бібліотечних моделей залишені в ../Parts.
Копії 60 деталей у PackAndGo — залежності збірки, не додаткові позиції закупівлі.
Фізична примірка, пробний друк і стендові випробування не виконані.
Густини моделей не задають фактичну масу виробу.
'''
(R/'05_SOLIDWORKS/Assembly/README_UA.txt').write_text(instructions)
(R/'05_SOLIDWORKS/README_UA.txt').write_text('''SOLIDWORKS RevG: загальна збірка завершена.
Відкрити Assembly/PackAndGo/JK_BMS_RevG_Wired.SLDASM.
Зберігати поруч усі 121 файл папки PackAndGo.
Вихідні 90 окремих моделей збережені в Parts; STEP-джерела — STEP_Sources.
Інструкції та результати перевірки — Assembly/README_UA.txt.
''')
(V/'STATUS_UA.txt').write_text('ЗАВЕРШЕНО: 60 із 60 компонентів; 60 Fixed; 0 помилок перебудови.\nЗбірка й усі залежності включені в 05_SOLIDWORKS/Assembly/PackAndGo.\nДіагностичні журнали попередніх невдалих спроб є історією; актуальний результат — completion.json.\n')
queue=json.loads((R/'08_Instructions_Service/validation/solidworks_conversion_queue.json').read_text())
items=[q for q in queue if q['assembly']]
state=json.loads((V/'progress.json').read_text());state.update({'status':'complete','inserted':[q['name'] for q in items],'saved':NATIVE,'method':'AddComponents3 + PackAndGo','finalComponents':60});(V/'progress.json').write_text(json.dumps(state,ensure_ascii=False,indent=2))
with (V/'assembly_component_map.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow(['№','Компонент','Нативний файл у збірці','X мм','Y мм','Z мм','Стан'])
 for n,q in enumerate(items,1):w.writerow([n,q['name'],'05_SOLIDWORKS/Assembly/PackAndGo/'+Path(q['native']).name,0,0,0,'Fixed / перевірено'])

# Keep the release documentation generator consistent with the delivered version.
p=R/'scripts/revg/release_docs.py';s=p.read_text()
s=s.replace('90 окремих SLDPRT; загальна SLDASM не включена за рішенням власника.','90 вихідних SLDPRT і завершена загальна SLDASM у Assembly/PackAndGo.')
s=s.replace('Загальної SLDASM немає за попередньою вказівкою власника.','Загальна SLDASM завершена: 05_SOLIDWORKS/Assembly/PackAndGo/JK_BMS_RevG_Wired.SLDASM.')
s=s.replace('90 окремих SLDPRT, повна STEP-збірка та друковані STL включені.','90 вихідних SLDPRT, переносна збірка на 60 компонентів, повна STEP і друковані STL включені.')
s=s.replace('Незавершені звіти спроби SLDASM у validation є лише діагностикою, не готовою збіркою.','Актуальний звіт завершення: validation/Native_Assembly_RevG/completion.json. Попередні невдалі спроби є історією.')
s=s.replace('RevG: інтерактивний START_HERE.html, 97 вибірних елементів, 3D та документи офлайн.','RevG + Native: завершена SLDASM на 60 компонентів, переносний PackAndGo на 121 файл.\nІнтерактивний START_HERE.html: 97 вибірних елементів, 3D та документи офлайн.')
p.write_text(s)

p=R/'scripts/revg/viewer.html';s=p.read_text()
s=s.replace("function quickDocuments(){return [", "function quickDocuments(){return [{path:'"+NATIVE+"',label:'Збірка SOLIDWORKS / SLDASM'},") if NATIVE not in s else s
s=s.replace("['step','stp','sldprt','stl']","['step','stp','sldprt','sldasm','stl']")
s=s.replace('Поточна версія зберігає рішення про відсутність загальної SLDASM.','Загальна SLDASM включена в 05_SOLIDWORKS/Assembly/PackAndGo. Відкривайте її у SOLIDWORKS безпосередньо з розпакованої папки; зберігайте поруч усі 121 файл залежностей.')
p.write_text(s)

p=R/'scripts/revg/build_viewer_data.py';s=p.read_text()
marker="data['archiveRoot']=R.name;data['archiveFile']=R.name+'.zip'"
block="""native_path='"""+NATIVE+"""'
if (R/native_path).is_file():
 data['nativeAssembly']={'path':native_path,'components':60,'fixed':60,'packFiles':121}
 data['notes'][2]='Загальна нативна SLDASM на 60 компонентів та повний PackAndGo включені; 90 вихідних SLDPRT збережені.'
 for item in items:
  adddoc(item['documents'],native_path,'Загальна збірка SOLIDWORKS (відкрити з папки PackAndGo)','model')
  adddoc(item['documents'],'05_SOLIDWORKS/Assembly/README_UA.txt','Як відкрити нативну збірку')
"""
if "data['nativeAssembly']" not in s:s=s.replace(marker,block+marker)
p.write_text(s)

# Update the existing mesh dataset without repeating tessellation.
p=R/'00_Viewer/viewer_data.json';data=json.loads(p.read_text())
data['nativeAssembly']={'path':NATIVE,'components':60,'fixed':60,'packFiles':121}
data['notes'][2]='Загальна нативна SLDASM на 60 компонентів та повний PackAndGo включені; 90 вихідних SLDPRT збережені.'
for item in data['items']:
 for path,label,kind in [(NATIVE,'Загальна збірка SOLIDWORKS (відкрити з папки PackAndGo)','model'),('05_SOLIDWORKS/Assembly/README_UA.txt','Як відкрити нативну збірку','document')]:
  if not any(d['path']==path for d in item['documents']):item['documents'].append({'path':path,'label':label,'kind':kind})
p.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
print('NATIVE_RELEASE_READY',report['components'],report['packAndGoFiles'])
