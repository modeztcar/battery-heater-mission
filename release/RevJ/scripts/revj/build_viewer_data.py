from pathlib import Path
import json,math,re,base64,collections,csv
import cadquery as cq
R=Path(__file__).resolve().parents[2];V=R/'00_Viewer';P=R/'04_3D_Assembly_STEP';records=json.loads((R/'08_Instructions_Service/validation/placed_parts.json').read_text());shopping=json.loads((R/'09_Procurement_UA/document_rows.json').read_text());shop={r['id']:r for r in shopping};queue=json.loads((R/'08_Instructions_Service/validation/solidworks_conversion_queue.json').read_text());native={x['name']:x['native'] for x in queue};catalog=json.loads((R/'00_Viewer/validation/pcb_solid_assignment_probe.json').read_text());items=[];triangles=0
materials=json.loads((R/'08_Instructions_Service/validation/RevJ/materials.json').read_text());active_materials=None
colors={'red':[.88,.07,.05],'black':[.09,.1,.12],'yellow':[1,.74,.08],'green':[.05,.65,.25],'blue':[.08,.4,1],'white':[.83,.88,.95],'orange':[1,.38,.05],'purple':[.6,.18,.8]}
def doc(path,label,kind='document'):
 assert (R/path).is_file(),path
 return {'path':path,'label':label,'kind':kind}
def adddoc(docs,path,label,kind='document'):
 if path and (R/path).is_file() and not any(x['path']==path for x in docs):docs.append(doc(path,label,kind))
def measure(s):
 b=s.BoundingBox();return [round(v,4) for v in [b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]]
def geometry(shape,color):
 global triangles
 chunks=[]
 for solid_index,s in enumerate(shape.Solids()):
  vs,fs=s.tessellate(.26,.40);triangles+=len(fs);b=s.BoundingBox();col=(active_materials[min(solid_index,len(active_materials)-1)] if active_materials else color)
  chunks.append({'p':[round(c,4) for v in vs for c in (v.x,v.y,v.z)],'i':[v for f in fs for v in f],'c':col})
 return chunks
base_refs={'01':'P29','02':'P30','03':'P01','04':'P02','05':'P03','06':'P03','07':'P06','09':'P31','10':'P04','11':'P32','12':None,'13':'P10','13a':'P11','14':'P33','15':'P38','16':'P34','17':'P35','18':'P36','19':'P37','20':'P39','22':'P05','23':'P07','24':'P09','25':'P08','26':'C01','27':'C01','28':'P28','29':'M05','30':'M06','31':'P40','32':'M08','33':'P43','34':'P41','35':'P41','36':'P43','37':'P38'}
extra_names={'06':'Активна область TFT 240×320','12':'Оболонка зовнішнього кабелю Ø5 мм','14_XT60E_M_male_contacts_RevJ':'Контакти XT60E-M','26':'Ізольований вузол SP_58V','27':'Ізольований вузол SP_GND'}
functions={'03':'Плата-носій 70×54 мм. На ній тільки 5 В / 3,3 В; силова лінія 58 В проходить окремим монтажем. Кожний із 15 компонентів плати доступний окремо в переліку.','04':'WeAct ESP32-C5-A N8R4: BLE-зв’язок із JK BMS, Wi-Fi, інтерфейс і керування підігрівом.','10':'Оптопара керує входом реле; контакти COM/NO комутують 58 В на нагрівач. Живлення модуля — 5 В від TPS54560.','22':'Перетворює вхід батареї до 58 В у 5 В для ESP32 та іншої електроніки. VIN+ підключений через NTC 5 Ом / 5 А.','23':'Цифрове вимірювання температури по 1-Wire; живлення 3,3 В, DQ на GPIO1.','24':'Незалежний нормально замкнений термозахист 60 °C, послідовно із зовнішнім нагрівачем.','25':'Обмежувач пускового струму на вході TPS54560: NTC 5 Ом / 5 А, 5D13. Не є датчиком температури DS18B20.','26':'Розгалуження захищених 58 В після FU1 на NTC/DC-DC і COM реле. Геометрія термоусадки умовна.','27':'Спільний мінус батареї, DC/DC, електроніки та виходу нагрівача. Геометрія ізоляції умовна.','28':'100 нФ між 3V3 і GND біля виходу кабелю зонда; виводи ізолювати.','12':'Умовна геометрія оболонки кабелю у вводі. Окремі внутрішні жили й їхні довжини обираються в групі «Дроти».'}
def groupof(prefix):
 if prefix in ['01','02','09','32']:return 'Корпус і друк'
 if prefix in ['03']:return 'Плата та компоненти'
 if prefix in ['04','05','06','07','10','22']:return 'Готові модулі'
 if prefix in ['17','18','19','20','15','31','33','34','35','36','37']:return 'Кріплення'
 if prefix in ['23','24','25','28']:return 'Датчики та захист'
 return 'Роз’єми й монтаж'
def explode(name,b):
 pr=name.split('_')[0];cx=(b[0]+b[3])/2;cy=(b[1]+b[4])/2
 if pr=='01':return [0,0,115]
 if pr=='02':return [0,0,-48]
 if pr=='03':return [0,0,18]
 if pr=='04':return [-12,0,68]
 if pr in ['05','06']:return [-10,-32,105]
 if pr=='30':return [-10,-32,155]
 if pr=='31':return [-10,-32,85]
 if pr=='07':return [-8,38,91]
 if pr=='09':return [-8,38,65]
 if pr=='10':return [45,18,48]
 if pr=='22':return [45,-25,40]
 if pr=='29':return [45,-25,22]
 if pr=='25':return [45,-25,70]
 if pr in ['17','18','19','20']:return [(cx-40)*.27,(cy-35)*.7,-28 if pr=='18' else 42]
 if pr in ['23','24']:return [-15,0,12] if pr=='23' else [35,0,12]
 if pr in ['13','13a','14','15','16']:return [58,0,10]
 if pr=='21':return [0,0,49]
 return [15 if cx>75 else -15,0,18]
for p in sorted(records,key=lambda x:x['name']):
 name=p['name'];pre=name.split('_')[0];sid=base_refs.get(pre)
 if pre=='21':sid='P17' if '_J4_' in name else 'P19' if '_J7_' in name else 'P18'
 row=shop.get(sid);s=cq.Shape.importBrep(str(P/'parts_BREP'/(name+'.brep')))
 title=extra_names.get(name) or extra_names.get(pre) or (row['item'] if row else name.replace('_',' '))
 if pre in ['11','12','15','17','18','19','20','21']:title+=' / '+name.split('_')[2] if len(name.split('_'))>2 else ''
 docs=[]
 if pre in ['11','12','13','14','16','24']:adddoc(docs,'08_Instructions_Service/Mechanical_RevJ_UA.pdf','Механіка RevJ: зміни, джерела та зазори')
 if pre in ['11','13','14','16']:adddoc(docs,'08_Instructions_Service/Updated_part_drawings/'+{'11':'PG7_Detailed_RevJ','13':'FU1_Holder_RevJ','14':'XT60E_M_Detailed_RevJ','16':'XT90_pair_Detailed_RevJ'}[pre]+'.pdf','Актуальні габаритні види RevJ')
 adddoc(docs,'08_Instructions_Service/Updated_part_drawings/'+name+'.pdf','Креслення / монтажні розміри RevJ')
 adddoc(docs,'08_Instructions_Service/Mechanical_RevJ_UA.pdf','Зміни й посадки RevJ')
 if pre=='05':adddoc(docs,'08_Instructions_Service/sources/RevI_CAD/GoldenMorning_GMT02002_drawing.webp','Креслення виробника TFT')
 adddoc(docs,p['file'],'STEP: деталь у встановленому положенні','model')
 nq=next((x for x in queue if x['category']=='placed_part' and x['name'].endswith(name)),None)
 if name=='29_TPS54560_printed_tray':nq=next(x for x in queue if x['name'].startswith('P48_'))
 if pre=='11':adddoc(docs,'08_Instructions_Service/Mechanical_RevJ_UA.pdf','PG7: отвір Ø12,5 мм')
 if pre=='31':adddoc(docs,'08_Instructions_Service/Updated_part_drawings/Screw_M2x5_DIN7985_RevJ.pdf','Гвинт дисплея M2×5')
 if pre=='15':adddoc(docs,'08_Instructions_Service/Updated_part_drawings/Screw_M2p5x6_DIN912_RevJ.pdf','Гвинт XT60 M2,5×6')
 if nq:adddoc(docs,nq['native'],'SOLIDWORKS: окрема деталь','model')
 stem=Path(row['model']).stem if row else ''
 for st in [name,stem,'Button_Cradle_RevD' if pre=='09' else '']:
  adddoc(docs,'08_Instructions_Service/sources/Reference_RevD_Element_Drawings/'+st+'.pdf','Креслення компонента (RevD, довідково)')
 if pre in ['25','29']:
  adddoc(docs,'08_Instructions_Service/Updated_part_drawings/'+name+'.pdf','Актуальне креслення RevF')
 if pre in ['01','02','09','32']:adddoc(docs,'05_Print_STL/'+name+'.stl','STL для друку','print')
 if pre=='32':adddoc(docs,'05_Print_STL/ESP32_retainer_RevJ.stl','STL U-утримувача','print')
 if pre=='03':
  adddoc(docs,'06_KiCad_Gerber/Carrier_RevD/docs/JK_BMS_Carrier_RevD.pdf','Схема плати-носія')
  adddoc(docs,'06_KiCad_Gerber/Carrier_RevD/JK_BMS_RevD_JLCPCB_Gerbers.zip','Gerber для виготовлення','fabrication')
 if pre in ['04','10','22','23','24','25','26','27']:
  adddoc(docs,'01_Principle_Schematic/JK_BMS_Power_RevE.pdf','Загальна принципова схема живлення')
 if pre=='04':adddoc(docs,'07_Software/Firmware/Arduino_IDE/JK_BMS_BLE_WiFi/README_UA.txt','Інструкція прошивки Arduino IDE')
 if row:adddoc(docs,'09_Procurement_UA/JK_BMS_Закупівля_Україна_RevJ.xlsx','Закупівля: актуальний Excel','purchase')
 b=measure(s);color=list(p['color'])
 overrides={'01':[.55,.62,.72],'02':[.5,.58,.68],'03':[.08,.37,.22],'04':[.10,.33,.24],'05':[.08,.11,.14],'06':[.035,.20,.31],'07':[.06,.32,.19],'09':[.37,.52,.65],'10':[.05,.25,.72],'11':[.12,.14,.17],'12':[.08,.09,.11],'13':[.15,.17,.20],'13a':[.7,.78,.83],'14':[.92,.63,.10],'16':[.92,.65,.12],'21':[.83,.85,.80],'22':[.08,.34,.19],'23':[.75,.8,.85],'24':[.67,.72,.76],'25':[.08,.1,.11],'26':[.65,.13,.12],'27':[.08,.09,.1],'28':[.59,.4,.25],'29':[.37,.52,.65]};color=overrides.get(pre,color)
 if 'male_contacts' in name:color=[.73,.77,.81]
 meshshape=s
 if pre=='03':meshshape=cq.Compound.makeCompound([s.Solids()[i] for i in catalog['unassigned']])
 active_materials=materials.get(name)
 item={'id':name,'name':title,'group':groupof(pre),'ref':row['ref'] if row else '', 'mpn':row['mpn'] if row else '', 'description':functions.get(pre,'')+' '+(row['note'] if row else ''),'dimensions':[round(b[i+3]-b[i],2) for i in range(3)],'bounds':b,'center':[(b[i]+b[i+3])/2 for i in range(3)],'explode':explode(name,b),'documents':docs,'purchaseId':sid,'source':p['file'],'geometry':geometry(meshshape,color),'role':'part','cover':pre in ['01','02'],'isGlass':pre=='30'}
 active_materials=None
 items.append(item);print(name,'triangles',sum(len(c['i'])//3 for c in item['geometry']),flush=True)
# Selectable PCB items use the actual solids from the saved assembled carrier, not reconstructed placement.
carrier=cq.Shape.importBrep(str(P/'parts_BREP/03_Carrier_RevD_JST_XA.brep'));solids=carrier.Solids();refs=collections.defaultdict(list)
for ref,i,dist,vol in catalog['assignments']:
 assert dist<.02 and vol<.01,(ref,dist,vol)
 refs[ref].append(solids[i])
for ref,ss in sorted(refs.items()):
 row=next(r for r in shopping if r['section']=='Компоненти плати' and ref in r['ref'].split(','));shape=cq.Compound.makeCompound(ss);b=measure(shape);col=[.84,.85,.78] if ref.startswith('J') else [.17,.18,.20] if ref.startswith(('R','D')) else [.6,.4,.22]
 ds=[doc('06_KiCad_Gerber/Carrier_RevD/docs/JK_BMS_Carrier_RevD.pdf','Схема: компонент '+ref),doc(row['model'],'STEP: бібліотечний компонент','model'),doc('09_Procurement_UA/JK_BMS_Закупівля_Україна_RevJ.xlsx','BOM плати та закупівля','purchase')]
 st=Path(row['model']).stem;adddoc(ds,'08_Instructions_Service/sources/Reference_RevD_Element_Drawings/'+st+'.pdf','Креслення компонента')
 adddoc(ds,native.get('LIB_'+st),'SOLIDWORKS: бібліотечний компонент','model')
 items.append({'id':'PCB_'+ref,'parent':'03_Carrier_RevD_JST_XA','name':ref+' / '+row['item'],'ref':ref,'mpn':row['mpn'],'group':'Плата та компоненти','description':'Компонент плати-носія RevD. '+row['note'],'dimensions':[round(b[i+3]-b[i],2) for i in range(3)],'bounds':b,'center':[(b[i]+b[i+3])/2 for i in range(3)],'explode':[0,0,41 if ref.startswith('J') else 31],'documents':ds,'purchaseId':row['id'],'source':row['model'],'geometry':geometry(shape,col),'role':'pcb_component'})
# Exact cable solids and accurate endpoint-to-solid assignment.
wirerecords=json.loads((R/'03_Wires_Harnesses/wire_routes.json').read_text());by=collections.defaultdict(list)
for w in wirerecords:by[w['harness']].append(w)
for hid,ww in by.items():
 shapes=cq.importers.importStep(str(R/'03_Wires_Harnesses'/hid/(hid+'_bodies.step'))).val().Solids();left=list(range(len(shapes)))
 for w in ww:
  a=cq.Vertex.makeVertex(*w['points_mm'][0]);z=cq.Vertex.makeVertex(*w['points_mm'][-1]);i=min(left,key=lambda i:shapes[i].distance(a)+shapes[i].distance(z));err=shapes[i].distance(a)+shapes[i].distance(z);assert err<.001,(w['id'],err);left.remove(i);shape=shapes[i];b=measure(shape)
  docs=[doc('03_Wires_Harnesses/'+hid+'/'+hid+'.step','STEP: повний джгут','model'),doc('03_Wires_Harnesses/Wire_lengths_RevJ.xlsx','Відомість довжин: Excel'),doc('03_Wires_Harnesses/Wire_lengths_RevJ.pdf','Відомість довжин: PDF')]
  adddoc(docs,'03_Wires_Harnesses/'+hid+'/'+hid+'_assembly.pdf','Монтажна картка джгута')
  adddoc(docs,'03_Wires_Harnesses/'+hid+'/'+hid+'_assembly.png','Монтажна картка: PNG')
  nq=next(x for x in queue if x['name']=='WIRE_'+hid);adddoc(docs,nq['native'],'SOLIDWORKS: кабельний джгут','model')
  purchase=next((r['id'] for r in shopping if r['mpn'].startswith('AWG'+w['AWG']+' /') and w['color'] in {'red':'червоний','black':'чорний','white':'білий','green':'зелений','blue':'синій','yellow':'жовтий','orange':'помаранчевий'} and {'red':'червоний','black':'чорний','white':'білий','green':'зелений','blue':'синій','yellow':'жовтий','orange':'помаранчевий'}[w['color']] in r['mpn']),None)
  items.append({'id':w['id'],'name':w['id']+' / '+w['net'],'group':'Дроти','ref':hid,'mpn':'AWG'+w['AWG'],'description':w['from']+' → '+w['to']+'. '+w['cut_note']+'. '+('Внутрішній дріт; довжина відрізання включає сервісний запас і закінцівки.' if w['inside_case'] else 'Зовнішній оглядовий відрізок: не входить у внутрішній метраж.'),'dimensions':[round(b[i+3]-b[i],2) for i in range(3)],'bounds':b,'center':[(b[i]+b[i+3])/2 for i in range(3)],'explode':[0,0,0],'documents':docs,'source':'03_Wires_Harnesses/'+hid+'/'+hid+'_bodies.step','purchaseId':purchase,'geometry':geometry(shape,colors[w['color']]),'role':'wire','wire':{k:v for k,v in w.items() if k!='points_mm'}})
# Offline thumbnails and archive-wide inventory.
for row in shopping:
 pic=R/row['image'];row['imageData']='data:image/jpeg;base64,'+base64.b64encode(pic.read_bytes()).decode()
files=[]
for p in sorted(R.rglob('*')):
 if p.is_file() and not any(q in p.parts for q in ['.git','__pycache__']) and not str(p.relative_to(R)).startswith(('00_Viewer','scripts/')) and p.name not in ['START_HERE.html','SHA256SUMS.txt']:
  files.append({'path':str(p.relative_to(R)),'name':p.name,'ext':p.suffix.lower().lstrip('.'),'bytes':p.stat().st_size})
data={'version':'RevJ','date':'30.11.2026','assemblyName':'JK BMS BLE / Wi-Fi + DS18B20','items':items,'shopping':shopping,'files':files,'stats':{'placedParts':len(records),'pcbComponents':len(refs),'wires':len(wirerecords),'internalWires':sum(w['inside_case'] for w in wirerecords),'viewerElements':len(items),'triangles':triangles},'notes':['RevJ: усі вузли на upper case; нижня кришка без електроніки. PG7 Ø12,5; XT60 зсередини; реле й DC/DC у верхніх нішах; U-утримувач ESP32. Пробна фізична примірка потрібна.','Рознесення — огляд складу, не монтажні координати. Геометрія дротів не деформується; довжини беруться з монтажної відомості.','Повна STEP-збірка RevJ та окремі моделі включені. Статус нативної SLDASM наведено в папці 05_SOLIDWORKS.']}
native_path='05_SOLIDWORKS/Assembly/PackAndGo/JK_BMS_RevJ_Wired.SLDASM'
if (R/native_path).is_file():
 data['nativeAssembly']={'path':native_path,'components':75,'fixed':75,'packFiles':151}
 data['notes'][2]='Загальна нативна SLDASM на 75 компонентів та повний PackAndGo включені; 107 вихідних SLDPRT збережені.'
 for item in items:
  adddoc(item['documents'],native_path,'Загальна збірка SOLIDWORKS (відкрити з папки PackAndGo)','model')
  adddoc(item['documents'],'05_SOLIDWORKS/Assembly/README_UA.txt','Як відкрити нативну збірку')
data['archiveRoot']=R.name;data['archiveFile']=R.name+'.zip'
(V/'viewer_data.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
(V/'validation/geometry_summary.json').write_text(json.dumps(data['stats'],indent=2));print('VIEWER_DATA_READY',data['stats'],flush=True)
