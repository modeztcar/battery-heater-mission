from pathlib import Path
import json,base64
R=Path(__file__).resolve().parents[2];V=R/'00_Viewer';p=V/'viewer_data.json';d=json.loads(p.read_text());q=json.loads((R/'08_Instructions_Service/validation/solidworks_conversion_queue.json').read_text());rows=json.loads((R/'09_Procurement_UA/document_rows.json').read_text());native='05_SOLIDWORKS/Assembly/PackAndGo/JK_BMS_RevJ_UpperMount.SLDASM';assert (R/native).is_file()
for row in rows:row['imageData']='data:image/jpeg;base64,'+base64.b64encode((R/row['image']).read_bytes()).decode()
d['shopping']=rows;d['version']='RevJ';d['packagedDate']='2026-12-01';d['nativeAssembly']=dict(path=native,components=75,fixed=75,packFiles=151);d['notes'][2]='Нативна SLDASM: 75 зафіксованих компонентів. PackAndGo: 151 файл. 107 вихідних моделей, включаючи бібліотечні довідкові варіанти.'
def add(item,path,label,kind='document'):
 assert (R/path).is_file(),path
 if not any(x['path']==path for x in item['documents']):item['documents'].append(dict(path=path,label=label,kind=kind))
for item in d['items']:
 for x in item['documents']:x['path']=x['path'].replace('Wire_lengths_RevI','Wire_lengths_RevJ')
 assert all((R/x['path']).is_file() for x in item['documents']),item['id']
 add(item,native,'Повна збірка SOLIDWORKS — відкривати з PackAndGo','model');add(item,'08_Instructions_Service/Mechanical_RevJ_UA.pdf','Механіка та порядок монтажу RevJ');add(item,'08_Instructions_Service/Service_manual_RevJ_UA.pdf','Сервісна інструкція RevJ')
 if item['role']=='part':
  add(item,'08_Instructions_Service/Updated_part_drawings/'+item['id']+'.pdf','CAD-види та габарити RevJ')
  nq=next(x for x in q if x['category']=='placed_part' and x['name'].endswith(item['id']));add(item,nq['native'],'Окрема native-деталь SOLIDWORKS','model')
 if item['role']=='wire':
  nq=next(x for x in q if x['name']=='WIRE_'+item['ref']);add(item,nq['native'],'Native-джгут SOLIDWORKS','model')
p.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':')));print('VIEWER_FINALIZED',len(d['items']),len(rows),75)
