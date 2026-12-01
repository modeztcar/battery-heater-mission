"""Convert only changed CAD, then create a new owned native assembly; preserve released RevH."""
from pathlib import Path
import json,subprocess,sys,shutil,hashlib,base64,argparse
R=Path(__file__).resolve().parents[2];V=R/'08_Instructions_Service/validation/RevJ/native';V.mkdir(exist_ok=True)
HOST='C:/Users/Admin/Documents/loko_3.0/bms_tester_heater/'+R.name;M=Path('/mnt/c/Users/Admin/Documents/loko_3.0/bms_tester_heater')/R.name
Q=json.loads((R/'08_Instructions_Service/validation/solidworks_conversion_queue.json').read_text());C=json.loads((R/'08_Instructions_Service/validation/RevJ/native_changed_queue.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
ap=argparse.ArgumentParser();ap.add_argument('--allow-low-memory',action='store_true');ap.add_argument('stage',choices=['convert','assemble','pack','readback']);args=ap.parse_args()
reason='Оновлення RevJ за прямим запитом власника: монтаж усіх вузлів на upper case, PG7 Ø12,5, порожня нижня кришка, без окремого лотка DC/DC, тільки нові файли.'
if args.allow_low_memory:reason+=' Власник окремо дозволив оновлення RevJ попри поточний брак committed-пам’яті.'
def call(verb,data,label,timeout=400):
 p=subprocess.run(['adom-bridge','--target','DESKTOP-QNS78U1','--ai-thread','JK BMS RevJ mechanical update',verb,json.dumps(data,ensure_ascii=False)],capture_output=True,text=True,timeout=timeout)
 if not p.stdout.strip():raise RuntimeError(p.stderr)
 d=json.loads(p.stdout)
 if isinstance(d.get('output'),str):
  try:d.update(json.loads(d['output']))
  except (ValueError,TypeError):pass
 (V/(label+'.json')).write_text(json.dumps(d,ensure_ascii=False,indent=2))
 if d.get('success') is False or d.get('ok') is False or d.get('status') in ['error','busy','timeout','pending','unreachable']:raise RuntimeError(json.dumps(d,ensure_ascii=False)[:3000])
 return d
def memory(label):
 d=call('swx_status',{},label);mem=d.get('memoryPressure') or d.get('memory',{});print('MEMORY',{k:mem.get(k) for k in ['commitAvailableMb','pressure','solidworksPrivateMb']},flush=True)
 if mem.get('pressure')=='critical' and not args.allow_low_memory:raise RuntimeError('Critical commit: permission is required before any new geometry operation.')
 if mem.get('commitAvailableMb',0)<300:raise RuntimeError('Less than 300 MB commit remains; stop before loading geometry.')
 return d
def opts():return {'ignoreMemoryPressure':args.allow_low_memory,'reason':reason}
def sync(p):
 dest=M/p.relative_to(R);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
def ps(script,label,timeout=180):return call('run_script',{'interpreter':'powershell','scriptB64':base64.b64encode(script.encode()).decode(),'timeoutSeconds':timeout},label,timeout+100)
statefile=V/'conversion_progress.json';state=json.loads(statefile.read_text()) if statefile.exists() else {}
if args.stage=='convert':
 memory('status_before_conversion')
 for folder in ['05_SOLIDWORKS/STEP_Sources','05_SOLIDWORKS/Parts','08_Instructions_Service/validation/RevJ/native','scripts/revj']:(M/folder).mkdir(parents=True,exist_ok=True)
 for q in Q:
  sync(R/q['source'])
  if (R/q['native']).is_file():sync(R/q['native'])
 for q in C:
  if state.get(q['name'],{}).get('verified') and (M/q['native']).is_file():continue
  assert not (M/q['native']).exists(),q['native']
  memory('status_'+q['name'])
  d=call('swx_import',dict(filePath=HOST+'/'+q['source'],**opts()),q['name']+'_import',600)
  identity=d.get('imported') or d.get('documentIdentity')
  if not isinstance(identity,dict):
   docs=call('swx_docs',{},q['name']+'_docs');matches=[x for x in docs['docs'] if Path(x.get('path','')).name.lower()==Path(q['source']).name.lower() or x.get('title','').lower().startswith(Path(q['source']).stem.lower())];assert len(matches)==1,matches;identity=matches[0]
  target={'path':identity['path']} if identity.get('path') else {'targetDocument':identity['title']}
  bodies=call('swx_inspect_bodies',target,q['name']+'_geometry',600);bb=bodies.get('bodies',[]);volume=sum(float(x.get('volumeMm3',0)) for x in bb);assert len(bb)==q['expected_solids'],(q['name'],len(bb),q['expected_solids']);error=abs(volume-q['expected_volume_mm3'])/max(q['expected_volume_mm3'],1);assert error<.005,(q['name'],volume,q['expected_volume_mm3'])
  saved=call('swx_save_as',dict(target,outputPath=HOST+'/'+q['native'],copy=True,**opts()),q['name']+'_save',600);assert (M/q['native']).is_file()
  closed=call('swx_close_doc',dict(target,save=False),q['name']+'_close',600)
  shutil.copy2(M/q['native'],R/q['native']);state[q['name']]={'verified':True,'volume_mm3':volume,'expected_volume_mm3':q['expected_volume_mm3'],'relative_error':error,'body_count':len(bb),'native':q['native'],'sha256':sha(R/q['native'])};statefile.write_text(json.dumps(state,ensure_ascii=False,indent=2));print('CONVERTED',len(state),'/',len(C),q['name'],flush=True)
 print('CONVERSIONS_COMPLETE',len(state),flush=True)
elif args.stage=='assemble':
 memory('status_before_assembly');assert len(list((R/'05_SOLIDWORKS/Parts').glob('*.SLDPRT')))==107
 for q in Q:
  assert (R/q['native']).is_file();sync(R/q['native']);sync(R/q['source'])
 d=call('swx_new_document',dict(type='assembly',**opts()),'new_assembly',600);identity=d['documentIdentity'];target=identity['path'];plan={'targetDocument':target,'projectRoot':HOST,'resultPath':HOST+'/08_Instructions_Service/validation/RevJ/native/bulk_insert_result.json','components':[{'filePath':HOST+'/'+q['native'],'sha256':sha(R/q['native']),'translation_mm':q.get('assembly_translation_mm',[0,0,0])} for q in Q if q['assembly']]};p=V/'bulk_plan.json';p.write_text(json.dumps(plan,ensure_ascii=False,indent=2));sync(p)
 script=R/'scripts/revj/insert_components_bulk.ps1';sync(script);ps('& '+"'"+HOST+"/scripts/revj/insert_components_bulk.ps1' -PlanPath '"+HOST+"/08_Instructions_Service/validation/RevJ/native/bulk_plan.json'",'bulk_host',300)
 shutil.copy2(M/'08_Instructions_Service/validation/RevJ/native/bulk_insert_result.json',V/'bulk_insert_result.json');bulk=json.loads((V/'bulk_insert_result.json').read_text(encoding='utf-8-sig'));assert bulk['Count']==bulk['FixedCount']==75 and bulk['TransformMaxError']==0
 call('swx_rebuild_check',{'path':target},'rebuild',600);call('swx_save',{'path':target},'checkpoint_save',600)
 output='C:/Users/Admin/AppData/Local/adom-solidworks-bridge/exports/RevJ_UpperMount_Final_20261130/JK_BMS_RevJ_Wired.SLDASM'
 saved=call('swx_save_as',dict(path=target,outputPath=output,copy=False,**opts()),'assembly_save_as',600);identity=saved['doc'];(V/'assembly_identity.json').write_text(json.dumps(identity,indent=2));call('swx_save',{'path':identity['path']},'assembly_saved',600)
 for verb,label in [('swx_bom','bom'),('swx_mass_properties','mass'),('swx_design_info','design_info')]:call(verb,{'path':identity['path']},label,600)
elif args.stage=='pack':
 identity=json.loads((V/'assembly_identity.json').read_text());folder=HOST+'/05_SOLIDWORKS/Assembly/PackAndGo';assert not list((M/'05_SOLIDWORKS/Assembly/PackAndGo').glob('*')) if (M/'05_SOLIDWORKS/Assembly/PackAndGo').exists() else True
 plan={'targetDocument':identity['path'],'outputFolder':folder,'projectRoot':HOST,'resultPath':HOST+'/08_Instructions_Service/validation/RevJ/native/typed_pack_result.json'};p=V/'pack_plan.json';p.write_text(json.dumps(plan,indent=2));sync(p);script=R/'scripts/revj/pack_native.ps1';sync(script);ps("& '"+HOST+"/scripts/revj/pack_native.ps1' -PlanPath '"+HOST+"/08_Instructions_Service/validation/RevJ/native/pack_plan.json'",'pack_host',300)
 shutil.copytree(M/'05_SOLIDWORKS/Assembly/PackAndGo',R/'05_SOLIDWORKS/Assembly/PackAndGo',dirs_exist_ok=True);shutil.copy2(M/'08_Instructions_Service/validation/RevJ/native/typed_pack_result.json',V/'typed_pack_result.json');pack=json.loads((V/'typed_pack_result.json').read_text(encoding='utf-8-sig'));assert all(x==0 for x in pack['Statuses']);subprocess.run([sys.executable,str(R/'scripts/revj/complete_step_bundle.py')],check=True);call('swx_close_doc',{'path':identity['path'],'save':True},'close_task_assembly',600)
 print('PACKED',pack['Documents'],flush=True)
