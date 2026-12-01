from pathlib import Path
import json,cadquery as cq
R=Path(__file__).resolve().parents[2];D=R/'04_3D_Assembly_STEP';H=R/'03_Wires_Harnesses'
records=json.loads((R/'08_Instructions_Service/validation/placed_parts.json').read_text());parts={p['name']:cq.Shape.importBrep(str(D/'parts_BREP'/(p['name']+'.brep'))) for p in records};materials=json.loads((R/'08_Instructions_Service/validation/RevJ/materials.json').read_text())
colors={'red':(.82,.04,.04),'black':(.06,.06,.07),'yellow':(.96,.7,.03),'green':(.05,.55,.2),'blue':(.04,.25,.85),'white':(.9,.9,.85),'orange':(.95,.3,.03),'purple':(.5,.1,.6)}
wires=json.loads((H/'wire_routes.json').read_text());groups={}
for w in wires:groups.setdefault(w['harness'],[]).append(w)
asm=cq.Assembly(name='JK_BMS_RevJ_Wired')
for rec in records:
 name=rec['name'];s=parts[name];cols=materials.get(name,[rec['color']]);sub=cq.Assembly(name=name)
 for i,solid in enumerate(s.Solids()):sub.add(solid,name='body_'+str(i+1),color=cq.Color(*cols[min(i,len(cols)-1)]))
 asm.add(sub)
for hid,ww in groups.items():
 ss=cq.importers.importStep(str(H/hid/(hid+'_bodies.step'))).val().Solids();left=list(range(len(ss)))
 for w in ww:
  a=cq.Vertex.makeVertex(*w['points_mm'][0]);z=cq.Vertex.makeVertex(*w['points_mm'][-1]);idx=min(left,key=lambda k:ss[k].distance(a)+ss[k].distance(z));left.remove(idx);asm.add(ss[idx],name=w['id'],color=cq.Color(*colors[w['color']]))
asm.save(str(D/'JK_BMS_RevJ_Wired.step'))
print('ASSEMBLY_STEP_READY')
