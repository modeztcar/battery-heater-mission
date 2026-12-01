"""Resume the requested SOLIDWORKS native assembly, retaining an operation log."""
from pathlib import Path
import json,subprocess,sys,hashlib
R=Path(__file__).resolve().parents[2]
V=R/'08_Instructions_Service/validation/Native_Assembly_RevG'
HOST='C:/Users/Admin/Documents/loko_3.0/bms_tester_heater/'+R.name
MOUNT=Path('/mnt/c/Users/Admin/Documents/loko_3.0/bms_tester_heater')/R.name
QUEUE=json.loads((R/'08_Instructions_Service/validation/solidworks_conversion_queue.json').read_text())
ITEMS=[q for q in QUEUE if q['assembly']]
REASON='Продовження незавершеної загальної збірки JK BMS за прямим запитом власника; попередній дозвіл «ігноруй, роби» стосується цієї роботи. Використовуються готові SLDPRT, без повторного імпорту.'
PROGRESS=V/'progress.json'

def call(verb,args,label=None,timeout=240):
    result=subprocess.run(['adom-bridge','--target','DESKTOP-QNS78U1','--ai-thread','JK BMS RevG native assembly',verb,json.dumps(args,ensure_ascii=False)],capture_output=True,text=True,timeout=timeout)
    if not result.stdout.strip():raise RuntimeError(result.stderr)
    d=json.loads(result.stdout)
    if isinstance(d.get('output'),str):
        try:d.update(json.loads(d.pop('output')))
        except ValueError:pass
    (V/((label or verb)+'.json')).write_text(json.dumps(d,ensure_ascii=False,indent=2))
    if d.get('success') is False or d.get('ok') is False or d.get('status') in ['error','busy','timeout','unreachable','pending']:
        raise RuntimeError(json.dumps(d,ensure_ascii=False)[:4500])
    return d

def progress():
    if PROGRESS.exists():return json.loads(PROGRESS.read_text())
    d=json.loads(Path('/tmp/jk_revg_new_assembly.json').read_text())
    if isinstance(d.get('output'),str):d.update(json.loads(d.pop('output')))
    assert d['success']
    (V/'new_document.json').write_text(json.dumps(d,ensure_ascii=False,indent=2))
    state={'document':d['documentIdentity'],'inserted':[]}
    PROGRESS.write_text(json.dumps(state,ensure_ascii=False,indent=2));return state

def insert(limit=None):
    state=progress();p=state['document']['path'];done=0
    for q in ITEMS:
        if q['name'] in state['inserted']:continue
        f=MOUNT/q['native'];assert f.is_file(),f
        assert hashlib.sha256(f.read_bytes()).digest()==hashlib.sha256((R/q['native']).read_bytes()).digest()
        d=call('swx_add_component',{'path':p,'filePath':HOST+'/'+q['native'],'positionMm':[0,0,0],'rotationDeg':[0,0,0],'fix':True,'ignoreMemoryPressure':True,'reason':REASON},'insert_'+q['name'])
        assert d.get('insertedCount',d.get('placedCount',0))==1,d
        assert d.get('placedCount')==1,d
        state['inserted'].append(q['name']);PROGRESS.write_text(json.dumps(state,ensure_ascii=False,indent=2));done+=1
        print('INSERTED',len(state['inserted']),len(ITEMS),q['name'],'memory',d.get('memoryPressure',{}).get('commitAvailableMb'),flush=True)
        if len(state['inserted'])%5==0:call('swx_save',{'path':p},'checkpoint_'+str(len(state['inserted'])))
        if d.get('memoryPressure',{}).get('commitAvailableMb',5000)<650:
            call('swx_save',{'path':p},'low_memory_checkpoint_'+str(len(state['inserted'])))
            raise RuntimeError('Commit headroom fell below 650 MB; assembly and progress saved, inspect before continuing')
        if limit and done>=limit:break
    return state

if __name__=='__main__':
    insert(int(sys.argv[1]) if len(sys.argv)>1 else None)
