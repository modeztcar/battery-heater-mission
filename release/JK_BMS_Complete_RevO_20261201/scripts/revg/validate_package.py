"""Check the unpacked RevG package. Optional first argument: original RevF ZIP."""
from pathlib import Path, PureWindowsPath
from zipfile import ZipFile
from html.parser import HTMLParser
import json, hashlib, sys
import openpyxl
import pymupdf as fitz

R=Path(__file__).resolve().parents[2]
V=R/'00_Viewer'
data=json.loads((V/'viewer_data.json').read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def missing_paths(records):
    return [p for p in records if not (R/p).is_file()]

assert missing_paths(['__negative_control_missing_file__'])==['__negative_control_missing_file__']
paths=[i['source'] for i in data['items']]
paths += [d['path'] for i in data['items'] for d in i['documents']]
paths += [r['image'] for r in data['shopping']]
paths += [r['files'] for r in data['shopping'] if r.get('files')]
paths += [f['path'] for f in data['files']]
assert not missing_paths(paths),missing_paths(paths)
assert len(data['items'])==len(set(i['id'] for i in data['items']))==97
assert all(i['description'].strip() and i['documents'] for i in data['items'])
assert sum(len(c['i'])//3 for i in data['items'] for c in i['geometry'])==93854
assert sum(i['role']=='pcb_component' for i in data['items'])==15
assert sum(i['role']=='wire' for i in data['items'])==34
assert len(data['shopping'])==52
assert all(r['imageData'].startswith('data:image/jpeg;base64,') for r in data['shopping'])
assert sum(bool(i.get('wire',{}).get('inside_case')) for i in data['items'])==28
assert len(list((R/'05_SOLIDWORKS/Parts').glob('*.SLDPRT')))==90
packed=R/'05_SOLIDWORKS/Assembly/PackAndGo'
native=packed/'JK_BMS_RevG_Wired.SLDASM'
assert len(list(packed.glob('*.SLDPRT')))==60
assert len(list(packed.glob('*.step')))==60
assert len(list(packed.iterdir()))==121
assert list(R.rglob('*.SLDASM'))==[native]
native_validation=json.loads((R/'05_SOLIDWORKS/Assembly/Native_assembly_validation.json').read_text())
assert native_validation['status']=='PASS'
assert native_validation['components']==native_validation['fixedComponents']==60
assert native_validation['rebuildErrors']==0
assert native_validation['relocationTest']['status']=='PASS'
assert sha(native)==native_validation['assemblySha256']
pack_report=json.loads((R/'08_Instructions_Service/validation/Native_Assembly_RevG/typed_pack_result.json').read_text(encoding='utf-8-sig'))
assert all(s==0 for s in pack_report['Statuses'])
assert {PureWindowsPath(p).name for p in pack_report['Sources']}=={p.name for p in packed.iterdir()}
assert data['nativeAssembly']['path']==str(native.relative_to(R))
assert all(any(d['path']==data['nativeAssembly']['path'] for d in i['documents']) for i in data['items'])
assert len(list((R/'05_Print_STL').glob('*.stl')))==4

class Dependencies(HTMLParser):
    def __init__(self): super().__init__();self.external=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        u=a.get('src') if tag in ('script','img','iframe') else a.get('href') if tag=='link' else None
        if u and not u.startswith('data:'):self.external.append(u)
p=Dependencies();p.feed((R/'START_HERE.html').read_text());assert not p.external,p.external

workbook=R/'09_Procurement_UA/JK_BMS_Закупівля_Україна_RevF.xlsx'
with ZipFile(workbook) as z:assert z.testzip() is None
wb=openpyxl.load_workbook(workbook)
assert len(wb.worksheets)==4
assert sum(len(s._images) for s in wb)==52
local=[]
for s in wb:
    for row in s:
        for c in row:
            u=c.hyperlink.target if c.hyperlink else None
            if u and not u.startswith(('http','#')):
                assert (workbook.parent/u).resolve().is_file(),u
                local.append(u)
pdf=fitz.open(R/'09_Procurement_UA/JK_BMS_Закупівля_Україна_RevF.pdf')
assert len(pdf)==15
assert sum(len(p.get_links()) for p in pdf)==52
purchase_validation=json.loads((R/'09_Procurement_UA/validation.json').read_text())
for f in purchase_validation['files']:
    assert sha(R/'09_Procurement_UA'/f['name'])==f['sha256']

gerber=R/'06_KiCad_Gerber/Carrier_RevD/JK_BMS_RevD_JLCPCB_Gerbers.zip'
with ZipFile(gerber) as z:assert z.testzip() is None
preserved=[]
source_hash=None
if len(sys.argv)>1:
    source=Path(sys.argv[1]);source_hash=sha(source)
    groups=('01_Principle_Schematic/','02_Assembly_Wiring_Images/','03_Wires_Harnesses/','04_3D_Assembly_STEP/','05_SOLIDWORKS/','05_Print_STL/','06_KiCad_Gerber/','07_Software/')
    with ZipFile(source) as z:
        for item in z.infolist():
            if item.is_dir():continue
            rel=item.filename.split('/',1)[1]
            if rel.startswith(groups) and rel not in ['05_SOLIDWORKS/README_UA.txt','05_SOLIDWORKS/Assembly/README_UA.txt']:
                assert (R/rel).is_file(),rel
                assert hashlib.sha256(z.read(item)).hexdigest()==sha(R/rel),rel
                preserved.append(rel)
report={'status':'PASS','selectableElements':97,'triangles':93854,'itemSourceAndDocumentPathsChecked':len(paths),'shoppingRows':52,'xlsxImages':52,'xlsxLocalFileLinks':len(local),'pdfPages':15,'pdfLinks':52,'originalNativeParts':90,'packedNativeParts':60,'packedStepReferences':60,'packAndGoFiles':121,'printedStlParts':4,'overallSldasm':data['nativeAssembly']['path'],'nativeAssemblySha256':sha(native),'nativeComponents':60,'nativeFixedComponents':60,'nativeRebuildErrors':0,'nativeRelocationTest':'PASS','externalRuntimeDependencies':p.external,'sourceFilesComparedUnchanged':len(preserved),'sourceArchiveSha256':source_hash,'negativeControlDetected':True,'xlsxAndGerberCrc':'PASS'}
(V/'validation/package_acceptance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False))
