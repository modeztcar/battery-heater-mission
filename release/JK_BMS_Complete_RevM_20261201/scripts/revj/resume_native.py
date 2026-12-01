from bridge_io import *
import hashlib
Q=json.loads((R/'08_Instructions_Service/validation/solidworks_conversion_queue.json').read_text());plan=json.loads((V/'bulk_plan.json').read_text());target=plan['targetDocument'];sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
memory('dec01_before_resume');docs=call('swx_docs',{},'dec01_docs_before_resume');assert docs['count']==0 or any(x.get('path')==target for x in docs.get('docs',[])),docs
for q in Q:
 p=R/q['native'];dest=M/q['native'];assert p.is_file()
 if dest.is_file():assert sha(dest)==sha(p),q['native']
 else:sync(p)
 if not (M/q['source']).is_file():sync(R/q['source'])
if docs['count']==0:call('swx_open',dict(path=target,readOnly=False,ignoreMemoryPressure=True,reason=reason),'dec01_partial_open')
call('swx_activate_document',dict(path=target),'dec01_activate_partial');memory('dec01_before_bulk')
s=R/'scripts/revj/insert_components_bulk.ps1';sync(s);sync(V/'bulk_plan.json')
ps("& '"+HOST+"/scripts/revj/insert_components_bulk.ps1' -PlanPath '"+HOST+"/08_Instructions_Service/validation/RevJ/native/bulk_plan.json'",'dec01_bulk_host',300)
shutil.copy2(M/'08_Instructions_Service/validation/RevJ/native/bulk_insert_result.json',V/'bulk_insert_result.json');bulk=json.loads((V/'bulk_insert_result.json').read_text(encoding='utf-8-sig'));assert bulk['Count']==bulk['FixedCount']==75 and bulk['TransformMaxError']<1e-9
call('swx_rebuild_check',dict(path=target),'rebuild');call('swx_save',dict(path=target),'checkpoint_save')
output='C:/Users/Admin/AppData/Local/adom-solidworks-bridge/exports/RevJ_UpperMount_Final_20261130/JK_BMS_RevJ_Wired.SLDASM'
saved=call('swx_save_as',dict(path=target,outputPath=output,copy=False,ignoreMemoryPressure=True,reason=reason),'assembly_save_as');identity=saved['doc'];(V/'assembly_identity.json').write_text(json.dumps(identity,indent=2));call('swx_save',dict(path=identity['path']),'assembly_saved')
for verb,label in [('swx_bom','bom'),('swx_mass_properties','mass'),('swx_design_info','design_info')]:call(verb,dict(path=identity['path']),label)
print('ASSEMBLY_COMPLETE_75_FIXED',flush=True)
