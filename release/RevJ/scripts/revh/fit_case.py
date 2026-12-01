"""Correct the FU1 reference mounting interface, without changing the printed case."""
from pathlib import Path
import json,math,shutil
import cadquery as cq
R=Path(__file__).resolve().parents[2];D=R/'04_3D_Assembly_STEP';P=D/'parts_BREP';V=R/'08_Instructions_Service/validation';S=R/'08_Instructions_Service/sources/RevH_CAD'
wall=155.8600862827185;fy=12.417762801174;fz=14.460558784
original=cq.Shape.importBrep(str(S/'FU1_RevG_before_nut_rotation.brep'));ss=original.Solids()
# The original simplified flange sat behind the declared panel face. Put the collar
# outside the panel, keep the original outer envelope, and remove internal overlap.
flange=ss[3].translate((1.8,0,0)).cut(cq.Solid.makeCylinder(2.7,2,cq.Vector(wall-.1,fy,fz),cq.Vector(1,0,0)))
housing=ss[0].fuse(ss[1]).fuse(flange).clean();cap=ss[2].cut(flange).clean();nut=ss[5].rotate((0,fy,fz),(1,fy,fz),30)
holder=cq.Compound.makeCompound(housing.Solids()+cap.Solids()+ss[4].Solids()+nut.Solids());assert holder.isValid()
path=P/'13_KLS5-254-2_Holder.brep';holder.exportBrep(str(path));placed=D/'parts_STEP/13_KLS5-254-2_Holder.step';cq.exporters.export(holder,str(placed));library=holder.translate((-wall,-fy,-fz));lib=D/'Component_Library/KLS5-254-2_Holder/KLS5-254-2_Holder.step';cq.exporters.export(library,str(lib))
records=json.loads((V/'placed_parts.json').read_text());queue=json.loads((V/'solidworks_conversion_queue.json').read_text());names={q['name'] for q in json.loads((V/'RevH/native_changed_queue.json').read_text()) if not q['name'].startswith('P01_')}
for q in queue:
 if q['name'] not in ['P16_13_KLS5-254-2_Holder','LIB_KLS5-254-2_Holder']:continue
 s=holder if q['category']=='placed_part' else library;src=placed if q['category']=='placed_part' else lib;old_native=R/q['native'];old_source=R/q['source'];q['native']='05_SOLIDWORKS/Parts/'+q['name']+'_FitRevH.SLDPRT';q['source']='05_SOLIDWORKS/STEP_Sources/'+q['name']+'_FitRevH.step';b=s.BoundingBox();q.update(expected_volume_mm3=s.Volume(),expected_solids=len(s.Solids()),expected_bounds_mm=[b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]);shutil.copy2(src,R/q['source']);names.add(q['name'])
 if old_native!=R/q['native']:old_native.unlink(missing_ok=True)
 if old_source!=R/q['source']:old_source.unlink(missing_ok=True)
for rec in records:
 if rec['name']=='13_KLS5-254-2_Holder':b=holder.BoundingBox();rec['bounds_mm']=[b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]
(V/'placed_parts.json').write_text(json.dumps(records,ensure_ascii=False,indent=2));(V/'solidworks_conversion_queue.json').write_text(json.dumps(queue,ensure_ascii=False,indent=2));(V/'RevH/native_changed_queue.json').write_text(json.dumps([q for q in queue if q['name'] in names],ensure_ascii=False,indent=2))
def overlap(a,b):return sum(max(0,x.intersect(y).Volume()) for x in a.Solids() for y in b.Solids())
case=cq.Shape.importBrep(str(P/'01_Upper_case_RevD.brep'));gland=cq.Shape.importBrep(str(P/'11_PG7_1_Detailed_RevH.brep'));fuse=cq.Shape.importBrep(str(P/'13a_Hollyland_Fuse_5x20.brep'))
report={'caseGeometryChanged':False,'holder_flange_shift_outward_mm':1.8,'nut_rotation_deg':30,'holder_case_common_mm3':overlap(holder,case),'holder_fuse_common_mm3':overlap(holder,fuse),'holder_PG7_common_mm3':overlap(holder,gland),'holder_PG7_clearance_mm':holder.distance(gland),'holder_case_clearance_mm':holder.distance(case),'solids':len(holder.Solids()),'status':'PASS'};assert all(report[k]<.001 for k in ['holder_case_common_mm3','holder_fuse_common_mm3','holder_PG7_common_mm3']),report;(V/'RevH/holder_interface_acceptance.json').write_text(json.dumps(report,indent=2));(V/'RevH/case_pocket_acceptance.json').unlink(missing_ok=True);print(report,flush=True)
