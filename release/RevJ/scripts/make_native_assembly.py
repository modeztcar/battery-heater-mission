from pathlib import Path
import sys,json,shutil,time
sys.path.insert(0,'/home/adom/project')
from jk_revf_tools import R,MOUNT,HOST,call
V=R/'08_Instructions_Service/validation';Q=json.loads((V/'solidworks_conversion_queue.json').read_text());state=json.loads((V/'solidworks_conversion_progress.json').read_text());items=[q for q in Q if q['assembly']]
assert all(state.get(q['name'],{}).get('verified') for q in Q),'Native component conversion incomplete'
reason='Створення замовленої нової збірки RevF; дозвіл власника на операцію з поточним дефіцитом пам’яті.'
progress=V/'native_assembly_progress.json';st=json.loads(progress.read_text()) if progress.exists() else {}
if not st.get('document'):
 d=call('swx_new_document',{'type':'assembly','purpose':'user','ignoreMemoryPressure':True,'reason':reason},'swx_final_assembly_new',timeout=600)
 doc=d.get('documentIdentity') or d.get('doc') or d.get('created')
 if not isinstance(doc,dict) or not doc.get('path'):doc=call('swx_docs',{},'swx_final_assembly_identity')['active']
 assert doc.get('type','assembly')=='assembly',doc
 st={'document':doc,'inserted':[]};progress.write_text(json.dumps(st,indent=2))
doc=st['document'];p=doc['path']
for i,q in enumerate(items,1):
 if q['name'] in st['inserted']:continue
 result=call('swx_add_component',{'path':p,'filePath':HOST+'/'+q['native'],'positionMm':[0,0,0],'ignoreMemoryPressure':True,'reason':reason},'swx_final_insert_'+q['name'],timeout=600)
 assert result.get('insertedCount',result.get('placedCount',1))==1,result
 st['inserted'].append(q['name']);progress.write_text(json.dumps(st,indent=2));print('INSERTED',i,len(items),q['name'],flush=True)
rebuild=call('swx_rebuild_check',{'path':p},'swx_final_assembly_rebuild',timeout=600)
bom=call('swx_bom',{'path':p,'format':'json'},'swx_final_assembly_bom',timeout=600)
(MOUNT/'05_SOLIDWORKS/Assembly').mkdir(exist_ok=True)
target='05_SOLIDWORKS/Assembly/JK_BMS_RevF_Wired.SLDASM'
saved=call('swx_save_as',{'path':p,'outputPath':HOST+'/'+target,'copy':False,'ignoreMemoryPressure':True,'reason':reason},'swx_final_assembly_save',timeout=600)
assert (MOUNT/target).exists() and (MOUNT/target).stat().st_size>10000
shutil.copy2(MOUNT/target,R/target)
# Package every reference into a dedicated delivery folder through SOLIDWORKS.
p=saved.get('doc',{}).get('path') or HOST+'/'+target
st['document']=saved.get('doc') or dict(doc,path=p)
st['saved']=target;progress.write_text(json.dumps(st,ensure_ascii=False,indent=2))
pack=call('swx_pack_and_go',{'path':p,'out':HOST+'/05_SOLIDWORKS/Assembly/PackAndGo'},'swx_final_pack_and_go',timeout=600,strict=False)
st.update({'saved':target,'rebuild':rebuild,'pack_status':pack.get('status')});progress.write_text(json.dumps(st,ensure_ascii=False,indent=2))
print('NATIVE_ASSEMBLY_SAVED',len(st['inserted']),flush=True)
