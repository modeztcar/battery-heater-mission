"""RevH: replace envelopes using sourced CAD; preserve unrelated RevG geometry."""
from pathlib import Path
import json, math, shutil
import cadquery as cq
from OCP.gp import gp_Trsf
from OCP.ShapeFix import ShapeFix_ShapeTolerance
from OCP.TopAbs import TopAbs_SHAPE
R=Path(__file__).resolve().parents[2]
D=R/'04_3D_Assembly_STEP'; P=D/'parts_BREP'; V=R/'08_Instructions_Service/validation'; H=R/'03_Wires_Harnesses'; SRC=R/'08_Instructions_Service/sources/RevH_CAD'
records=json.loads((V/'placed_parts.json').read_text()); parts={p['name']:cq.Shape.importBrep(str(P/(p['name']+'.brep'))) for p in records}
palette={}; changed={}; aliases={}
def bounds(s):
 b=s.BoundingBox(); return [b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]
def cylinder(r,h,z=0):return cq.Solid.makeCylinder(r,h,cq.Vector(0,0,z))
def transform(s,m,t=(0,0,0)):
 ShapeFix_ShapeTolerance().LimitTolerance(s.wrapped,1e-5,0,TopAbs_SHAPE)
 tr=gp_Trsf();tr.SetValues(*[v for i in range(3) for v in list(m[i])+[t[i]]]);return s.moved(cq.Location(tr))
def replace(old,new,s,cols):
 assert s.isValid(),new
 parts.pop(old);parts[new]=s;changed[new]=s;aliases[old]=new;palette[new]=cols
 for rec in records:
  if rec['name']==old:rec.update(name=new,file='04_3D_Assembly_STEP/parts_STEP/'+new+'.step',bounds_mm=bounds(s));break

# Manufacturer PG7 body/cap/seal + dimensioned PG7 AF15 locknut and 2 mm washer.
g=cq.importers.importStep(str(SRC/'Weidmuller_1909760000_PG7.stp')).val().moved(cq.Location(cq.Vector(-7.5,-8.383527858888,0)))
rad=15/math.sqrt(3)
nut=cq.Workplane('XY').polyline([(rad*math.cos(math.radians(30+60*i)),rad*math.sin(math.radians(30+60*i))) for i in range(6)]).close().extrude(2.8).val().cut(cylinder(6.25,2.8)).translate((0,0,.6))
washer=cylinder(8.25,2,6).cut(cylinder(6.25,2,6))
gland=cq.Compound.makeCompound(g.Solids()+nut.Solids()+washer.Solids())
wall=155.86008628
for i,(x,y,z,sign) in enumerate([(wall,29,14.460558784,1),(wall,45.5,14.460558784,1),(0,51,15.5,-1)],1):
 mat=[[0,0,sign],[1,0,0],[0,sign,0]]
 placed=transform(gland,mat,(x-sign*6,y,z))
 replace(f'11_PG7_{i}_ENVELOPE',f'11_PG7_{i}_Detailed_RevH',placed,[[.15,.17,.19],[.15,.17,.19],[.15,.17,.19],[.65,.69,.73],[.05,.06,.07]])

# Exact downloaded XT60E-M geometry, separated at contact cylinders for material display.
xt=cq.importers.importStep(str(SRC/'XT60E-M_PedroS235.step')).val()
mask=cq.Compound.makeCompound([cq.Solid.makeCylinder(2.1,20,cq.Vector(a,0,-14)) for a in [-3.6,3.6]])
contacts=xt.intersect(mask); plastic=xt.cut(mask)
mat=[[0,0,1],[0,-1,0],[1,0,0]];origin=(wall+4,60.712967424,14.5)
replace('14_XT60E_M_27p1mm_flange','14_XT60E_M_Detailed_RevH',transform(plastic,mat,origin),[[.96,.66,.08]])
replace('14_XT60E_M_male_contacts','14_XT60E_M_male_contacts',transform(contacts,mat,origin),[[.79,.62,.22]])

# Classic cable XT90 pair. Service position: halves disconnected, 5 mm face gap.
m=cq.Shape.importBrep(str(SRC/'XT90_M_fixed.brep')).rotate((0,0,0),(0,0,1),23.589035523510486)
b=m.Solids()[0].BoundingBox();m=m.translate((-(b.xmin+b.xmax)/2,-(b.ymin+b.ymax)/2,-b.zmin))
f=cq.importers.importStep(str(SRC/'XT90_F_ZINKTiti.step')).val().translate((0,-1.8,0))
f=f.rotate((0,0,0),(0,1,0),180).translate((0,0,20.7+19.7+5))
pair=cq.Compound.makeCompound(m.Solids()+f.Solids())
# local x thickness -> world z, local y width -> -world y, local z axis -> world x.
xt90=transform(pair,mat,(205.5859191693,38,14.5))
replace('16_XT90_cable_end_ENVELOPE','16_XT90_pair_Detailed_RevH',xt90,[[.96,.66,.08],[.79,.62,.22],[.79,.62,.22],[.79,.62,.22],[.79,.62,.22],[.96,.66,.08]])
old_sk=parts['24_SK1_KSD9700_NC_external']
replace('24_SK1_KSD9700_NC_external','24_SK1_KSD9700_NC_external',old_sk.translate((0,30,0)),[[.67,.72,.76]])

# Load previously verified routing helpers without executing the old model builder.
ns={};source=(R/'scripts/build_harness_model.py').read_text();exec(source[source.index('def vec('):source.index("colors={'red'")],{'cq':cq,'math':math},ns)
path_round=ns['path_round'];path_round.__globals__.update(ns)
def tube(pts,od):
 path=path_round(pts,5);t=(cq.Vector(*pts[1])-cq.Vector(*pts[0])).normalized()
 s=cq.Solid.sweep(cq.Wire.makeCircle(od/2,cq.Vector(*pts[0]),t),[],path,isFrenet=True)
 assert s.isValid();return s,path.Length()
for i,y,ey in [(1,29,43.52255),(2,45.5,32.47745)]:
 s,_=tube([(wall+24,y,14.5),(190,y,14.5),(201.36,ey,14.5)],5)
 replace(f'12_Cable_{i}_D5',f'12_Cable_{i}_D5',s,[[.09,.1,.12]])
replace('12_Cable_3_D5','12_Cable_3_D5',cq.Solid.makeCylinder(2.5,21.5,cq.Vector(-45.5,51,15.5),cq.Vector(1,0,0)),[[.09,.1,.12]])

wires=json.loads((H/'wire_routes.json').read_text());harness={};wire_shapes={}
for w in wires:harness.setdefault(w['harness'],[]).append(w)
newpoints={
 'H05_HEATER_OUT-01':[(125,46.2,7.6),(131,49,10),(138,52,15),(146.26008628,60.712967424,18.1)],
 'H05_HEATER_OUT-02':[(130,64,10),(138,65,10),(143,63,10.9),(146.26008628,60.712967424,10.9)],
 'EXT02_THERMAL-01':[(162.86008628,60.712967424,18.1),(181,71,18),(199,78.2,13.85),(212,78.2,13.85)],
 'EXT02_THERMAL-02':[(212,81.8,13.85),(200,88,13.85),(218,96,13.85),(246,96,13.85)],
 'EXT03_HEATER_RETURN-01':[(162.86008628,60.712967424,10.9),(179,70,10.9),(218,100,10.9),(246,100,10.9)]}
colors={'red':(.82,.04,.04),'black':(.06,.06,.07),'yellow':(.96,.7,.03),'green':(.05,.55,.2),'blue':(.04,.25,.85),'white':(.9,.9,.85),'orange':(.95,.3,.03),'purple':(.5,.1,.6)}
wirechanges=[]
for hid,ww in harness.items():
 ss=cq.importers.importStep(str(H/hid/(hid+'_bodies.step'))).val().Solids();left=list(range(len(ss)));out=[];ha=cq.Assembly(name=hid)
 for w in ww:
  a=cq.Vertex.makeVertex(*w['points_mm'][0]);z=cq.Vertex.makeVertex(*w['points_mm'][-1]);idx=min(left,key=lambda k:ss[k].distance(a)+ss[k].distance(z));left.remove(idx);s=ss[idx]
  if w['id'] in newpoints:
   old={k:w[k] for k in ['route_mm','cut_length_mm','points_mm']};s,length=tube(newpoints[w['id']],w['outer_diameter_mm']);w.update(points_mm=newpoints[w['id']],route_mm=round(length,1),cut_length_mm=math.ceil((length+w['service_allowance_mm']+w['termination_allowance_total_mm'])/5)*5)
   wirechanges.append({'id':w['id'],'before':old,'after':{k:w[k] for k in old}})
  wire_shapes[w['id']]=s;out.append(s);ha.add(s,name=w['id'],color=cq.Color(*colors[w['color']]))
 if any(w['id'] in newpoints for w in ww):
  ha.save(str(H/hid/(hid+'.step')));cq.exporters.export(cq.Compound.makeCompound(out),str(H/hid/(hid+'_bodies.step')));(H/hid/'wire_list.json').write_text(json.dumps(ww,ensure_ascii=False,indent=2))

for name,s in changed.items():
 s.exportBrep(str(P/(name+'.brep')));cq.exporters.export(s,str(D/'parts_STEP'/(name+'.step')))
for old,new in aliases.items():
 if old!=new:
  for folder,ext in [(P,'.brep'),(D/'parts_STEP','.step')]:
   (folder/(old+ext)).unlink(missing_ok=True)
(V/'placed_parts.json').write_text(json.dumps(records,ensure_ascii=False,indent=2));(H/'wire_routes.json').write_text(json.dumps(wires,ensure_ascii=False,indent=2));(V/'RevH/materials.json').write_text(json.dumps(palette,indent=2));(V/'RevH/wire_changes.json').write_text(json.dumps(wirechanges,ensure_ascii=False,indent=2));(V/'RevH/aliases.json').write_text(json.dumps(aliases,indent=2))

# Native queue: new filenames only for changed geometry, preserve unrelated parts.
qp=V/'solidworks_conversion_queue.json';queue=json.loads(qp.read_text());native_changed=[]
for q in queue:
 oldname=Path(q['source']).stem[4:] if q['category']=='placed_part' else None
 if oldname in aliases:
  name=aliases[oldname];s=parts[name];q['name']=q['name'][:4]+name;src=D/'parts_STEP'/(name+'.step')
 elif q['category']=='harness' and any(w['id'] in newpoints for w in harness[q['name'][5:]]):
  src=H/q['name'][5:]/(q['name'][5:]+'_bodies.step');s=cq.importers.importStep(str(src)).val()
 else:continue
 old_native=R/q['native'];old_source=R/q['source'];q['source']='05_SOLIDWORKS/STEP_Sources/'+q['name']+'_RevH.step';q['native']='05_SOLIDWORKS/Parts/'+q['name']+'_RevH.SLDPRT';q.update(expected_volume_mm3=s.Volume(),expected_bounds_mm=bounds(s),expected_solids=len(s.Solids()));shutil.copy2(src,R/q['source'])
 old_native.unlink(missing_ok=True);old_source.unlink(missing_ok=True);native_changed.append(q)
qp.write_text(json.dumps(queue,ensure_ascii=False,indent=2));(V/'RevH/native_changed_queue.json').write_text(json.dumps(native_changed,ensure_ascii=False,indent=2))

# New assembly with material-aware detail, all in unchanged project coordinates.
asm=cq.Assembly(name='JK_BMS_RevH_Wired')
for rec in records:
 name=rec['name'];s=parts[name];cols=palette.get(name,[rec['color']])
 if len(cols)>1:
  sub=cq.Assembly(name=name)
  for i,solid in enumerate(s.Solids()):sub.add(solid,name='body_'+str(i+1),color=cq.Color(*cols[min(i,len(cols)-1)]))
  asm.add(sub)
 else:asm.add(s,name=name,color=cq.Color(*cols[0]))
for w in wires:asm.add(wire_shapes[w['id']],name=w['id'],color=cq.Color(*colors[w['color']]))
asm.save(str(D/'JK_BMS_RevH_Wired.step'));(D/'JK_BMS_RevF_Wired.step').unlink(missing_ok=True)

checks=[]
def check(a,b,maximum=.001):
 sa,sb=parts[a],parts[b];common=sa.intersect(sb).Volume();distance=sa.distance(sb);checks.append({'a':a,'b':b,'intersection_mm3':common,'clearance_mm':distance,'pass':common<=maximum});print(a,b,common,distance,flush=True)
check('16_XT90_pair_Detailed_RevH','24_SK1_KSD9700_NC_external')
for i in range(1,4):
 for other in ['01_Upper_case_RevD','02_Lower_cover_RevD','03_Carrier_RevD_JST_XA','14_XT60E_M_Detailed_RevH']:
  check(f'11_PG7_{i}_Detailed_RevH',other)
check('11_PG7_1_Detailed_RevH','11_PG7_2_Detailed_RevH')
check('14_XT60E_M_Detailed_RevH','01_Upper_case_RevD');check('14_XT60E_M_Detailed_RevH','02_Lower_cover_RevD')
(V/'RevH/mechanical_clearance.json').write_text(json.dumps({'checks':checks,'status':'PASS' if all(c['pass'] for c in checks) else 'REVIEW','nativeChanged':len(native_changed),'note':'PG7 seal compressed nominally at wall; XT90 halves disconnected in service view, face gap 5 mm. Physical fit untested.'},indent=2))
print('REVH_MECHANICS',len(parts),'parts',len(wires),'wires',len(native_changed),'native updates',flush=True)
