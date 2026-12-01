"""Refresh archive paths without recomputing unchanged mesh geometry."""
from pathlib import Path
import json
R=Path(__file__).resolve().parents[2]
p=R/'00_Viewer/viewer_data.json'
d=json.loads(p.read_text())
d['date']='30.11.2026'
d['packagedDate']='2026-11-30'
d['files']=[]
for f in sorted(R.rglob('*')):
 if not f.is_file() or '__pycache__' in f.parts:continue
 rel=str(f.relative_to(R))
 if rel.startswith(('00_Viewer/','scripts/')) or rel in ['START_HERE.html','SHA256SUMS.txt']:continue
 d['files'].append({'path':rel,'name':f.name,'ext':f.suffix.lower().lstrip('.'),'bytes':f.stat().st_size})
p.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':')))
print('INVENTORY_READY',len(d['files']))
