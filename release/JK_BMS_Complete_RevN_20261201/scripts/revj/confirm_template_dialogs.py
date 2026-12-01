"""Background UIA confirmation ONLY of this task's attributed import-template dialogs.
User explicitly authorised confirming opening dialogs and renewed the Bridge grant.
No settings, unknown dialogs, import-healing decisions or user documents are touched.
"""
from pathlib import Path
import subprocess,json,time
R=Path(__file__).resolve().parents[2];V=R/'08_Instructions_Service/validation/RevJ/native'
Q=json.loads((V.parent/'native_changed_queue.json').read_text())
base=['adom-bridge','--target','DESKTOP-QNS78U1','--ai-thread','JK BMS RevJ mechanical update']
def call(v,a):
 p=subprocess.run(base+[v,json.dumps(a,ensure_ascii=False)],capture_output=True,text=True,timeout=35);d=json.loads(p.stdout)
 if isinstance(d.get('output'),str):
  try:d.update(json.loads(d['output']))
  except ValueError:pass
 return d
def nodes(x):
 yield x
 for n in x.get('children',[]):yield from nodes(n)
for iteration in range(240):
 Q=json.loads((V.parent/"native_changed_queue.json").read_text())
 state=json.loads((V/'conversion_progress.json').read_text()) if (V/'conversion_progress.json').exists() else {}
 todo=[q for q in Q if not state.get(q['name'],{}).get('verified')]
 if not todo:print('ALL_CONVERSIONS_VERIFIED');break
 prog=call('swx_progress',{});active=prog.get('active',[])
 if not any(a.get('phase')=='import' and a.get('stepLabel')=='Importing '+Path(todo[0]['source']).name for a in active):time.sleep(5);continue
 win=call('desktop_list_windows',{});windows=win.get('data',{}).get('windows',[])
 candidates=[w for w in windows if w.get('image','').lower()=='sldworks.exe' and w.get('title')=='New SOLIDWORKS Document']
 if len(candidates)==1:
  hwnd=candidates[0]['hwnd'];tree=call('desktop_ui_tree',{'hwnd':hwnd});nn=list(nodes(tree.get('root',{})))
  chosen=[x for x in nn if x.get('role')=='ListItem' and x.get('selected')]
  if len(chosen)!=1 or chosen[0].get('name') not in ['Part','Assembly']:
   print('STOP_UNKNOWN_TEMPLATE',chosen,flush=True);break
  result=call('desktop_ui_click',{'hwnd':hwnd,'name':'OK','role':'button'})
  with (V/'template_confirmations.jsonl').open('a') as f:f.write(json.dumps({'source':todo[0]['source'],'selectedTemplate':chosen[0]['name'],'hwnd':hwnd,'result':result},ensure_ascii=False)+'\n')
  print('CONFIRMED',todo[0]['name'],chosen[0]['name'],result.get('success'),flush=True)
  if not result.get('success'):break
 time.sleep(5)
