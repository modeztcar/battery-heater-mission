from pathlib import Path
import subprocess,json,shutil,base64
W=Path('/home/adom/project');R=W/'JK_BMS_Complete_RevF_20261127'
HOST='C:/Users/Admin/Documents/loko_3.0/bms_tester_heater/'+R.name
MOUNT=Path('/mnt/c/Users/Admin/Documents/loko_3.0/bms_tester_heater')/R.name
def call(verb,args,name=None,timeout=400,strict=True):
 p=subprocess.run(['adom-bridge','--target','DESKTOP-QNS78U1','--ai-thread','JK BMS RevF повний пакет','--container-name','DESKTOP-QNS78U1',verb,json.dumps(args,ensure_ascii=False)],capture_output=True,text=True,timeout=timeout)
 if not p.stdout.strip():raise RuntimeError(p.stderr)
 d=json.loads(p.stdout)
 if isinstance(d.get('output'),str):
  try:d.update(json.loads(d.pop('output')))
  except (ValueError,TypeError):pass
 (R/'08_Instructions_Service/validation').mkdir(parents=True,exist_ok=True)
 (R/'08_Instructions_Service/validation'/((name or verb)+'.json')).write_text(json.dumps(d,ensure_ascii=False,indent=2))
 if strict and (d.get('success') is False or d.get('ok') is False or d.get('status') in ['error','busy','unreachable','pending']):raise RuntimeError(json.dumps(d,ensure_ascii=False)[:2200])
 return d
def ps(code,name='host_script',timeout=120):
 return call('run_script',{'interpreter':'powershell','scriptB64':base64.b64encode(code.encode()).decode(),'timeoutSeconds':timeout},name,timeout+100)
def init():
 R.mkdir(exist_ok=False)
 for n in ['01_Principle_Schematic','02_Assembly_Wiring_Images','03_Wires_Harnesses','04_3D_Assembly_STEP','05_SOLIDWORKS/Parts','05_SOLIDWORKS/Assembly','05_SOLIDWORKS/STEP_Sources','05_Print_STL','06_KiCad_Gerber','07_Software','08_Instructions_Service','08_Instructions_Service/validation','08_Instructions_Service/sources','scripts']:(R/n).mkdir(parents=True,exist_ok=True)
 old=W/'JK_BMS_DS18B20_RevD_20261127'
 shutil.copytree(W/'JK_BMS_TPS54560_Schematic_RevE_20261127',R/'01_Principle_Schematic',dirs_exist_ok=True)
 shutil.copytree(old/'electronics/Carrier_RevD',R/'06_KiCad_Gerber/Carrier_RevD',ignore=shutil.ignore_patterns('__pycache__'))
 shutil.copytree(old/'firmware',R/'07_Software/Firmware')
 shutil.copytree(old/'software',R/'07_Software/Windows')
 shutil.copytree(old/'mechanical/components',R/'04_3D_Assembly_STEP/Component_Library',ignore=shutil.ignore_patterns('__pycache__'))
 shutil.copytree(old/'datasheets',R/'08_Instructions_Service/datasheets')
 shutil.copytree(old/'docs/reference_RevC',R/'08_Instructions_Service/reference_RevC')
 for n in ['BUILD_VALIDATION.txt','USB_README_UA.md','WINDOWS_RECOVERY_UA.md']:shutil.copy2(old/'docs'/n,R/'08_Instructions_Service'/n)
 shutil.copytree(old/'procurement',R/'08_Instructions_Service/procurement_previous')
 for n in ['board_audit.json','schematic_pcb_net_parity.json','final_drc.json','final_erc.json','model_check.json']:
  shutil.copy2(old/'validation'/n,R/'08_Instructions_Service/validation'/('carrier_'+n))
 shutil.copytree(W/'JK_BMS_Assembly_RevE_TPS54560_20261127/parts',R/'04_3D_Assembly_STEP/parts_BREP')
 shutil.copy2(W/'make_jk_power_schematic.py',R/'scripts/make_jk_power_schematic_original.py')
 shutil.copy2(W/'jk_revf_tools.py',R/'scripts/bridge_tools.py')
 (R/'08_Instructions_Service/WORK_PLAN_UA.md').write_text('''# План RevF
Погоджена схема RevE:58V→NTC5Ω/5A→TPS54560→5V; реле комутує окремі58V.
Зробити реєстр проводів і кабельні збірки, їх 3D-геометрію, монтажні картинки,
повну модель із периферією, SLDPRT/SLDASM, STL, актуальний KiCad/Gerber, програмне забезпечення і сервіс.
Критична пам’ять Windows; власник дозволив ігнорувати обмеження для конвертації цього пакета.
Оригінальні користувацькі документи й програми не закривати; створені документи закривати після перевірки.
''')
 print(R)
if __name__=='__main__':init()
