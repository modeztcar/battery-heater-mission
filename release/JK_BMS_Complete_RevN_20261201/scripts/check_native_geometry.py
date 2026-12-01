from pathlib import Path
import json
R=Path(__file__).resolve().parents[1];V=R/'08_Instructions_Service/validation';q=json.loads((V/'solidworks_conversion_queue.json').read_text());s=json.loads((V/'solidworks_conversion_progress.json').read_text());checks=[]
for r in q:
 a=s.get(r['name'],{});assert a.get('verified'),r['name']
 d=json.loads((V/('swx_'+r['name']+'_bodies.json')).read_text());b=d.get('bodies',[]);assert b
 mins=[min(x['bbox']['minMm'][i] for x in b) for i in range(3)];maxs=[max(x['bbox']['maxMm'][i] for x in b) for i in range(3)];delta=max(abs(x-y) for x,y in zip(mins+maxs,r['expected_bounds_mm']))
 checks.append({'name':r['name'],'bounds_max_error_mm':delta,'solid_bodies':len(b),'expected_solids':r['expected_solids'],'relative_volume_error':a['relative_volume_error']})
assert all(x['bounds_max_error_mm']<.1 and x['solid_bodies']==x['expected_solids'] and x['relative_volume_error']<.03 for x in checks)
(V/'native_geometry_final_check.json').write_text(json.dumps(checks,indent=2));print('NATIVE_GEOMETRY_CHECK_PASS',len(checks))
