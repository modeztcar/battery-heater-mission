from pathlib import Path
import json,shutil,cadquery as cq
R=Path(__file__).resolve().parents[1];D=R/'04_3D_Assembly_STEP';S=R/'05_SOLIDWORKS/STEP_Sources';V=R/'08_Instructions_Service/validation'
lib=D/'Component_Library'
old=lib/'KLS6_MF72_5D9_5ohm_3A'
if old.exists():shutil.move(str(old),str(R/'08_Instructions_Service/sources/NTC_5D9_superseded'))
n=lib/'KLS6_MF72_5D13_5ohm_5A';n.mkdir(exist_ok=True)
disc=cq.Solid.makeCylinder(6.75,6,cq.Vector(0,-3,6.75),cq.Vector(0,1,0))
lead1=cq.Solid.makeCylinder(.4,29,cq.Vector(-3.75,0,-25),cq.Vector(0,0,1));lead2=cq.Solid.makeCylinder(.4,29,cq.Vector(3.75,0,-25),cq.Vector(0,0,1))
ntc=cq.Compound.makeCompound([disc,lead1,lead2]);cq.exporters.export(ntc,str(n/'KLS6_MF72_5D13_5ohm_5A.step'))
(n/'README_UA.md').write_text('KLS MF72-5D13:5Ω/5A за каталогом, D13.5,T6,крок7.5,прямі виводи25. Форма покриття та переходів спрощена. Замінює раніше обраний5D9/3A відповідно до останнього уточнення користувача.\n')
queue=[]
def add(name,src,shape,category,assembly):
 dst=S/(name+'.step');shutil.copy2(src,dst)
 b=shape.BoundingBox();queue.append({'name':name,'source':str(dst.relative_to(R)),'native':'05_SOLIDWORKS/Parts/'+name+'.SLDPRT','category':category,'assembly':assembly,'expected_volume_mm3':shape.Volume(),'expected_bounds_mm':[b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax],'expected_solids':len(shape.Solids())})
for i,p in enumerate(sorted((D/'parts_STEP').glob('*.step')),1):
 shape=cq.Shape.importBrep(str(D/'parts_BREP'/(p.stem+'.brep')))
 add('P'+str(i).zfill(2)+'_'+p.stem,p,shape,'placed_part',True)
for p in sorted(lib.rglob('*.step')):
 # The relay folder contains the same model twice; export one authoritative copy.
 if p.parent.name=='Relay_FC65_cooler' and p.name!='Relay_FC65_5V_30A_Detailed.step':continue
 name='LIB_'+p.stem
 if any(x['name']==name for x in queue):continue
 add(name,p,cq.importers.importStep(str(p)).val(),'library_part',False)
for p in sorted((R/'03_Wires_Harnesses').glob('*/*_bodies.step')):
 hid=p.parent.name;add('WIRE_'+hid,p,cq.importers.importStep(str(p)).val(),'harness',True)
(V/'solidworks_conversion_queue.json').write_text(json.dumps(queue,ensure_ascii=False,indent=2))
print('Native conversions',len(queue),'assembly components',sum(q['assembly'] for q in queue))
