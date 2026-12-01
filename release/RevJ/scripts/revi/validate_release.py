from pathlib import Path
from zipfile import ZipFile
from html.parser import HTMLParser
from collections import Counter
import json,hashlib,math
import openpyxl,pymupdf as fitz,vtk
R=Path(__file__).resolve().parents[2];V=R/'00_Viewer';O=R/'08_Instructions_Service/validation/RevI';d=json.loads((V/'viewer_data.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def missing(paths):return [p for p in paths if not (R/p).is_file()]
assert missing(['__negative_missing__'])==['__negative_missing__']
paths=[i['source'] for i in d['items']]+[x['path'] for i in d['items'] for x in i['documents']]+[x['path'] for x in d['files']]+[x['image'] for x in d['shopping']]+[x['files'] for x in d['shopping'] if x.get('files')]+[x['model'] for x in d['shopping'] if x.get('model')]
assert not missing(paths),missing(paths)
assert len(d['items'])==len({i['id'] for i in d['items']})==102
triangles=sum(len(c['i'])//3 for i in d['items'] for c in i['geometry']);assert triangles==d['stats']['triangles'] and triangles>100000
assert Counter(i['role'] for i in d['items'])=={'part':53,'pcb_component':15,'wire':34}
assert len(d['shopping'])==55 and all(r['imageData'].startswith('data:image/jpeg;base64,') for r in d['shopping'])
q=json.loads((R/'08_Instructions_Service/validation/solidworks_conversion_queue.json').read_text());assert len(q)==96 and sum(x['assembly'] for x in q)==65
assert len(list((R/'05_SOLIDWORKS/Parts').glob('*.SLDPRT')))==96
assert len(list((R/'05_SOLIDWORKS/STEP_Sources').glob('*.step')))==96
for x in q:assert (R/x['native']).is_file() and (R/x['native']).stat().st_size>512,x['native']
packed=R/'05_SOLIDWORKS/Assembly/PackAndGo';native=packed/'JK_BMS_RevI_Wired.SLDASM';assert len(list(packed.iterdir()))==131 and len(list(packed.glob('*.SLDPRT')))==65 and len(list(packed.glob('*.step')))==65;assert list(R.rglob('*.SLDASM'))==[native]
n=json.loads((R/'05_SOLIDWORKS/Assembly/Native_assembly_validation.json').read_text());assert n['status']=='PASS' and n['components']==n['fixedComponents']==65 and n['rebuildErrors']==0 and n['relocationTest']['status']=='PASS';assert sha(native)==n['assemblySha256'];assert d['nativeAssembly']['path']==str(native.relative_to(R));assert all(any(x['path']==d['nativeAssembly']['path'] for x in i['documents']) for i in d['items'])
assert Counter(sha(R/x['source']) for x in q if x['assembly'])==Counter(sha(p) for p in packed.glob('*.step'))
mech=json.loads((O/'mechanical_acceptance.json').read_text());assert mech['status']=='PASS' and mech['xt90_sk1_clearance_mm']>25 and mech['negative_control_glass_overlap_mm3']>1 and len(mech['pg7_bore_checks'])==3 and mech['lcd_holes_verified']==4
stls=[]
for p in sorted((R/'05_Print_STL').glob('*.stl')):
 reader=vtk.vtkSTLReader();reader.SetFileName(str(p));reader.MergingOn();reader.Update();mesh=reader.GetOutput()
 edges=vtk.vtkFeatureEdges();edges.SetInputData(mesh);edges.BoundaryEdgesOn();edges.NonManifoldEdgesOn();edges.FeatureEdgesOff();edges.ManifoldEdgesOff();edges.Update()
 mass=vtk.vtkMassProperties();mass.SetInputData(mesh);mass.Update();volume=mass.GetVolume();bad=edges.GetOutput().GetNumberOfCells()
 assert bad==0 and volume>0,(p.name,bad,volume)
 stls.append(dict(file=p.name,watertight=True,boundaryAndNonManifoldEdges=bad,volumeMm3=volume,faces=mesh.GetNumberOfCells(),method='VTK STLReader with exact vertex merge and FeatureEdges'))
assert len(stls)==5;(O/'print_mesh_validation.json').write_text(json.dumps(stls,indent=2))
class Dependencies(HTMLParser):
 def __init__(self):super().__init__();self.external=[]
 def handle_starttag(self,t,attrs):
  a=dict(attrs);u=a.get('src') if t in ['script','img','iframe'] else a.get('href') if t=='link' else None
  if u and not u.startswith('data:'):self.external.append(u)
p=Dependencies();p.feed((R/'START_HERE.html').read_text());assert not p.external,p.external
xlsx=R/'09_Procurement_UA/JK_BMS_Закупівля_Україна_RevI.xlsx';wb=openpyxl.load_workbook(xlsx);assert len(wb.worksheets)==4 and sum(len(s._images) for s in wb)==55
for s in wb:
 for row in s:
  for c in row:
   u=c.hyperlink.target if c.hyperlink else None
   if u and not u.startswith(('http','#')):assert (xlsx.parent/u).resolve().is_file(),u
pdf=fitz.open(R/'09_Procurement_UA/JK_BMS_Закупівля_Україна_RevI.pdf');assert len(pdf)==15 and sum(len(p.get_links()) for p in pdf)==55
with ZipFile(R/'06_KiCad_Gerber/Carrier_RevD/JK_BMS_RevD_JLCPCB_Gerbers.zip') as z:assert z.testzip() is None
source=R.parent/'JK_BMS_Complete_RevH_Offline_20261129.zip';assert sha(source)=='23b39b65e02199dc40220f4faf1ad4e4189c23268785a2d33aa6ac0b3d0a1d49'
preserved=[]
with ZipFile(source) as z:
 root=z.namelist()[0].split('/')[0]
 for f in sorted(R.rglob('*')):
  rel=str(f.relative_to(R))
  if f.is_file() and (rel.startswith(('01_Principle_Schematic/','06_KiCad_Gerber/','07_Software/')) or rel=='05_Print_STL/09_Button_cradle_RevD.stl'):
   assert sha(f)==hashlib.sha256(z.read(root+'/'+rel)).hexdigest(),rel;preserved.append(rel)
 for row in json.loads((O/'unchanged_native_provenance.json').read_text()):
  assert sha(R/row['destination'])==row['sha256']==hashlib.sha256(z.read(root+'/'+row['source'])).hexdigest(),row['name']
current=json.loads((O/'native/conversion_progress.json').read_text());changed=json.loads((O/'native_changed_queue.json').read_text());assert len(changed)==len(current)==25
for row in changed:assert current[row['name']]['verified'] and sha(R/row['native'])==current[row['name']]['sha256']
(O/'preserved_electronics_firmware.json').write_text(json.dumps(dict(sourceArchive=source.name,sha256=sha(source),paths=preserved),ensure_ascii=False,indent=2))
report=dict(status='PASS',selectableElements=102,triangles=triangles,pathsChecked=len(paths),shoppingRows=55,xlsxImages=55,pdfPages=len(pdf),pdfLinks=55,nativeComponents=65,nativeFixedComponents=65,nativeRebuildErrors=0,nativeRelocationTest='PASS',originalNativeParts=96,updatedNativeParts=25,packAndGoFiles=131,packedNativeParts=65,packedStepReferences=65,nativeAssemblySha256=sha(native),overallSldasm=str(native.relative_to(R)),printedStlParts=5,preservedElectricalFirmwareAndPrintFiles=len(preserved),XT90_SK1_clearance_mm=mech['xt90_sk1_clearance_mm'],externalRuntimeDependencies=p.external,negativeControlsDetected=True)
(V/'validation/package_acceptance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(report,flush=True)
