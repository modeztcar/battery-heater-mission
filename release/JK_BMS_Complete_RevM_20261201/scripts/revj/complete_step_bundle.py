"""Keep one verified STEP source copy for every native assembly component.
PackAndGo may list fewer STEP inputs for embedded imports; preserve its truthful
API document count and supplement source copies without altering native files.
"""
from pathlib import Path
from collections import Counter,defaultdict
import json,hashlib,shutil
R=Path(__file__).resolve().parents[2];V=R/'08_Instructions_Service/validation/RevJ/native';P=R/'05_SOLIDWORKS/Assembly/PackAndGo';M=Path('/mnt/c/Users/Admin/Documents/loko_3.0/bms_tester_heater/RevJ_Native_Work_20261201/05_SOLIDWORKS/Assembly/PackAndGo')
Q=[q for q in json.loads((R/'08_Instructions_Service/validation/solidworks_conversion_queue.json').read_text()) if q['assembly']];sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();expected=Counter(sha(R/q['source']) for q in Q);existing=Counter(sha(p) for p in P.glob('*.step'));assert not existing-expected
lookup=defaultdict(list)
old=R.parent/'JK_BMS_RevJ_Engineering_Worklogs_20261130/first_native_pack'
for p in old.glob('*.step'):lookup[sha(p)].append(p)
added=[]
for q in Q:
 h=sha(R/q['source'])
 if existing[h]:existing[h]-=1;continue
 candidates=lookup.get(h,[]);src=candidates[0] if candidates else R/q['source'];dest=P/src.name
 assert not dest.exists(),dest
 shutil.copy2(src,dest);shutil.copy2(src,M/src.name);added.append(dict(component=q['name'],file=src.name,sha256=h))
assert len(list(P.glob('*.SLDPRT')))==75 and len(list(P.glob('*.step')))==75 and len(list(P.iterdir()))==151
assert Counter(sha(p) for p in P.glob('*.step'))==expected
api=json.loads((V/'typed_pack_result.json').read_text(encoding='utf-8-sig'));assert all(x==0 for x in api['Statuses'])
report=dict(status='PASS',apiPackAndGoDocuments=api['Documents'],apiStepDependencies=sum(str(x).lower().endswith('.step') for x in api['Sources']),supplementedStepSources=len(added),nativeParts=75,stepSourceCopies=75,bundleFiles=151,added=added,note='Native files are unchanged from the successful API PackAndGo. Supplementary STEP copies match the conversion inputs byte for byte.')
(V/'step_bundle_completion.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print('BUNDLE_COMPLETE',report['bundleFiles'],'API',api['Documents'],'supplemented',len(added))
