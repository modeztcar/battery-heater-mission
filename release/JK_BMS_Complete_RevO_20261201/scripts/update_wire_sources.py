from pathlib import Path
import json,shutil,math,cadquery as cq
R=Path(__file__).resolve().parents[1];V=R/'08_Instructions_Service/validation';qp=V/'solidworks_conversion_queue.json';sp=V/'solidworks_conversion_progress.json';q=json.loads(qp.read_text());st=json.loads(sp.read_text());M=Path('/mnt/c/Users/Admin/Documents/loko_3.0/bms_tester_heater')/R.name;reject=R.parent/'JK_BMS_RevF_work_rejected';reject.mkdir(exist_ok=True)
for hid in ['H01_POWER_IN','H03_DCDC_INPUT','H06_TFT']:
 r=next(x for x in q if x['name']=='WIRE_'+hid)
 if hid!='H06_TFT':
  for base in [R,M]:
   old=base/r['native']
   if old.exists():shutil.move(old,reject/(('host_' if base==M else 'local_')+old.name))
  r['source']='05_SOLIDWORKS/STEP_Sources/WIRE_'+hid+'_RevF2.step';r['native']='05_SOLIDWORKS/Parts/WIRE_'+hid+'_RevF2.SLDPRT'
 src=R/'03_Wires_Harnesses'/hid/(hid+'_bodies.step');shutil.copy2(src,R/r['source']);s=cq.importers.importStep(str(src)).val();b=s.BoundingBox();r.update({'expected_volume_mm3':s.Volume(),'expected_bounds_mm':[b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax],'expected_solids':len(s.Solids())});st.pop(r['name'],None)
qp.write_text(json.dumps(q,ensure_ascii=False,indent=2));sp.write_text(json.dumps(st,ensure_ascii=False,indent=2))
# Verify centerline radii exceed wire radii at every corner, preventing folded tube faces.
checks=[]
for r in json.loads((R/'03_Wires_Harnesses/wire_routes.json').read_text()):
 radii=[];pts=r['points_mm']
 for a,b,c in zip(pts,pts[1:],pts[2:]):
  u=[b[i]-a[i] for i in range(3)];v=[c[i]-b[i] for i in range(3)];l=math.sqrt(sum(x*x for x in u));m=math.sqrt(sum(x*x for x in v));ang=math.acos(max(-1,min(1,sum(x*y for x,y in zip(u,v))/l/m)));t=math.tan(ang/2)
  if t>.001:radii.append(min((5 if r['AWG']=='20' else 3)*t,l*.3,m*.3)/t)
 minimum=min(radii) if radii else 999;assert minimum>r['outer_diameter_mm']/2*1.05,(r['id'],minimum)
 checks.append({'wire':r['id'],'minimum_centerline_bend_radius_mm':minimum,'wire_radius_mm':r['outer_diameter_mm']/2})
(V/'wire_bend_geometry_check.json').write_text(json.dumps(checks,indent=2));print('WIRE_SOURCES_UPDATED; ALL_BEND_RADII_VALID')
