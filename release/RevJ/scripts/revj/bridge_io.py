from pathlib import Path
import json,subprocess,shutil,base64
R=Path(__file__).resolve().parents[2];V=R/'08_Instructions_Service/validation/RevJ/native';M=Path('/mnt/c/Users/Admin/Documents/loko_3.0/bms_tester_heater')/R.name;HOST='C:/Users/Admin/Documents/loko_3.0/bms_tester_heater/'+R.name
reason='Завершення RevJ за прямим дорученням власника: upper case, PG7 Ø12,5, усі модулі зверху; окремо дозволено перезапуск SOLIDWORKS і роботу попри брак пам’яті.'
def call(verb,data,label,timeout=600):
 p=subprocess.run(['adom-bridge','--target','DESKTOP-QNS78U1','--ai-thread','JK BMS RevJ mechanical update',verb,json.dumps(data,ensure_ascii=False)],capture_output=True,text=True,timeout=timeout)
 if not p.stdout.strip():raise RuntimeError(p.stderr)
 d=json.loads(p.stdout)
 if isinstance(d.get('output'),str):
  try:d.update(json.loads(d['output']))
  except (ValueError,TypeError):pass
 (V/(label+'.json')).write_text(json.dumps(d,ensure_ascii=False,indent=2))
 if d.get('success') is False or d.get('ok') is False or d.get('status') in ['error','busy','timeout','pending','unreachable'] or (verb=='run_script' and d.get('stderr','').strip()):raise RuntimeError(str(d)[:3500])
 return d
def sync(p):
 d=M/p.relative_to(R);d.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,d)
def ps(script,label,timeout=300):
 inner=base64.b64encode(script.encode('utf-8')).decode();wrapper="$ErrorActionPreference='Stop'; & ([ScriptBlock]::Create([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('"+inner+"'))))"
 return call('run_script',dict(interpreter='powershell',scriptB64=base64.b64encode(wrapper.encode('ascii')).decode(),timeoutSeconds=timeout),label,timeout+100)
def memory(label):
 d=call('swx_status',{},label);m=d.get('memory') or d.get('memoryPressure',{});print('MEMORY',m.get('commitAvailableMb'),m.get('pressure'),flush=True);assert m.get('commitAvailableMb',0)>300,'Stop before geometry: commit headroom below 300MB';assert d.get('solidworks',{}).get('ready'),'SOLIDWORKS not ready';return d
