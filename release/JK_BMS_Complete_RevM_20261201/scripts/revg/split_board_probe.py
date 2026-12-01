from pathlib import Path
import re,json,cadquery as cq,math
R=Path('/home/adom/project/JK_BMS_Complete_RevG_Offline_20261127');file=R/'06_KiCad_Gerber/Carrier_RevD/2d-layouts/JK_BMS_Carrier_RevD.kicad_pcb'
tokens=re.findall(r'"(?:\\.|[^"\\])*"|\(|\)|[^\s()]+',file.read_text());stack=[];root=None
for t in tokens:
 if t=='(':
  x=[]
  if stack:stack[-1].append(x)
  else:root=x
  stack.append(x)
 elif t==')':stack.pop()
 else:stack[-1].append(json.loads(t) if t.startswith('"') else t)
def child(x,name):return next((a for a in x if isinstance(a,list) and a and a[0]==name),None)
carrier=cq.Shape.importBrep(str(R/'04_3D_Assembly_STEP/parts_BREP/03_Carrier_RevD_JST_XA.brep'));actual=carrier.Solids();world=[]
for f in root:
 if not isinstance(f,list) or not f or f[0]!='footprint':continue
 model=child(f,'model')
 if model is None:continue
 ref=next(a[2] for a in f if isinstance(a,list) and a[:2]==['property','Reference']);at=child(f,'at');x,y=map(float,at[1:3]);angle=float(at[3]) if len(at)>3 else 0
 source=R/'06_KiCad_Gerber/Carrier_RevD/3d-models'/Path(model[1]).name;s=cq.importers.importStep(str(source)).val();xyz=lambda name:list(map(float,child(child(model,name),'xyz')[1:]));print(ref,at[1:],xyz('offset'),xyz('rotate'))
 assert xyz('scale')==[1,1,1];rot=xyz('rotate');off=xyz('offset');assert rot==[0,0,0] and off==[0,0,0]
 shape=s.rotate((0,0,0),(0,0,1),angle+180).translate((124-x,y-40.5,6.6))
 for solid in shape.Solids():world.append((ref,solid))
print('ACTUAL',len(actual),'MODELS',len(world))
remaining=list(range(len(actual)));out=[]
for ref,shape in world:
 c=shape.Center();best=min(remaining,key=lambda i:(actual[i].Center()-c).Length);dist=(actual[best].Center()-c).Length;v=abs(actual[best].Volume()-shape.Volume());print(ref,best,round(dist,5),round(v,5));out.append((ref,best,dist,v));remaining.remove(best)
print('LEFT',remaining)
(R/'00_Viewer/validation/pcb_solid_assignment_probe.json').write_text(json.dumps({'assignments':out,'unassigned':remaining},indent=2))
