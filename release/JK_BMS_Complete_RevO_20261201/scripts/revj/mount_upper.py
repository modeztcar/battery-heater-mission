from pathlib import Path
import cadquery as cq,json,math,shutil
from OCP.gp import gp_Trsf
R=Path(__file__).resolve().parents[2];V=R/'08_Instructions_Service/validation';D=R/'04_3D_Assembly_STEP';B=R.parent/'JK_BMS_Complete_RevI_Offline_20261130';H=R/'03_Wires_Harnesses'
records=json.loads((V/'placed_parts.json').read_text());q=json.loads((V/'solidworks_conversion_queue.json').read_text());m=json.loads((V/'RevI/materials.json').read_text());changed=[]
def box(x,y,z,a,b,c):return cq.Solid.makeBox(a,b,c,cq.Vector(x,y,z))
def cyl(r,h,x,y,z,axis=(0,0,1)):return cq.Solid.makeCylinder(r,h,cq.Vector(x,y,z),cq.Vector(*axis))
def bounds(s):
 b=s.BoundingBox();return [b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]
def put(n,s):
 assert s.isValid(),n
 rec=next(x for x in records if x['name']==n);rec['bounds_mm']=bounds(s);s.exportBrep(str(D/'parts_BREP'/(n+'.brep')));cq.exporters.export(s,str(R/rec['file']))
 row=next(x for x in q if x.get('category')=='placed_part' and x['name'][4:]==n);oldnative=R/row['native'];oldsrc=R/row['source'];row['native']='05_SOLIDWORKS/Parts/'+row['name']+'_RevJ.SLDPRT';row['source']='05_SOLIDWORKS/STEP_Sources/'+row['name']+'_RevJ.step';row.update(expected_volume_mm3=s.Volume(),expected_bounds_mm=bounds(s),expected_solids=len(s.Solids()));shutil.copy2(R/rec['file'],R/row['source']);changed.append(row)
 if oldnative!=R/row['native']:oldnative.unlink(missing_ok=True)
 if oldsrc!=R/row['source']:oldsrc.unlink(missing_ok=True)
def add(n,s,color=(.65,.65,.68)):
 records.append(dict(name=n,file='04_3D_Assembly_STEP/parts_STEP/'+n+'.step',color=color,bounds_mm=bounds(s)));m[n]=[color];q.append(dict(name='J_'+n,category='placed_part',assembly=True,native='05_SOLIDWORKS/Parts/J_'+n+'_RevJ.SLDPRT',source='05_SOLIDWORKS/STEP_Sources/J_'+n+'_RevJ.step',expected_solids=len(s.Solids()),expected_volume_mm3=s.Volume(),expected_bounds_mm=bounds(s)))
 s.exportBrep(str(D/'parts_BREP'/(n+'.brep')));cq.exporters.export(s,str(R/records[-1]['file']));shutil.copy2(R/records[-1]['file'],R/q[-1]['source']);changed.append(q[-1])
# Export contains six sealed micro-cavities inside the button face wall. Preserve
# the exact original files, and use its valid exterior shell for the repaired body.
user=cq.importers.importStep(str(R/'08_Instructions_Service/sources/RevJ_User/Upper_case_user_20261130.step')).val();shells=[cq.Solid.makeSolid(a) for a in user.Shells()];upper=max(shells,key=lambda x:x.Volume());filled=upper.Volume()-user.Volume();assert 0<filled<13 and upper.isValid()
L=155.8600862827185
for x,y,z in [(L-3,29,14.460558784),(L-3,45.5,14.460558784),(-1,51,15.5)]:upper=upper.cut(cyl(6.25,5,x,y,z,(1,0,0)))
# Carrier screws enter from the open underside. The supporting ribs join the walls
# below the display/button PCB, leaving the lower cover free.
for x,y in [(8,13.5),(27,13.5),(8,59.5),(37,59.5)]:
 upper=upper.fuse(cyl(2.5,14.49,x,y,6.51))
 upper=upper.fuse(box(2,y-2,18.5,x+.5,4,2.5) if y<20 else box(x-2,y-1,18.5,4,69-y,2.5))
 upper=upper.cut(cyl(1.25,10.9,x,y,6.4))
# Existing module orientation is preserved to match the owner's moulded niches.
for n,dz in [('10_Relay_FC65_cooler',2.5),('22_TPS54560_58V_to_5V',12.5)]:put(n,cq.Shape.importBrep(str(D/'parts_BREP'/(n+'.brep'))).translate((0,0,dz)))
for x,y in [(79.552391125,32),(123.552391125,32),(79.552391125,60),(123.552391125,60)]:
 upper=upper.fuse(cyl(2.5,22.3,x,y,6.7));upper=upper.cut(cyl(1.25,10.9,x,y,6.6))
# DC/DC held by screw/washer edge retainers, not a separate printed tray.
for y in [3.5,26.5]:
 boss=cyl(2.6,11.465,99,y,17.535).cut(box(78.95,4.95,17.4,40.1,20.1,1.735));upper=upper.fuse(boss);upper=upper.cut(cyl(.8,5.2,99,y,17.3))
# Removable ESP32 edge retainer: two pads avoid the central underside electronics.
for x in [41.4,72]:
 upper=upper.fuse(cyl(2,5.8,x,52.5,15.2));upper=upper.cut(cyl(.8,4.3,x,52.5,15.1))
upper=upper.fuse(box(39.4,52.5,18.5,4,9,2.5)).fuse(box(35,57.5,18.5,8.4,4,2.5)).fuse(box(70,51.5,18.5,4,18,2.5))
strap=box(39.4,50,13.7,34.6,5,1.5).cut(box(45,49.9,14.4,22.8,5.2,1))
for x in [41.4,72]:strap=strap.cut(cyl(1.1,2,x,52.5,13.5))
add('32_ESP32_removable_retainer_RevJ',strap,(.25,.25,.28));cq.exporters.export(strap,str(R/'05_Print_STL/ESP32_retainer_RevJ.stl'),tolerance=.05)
upper=upper.clean();assert len(upper.Solids())==1;put('01_Upper_case_RevI',upper);cq.exporters.export(upper,str(R/'05_Print_STL/01_Upper_case_RevI.stl'),tolerance=.05)
lower=cq.Shape.importBrep(str(D/'parts_BREP/02_Lower_cover_RevI.brep')).cut(box(5,5,.001,L-10,60,6)).clean();put('02_Lower_cover_RevI',lower);cq.exporters.export(lower,str(R/'05_Print_STL/02_Lower_cover_RevI.stl'),tolerance=.05)
# Remove former nuts/spacers and lower-cover screws; reuse the known M3x12 shape.
old=[x for x in records if x['name'].startswith(('17_','18_','19_'))]
screw=cq.Shape.importBrep(str(D/'parts_BREP/18_Screw_2_M3x12.brep'))
for rec in old:
 records.remove(rec)
 rows=[x for x in q if x.get('category')=='placed_part' and x['name'][4:]==rec['name']]
 for row in rows:
  q.remove(row);(R/row['native']).unlink(missing_ok=True);(R/row['source']).unlink(missing_ok=True)
for i,(x,y,ztop) in enumerate([(8,13.5,5),(27,13.5,5),(8,59.5,5),(37,59.5,5),(79.552391125,32,5.1),(123.552391125,32,5.1),(79.552391125,60,5.1),(123.552391125,60,5.1)],1):add(f'18_Upper_mount_M3x12_{i}_RevJ',screw.translate((x-8,y-13.5,ztop+3)))
tft=cq.Shape.importBrep(str(D/'parts_BREP/31_TFT_M2x5_1_RevI.brep')) if (D/'parts_BREP/31_TFT_M2x5_1_RevI.brep').exists() else cq.Shape.importBrep(str(next((D/'parts_BREP').glob('31_*.brep'))));bb=tft.BoundingBox();cx=(bb.xmin+bb.xmax)/2;cy=(bb.ymin+bb.ymax)/2
for i,(x,y,z) in enumerate([(99,3.5,17.035),(99,26.5,17.035),(41.4,52.5,13.7),(72,52.5,13.7)],1):add(f'33_Upper_retainer_M2x5_{i}_RevJ',tft.translate((x-cx,y-cy,z-22.9)))
for i,y in enumerate([3.5,26.5],1):add(f'34_DCDC_washer_M2_{i}_RevJ',cyl(3,.5,99,y,17.035).cut(cyl(1.1,.6,99,y,17)))
# Restore original, unscaled PG7 manufacturer model for the requested 12.5 mm holes.
g=cq.importers.importStep(str(R.parent/'JK_BMS_Complete_RevH_Offline_20261129/04_3D_Assembly_STEP/Component_Library/PG7_cable_gland/PG7_cable_gland.step')).val()
for i,(x,y,z,sg) in enumerate([(L,29,14.460558784,1),(L,45.5,14.460558784,1),(0,51,15.5,-1)],1):
 t=gp_Trsf();mat=[[0,0,sg],[1,0,0],[0,sg,0]];off=[x-sg*6,y,z];t.SetValues(*[v for j in range(3) for v in mat[j]+[off[j]]]);put(f'11_PG7_{i}_D12_reference_RevI',g.moved(cq.Location(t)))
(V/'placed_parts.json').write_text(json.dumps(records,ensure_ascii=False,indent=2));(V/'solidworks_conversion_queue.json').write_text(json.dumps(q,ensure_ascii=False,indent=2));(V/'RevJ/materials.json').write_text(json.dumps(m));(V/'RevJ/native_changed_queue.json').write_text(json.dumps(changed,ensure_ascii=False,indent=2));(V/'RevJ/mounting_geometry.json').write_text(json.dumps(dict(placedParts=len(records),components=sum(bool(x['assembly']) for x in q),nativeSources=len(q),sealedCavitiesFilledMm3=filled,pg7HoleDiameterMm=12.5,originalUserGeometryPreserved=True,physicalFit='not_tested'),indent=2));print('UPPER_MOUNTS_READY',len(records),len(q),len(changed),flush=True)
