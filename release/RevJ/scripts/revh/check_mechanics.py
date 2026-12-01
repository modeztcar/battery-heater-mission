from pathlib import Path
import json,cadquery as cq,itertools
R=Path(__file__).resolve().parents[2];V=R/'08_Instructions_Service/validation/RevH';rows=json.loads((R/'08_Instructions_Service/validation/placed_parts.json').read_text());parts={x['name']:cq.Shape.importBrep(str(R/'04_3D_Assembly_STEP/parts_BREP'/(x['name']+'.brep'))) for x in rows};targets=[x for x in parts if '_Detailed_RevH' in x or x.startswith(('12_Cable_','24_SK1','13_KLS5'))];checks=[]
for a in targets:
 s=parts[a];assert s.isValid(),a;ba=s.BoundingBox()
 for b,t in parts.items():
  if a==b or (b in targets and a>b):continue
  bb=t.BoundingBox()
  if any([ba.xmin>bb.xmax,ba.xmax<bb.xmin,ba.ymin>bb.ymax,ba.ymax<bb.ymin,ba.zmin>bb.zmax,ba.zmax<bb.zmin]):continue
  volume=sum(max(0,x.intersect(y).Volume()) for x in s.Solids() for y in t.Solids());checks.append({'a':a,'b':b,'intersection_mm3':volume,'pass':volume<.001});print(a,b,round(volume,6),flush=True)
assert all(x['pass'] for x in checks),[x for x in checks if not x['pass']]
# Negative control: the original RevG overlap must still be detected by this method.
old=R/'08_Instructions_Service/sources/Before_RevH';a=cq.Shape.importBrep(str(old/'16_XT90_cable_end_ENVELOPE.brep'));b=cq.Shape.importBrep(str(old/'24_SK1_KSD9700_NC_external.brep'));negative=a.intersect(b).Volume();assert negative>190
s=parts['16_XT90_pair_Detailed_RevH'];t=parts['24_SK1_KSD9700_NC_external'];gap=s.distance(t);assert gap>25 and s.intersect(t).Volume()<.001
report={'status':'PASS','checks':checks,'newPartShapesValid':len(targets),'negativeControlOldOverlapMm3':negative,'XT90_SK1_intersection_mm3':s.intersect(t).Volume(),'XT90_SK1_clearance_mm':gap,'notes':['PG7 washer contact at wall and between adjacent washers is intentional nominal touching.','No physical fit test performed.']};(V/'mechanical_acceptance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print('MECHANICAL_ACCEPTANCE_PASS',len(checks),gap,flush=True)
