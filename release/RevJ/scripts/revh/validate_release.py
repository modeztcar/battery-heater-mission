from pathlib import Path,PureWindowsPath
from zipfile import ZipFile
from html.parser import HTMLParser
from collections import Counter
import json,hashlib
import openpyxl,pymupdf as fitz
R=Path(__file__).resolve().parents[2];V=R/'00_Viewer';d=json.loads((V/'viewer_data.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def missing(pp):return [p for p in pp if not (R/p).is_file()]
assert missing(['__negative_missing__'])==['__negative_missing__']
paths=[i['source'] for i in d['items']]+[x['path'] for i in d['items'] for x in i['documents']]+[x['path'] for x in d['files']]+[x['image'] for x in d['shopping']]+[x['files'] for x in d['shopping'] if x.get('files')];assert not missing(paths),missing(paths)
assert len(d['items'])==len({i['id'] for i in d['items']})==97;triangles=sum(len(c['i'])//3 for i in d['items'] for c in i['geometry']);assert triangles==d['stats']['triangles'] and triangles>100000
assert len(d['shopping'])==52 and all(r['imageData'].startswith('data:image/jpeg;base64,') for r in d['shopping']);assert sum(i['role']=='pcb_component' for i in d['items'])==15;assert sum(i['role']=='wire' for i in d['items'])==34
q=json.loads((R/'08_Instructions_Service/validation/solidworks_conversion_queue.json').read_text());assert len(q)==90 and sum(x['assembly'] for x in q)==60
parts=R/'05_SOLIDWORKS/Parts';assert len(list(parts.glob('*.SLDPRT')))==90
for x in q:assert (R/x['native']).is_file() and (R/x['native']).stat().st_size>512,x['native']
packed=R/'05_SOLIDWORKS/Assembly/PackAndGo';native=packed/'JK_BMS_RevH_Wired.SLDASM';assert len(list(packed.iterdir()))==121 and len(list(packed.glob('*.SLDPRT')))==60 and len(list(packed.glob('*.step')))==60;assert list(R.rglob('*.SLDASM'))==[native]
n=json.loads((R/'05_SOLIDWORKS/Assembly/Native_assembly_validation.json').read_text());assert n['status']=='PASS' and n['components']==n['fixedComponents']==60 and n['rebuildErrors']==0;assert n['relocationTest']['status']=='PASS';assert sha(native)==n['assemblySha256'];assert d['nativeAssembly']['path']==str(native.relative_to(R));assert all(any(x['path']==d['nativeAssembly']['path'] for x in i['documents']) for i in d['items'])
assert Counter(sha(R/x['source']) for x in q if x['assembly'])==Counter(sha(p) for p in packed.glob('*.step'))
mech=json.loads((R/'08_Instructions_Service/validation/RevH/mechanical_acceptance.json').read_text());assert mech['status']=='PASS' and mech['XT90_SK1_clearance_mm']>25 and mech['XT90_SK1_intersection_mm3']<.001 and mech['negativeControlOldOverlapMm3']>190
assert len(list((R/'05_Print_STL').glob('*.stl')))==4
class Dependencies(HTMLParser):
 def __init__(self):super().__init__();self.external=[]
 def handle_starttag(self,t,attrs):
  a=dict(attrs);u=a.get('src') if t in ['script','img','iframe'] else a.get('href') if t=='link' else None
  if u and not u.startswith('data:'):self.external.append(u)
p=Dependencies();p.feed((R/'START_HERE.html').read_text());assert not p.external,p.external
xlsx=R/'09_Procurement_UA/JK_BMS_Закупівля_Україна_RevH.xlsx';wb=openpyxl.load_workbook(xlsx);assert len(wb.worksheets)==4 and sum(len(s._images) for s in wb)==52
for s in wb:
 for row in s:
  for c in row:
   u=c.hyperlink.target if c.hyperlink else None
   if u and not u.startswith(('http','#')):assert (xlsx.parent/u).resolve().is_file(),u
pdf=fitz.open(R/'09_Procurement_UA/JK_BMS_Закупівля_Україна_RevH.pdf');assert len(pdf)==15 and sum(len(p.get_links()) for p in pdf)==52
for f in json.loads((R/'09_Procurement_UA/validation.json').read_text())['files']:assert sha(R/'09_Procurement_UA'/f['name'])==f['sha256']
with ZipFile(R/'06_KiCad_Gerber/Carrier_RevD/JK_BMS_RevD_JLCPCB_Gerbers.zip') as z:assert z.testzip() is None
preserved=json.loads((R/'08_Instructions_Service/validation/RevH/preserved_electronics_firmware_prints.json').read_text());source=R.parent/preserved['sourceArchive'];assert sha(source)==preserved['sourceSha256']
with ZipFile(source) as z:
 root=z.namelist()[0].split('/')[0]
 original={x['name']:x for x in json.loads(z.read(root+'/08_Instructions_Service/validation/solidworks_conversion_queue.json'))}
 changed={x['name'] for x in json.loads((R/'08_Instructions_Service/validation/RevH/native_changed_queue.json').read_text())};state=json.loads((R/'08_Instructions_Service/validation/RevH/native/conversion_progress.json').read_text())
 for x in q:
  if x['name'] in changed:assert sha(R/x['native'])==state[x['name']]['sha256'],x['name']
  else:assert sha(R/x['native'])==hashlib.sha256(z.read(root+'/'+original[x['name']]['native'])).hexdigest(),x['name']
 for rel in preserved['paths']:assert sha(R/rel)==hashlib.sha256(z.read(root+'/'+rel)).hexdigest(),rel
report={'status':'PASS','selectableElements':97,'triangles':triangles,'pathsChecked':len(paths),'shoppingRows':52,'xlsxImages':52,'pdfPages':15,'pdfLinks':52,'nativeComponents':60,'nativeFixedComponents':60,'nativeRebuildErrors':0,'nativeRelocationTest':'PASS','originalNativeParts':90,'updatedNativeParts':18,'packAndGoFiles':121,'packedNativeParts':60,'packedStepReferences':60,'nativeAssemblySha256':sha(native),'overallSldasm':str(native.relative_to(R)),'printedStlParts':4,'preservedElectricalFirmwareAndPrintFiles':len(preserved['paths']),'XT90_SK1_clearance_mm':mech['XT90_SK1_clearance_mm'],'externalRuntimeDependencies':p.external,'negativeControlsDetected':True}
(V/'validation/package_acceptance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(report,flush=True)
