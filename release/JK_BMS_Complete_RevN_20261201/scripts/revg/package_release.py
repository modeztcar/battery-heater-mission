"""Create the archive next to the project directory and verify every included file."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib,json
R=Path(__file__).resolve().parents[2]
archive=R.parent/(R.name+'.zip')
acceptance=json.loads((R/'00_Viewer/validation/package_acceptance.json').read_text())
browser=json.loads((R/'00_Viewer/validation/browser_acceptance.json').read_text())
assert acceptance['status']=='PASS' and acceptance['nativeComponents']==60
assert browser.get('nativeAssemblyLinkDownload') and browser.get('nativeAssemblyLinkedFromAllElements')
assert not browser['httpRequests'] and not browser['pageErrors']
files=sorted(p for p in R.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.name!='SHA256SUMS.txt')
hashes={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
manifest=R/'SHA256SUMS.txt'
manifest.write_text(''.join(f'{v}  {p}\n' for p,v in hashes.items()))
with ZipFile(archive,'w',compression=ZIP_DEFLATED,compresslevel=6) as z:
    for p in files+[manifest]:z.write(p,str(Path(R.name)/p.relative_to(R)))
with ZipFile(archive) as z:
    assert z.testzip() is None
    for p,h in hashes.items():assert hashlib.sha256(z.read(R.name+'/'+p)).hexdigest()==h,p
    data=json.loads(z.read(R.name+'/00_Viewer/viewer_data.json'))
    refs=[i['source'] for i in data['items']]+[d['path'] for i in data['items'] for d in i['documents']]+[r['image'] for r in data['shopping']]+[r['files'] for r in data['shopping'] if r.get('files')]
    names=set(z.namelist())
    assert all(R.name+'/'+p in names for p in refs)
report={'archive':archive.name,'packagedDate':'2026-11-29','bytes':archive.stat().st_size,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'files':len(files)+1,'manifestEntries':len(hashes),'zipCrc':'PASS','allFilesSha256':'PASS','viewerReferencesInZip':'PASS','nativeAssemblyIncluded':True,'nativeComponents':60,'nativeRebuildErrors':0,'nativeAssemblySha256':acceptance['nativeAssemblySha256'],'offlineBrowserAcceptance':'PASS'}
(R.parent/(R.name+'_delivery.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False))
