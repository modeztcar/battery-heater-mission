from pathlib import Path
import json,hashlib,shutil,zipfile
import sys
sys.path.insert(0,'/home/adom/project')
from jk_revf_tools import R,MOUNT
V=R/'08_Instructions_Service/validation';q=json.loads((V/'solidworks_conversion_queue.json').read_text());assert len(q)==90
assert all((R/r['native']).is_file() for r in q)
# User explicitly requested this delivery without an overall native SLDASM.
assert not (R/'05_SOLIDWORKS/Assembly/JK_BMS_RevF_Wired.SLDASM').exists()
fit=json.loads((V/'new_parts_fit.json').read_text());assert not fit['intersections']
meshes=json.loads((V/'print_mesh_check.json').read_text());assert len(meshes)==4 and all(x['boundary_or_nonmanifold_edges']==0 for x in meshes)
assert len(list((R/'03_Wires_Harnesses').glob('H*/*_assembly.pdf')))==9
assert json.loads((R/'03_Wires_Harnesses/length_summary.json').read_text())['internal_wires']==28
# Native Pack and Go output is produced on Windows; copy it into the deliverable.
pack=MOUNT/'05_SOLIDWORKS/Assembly/PackAndGo'
if pack.exists():shutil.copytree(pack,R/'05_SOLIDWORKS/Assembly/PackAndGo',dirs_exist_ok=True)
# Remove generated caches and desktop lock/config files from the deliverable only.
for p in list(R.rglob('*')):
 if p.is_file() and (p.name.startswith('~$') or p.suffix in ['.pyc','.kicad_prl']):p.unlink()
for p in list(R.rglob('__pycache__')):shutil.rmtree(p)
summary={'package':'RevF','native_models':90,'placed_parts':48,'native_assembly_included':False,'native_assembly_omitted_by_user':True,'pack_and_go_included':False,'harness_models':12,'internal_harnesses':9,'internal_wires':28,'print_STL':4,'new_parts_fit_intersections':0,'scope':'NTC and new TPS tray vs placed components; full wire clash checks and physical trials not performed','pcb_revision':'RevD unchanged','system_schematic_revision':'RevE unchanged','firmware':'v4.3.0 unchanged','gerber_zip':str(next((R/'06_KiCad_Gerber').rglob('*Gerber*.zip')).relative_to(R))}
(V/'final_package_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
# Hash every delivered file, excluding the manifest itself.
lines=[]
for p in sorted(R.rglob('*')):
 if p.is_file() and p.name!='SHA256SUMS.txt':lines.append(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(R)))
(R/'SHA256SUMS.txt').write_text('\n'.join(lines)+'\n')
shutil.copytree(R,MOUNT,dirs_exist_ok=True)
zpath=R.parent/'JK_BMS_RevF_20261127_No_SLDASM.zip'
with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in sorted(R.rglob('*')):
  if p.is_file():z.write(p,Path(R.name)/p.relative_to(R))
with zipfile.ZipFile(zpath) as z:assert z.testzip() is None
hostzip=MOUNT.parent/zpath.name;shutil.copy2(zpath,hostzip)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(zpath)==sha(hostzip)
print(json.dumps({'zip':str(zpath),'host_zip':str(hostzip),'bytes':zpath.stat().st_size,'files':len(lines)+1,'sha256':sha(zpath)},ensure_ascii=False,indent=2))
