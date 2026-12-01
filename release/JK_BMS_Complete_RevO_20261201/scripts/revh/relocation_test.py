from pathlib import Path,PureWindowsPath
import json,subprocess,shutil,hashlib
R=Path(__file__).resolve().parents[2];V=R/'08_Instructions_Service/validation/RevH/native';M=Path('/mnt/c/Users/Admin/Documents/loko_3.0/bms_tester_heater')/R.name;T=M.parent/'JK_BMS_RevH_Portability_Check_20261129'/'Перенесена збірка';HOST='C:/Users/Admin/Documents/loko_3.0/bms_tester_heater/JK_BMS_RevH_Portability_Check_20261129/Перенесена збірка';target=HOST+'/JK_BMS_RevH_Wired.SLDASM'
def call(verb,args,label):
 p=subprocess.run(['adom-bridge','--target','DESKTOP-QNS78U1','--ai-thread','JK BMS RevH portability',verb,json.dumps(args,ensure_ascii=False)],capture_output=True,text=True,timeout=600);assert p.stdout,p.stderr;d=json.loads(p.stdout)
 if isinstance(d.get('output'),str):
  try:d.update(json.loads(d['output']))
  except ValueError:pass
 (V/(label+'.json')).write_text(json.dumps(d,ensure_ascii=False,indent=2))
 if d.get('success') is False or d.get('status') in ['error','busy','timeout','pending']:raise RuntimeError(str(d)[:2500])
 return d
T.parent.mkdir(exist_ok=True)
if T.exists():
 assert len(list(T.iterdir()))==121 and all(hashlib.sha256(p.read_bytes()).digest()==hashlib.sha256((M/'05_SOLIDWORKS/Assembly/PackAndGo'/p.name).read_bytes()).digest() for p in T.iterdir())
else:shutil.copytree(M/'05_SOLIDWORKS/Assembly/PackAndGo',T)
holds=[]
try:
 for rel in ['05_SOLIDWORKS/Assembly/PackAndGo','05_SOLIDWORKS/Parts','05_SOLIDWORKS/STEP_Sources']:
  a=M/rel;b=a.with_name(a.name+'._validation_hold');assert not b.exists();a.rename(b);holds.append((a,b))
 opened=call('swx_new_document',{'type':'assembly','template':target,'ignoreMemoryPressure':True,'reason':'Перевірка переносної копії створеної нами збірки RevH; оригінальні папки її деталей і STEP тимчасово недоступні. Дозвіл на відкриття та обмеження пам’яті надано власником.'},'relocated_open')
 identity=opened.get('created') or opened['documentIdentity'];actual=identity.get('path');assert actual and PureWindowsPath(actual).name=='JK_BMS_RevH_Wired.SLDASM',opened
 bom=call('swx_bom',{'path':actual},'relocated_bom');mass=call('swx_mass_properties',{'path':actual},'relocated_mass');design=call('swx_design_info',{'path':actual},'relocated_design')
 assert bom['rowCount']==60 and design['components']==60 and design['featureErrors']==0 and not design['needsRebuild']
 paths=[]
 for row in bom['rows']:
  p=row.get('path') or row.get('file') or row.get('filePath');assert p,row;paths.append(p)
 norm=lambda p:str(PureWindowsPath(p)).lower()
 assert all(norm(p).startswith(norm(HOST)+'\\') for p in paths),paths
 expected=json.loads((V/'mass.json').read_text())['volumeMm3'];assert abs(mass['volumeMm3']-expected)<.001
 call('swx_close_doc',{'path':actual,'save':False},'relocated_close')
 report={'status':'PASS','components':60,'featureErrors':0,'needsRebuild':0,'allNativePartPathsInsideRelocatedFolder':True,'originalPackPartsAndStepFoldersUnavailable':True,'unicodeAndSpacesInPath':True,'volumeMm3':mass['volumeMm3'],'openedPath':actual,'files':121};(V/'relocation_acceptance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(report,flush=True)
finally:
 for a,b in reversed(holds):
  if b.exists():assert not a.exists();b.rename(a)
