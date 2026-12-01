from pathlib import Path
import json,shutil,sys,csv
sys.path.insert(0,'/home/adom/project')
from jk_revf_tools import R,MOUNT
V=R/'08_Instructions_Service/validation';qp=V/'solidworks_conversion_queue.json';sp=V/'solidworks_conversion_progress.json';q=json.loads(qp.read_text());st=json.loads(sp.read_text());wires=json.loads((R/'03_Wires_Harnesses/wire_routes.json').read_text());records=[]
assert all(st.get(x['name'],{}).get('verified') for x in q),'Conversion incomplete'
for r in q:
 a=st[r['name']];assert (R/r['native']).is_file(),r['name']
 # Native cable file names display the per-conductor cutting lengths in the assembly tree.
 if r['category']=='harness' and 'WIRE_H' in r['name']:
  hid=r['name'].removeprefix('WIRE_').removesuffix('_bodies');ww=[w for w in wires if w['harness']==hid]
  if ww:
   nm=Path(r['native']).stem+'_L'+'_'.join(str(w['cut_length_mm']) for w in ww)+'mm.SLDPRT';new=str(Path(r['native']).with_name(nm))
   if new!=r['native']:
    shutil.move(R/r['native'],R/new);shutil.move(MOUNT/r['native'],MOUNT/new);r['native']=new;a['native']=new
 records.append({'name':r['name'],'category':r['category'],'assembly':r['assembly'],'native':r['native'],'solid_bodies':a['body_count'],'expected_solids':r['expected_solids'],'relative_volume_error':a['relative_volume_error'],'bytes':a['bytes']})
# Remove the superseded tray conversion from the deliverable, preserve it in task working evidence.
rejected=R.parent/'JK_BMS_RevF_work_rejected';rejected.mkdir(exist_ok=True)
for base in [R,MOUNT]:
 for path in (base/'05_SOLIDWORKS/Parts').glob('*'):
  if path.name=='P48_29_TPS54560_printed_tray.SLDPRT' or path.suffix=='.quarantine':
   dest=rejected/(('host_' if base==MOUNT else 'local_')+path.name)
   shutil.move(path,dest)
for base in [R,MOUNT]:
 old=base/'05_SOLIDWORKS/STEP_Sources/P48_29_TPS54560_printed_tray.step'
 if old.exists():shutil.move(old,rejected/(('host_' if base==MOUNT else 'local_')+old.name))
# Exclude superseded task STEP sources from the current-model folder.
valid_sources={Path(x['source']).name for x in q}
for old in list((R/'05_SOLIDWORKS/STEP_Sources').glob('*.step')):
 if old.name not in valid_sources:
  shutil.move(old,rejected/('local_'+old.name))
  hostold=MOUNT/'05_SOLIDWORKS/STEP_Sources'/old.name
  if hostold.exists():shutil.move(hostold,rejected/('host_'+old.name))
qp.write_text(json.dumps(q,ensure_ascii=False,indent=2));sp.write_text(json.dumps(st,ensure_ascii=False,indent=2));(V/'native_model_catalogue.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
with (R/'05_SOLIDWORKS/Native_models_catalogue.csv').open('w',encoding='utf-8-sig',newline='') as f:
 out=csv.DictWriter(f,fieldnames=list(records[0]));out.writeheader();out.writerows(records)
(R/'05_SOLIDWORKS/README_UA.txt').write_text('''SOLIDWORKS 2022: 90 native деталей — 48 розміщених деталей, 30 окремих бібліотечних моделей, 12 кабельних збірок як багатотільні деталі.
Збірка містить 60 компонентів (48 деталей + 12 джгутів); 6 зовнішніх дротів показані оглядово.
Деталі імпортовані з STEP без параметричної історії; вихідні STEP включені.
Компоненти вставлені в загальній системі координат із початком [0,0,0]; монтажні залежності не створювалися.
Довжини внутрішніх дротів додані до імен кабельних файлів після _L; порядок — як у wire_list.json.
Числа у назвах — довжини відрізання із запасом, а не геометричні довжини тіл.
Збереження перевірене за ідентичністю документа й об’ємом імпортованої геометрії; приклад файлу відкрито повторно.
Фактичний результат перевірки збірки та Pack and Go — у validation.
''')
print('CATALOGUE_READY',len(records),sum(r['assembly'] for r in records))
