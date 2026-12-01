"""Final drawing crosscheck: pad row is 2.8 from PCB edge; 5.6 is BL offset."""
from pathlib import Path
import json,shutil,hashlib
import cadquery as cq
R=Path(__file__).resolve().parents[2];D=R/'04_3D_Assembly_STEP';V=R/'08_Instructions_Service/validation';O=V/'RevI';W=R.parent/'JK_BMS_RevI_Engineering_Worklogs_20261130'/'before_pinrow_correction';W.mkdir(parents=True,exist_ok=True)
cx=37.930043;cy=22.5;px=cx-31+2.8;ys=[cy-37.25/2+10.72+2.54*i for i in range(7)]
def cyl(rad,h,x,y,z):return cq.Solid.makeCylinder(rad,h,cq.Vector(x,y,z))
pcb=cq.Solid.makeBox(62,37.25,1.2,cq.Vector(cx-31,cy-37.25/2,22.9))
for x,y in [(cx+a,cy+b) for a in [-29,29] for b in [-14,14]]:pcb=pcb.cut(cyl(1.25,2,x,y,22.5))
pads=[]
for y in ys:pcb=pcb.cut(cyl(.4,2,px,y,22.5));pads.append(cyl(.8,.025,px,y,22.875).cut(cyl(.4,.05,px,y,22.87)))
frame=cq.Solid.makeBox(52,36.5,2.2,cq.Vector(cx-26,cy-18.25,24.1));lcd=cq.Compound.makeCompound([pcb,frame]+pads);assert lcd.isValid()
name='05_TFT_GMT02002_58x28_RevI';lcd.exportBrep(str(D/'parts_BREP'/(name+'.brep')));cq.exporters.export(lcd,str(D/'parts_STEP'/(name+'.step')))
lib=lcd.translate((-cx,-cy,-22.9));cq.exporters.export(lib,str(D/'Component_Library/TFT_GMT020_02_7P/TFT_GMT020_02_7P.step'))
q=json.loads((V/'solidworks_conversion_queue.json').read_text());progress=O/'native/conversion_progress.json';state=json.loads(progress.read_text());changed=json.loads((O/'native_changed_queue.json').read_text());selected=['P05_05_TFT_GMT02002_58x28_RevI','LIB_TFT_GMT020_02_7P','WIRE_H06_TFT']
for a in q:
 if a['name'] not in selected:continue
 old=dict(a)
 if (R/a['native']).exists():shutil.move(R/a['native'],W/Path(a['native']).name)
 if (R/a['source']).exists():shutil.move(R/a['source'],W/Path(a['source']).name)
 if a['name'] in state:(W/(a['name']+'_previous_validation.json')).write_text(json.dumps(state.pop(a['name']),indent=2))
 a['native']='05_SOLIDWORKS/Parts/'+a['name']+'_RevI_PinRow2p8.SLDPRT';a['source']='05_SOLIDWORKS/STEP_Sources/'+a['name']+'_RevI_PinRow2p8.step'
 if a['name']!='WIRE_H06_TFT':
  s=lcd if a['name'].startswith('P05_') else lib;b=s.BoundingBox();a.update(expected_volume_mm3=s.Volume(),expected_bounds_mm=[b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax],expected_solids=9);cq.exporters.export(s,str(R/a['source']))
for p in [V/'solidworks_conversion_queue.json',O/'native_changed_queue.json']:
 data=q if p.name=='solidworks_conversion_queue.json' else [next(a for a in q if a['name']==x['name']) for x in changed];p.write_text(json.dumps(data,ensure_ascii=False,indent=2))
progress.write_text(json.dumps(state,ensure_ascii=False,indent=2));wires=json.loads((R/'03_Wires_Harnesses/wire_routes.json').read_text())
for i,w in enumerate(w for w in wires if w['harness']=='H06_TFT'):w['points_mm'][-1]=[px,ys[i],22.875]
(R/'03_Wires_Harnesses/wire_routes.json').write_text(json.dumps(wires,ensure_ascii=False,indent=2));par=json.loads((O/'design_parameters.json').read_text());par.update(lcd_header_row_from_short_edge_mm=2.8,lcd_header_hole_diameter_mm=.8,lcd_header_pitch_mm=2.54);(O/'design_parameters.json').write_text(json.dumps(par,ensure_ascii=False,indent=2))
print('DRAWING_PINROW_CORRECTED',px,'remaining conversions',25-len(state))
