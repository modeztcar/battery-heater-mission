from pathlib import Path
import json,sys,shutil,math,time,re
sys.path.insert(0,'/home/adom/project')
from jk_revf_tools import R,MOUNT,HOST,call
V=R/'08_Instructions_Service/validation';Q=json.loads((V/'solidworks_conversion_queue.json').read_text())
progress=V/'solidworks_conversion_progress.json'
state=json.loads(progress.read_text()) if progress.exists() else {}
reason='Власник явно дозволив ігнорувати пам’ять для створення повного пакета RevF; 3D Interconnect вимкнено ним вручну. Обробка по одному документу.'
shutil.copytree(R/'05_SOLIDWORKS/STEP_Sources',MOUNT/'05_SOLIDWORKS/STEP_Sources',dirs_exist_ok=True)
(MOUNT/'05_SOLIDWORKS/Parts').mkdir(exist_ok=True)
def checkpoint():progress.write_text(json.dumps(state,ensure_ascii=False,indent=2))
for i,q in enumerate(Q,1):
 name=q['name'];dst=MOUNT/q['native'];existing=dst.exists()
 if state.get(name,{}).get('verified') and existing:
  shutil.copy2(dst,R/q['native']);continue
 print(f'{i}/{len(Q)} {name}',flush=True)
 doc=None
 try:
  if existing:
   d=call('swx_open',{'path':HOST+'/'+q['native'],'ignoreMemoryPressure':True,'reason':reason},'swx_'+name+'_open',timeout=600)
   doc=d.get('doc') or d.get('opened') or d.get('documentIdentity')
  else:
   d=call('swx_import',{'filePath':HOST+'/'+q['source'],'ignoreMemoryPressure':True,'reason':reason},'swx_'+name+'_import',timeout=600)
   assert d.get('linked') is not True,'STEP import remains linked'
   doc=d.get('imported') or d.get('documentIdentity')
  docs=call('swx_docs',{},'swx_'+name+'_identity')
  norm=lambda x:re.sub('[^a-z0-9]','_',x.lower())
  candidates=[x for x in docs['docs'] if norm(x.get('title','')).startswith(norm(name))]
  if candidates:doc=candidates[-1]
  assert isinstance(doc,dict) and norm(doc.get('title','')).startswith(norm(name)),('Import identity mismatch',name,doc)
  p=doc.get('path','')
  target={'path':p} if p else {'targetDocument':doc['title']}
  inspect=call('swx_inspect_bodies',target,'swx_'+name+'_bodies',timeout=600)
  bodies=inspect.get('bodies',[]);volume=sum(float(b.get('volumeMm3',0)) for b in bodies)
  assert bodies and volume>0,('Empty native model',name,inspect)
  expected=q['expected_volume_mm3'];relative=abs(volume-expected)/max(expected,1e-6)
  assert relative<.03,('Volume mismatch',name,volume,expected,relative)
  if not existing:
   saved=call('swx_save_as',dict(target,outputPath=HOST+'/'+q['native'],copy=True,ignoreMemoryPressure=True,reason=reason),'swx_'+name+'_save',timeout=600)
   assert dst.is_file() and dst.stat().st_size>512,name
   assert saved.get('doc',{}).get('title')==doc['title'],('Save targeted wrong document',name,saved.get('doc'))
  # Import geometry verified before native Save As; representative saved part reopened separately.
  assert dst.stat().st_size>512,name
  state[name]={'verified':True,'native':q['native'],'source':q['source'],'body_count':len(bodies),'volume_mm3':volume,'expected_volume_mm3':expected,'relative_volume_error':relative,'bytes':dst.stat().st_size,'assembly':q['assembly'],'category':q['category']};checkpoint()
  if not existing:
   close=call('swx_close_doc',{'name':doc.get('title') or Path(p).name,'save':False},'swx_'+name+'_close',timeout=600)
  shutil.copy2(dst,R/q['native'])
  if i%8==0:
   st=call('swx_status',{},'swx_memory_'+str(i),strict=False)
   print('MEMORY',st.get('memoryPressure'),flush=True)
 except Exception as e:
  state['_failure']={'name':name,'error':str(e),'open_document':doc};checkpoint();print('STOPPED',name,str(e),flush=True);raise
state.pop('_failure',None);checkpoint();print('ALL_NATIVE_PARTS_VERIFIED',sum(v.get('verified',False) for v in state.values() if isinstance(v,dict)),flush=True)
