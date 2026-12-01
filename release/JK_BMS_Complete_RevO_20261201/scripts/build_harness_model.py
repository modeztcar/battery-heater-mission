from pathlib import Path
import math,json,csv,shutil
import cadquery as cq
R=Path(__file__).resolve().parents[1];W=R.parent
D=R/'04_3D_Assembly_STEP';H=R/'03_Wires_Harnesses';V=R/'08_Instructions_Service/validation'
P=D/'parts_BREP';P.mkdir(exist_ok=True)
obsolete={'15_XT60_M2p5_5.5','15_XT60_M2p5_30.5'}
parts={p.stem:cq.Shape.importBrep(str(p)) for p in P.glob('*.brep') if p.stem not in obsolete}
for n in obsolete:
 for folder,ext in [(P,'.brep'),(D/'parts_STEP','.step')]:
  p=folder/(n+ext)
  if p.exists():p.unlink()
def box(x,y,z,a,b,c):return cq.Solid.makeBox(a,b,c,cq.Vector(x,y,z))
def cyl(x,y,z,r,h,axis=(0,0,1)):return cq.Solid.makeCylinder(r,h,cq.Vector(x,y,z),cq.Vector(*axis))
def vec(p):return cq.Vector(*p)
def path_round(points,radius):
 pts=[vec(p) for p in points];edges=[];last=pts[0]
 for i in range(1,len(pts)-1):
  a,b,c=pts[i-1:i+2];u=(b-a).normalized();v=(c-b).normalized();ang=math.acos(max(-1,min(1,u.dot(v))))
  if ang<.01 or math.pi-ang<.01:continue
  tangent=math.tan(ang/2);trim=min(radius*tangent,(b-a).Length*.30,(c-b).Length*.30);rr=trim/tangent
  q=b-u*trim;e=b+v*trim;w=(v-u*u.dot(v)).normalized();centre=q+w*rr;n=u.cross(v).normalized();rv=q-centre
  mid=centre+rv*math.cos(ang/2)+n.cross(rv)*math.sin(ang/2)+n*(n.dot(rv))*(1-math.cos(ang/2))
  if (q-last).Length>.001:edges.append(cq.Edge.makeLine(last,q))
  edges.append(cq.Edge.makeThreePointArc(q,mid,e));last=e
 if (pts[-1]-last).Length>.001:edges.append(cq.Edge.makeLine(last,pts[-1]))
 return cq.Wire.assembleEdges(edges)
colors={'red':(.82,.04,.04),'black':(.06,.06,.07),'yellow':(.96,.7,.03),'green':(.05,.55,.2),'blue':(.04,.25,.85),'white':(.9,.9,.85),'orange':(.95,.3,.03),'purple':(.5,.1,.6)}
wires=[];harness={}
def lead(hid,n,net,frm,to,pts,color='red',awg='20',od=1.9,service=12,terminal=10,inside=True,cut_kind='Відрізати за орієнтиром після примірки'):
 path=path_round(pts,5 if awg=='20' else 3)
 tangent=(vec(pts[1])-vec(pts[0])).normalized();profile=cq.Wire.makeCircle(od/2,vec(pts[0]),tangent)
 try:shape=cq.Solid.sweep(profile,[],path,isFrenet=True)
 except Exception:
  shape=cq.Workplane(cq.Plane(origin=vec(pts[0]),normal=tangent)).circle(od/2).sweep(cq.Workplane(obj=path),isFrenet=True).val()
 length=path.Length();cut=math.ceil((length+service+terminal)/5)*5
 record={'id':f'{hid}-{n:02d}','harness':hid,'net':net,'from':frm,'to':to,'color':color,'AWG':awg,'outer_diameter_mm':od,'route_mm':round(length,1),'service_allowance_mm':service,'termination_allowance_total_mm':terminal,'cut_length_mm':cut,'inside_case':inside,'cut_note':cut_kind,'points_mm':pts}
 wires.append(record);harness.setdefault(hid,[]).append((record,shape));print(record['id'],round(length,1),cut,flush=True)

# Power circuit. Terminal coordinates are estimates from component models and must be checked on hardware.
lead('H01_POWER_IN',1,'BAT58','PG7-1 / АКБ+','FU1 / вхід',[(149,29,14.46),(136,29,11),(125,23,11),(127,12.42,14.46)])
lead('H01_POWER_IN',2,'GND','PG7-2 / АКБ−','SP_GND',[(149,45.5,14.46),(135,47,9),(131,59,9),(130,64,10)],color='black')
lead('H02_58V_BRANCH',1,'58V_FUSED','FU1 / вихід','SP_58V',[(137,18.5,14.46),(136,23,13),(131,25,11)])
lead('H02_58V_BRANCH',2,'58V_FUSED','SP_58V','K1 COM',[(131,25,11),(132,30,10),(131,39,8),(125,41.12,7.6)])
lead('H02_58V_BRANCH',3,'58V_FUSED','SP_58V','RT1 / вхід',[(131,25,11),(123,26,10),(99,26,16),(84,24,17.8),(83,20,18)])
lead('H03_DCDC_INPUT',1,'DCDC_VIN','RT1 / вихід','TPS54560 VIN+',[(90.5,20,18),(77,20,17),(77,10,10),(80.5,8.5,6.6)],od=1.7)
lead('H03_DCDC_INPUT',2,'GND','SP_GND','TPS54560 VIN−',[(130,64,10),(72,64.5,9),(72,26,9),(76,24,8),(80.5,23.5,6.6)],color='black',od=1.7)
lead('H04_5V_CARRIER',1,'+5V','TPS54560 OUT+','J3.1 +5V',[(118.5,10.5,6.6),(121,8,9),(121,3.7,9),(20,3.7,9),(20,15.5,13.2)],awg='24',od=1.3,service=15)
lead('H04_5V_CARRIER',2,'GND','TPS54560 OUT−','J3.2 GND',[(118.5,23.5,6.6),(123,24.5,9),(123,3.7,11),(15,3.7,11),(15,15.5,13.2)],color='black',awg='24',od=1.3,service=15)
lead('H05_HEATER_OUT',1,'58V_HEAT','K1 NO','XT60E-M / +',[(125,46.2,7.6),(131,49,10),(138,52,15),(145.2,60.71,18.1)])
lead('H05_HEATER_OUT',2,'GND','SP_GND','XT60E-M / −',[(130,64,10),(138,65,10),(143,63,10.9),(145.2,60.71,10.9)],color='black')

# Existing electrical pin order from the saved KiCad board; mechanical exits at each module are estimates.
for i,(net,color) in enumerate([('GND','black'),('+3V3','red'),('TFT_SCK','yellow'),('TFT_MOSI','green'),('TFT_RST','blue'),('TFT_DC','white'),('TFT_CS','orange')]):
 sx=27-2.5*i;ex=30.24-2.54*i
 lead('H06_TFT',i+1,net,f'J4.{i+1}',f'TFT {i+1} / {net}',[(sx,25.5,18.3),(sx,30,21),(ex,36,21.5),(ex,40.7,22.8)],color=color,awg='26',od=1.05,service=25,terminal=10)
for i,(net,color) in enumerate([('GND','black'),('ONEWIRE','yellow'),('+3V3','red')]):
 sx=28-2.5*i;ey=51+(i-1)*.9
 lead('H07_SENSOR',i+1,net,f'J5.{i+1}',f'PG7-3 / TS1 {net}',[(sx,38.5,18.3),(sx,42,20),(9,45+i,20),(7,ey,15.5),(5.5,ey,15.5)],color=color,awg='26',od=1.05,service=20,terminal=8,cut_kind='Внутрішній припуск зонда; повний заводський кабель за цим числом не обрізати')
for i,(net,color) in enumerate([('GND','black'),('BTN_UP','green'),('BTN_DOWN','blue'),('BTN_OK','white')]):
 sx=30-2.5*i;ex=40.937-3.5*i
 lead('H08_KEYS',i+1,net,f'J7.{i+1}',f'SW1 / {net}',[(sx,53.5,18.3),(sx+2,59+i*.5,19),(ex,62.5,19.2),(ex,48,21.4)],color=color,awg='26',od=1.05,service=25,terminal=10)
for i,(net,color,yend) in enumerate([('+5V','red',41.04),('GND','black',46.12),('RELAY_IN','yellow',51.2)]):
 lead('H09_RELAY_CTRL',i+1,net,f'J6.{i+1}',f'K1 / {net}',[(10,37.5+2.5*i,18.3),(12,40+1.4*i,21.4),(70,40+1.4*i,21.4),(73,44+2*i,15),(76.5,yend,7.6)],color=color,awg='26',od=1.05,service=18,terminal=10)

# External probe / thermal switch are shown to make every used control element visible.
probe=cyl(-110,51,15.5,3,50,(1,0,0));parts['23_TS1_DS18B20_probe']=probe
thermal=cq.Workplane('XY').box(20,7.5,3.7,centered=(False,True,False)).edges('|Z').fillet(1).val().translate((212,50,12))
parts['24_SK1_KSD9700_NC_external']=thermal
ntc=cyl(86.75,20,18,6.75,6)
parts['25_RT1_MF72_5D13_5ohm_5A']=ntc
# Two heat-shrunk split points; geometry is a routing proxy, not an approved joint process.
parts['26_SP58_heatshrink_reference']=cyl(131,25,8,2.1,6)
parts['27_SPGND_heatshrink_reference']=cyl(130,64,7,2.1,6)
parts['28_CS1_100nF_near_probe']=cq.Compound.makeCompound([box(6.5,50.4,14.8,2,1.25,.8),box(6.4,50.35,14.75,.35,1.35,.85),box(8.15,50.35,14.75,.35,1.35,.85)])
tray=box(78.5,4.5,3.5,41,21,1.5)
for x,y,a,b in [(77.7,3.7,42.6,.8),(77.7,25.5,42.6,.8),(77.7,4.5,.8,21),(119.5,4.5,.8,21)]:tray=tray.fuse(box(x,y,3.5,a,b,2.8))
# Clearance reliefs for existing lower-cover bosses; retain 0.3 mm assembly gap.
cover=parts['02_Lower_cover_RevD']
for dx,dy in [(0,0),(.3,0),(-.3,0),(0,.3),(0,-.3)]:tray=tray.cut(cover.translate((dx,dy,0)))
parts['29_TPS54560_printed_tray']=tray
for i,(net,color) in enumerate([('GND','black'),('ONEWIRE','yellow'),('+3V3','red')]):
 lead('EXT01_PROBE',i+1,net,'TS1 / кабель',f'PG7-3 / {net}',[(-60,51+(i-1)*.9,15.5),(-40,49+(i-1)*.9,15.5),(-20,51+(i-1)*.9,15.5),(-5.5,51+(i-1)*.9,15.5)],color=color,awg='26',od=1.05,service=0,terminal=0,inside=False,cut_kind='Лише показаний зовнішній відрізок; заводська довжина зонда не задана')
lead('EXT02_THERMAL',1,'HEAT_TO_SK1','XT60E-M / + зовні','SK1 / вхід',[(162,60.71,18.1),(177,65,17),(197,52,14),(212,48.2,13.85)],awg='20',od=1.9,service=0,terminal=0,inside=False,cut_kind='Зовнішній оглядовий відрізок; не входить у внутрішню нарізку')
lead('EXT02_THERMAL',2,'HEAT_AFTER_SK1','SK1 / вихід','До нагрівача / +',[(212,51.8,13.85),(199,57,13.85),(216,64,13.85),(246,64,13.85)],awg='20',od=1.9,service=0,terminal=0,inside=False,cut_kind='Зовнішній оглядовий відрізок; довжину до нагрівача виміряти')
lead('EXT03_HEATER_RETURN',1,'GND','XT60E-M / − зовні','До нагрівача / −',[(162,60.71,10.9),(179,67,10.9),(218,68,10.9),(246,68,10.9)],color='black',awg='20',od=1.9,service=0,terminal=0,inside=False,cut_kind='Зовнішній оглядовий відрізок; довжину до нагрівача виміряти')

partmeta=[];asm=cq.Assembly(name='JK_BMS_RevF_Wired')
for n,s in parts.items():
 s.exportBrep(str(P/(n+'.brep')));out=D/'parts_STEP';out.mkdir(exist_ok=True);cq.exporters.export(s,str(out/(n+'.step')))
 i=int(n[:2]);color=(.55,.58,.64) if i in [1,2,9] else (.1,.35,.18) if i in [3,7,22] else (.1,.25,.65) if i in [4,10] else (.9,.65,.1) if i in [14,16] else (.2,.2,.22)
 asm.add(s,name=n,color=cq.Color(*color));bb=s.BoundingBox();partmeta.append({'name':n,'file':str((out/(n+'.step')).relative_to(R)),'color':color,'bounds_mm':[bb.xmin,bb.ymin,bb.zmin,bb.xmax,bb.ymax,bb.zmax]})
for hid,items in harness.items():
 ha=cq.Assembly(name=hid);group=[]
 for wr,s in items:ha.add(s,name=wr['id'],color=cq.Color(*colors[wr['color']]));asm.add(s,name=wr['id'],color=cq.Color(*colors[wr['color']]));group.append(s)
 hd=H/hid;hd.mkdir(exist_ok=True);ha.save(str(hd/(hid+'.step')))
 cq.exporters.export(cq.Compound.makeCompound(group),str(hd/(hid+'_bodies.step')))
 (hd/'wire_list.json').write_text(json.dumps([w for w,s in items],ensure_ascii=False,indent=2))
 (hd/'README_UA.md').write_text('# '+hid+'\n\nОрієнтовна кабельна збірка за 3D-компонуванням. Довжини по осі траєкторії, припуски сервісу та кінцевих з’єднань наведені окремо. Колір умовний; контакти визначаються таблицею. Остаточну нарізку звірити на зібраному корпусі.\n')
asm.save(str(D/'JK_BMS_RevF_Wired.step'))
(V/'placed_parts.json').write_text(json.dumps(partmeta,ensure_ascii=False,indent=2))
(H/'wire_routes.json').write_text(json.dumps(wires,ensure_ascii=False,indent=2))
with (H/'Wire_lengths_inside.csv').open('w',encoding='utf-8-sig',newline='') as f:
 fields=['id','harness','net','from','to','color','AWG','route_mm','service_allowance_mm','termination_allowance_total_mm','cut_length_mm','cut_note']
 wr=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');wr.writeheader();wr.writerows([w for w in wires if w['inside_case']])
totals={}
for wr in wires:
 if wr['inside_case']:totals[wr['AWG']]=totals.get(wr['AWG'],0)+wr['cut_length_mm']
(H/'length_summary.json').write_text(json.dumps({'internal_wires':sum(w['inside_case'] for w in wires),'cut_totals_mm_by_AWG':totals,'note':'Орієнтовно, включено сервіс і закінцівки; зовнішні відрізки виключено.'},ensure_ascii=False,indent=2))
print('Finished:',len(parts),'parts',len(wires),'wires',totals,flush=True)
