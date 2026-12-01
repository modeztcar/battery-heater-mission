"""Replace tight short-edge wire bends with gentle analytic circular arcs.
The rejected import was caught by per-body native volume/bounds validation.
"""
from pathlib import Path
import json,math,shutil,csv
import cadquery as cq
R=Path(__file__).resolve().parents[2];H=R/'03_Wires_Harnesses';V=R/'08_Instructions_Service/validation';O=V/'RevI'
wires=json.loads((H/'wire_routes.json').read_text());ww=[w for w in wires if w['harness']=='H06_TFT'];asm=cq.Assembly(name='H06_TFT');solids=[];report=[]
colors={'black':(.06,.06,.07),'red':(.82,.04,.04),'yellow':(.96,.7,.03),'green':(.05,.55,.2),'blue':(.04,.25,.85),'white':(.9,.9,.85),'orange':(.95,.3,.03)}
for w in ww:
 start=cq.Vector(*w['points_mm'][0]);end=cq.Vector(*w['points_mm'][-1]);delta=end-start
 horizontal=cq.Vector(delta.x,delta.y,0).normalized();normal=(cq.Vector(0,0,1)*math.hypot(delta.x,delta.y)-horizontal*delta.z).normalized()
 mid=(start+end)*.5+normal*.25
 edge=cq.Edge.makeThreePointArc(start,mid,end);path=cq.Wire.assembleEdges([edge]);radius=edge.radius();assert radius>3
 s=cq.Solid.sweep(cq.Wire.makeCircle(w['outer_diameter_mm']/2,start,edge.tangentAt(0)),[],path,isFrenet=True)
 assert s.isValid();length=path.Length();analytic=math.pi*(w['outer_diameter_mm']/2)**2*length;assert abs(s.Volume()-analytic)<.00001
 before={k:w[k] for k in ['points_mm','route_mm','cut_length_mm']};w.update(points_mm=[start.toTuple(),mid.toTuple(),end.toTuple()],route_mm=round(length,1),cut_length_mm=math.ceil((length+w['service_allowance_mm']+w['termination_allowance_total_mm'])/5)*5,route_geometry='single circular arc, sag 0.25 mm',bend_radius_mm=round(radius,3))
 report.append(dict(id=w['id'],before=before,after={k:w[k] for k in before},bend_radius_mm=radius,volume_mm3=s.Volume(),analytic_volume_mm3=analytic));solids.append(s);asm.add(s,name=w['id'],color=cq.Color(*colors[w['color']]))
s=cq.Compound.makeCompound(solids);cq.exporters.export(s,str(H/'H06_TFT/H06_TFT_bodies.step'));asm.save(str(H/'H06_TFT/H06_TFT.step'))
(H/'H06_TFT/wire_list.json').write_text(json.dumps(ww,ensure_ascii=False,indent=2));(H/'wire_routes.json').write_text(json.dumps(wires,ensure_ascii=False,indent=2));(O/'tft_route_translation_correction.json').write_text(json.dumps(dict(reason='Previous short-segment fillets gave a 3.2 percent native volume error, with a visibly incorrect bounding box on wire 7. No native file for that attempt was saved.',rejected_source_volume_mm3=77.0535994047,rejected_native_volume_mm3=74.576,records=report),ensure_ascii=False,indent=2))
qp=V/'solidworks_conversion_queue.json';q=json.loads(qp.read_text());row=next(x for x in q if x['name']=='WIRE_H06_TFT');old=row['source'];row['source']='05_SOLIDWORKS/STEP_Sources/WIRE_H06_TFT_RevI_PinRow2p8.step';b=s.BoundingBox();row.update(expected_volume_mm3=s.Volume(),expected_bounds_mm=[b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax],expected_solids=7);shutil.copy2(H/'H06_TFT/H06_TFT_bodies.step',R/row['source']);(R/old).unlink(missing_ok=True) if old!=row['source'] else None;qp.write_text(json.dumps(q,ensure_ascii=False,indent=2))
cp=O/'native_changed_queue.json';changed=json.loads(cp.read_text());changed=[row if x['name']=='WIRE_H06_TFT' else x for x in changed];cp.write_text(json.dumps(changed,ensure_ascii=False,indent=2))
with (H/'Wire_lengths_inside.csv').open('w',encoding='utf-8-sig',newline='') as f:
 wr=csv.DictWriter(f,fieldnames=['id','harness','net','from','to','color','AWG','route_mm','service_allowance_mm','termination_allowance_total_mm','cut_length_mm','cut_note'],extrasaction='ignore');wr.writeheader();wr.writerows([w for w in wires if w['inside_case']])
totals={g:sum(w['cut_length_mm'] for w in wires if w['inside_case'] and w['AWG']==g) for g in ['20','24','26']};(H/'length_summary.json').write_text(json.dumps(dict(internal_wires=28,cut_totals_mm_by_AWG=totals,note='RevI; estimated, fit before cutting.'),ensure_ascii=False,indent=2));(V/'expected_full_geometry.json').write_text(json.dumps(dict(volumeMm3=sum(x['expected_volume_mm3'] for x in q if x['assembly']),components=65,nativeSources=96),indent=2))
print('H06_ANALYTIC_ARCS_READY',totals,[w['cut_length_mm'] for w in ww])
