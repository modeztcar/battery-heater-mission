from pathlib import Path
import json,math,shutil,csv
import cadquery as cq
from OCP.gp import gp_Trsf
R=Path(__file__).resolve().parents[2];D=R/'04_3D_Assembly_STEP';V=R/'08_Instructions_Service/validation';H=R/'03_Wires_Harnesses'
records=json.loads((V/'placed_parts.json').read_text());parts={r['name']:cq.Shape.importBrep(str(D/'parts_BREP'/(r['name']+'.brep'))) for r in records};materials=json.loads((V/'RevH/materials.json').read_text());queue=json.loads((V/'solidworks_conversion_queue.json').read_text());changed=json.loads((V/'RevH/native_changed_queue.json').read_text());names={q['name'] for q in changed}
ns={};source=(R/'scripts/build_harness_model.py').read_text();exec(source[source.index('def vec('):source.index("colors={'red'")],{'cq':cq,'math':math},ns);path_round=ns['path_round'];path_round.__globals__.update(ns)
for i,y,ey in [(1,29,32.47745),(2,45.5,43.52255)]:
 pts=[(179.86008628,y,14.5),(190,y,14.5),(199.36,ey,14.5)];path=path_round(pts,7);s=cq.Solid.sweep(cq.Wire.makeCircle(2.5,cq.Vector(*pts[0]),cq.Vector(1,0,0)),[],path,isFrenet=True)
 tip=cq.Solid.makeCylinder(.4,4,cq.Vector(199.36,ey,14.5),cq.Vector(1,0,0));parts[f'12_Cable_{i}_D5']=cq.Compound.makeCompound(s.Solids()+[tip]);materials[f'12_Cable_{i}_D5']=[[.09,.1,.12],[.79,.62,.22]]
# Orient only the existing fuseholder hex nut flat towards PG7-1; axis and terminals stay fixed.
original=R/'08_Instructions_Service/sources/RevH_CAD/FU1_RevG_before_nut_rotation.brep'
fu=cq.Shape.importBrep(str(original));ss=fu.Solids();ss[5]=ss[5].rotate((0,12.417762801174,14.460558784),(1,12.417762801174,14.460558784),30);parts['13_KLS5-254-2_Holder']=cq.Compound.makeCompound(ss)
fuq=next(q for q in queue if q['category']=='placed_part' and q['name'][4:]=='13_KLS5-254-2_Holder')
if fuq['name'] not in names:
 (R/fuq['native']).unlink(missing_ok=True);(R/fuq['source']).unlink(missing_ok=True);fuq['source']='05_SOLIDWORKS/STEP_Sources/'+fuq['name']+'_RevH.step';fuq['native']='05_SOLIDWORKS/Parts/'+fuq['name']+'_RevH.SLDPRT';names.add(fuq['name'])
for rec in records:
 s=parts[rec['name']];b=s.BoundingBox();rec['bounds_mm']=[b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]
 if rec['name'].startswith(('12_Cable_','13_KLS5')):
  s.exportBrep(str(D/'parts_BREP'/(rec['name']+'.brep')));cq.exporters.export(s,str(R/rec['file']))
(V/'placed_parts.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
(V/'RevH/materials.json').write_text(json.dumps(materials,indent=2))
def inverse(s,m,t):
 tr=gp_Trsf();tr.SetValues(*[v for i in range(3) for v in list(m[i])+[t[i]]]);return s.moved(cq.Location(tr).inverse)
mat=[[0,0,1],[0,-1,0],[1,0,0]]
lib={
 'PG7_cable_gland':inverse(parts['11_PG7_1_Detailed_RevH'],[[0,0,1],[1,0,0],[0,1,0]],(149.86008628,29,14.460558784)),
 'XT60E_M':inverse(cq.Compound.makeCompound(parts['14_XT60E_M_Detailed_RevH'].Solids()+parts['14_XT60E_M_male_contacts'].Solids()),mat,(159.86008628,60.712967424,14.5)),
 'XT90_pair_REFERENCE':inverse(parts['16_XT90_pair_Detailed_RevH'],mat,(205.5859191693,38,14.5))}
for name,s in lib.items():
 src=D/'Component_Library'/name/(name+'.step');cq.exporters.export(s,str(src));q=next(q for q in queue if q['name']=='LIB_'+name)
 if q['name'] not in names:
  (R/q['native']).unlink(missing_ok=True);(R/q['source']).unlink(missing_ok=True);q['source']='05_SOLIDWORKS/STEP_Sources/'+q['name']+'_RevH.step';q['native']='05_SOLIDWORKS/Parts/'+q['name']+'_RevH.SLDPRT';names.add(q['name'])
 (src.parent/'README_UA.md').write_text('RevH: детальна купована модель. Джерела, походження геометрії, монтажні допуски та відмінності аналогів — 08_Instructions_Service/Mechanical_RevH_UA.md. XT90 у сервісному роз’єднаному положенні, зазор торців 5 мм. Різьба допоміжної гайки PG7 умовна; її монтажний діаметр та AF збережено.\n')
for q in queue:
 if q['name'] not in names:continue
 if q['category']=='placed_part':s=parts[q['name'][4:]];src=D/'parts_STEP'/(q['name'][4:]+'.step')
 elif q['category']=='library_part':s=lib[q['name'][4:]];src=D/'Component_Library'/q['name'][4:]/(q['name'][4:]+'.step')
 else:src=H/q['name'][5:]/(q['name'][5:]+'_bodies.step');s=cq.importers.importStep(str(src)).val()
 b=s.BoundingBox();q.update(expected_volume_mm3=s.Volume(),expected_bounds_mm=[b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax],expected_solids=len(s.Solids()));shutil.copy2(src,R/q['source'])
(V/'solidworks_conversion_queue.json').write_text(json.dumps(queue,ensure_ascii=False,indent=2));(V/'RevH/native_changed_queue.json').write_text(json.dumps([q for q in queue if q['name'] in names],ensure_ascii=False,indent=2))
colors={'red':(.82,.04,.04),'black':(.06,.06,.07),'yellow':(.96,.7,.03),'green':(.05,.55,.2),'blue':(.04,.25,.85),'white':(.9,.9,.85),'orange':(.95,.3,.03),'purple':(.5,.1,.6)}
wires=json.loads((H/'wire_routes.json').read_text());groups={}
for w in wires:groups.setdefault(w['harness'],[]).append(w)
asm=cq.Assembly(name='JK_BMS_RevH_Wired')
for rec in records:
 name=rec['name'];s=parts[name];cols=materials.get(name,[rec['color']]);sub=cq.Assembly(name=name)
 for i,solid in enumerate(s.Solids()):sub.add(solid,name='body_'+str(i+1),color=cq.Color(*cols[min(i,len(cols)-1)]))
 asm.add(sub)
for hid,ww in groups.items():
 ss=cq.importers.importStep(str(H/hid/(hid+'_bodies.step'))).val().Solids();left=list(range(len(ss)))
 for w in ww:
  a=cq.Vertex.makeVertex(*w['points_mm'][0]);z=cq.Vertex.makeVertex(*w['points_mm'][-1]);idx=min(left,key=lambda k:ss[k].distance(a)+ss[k].distance(z));left.remove(idx);asm.add(ss[idx],name=w['id'],color=cq.Color(*colors[w['color']]))
asm.save(str(D/'JK_BMS_RevH_Wired.step'))
with (H/'Wire_lengths_inside.csv').open('w',encoding='utf-8-sig',newline='') as f:
 fields=['id','harness','net','from','to','color','AWG','route_mm','service_allowance_mm','termination_allowance_total_mm','cut_length_mm','cut_note'];w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows([q for q in wires if q['inside_case']])
totals={g:sum(w['cut_length_mm'] for w in wires if w['inside_case'] and w['AWG']==g) for g in ['20','24','26']};(H/'length_summary.json').write_text(json.dumps({'internal_wires':28,'cut_totals_mm_by_AWG':totals,'note':'Орієнтовно; зовнішні відрізки окремо. RevH.'},ensure_ascii=False,indent=2))
common=parts['12_Cable_1_D5'].intersect(parts['12_Cable_2_D5']).Volume();assert common<.001
(V/'RevH/fuseholder_nut_clearance.json').write_text(json.dumps({'rotation_about_axis_deg':30,'terminals_changed':False,'intersection_mm3':parts['11_PG7_1_Detailed_RevH'].intersect(parts['13_KLS5-254-2_Holder']).Volume(),'clearance_mm':parts['11_PG7_1_Detailed_RevH'].distance(parts['13_KLS5-254-2_Holder'])},indent=2))
(V/'RevH/outer_cables_check.json').write_text(json.dumps({'intersection_mm3':common,'clearance_mm':parts['12_Cable_1_D5'].distance(parts['12_Cable_2_D5']),'status':'PASS'},indent=2))
print('ASSETS_REFRESHED',len(names),'native conversions',totals,flush=True)
