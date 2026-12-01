from pathlib import Path
import json,shutil,cadquery as cq
R=Path(__file__).resolve().parents[1];V=R/'08_Instructions_Service/validation';p=V/'solidworks_conversion_queue.json';q=json.loads(p.read_text())
for r in q:
 if r['name'].startswith('P48_29_'):
  r['name']='P48_29_TPS54560_tray_clearance_RevF';r['source']='05_SOLIDWORKS/STEP_Sources/'+r['name']+'.step';r['native']='05_SOLIDWORKS/Parts/'+r['name']+'.SLDPRT'
  s=cq.Shape.importBrep(str(R/'04_3D_Assembly_STEP/parts_BREP/29_TPS54560_printed_tray.brep'));r['expected_volume_mm3']=s.Volume();r['expected_solids']=len(s.Solids());b=s.BoundingBox();r['expected_bounds_mm']=[b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax];shutil.copy2(R/'04_3D_Assembly_STEP/parts_STEP/29_TPS54560_printed_tray.step',R/r['source'])
p.write_text(json.dumps(q,ensure_ascii=False,indent=2));print('Updated tray native source')
