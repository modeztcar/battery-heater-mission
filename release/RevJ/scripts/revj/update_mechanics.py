"""RevJ measured mounting changes. Inputs are the immutable, released RevH package.

Do not scale bought parts. PG7 nominal 12 mm neck is a separately labelled
reference variant, not a false manufacturer model of the 12.5 mm Weidmuller.
"""
from pathlib import Path
import json, math, shutil, csv, hashlib, zipfile
import cadquery as cq
from OCP.gp import gp_Trsf
from OCP.ShapeFix import ShapeFix_ShapeTolerance
from OCP.TopAbs import TopAbs_SHAPE

R=Path(__file__).resolve().parents[2]
B=R.parent/'JK_BMS_Complete_RevH_Offline_20261129'
D=R/'04_3D_Assembly_STEP'; P=D/'parts_BREP'
V=R/'08_Instructions_Service/validation'; O=V/'RevJ'
H=R/'03_Wires_Harnesses'
base_records=json.loads((B/'08_Instructions_Service/validation/placed_parts.json').read_text())
records=json.loads(json.dumps(base_records))
parts={p['name']:cq.Shape.importBrep(str(B/'04_3D_Assembly_STEP/parts_BREP'/(p['name']+'.brep'))) for p in records}
palette=json.loads((B/'08_Instructions_Service/validation/RevH/materials.json').read_text())
aliases={}; changed={}; library={}
L=155.8600862827185; cx=37.930043; cy=22.5; xty=60.712967424

def js(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2))
def bounds(s):
 b=s.BoundingBox();return [b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]
def box(x,y,z,dx,dy,dz):return cq.Solid.makeBox(dx,dy,dz,cq.Vector(x,y,z))
def cyl(r,h,x=0,y=0,z=0,d=(0,0,1)):return cq.Solid.makeCylinder(r,h,cq.Vector(x,y,z),cq.Vector(*d))
def transform(s,m,t):
 ShapeFix_ShapeTolerance().LimitTolerance(s.wrapped,1e-5,0,TopAbs_SHAPE)
 tr=gp_Trsf();tr.SetValues(*[v for i in range(3) for v in list(m[i])+[t[i]]]);return s.moved(cq.Location(tr))
def replace(old,new,s,cols=None):
 assert s.isValid(),new
 parts.pop(old);parts[new]=s;changed[new]=s;aliases[old]=new
 if cols:palette[new]=cols
 elif old in palette:palette[new]=palette.pop(old)
 for rec in records:
  if rec['name']==old:
   rec.update(name=new,file='04_3D_Assembly_STEP/parts_STEP/'+new+'.step',bounds_mm=bounds(s));break
 else:raise AssertionError(old)
def add(name,s,color):
 assert s.isValid(),name
 parts[name]=s;changed[name]=s;palette[name]=[color]
 records.append(dict(name=name,file='04_3D_Assembly_STEP/parts_STEP/'+name+'.step',color=color,bounds_mm=bounds(s)))
def export(s,path):path.parent.mkdir(parents=True,exist_ok=True);cq.exporters.export(s,str(path))

# Display measured by the owner; 1.20 mm PCB and header position from GoldenMorning.
# The 52 x 36.5 envelope deliberately follows the owner's actual module, rather
# than shrinking it to the smaller nominal manufacturer's BL drawing.
holes=[(cx+a,cy+b) for a in [-29,29] for b in [-14,14]]
pcb=box(cx-31,cy-37.25/2,22.9,62,37.25,1.2)
for x,y in holes:pcb=pcb.cut(cyl(1.25,2,x,y,22.5))
frame=box(cx-26,cy-18.25,24.1,52,36.5,2.2)
# Empty plated solder holes: H06 is soldered directly; no 12.1 mm straight header.
# Pad row is 2.8 mm from the short edge and has the documented 2.54 mm pitch.
pad_x=cx-31+2.8; pad_y0=cy-37.25/2+10.72
pad_y=[pad_y0+2.54*i for i in range(7)]
pads=[]
for y in pad_y:
 pcb=pcb.cut(cyl(.4,2,pad_x,y,22.5))
 pads.append(cyl(.8,.025,pad_x,y,22.875).cut(cyl(.4,.05,pad_x,y,22.87)))
lcd=cq.Compound.makeCompound([pcb,frame]+pads)
replace('05_TFT_ST7789_2inch_ENVELOPE','05_TFT_GMT02002_58x28_RevJ',lcd,[[.06,.30,.18],[.09,.10,.12]]+[[.72,.56,.19]]*7)
active=box(cx-20.4,cy-15.3,26.3,40.8,30.6,.1)
replace('06_TFT_active_area','06_TFT_active_area_RevJ',active,[[.035,.20,.31]])
library['TFT_GMT020_02_7P']=lcd.translate((-cx,-cy,-22.9))

# New display pocket, top glass lip and four integral fixing posts.
upper=parts['01_Upper_case_RevD']
upper=upper.fuse(box(cx-33,cy-20,26.5,66,40,2.5))
upper=upper.cut(box(cx-31.2,cy-18.825,21.5,62.4,37.65,2.6))
upper=upper.fuse(box(cx-28.2,cy-20.2,28.8,56.4,40.4,1.7))
upper=upper.cut(box(cx-26.2,cy-18.45,24.0,52.4,36.9,2.6))
upper=upper.cut(box(cx-25,cy-17,26.3,50,34,5))
upper=upper.cut(box(cx-26.2,cy-18.2,28.3,52.4,36.4,4))
for x,y in holes:
 upper=upper.fuse(cyl(2.4,2.5,x,y,24.1))
 # M2 tap pilot, blind; screw M2 x 5 ends at 27.9, below exterior.
 upper=upper.cut(cyl(.8,4.15,x,y,24.0))

# Restore only old wall holes, then machine the owner's nominal diameter exactly.
pgposes=[(L,29,14.460558784,1),(L,45.5,14.460558784,1),(0,51,15.5,-1)]
for x,y,z,sign in pgposes:
 upper=upper.fuse(box(L-2.5 if sign==1 else 0,y-7,z-7,2.5,14,14))
 upper=upper.cut(cyl(6,4,L-3 if sign==1 else -1,y,z,(1,0,0)))

# XT60E-M rear flange must sit against the INNER face of the 2.5 mm end wall.
# Its 27.18 mm flange needs local roof relief, and matching lower-cover relief.
upper=upper.fuse(box(148,53.5,26.4,L-148,14.5,4.1))
upper=upper.fuse(box(L-2.5,53.5,1.25,2.5,14.5,26.5))
xt_pocket=box(L-6.7,xty-6.2,.71,4.2,12.4,27.58)
upper=upper.cut(xt_pocket)
upper=upper.cut(box(L-3,xty-4.25,6.5,5,8.5,16))
for z in [4.25,24.75]:upper=upper.cut(cyl(1.4,5,L-3,xty,z,(1,0,0)))
upper=upper.clean()
lower=parts['02_Lower_cover_RevD'].cut(xt_pocket).clean()
replace('01_Upper_case_RevD','01_Upper_case_RevJ',upper)
replace('02_Lower_cover_RevD','02_Lower_cover_RevJ',lower)

glass=box(cx-26,cy-18,28.45,52,36,2)
add('30_Protective_glass_52x36x2_RevJ',glass,[.58,.84,.91])
shim=box(-26,-18,0,52,36,1).cut(box(-25,-17,-.1,50,34,1.2))
library['Glass_spacer_52x36x1_RevJ']=shim
export(shim,R/'05_Print_STL/Glass_spacer_52x36x1_RevJ.stl')
for i,(x,y) in enumerate(holes,1):
 # DIN 7985 M2x5, simplified smooth nominal shank; thread is not modelled.
 screw=cyl(1,5,x,y,22.9).fuse(cyl(2,1.6,x,y,21.3))
 cross=box(x-1.25,y-.3,21.29,2.5,.6,.9).fuse(box(x-.3,y-1.25,21.29,.6,2.5,.9))
 screw=screw.cut(cross)
 add(f'31_TFT_M2x5_{i}_RevJ',screw,[.62,.65,.69])

# PG7 reference variant: change the neck only, not caps, cable seal or overall size.
g=cq.importers.importStep(str(B/'04_3D_Assembly_STEP/Component_Library/PG7_cable_gland/PG7_cable_gland.step')).val()
ss=g.Solids();assert len(ss)==5
neck_mask=cyl(15,8).cut(cyl(6,8))
body=ss[2].cut(neck_mask)
rad=15/math.sqrt(3)
nut=cq.Workplane('XY').polyline([(rad*math.cos(math.radians(30+60*i)),rad*math.sin(math.radians(30+60*i))) for i in range(6)]).close().extrude(2.8).val().cut(cyl(6.05,2.8)).translate((0,0,.6))
washer=cyl(8.25,2,z=6).cut(cyl(6.05,2,z=6))
gland=cq.Compound.makeCompound([ss[0],ss[1],body,nut,washer])
assert gland.isValid();library['PG7_cable_gland']=gland
for i,(x,y,z,sign) in enumerate(pgposes,1):
 s=transform(gland,[[0,0,sign],[1,0,0],[0,sign,0]],(x-sign*6,y,z))
 replace(f'11_PG7_{i}_Detailed_RevH',f'11_PG7_{i}_D12_reference_RevJ',s,[[.15,.17,.19]]*3+[[.65,.69,.73],[.05,.06,.07]])

# XT60 detail is preserved, only translated by -6.5 mm to inside mounting.
replace('14_XT60E_M_Detailed_RevH','14_XT60E_M_Inside_RevJ',parts['14_XT60E_M_Detailed_RevH'].translate((-6.5,0,0)))
replace('14_XT60E_M_male_contacts','14_XT60E_M_male_contacts_RevJ',parts['14_XT60E_M_male_contacts'].translate((-6.5,0,0)))
for z in [4.25,24.75]:
 screw=cyl(1.25,6,L-6,xty,z,(1,0,0)).fuse(cyl(2.25,2.5,L,xty,z,(1,0,0)))
 socket=cq.Workplane('YZ',origin=(L+1,xty,z)).polygon(6,2/math.cos(math.pi/6)).extrude(2).val()
 screw=screw.cut(socket)
 replace(f'15_XT60_M2p5_{z}',f'15_XT60_M2p5x6_{z}_RevJ',screw,[[.2,.2,.22]])
library['Screw_M2p5_XT60']=screw.translate((-L,-xty,-z))

# Lengthen the removable DC/DC bay by 0.50 mm, symmetrically; PCB remains 40x20.
tray=box(78.25,4.5,3.5,41.5,21,1.5)
for args in [(77.45,3.7,3.5,.8,22.6,2.8),(119.75,3.7,3.5,.8,22.6,2.8),(78.25,3.7,3.5,41.5,.8,2.8),(78.25,25.5,3.5,41.5,.8,2.8)]:tray=tray.fuse(box(*args))
for dx,dy in [(0,0),(.3,0),(-.3,0),(0,.3),(0,-.3)]:tray=tray.cut(lower.translate((dx,dy,0)))
tray=tray.clean()
replace('29_TPS54560_printed_tray','29_TPS54560_tray_Lplus0p5_RevJ',tray)

# Rebuild only moved wire endpoints and the corrected short-edge TFT solder row.
ns={};source=(R/'scripts/build_harness_model.py').read_text();exec(source[source.index('def vec('):source.index("colors={'red'")],{'cq':cq,'math':math},ns)
path_round=ns['path_round'];path_round.__globals__.update(ns)
def tube(pts,od,r=5):
 path=path_round(pts,r);t=(cq.Vector(*pts[1])-cq.Vector(*pts[0])).normalized()
 s=cq.Solid.sweep(cq.Wire.makeCircle(od/2,cq.Vector(*pts[0]),t),[],path,isFrenet=True)
 assert s.isValid();return s,path.Length()
wires=json.loads((B/'03_Wires_Harnesses/wire_routes.json').read_text());groups={}
newpoints={
 'H05_HEATER_OUT-01':[(125,46.2,7.6),(131,49,10),(135,52,15),(L-16.1,xty,18.1)],
 'H05_HEATER_OUT-02':[(130,64,10),(134,65,10),(137,63,10.9),(L-16.1,xty,10.9)],
 'EXT02_THERMAL-01':[(L+.5,xty,18.1),(181,71,18),(199,78.2,13.85),(212,78.2,13.85)],
 'EXT03_HEATER_RETURN-01':[(L+.5,xty,10.9),(179,70,10.9),(218,100,10.9),(246,100,10.9)]}
for i,w in enumerate([w for w in wires if w['harness']=='H06_TFT']):
 start=w['points_mm'][0];y=pad_y[i]
 newpoints[w['id']]=[start,(start[0],start[1],21),(pad_x,y,21.4),(pad_x,y,22.875)]
colors={'red':(.82,.04,.04),'black':(.06,.06,.07),'yellow':(.96,.7,.03),'green':(.05,.55,.2),'blue':(.04,.25,.85),'white':(.9,.9,.85),'orange':(.95,.3,.03),'purple':(.5,.1,.6)}
wirechanges=[];changed_harnesses=set()
for w in wires:groups.setdefault(w['harness'],[]).append(w)
for hid,ww in groups.items():
 if not any(w['id'] in newpoints for w in ww):continue
 changed_harnesses.add(hid)
 ss=cq.importers.importStep(str(B/'03_Wires_Harnesses'/hid/(hid+'_bodies.step'))).val().Solids();left=list(range(len(ss)));out=[];asm=cq.Assembly(name=hid)
 for w in ww:
  a=cq.Vertex.makeVertex(*w['points_mm'][0]);z=cq.Vertex.makeVertex(*w['points_mm'][-1]);idx=min(left,key=lambda k:ss[k].distance(a)+ss[k].distance(z));left.remove(idx);s=ss[idx]
  if w['id'] in newpoints:
   before={k:w[k] for k in ['route_mm','cut_length_mm','points_mm']};pts=newpoints[w['id']]
   s,length=tube(pts,w['outer_diameter_mm'],3 if hid=='H06_TFT' else 5)
   w.update(points_mm=pts,route_mm=round(length,1),cut_length_mm=math.ceil((length+w['service_allowance_mm']+w['termination_allowance_total_mm'])/5)*5)
   wirechanges.append(dict(id=w['id'],before=before,after={k:w[k] for k in before}))
  out.append(s);asm.add(s,name=w['id'],color=cq.Color(*colors[w['color']]))
 asm.save(str(H/hid/(hid+'.step')));export(cq.Compound.makeCompound(out),H/hid/(hid+'_bodies.step'));js(H/hid/'wire_list.json',ww)
js(H/'wire_routes.json',wires);js(O/'wire_changes.json',wirechanges)
with (H/'Wire_lengths_inside.csv').open('w',encoding='utf-8-sig',newline='') as f:
 writer=csv.DictWriter(f,fieldnames=['id','harness','net','from','to','color','AWG','route_mm','service_allowance_mm','termination_allowance_total_mm','cut_length_mm','cut_note'],extrasaction='ignore');writer.writeheader();writer.writerows([w for w in wires if w['inside_case']])
js(H/'length_summary.json',dict(internal_wires=sum(w['inside_case'] for w in wires),cut_totals_mm_by_AWG={g:sum(w['cut_length_mm'] for w in wires if w['inside_case'] and w['AWG']==g) for g in ['20','24','26']},note='RevJ: preliminary cut lengths; fit before cutting.'))

# Save current parts and remove superseded geometry only in the new revision.
for old,new in aliases.items():
 if old!=new:
  for folder,ext in [(P,'.brep'),(D/'parts_STEP','.step')]: (folder/(old+ext)).unlink(missing_ok=True)
for name,s in changed.items():s.exportBrep(str(P/(name+'.brep')));export(s,D/'parts_STEP'/(name+'.step'))
for name in ['01_Upper_case_RevJ','02_Lower_cover_RevJ','29_TPS54560_tray_Lplus0p5_RevJ']:
 export(parts[name],R/'05_Print_STL'/(name+'.stl'))
for old in ['01_Upper_case_RevD','02_Lower_cover_RevD','29_TPS54560_printed_tray']:(R/'05_Print_STL'/(old+'.stl')).unlink(missing_ok=True)
for name,s in library.items():export(s,D/'Component_Library'/name/(name+'.step'))
js(V/'placed_parts.json',records);js(O/'materials.json',palette);js(O/'aliases.json',aliases)

# Stable per-component source paths in a NEW revision; unchanged binaries copied verbatim.
queue=json.loads((B/'08_Instructions_Service/validation/solidworks_conversion_queue.json').read_text());native_changed=[];provenance=[]
for q in queue:
 old=dict(q);s=None;src=None
 if q['category']=='placed_part':
  oldpart='29_TPS54560_printed_tray' if q['name'].startswith('P48_') else q['name'][4:];newpart=aliases.get(oldpart,oldpart)
  if newpart in changed:q['name']=q['name'][:4]+newpart;s=parts[newpart];src=D/'parts_STEP'/(newpart+'.step')
 elif q['category']=='library_part' and q['name'][4:] in library:
  s=library[q['name'][4:]];src=D/'Component_Library'/q['name'][4:]/(q['name'][4:]+'.step')
 elif q['category']=='harness' and q['name'][5:] in changed_harnesses:
  src=H/q['name'][5:]/(q['name'][5:]+'_bodies.step');s=cq.importers.importStep(str(src)).val()
 q['source']='05_SOLIDWORKS/STEP_Sources/'+q['name']+'_RevJ.step'
 q['native']='05_SOLIDWORKS/Parts/'+q['name']+'_RevJ.SLDPRT'
 shutil.copy2(src if src else B/old['source'],R/q['source'])
 if s is not None:
  q.update(expected_volume_mm3=s.Volume(),expected_bounds_mm=bounds(s),expected_solids=len(s.Solids()));native_changed.append(q)
 else:
  shutil.copy2(B/old['native'],R/q['native']);provenance.append(dict(name=q['name'],source=old['native'],destination=q['native'],sha256=hashlib.sha256((R/q['native']).read_bytes()).hexdigest()))
for i,rec in enumerate(records[len(base_records):],49):
 name=rec['name'];s=parts[name]
 q=dict(name=f'P{i:02d}_'+name,source=f'05_SOLIDWORKS/STEP_Sources/P{i:02d}_{name}_RevJ.step',native=f'05_SOLIDWORKS/Parts/P{i:02d}_{name}_RevJ.SLDPRT',category='placed_part',assembly=True,expected_volume_mm3=s.Volume(),expected_bounds_mm=bounds(s),expected_solids=len(s.Solids()))
 shutil.copy2(D/'parts_STEP'/(name+'.step'),R/q['source']);queue.append(q);native_changed.append(q)
name='Glass_spacer_52x36x1_RevJ';s=library[name]
q=dict(name='LIB_'+name,source=f'05_SOLIDWORKS/STEP_Sources/LIB_{name}_RevJ.step',native=f'05_SOLIDWORKS/Parts/LIB_{name}_RevJ.SLDPRT',category='library_part',assembly=False,expected_volume_mm3=s.Volume(),expected_bounds_mm=bounds(s),expected_solids=len(s.Solids()))
shutil.copy2(D/'Component_Library'/name/(name+'.step'),R/q['source']);queue.append(q);native_changed.append(q)
keep_native={Path(q['native']).name for q in queue};keep_source={Path(q['source']).name for q in queue}
for p in (R/'05_SOLIDWORKS/Parts').glob('*.SLDPRT'):
 if p.name not in keep_native:p.unlink()
for p in (R/'05_SOLIDWORKS/STEP_Sources').glob('*.step'):
 if p.name not in keep_source:p.unlink()
js(V/'solidworks_conversion_queue.json',queue);js(O/'native_changed_queue.json',native_changed);js(O/'unchanged_native_provenance.json',provenance)
js(O/'design_parameters.json',dict(case_length=L,case_width=70,case_main_roof_z=29,case_bezel_roof_z=30.5,pg_hole_diameter=12,pg_neck_reference_diameter=12,lcd_center=[cx,cy],lcd_pcb=[62,37.25,1.2],lcd_frame=[52,36.5,2.2],lcd_holes=holes,lcd_hole_diameter=2.5,lcd_post_pilot_diameter=1.6,lcd_post_tap='M2x0.4',lcd_inner_cavity=[52.4,36.9],view_opening=[50,34],cover_glass=[52,36,2],glass_recess=[52.4,36.4,2.2],glass_seat_floor_z=28.3,glass_bottom_z=28.45,glass_adhesive_gap=.15,glass_1mm_optional_spacer=1,xt60_mount='inside',xt60_inner_wall_x=L-2.5,xt60_translation=[-6.5,0,0],xt60_panel_opening=[8.5,16],xt60_hole_pitch=20.5,xt60_hole_diameter=2.8,dcdc_bay_before=41,dcdc_bay_after=41.5,dcdc_outer_before=42.6,dcdc_outer_after=43.1,placed_parts=len(records),native_sources=len(queue),native_assembly_components=sum(q['assembly'] for q in queue),native_changed=len(native_changed),physical_fit='not_tested'))
print('REV_I_GEOMETRY',len(records),'placed',len(queue),'source parts',len(native_changed),'native conversions',flush=True)
