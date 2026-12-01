from pathlib import Path
from collections import Counter
from zipfile import ZipFile
from html.parser import HTMLParser
import json,hashlib,math
import openpyxl,pymupdf
R=Path(__file__).resolve().parents[2];V=R/'08_Instructions_Service/validation/RevJ';D=json.loads((R/'00_Viewer/viewer_data.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();Q=json.loads((V.parent/'solidworks_conversion_queue.json').read_text())
paths=[x['source'] for x in D['items']]+[a['path'] for x in D['items'] for a in x['documents']]+[x['path'] for x in D['files']]+[x[k] for x in D['shopping'] for k in ['image','files','model'] if x.get(k)]
missing=lambda paths:[x for x in paths if not (R/x).is_file()]
assert missing(['NEGATIVE_MISSING_FILE'])==['NEGATIVE_MISSING_FILE'];assert not missing(paths),missing(paths)
assert len(D['items'])==len({x['id'] for x in D['items']})==112
assert Counter(x['role'] for x in D['items'])==dict(part=63,pcb_component=15,wire=34)
assert sum(len(c['i'])//3 for i in D['items'] for c in i['geometry'])==D['stats']['triangles']
assert len(D['shopping'])==56 and len(Q)==107 and sum(x['assembly'] for x in Q)==75
for q in Q:assert (R/q['native']).stat().st_size>512 and (R/q['source']).is_file()
P=R/'05_SOLIDWORKS/Assembly/PackAndGo';native=P/'JK_BMS_RevJ_UpperMount.SLDASM';assert len(list(P.iterdir()))==151 and len(list(P.glob('*.SLDPRT')))==len(list(P.glob('*.step')))==75
assert Counter(sha(R/x['source']) for x in Q if x['assembly'])==Counter(sha(x) for x in P.glob('*.step'))
n=json.loads((R/'05_SOLIDWORKS/Assembly/Native_assembly_validation.json').read_text());assert n['status']=='PASS' and n['components']==n['fixedComponents']==75 and n['rebuildErrors']==0 and n['nativeGeometryReadback']=='PASS' and n['relocationTest']['status']=='PASS';assert n['assemblySha256']==sha(native)
assert all(any(x['path']==str(native.relative_to(R)) for x in i['documents']) for i in D['items'])
state=json.loads((V/'native/conversion_progress.json').read_text());assert len(state)==36
for q in Q:
 if q['name'] in state:assert state[q['name']]['verified'] and sha(R/q['native'])==state[q['name']]['sha256']
# Reused native files must match a previously delivered native file, including unscaled factory library models.
bases=[R.parent/'JK_BMS_Complete_RevI_Offline_20261130',R.parent/'JK_BMS_Complete_RevH_Offline_20261129'];old={sha(p) for b in bases for p in (b/'05_SOLIDWORKS').rglob('*.SLDPRT')};reused=[]
for q in Q:
 if q['name'] not in state:assert sha(R/q['native']) in old,q['native'];reused.append(q['name'])
assert len(reused)==71
(V/'unchanged_native_provenance.json').write_text(json.dumps(dict(status='PASS',files=71,baselines=[x.name for x in bases],components=reused),indent=2))
fit=json.loads((V/'final_fit_probe.json').read_text());assert len(fit)==68 and all(x['pass_'] for x in fit)
for name in ['print_mesh_validation','geometry_negative_control','preserved_electronics_firmware','pcb_mounting_gerber_check']:
 x=json.loads((V/(name+'.json')).read_text());assert x['status']=='PASS',name
assert len(list((R/'05_Print_STL').glob('*.stl')))==5
xlsx=R/'09_Procurement_UA/JK_BMS_Закупівля_Україна_RevJ.xlsx';wb=openpyxl.load_workbook(xlsx);assert len(wb.worksheets)==4 and sum(len(s._images) for s in wb)==56
for s in wb:
 for row in s:
  for c in row:
   u=c.hyperlink.target if c.hyperlink else None
   if u and not u.startswith(('http','#')):assert (xlsx.parent/u).resolve().is_file(),u
pdf=pymupdf.open(R/'09_Procurement_UA/JK_BMS_Закупівля_Україна_RevJ.pdf');expected=1+sum(math.ceil(n/4) for n in Counter(x['section'] for x in D['shopping']).values());assert len(pdf)==expected;assert sum(len(p.get_links()) for p in pdf)==56
with ZipFile(R/'06_KiCad_Gerber/Carrier_RevD/JK_BMS_RevD_JLCPCB_Gerbers.zip') as z:assert z.testzip() is None
class Links(HTMLParser):
 def __init__(self):super().__init__();self.external=[]
 def handle_starttag(self,t,attrs):
  a=dict(attrs);u=a.get('src') if t in ['script','img','iframe'] else a.get('href') if t=='link' else None
  if u and not u.startswith('data:'):self.external.append(u)
l=Links();l.feed((R/'START_HERE.html').read_text());assert not l.external
browser=json.loads((R/'00_Viewer/validation/browser_acceptance.json').read_text());assert browser['elements']==112 and browser['shopping']==56 and browser['nativeAssemblyLinkDownload'] and not browser['httpRequests'] and not browser['pageErrors']
report=dict(status='PASS',selectableElements=112,shoppingRows=56,nativeComponents=75,nativeFixedComponents=75,sourceNativeModels=107,updatedNativeModels=36,reusedNativeModels=71,packAndGoFiles=151,geometryPairChecks=68,printedStlParts=5,xlsxImages=56,pdfPages=len(pdf),pdfLinks=56,pathsChecked=len(paths),nativeAssemblySha256=sha(native),nativeRelocationTest='PASS',externalRuntimeDependencies=[],physicalFitAndBenchTests='not_performed')
(R/'00_Viewer/validation/package_acceptance.json').write_text(json.dumps(report,indent=2));(V/'release_summary.json').write_text(json.dumps(report,indent=2));print(report)
