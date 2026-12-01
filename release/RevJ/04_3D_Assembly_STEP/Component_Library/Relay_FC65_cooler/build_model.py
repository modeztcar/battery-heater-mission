"""Photo reconstruction, not manufacturer CAD. Millimetres; see README_UA.md."""
from pathlib import Path
import json, math
import cadquery as cq

OUT = Path(__file__).resolve().parent
RED=(.68,.055,.035); BLUE=(.025,.25,.68); BLACK=(.045,.045,.05)
SILVER=(.72,.74,.76); GOLD=(.67,.48,.12); WHITE=(.91,.91,.84)
A=cq.Assembly(name='FC65_5V_30A_photo_reconstruction')
parts=[]
def add(name, shape, color):
    if isinstance(shape,cq.Workplane): shape=shape.val()
    assert shape.isValid(), name
    A.add(shape,name=name,color=cq.Color(*color))
    parts.append((name,shape,color))
    return shape
def box(x,y,z,l,w,h):
    return cq.Solid.makeBox(l,w,h,cq.Vector(x,y,z))
def cyl(x,y,z,r,h,axis=(0,0,1)):
    return cq.Solid.makeCylinder(r,h,cq.Vector(x,y,z),cq.Vector(*axis))
def text(name,string,x,y,z,size=1.2,color=WHITE):
    s=cq.Workplane('XY').text(string,size,.02,font='DejaVu Sans',halign='left',valign='bottom',combine=True).val()
    add(name,s.translate((x,y,z)),color)

# Seller: PCB 50 x 33, holes diameter 3, pitches 44 x 28.
# Photo-estimated PCB thickness and location within total 24 mm envelope.
pcb=cq.Workplane('XY').box(50,33,1.6,centered=(False,False,False)).edges('|Z').fillet(1.8).val().translate((0,0,2))
for x in (3,47):
    for y in (2.5,30.5): pcb=pcb.cut(cyl(x,y,1.9,1.5,1.8))
add('PCB_red_50x33_t1p6_ASSUMED',pcb,RED)

# Asymmetric relay shell and moulded lid seams, estimated from both photographs.
outline=[(13.6,15),(16.1,15),(16.1,.25),(39,.25),(39,19.5),(44,19.5),(44,32.75),(13.6,32.75)]
body=cq.Workplane('XY').polyline(outline).close().extrude(20.3).val().translate((0,0,3.6))
try: body=cq.Workplane(obj=body).edges('|Z').fillet(.35).val()
except Exception: pass
add('Relay_blue_moulded_shell_PHOTO_ESTIMATE',body,BLUE)
lid=cq.Workplane('XY').polyline(outline).close().extrude(.10).val().translate((0,0,23.88))
add('Relay_lid_moulding_seam',lid,(.045,.30,.73))
add('Relay_moulded_round_boss',cyl(41.5,30.7,23.98,.65,.02),BLUE)
for i,(label,x,y,size) in enumerate([('SLA-05VDC-SL-C',17.2,19.2,1.65),('30A 250VAC / 30VDC',17.3,16.5,1.15),('1HP 120VAC',19,12.1,1.2),('30A 240VAC',19,8.8,1.2)]):
    text('Relay_legend_'+str(i),label,x,y,23.98,size)

def terminal(name,x,y,face):
    # Three 5.08 mm screw positions; screw recesses, wire entries and pins.
    b=box(x,y,3.6,8,15.24,10)
    for i in range(3):
        yy=y+2.54+i*5.08
        b=b.cut(cyl(x+4,yy,11.7,1.85,2.1))
        b=b.cut(box(x-.1 if face<0 else x+4.8,yy-1.65,5,3.3,3.3,3.6))
    add(name+'_blue_housing',b,BLUE)
    for i in range(3):
        yy=y+2.54+i*5.08
        screw=cyl(x+4,yy,11.73,1.47,.55).cut(box(x+1.9,yy-.22,12.02,4.2,.44,.4))
        add(name+'_screw_'+str(i+1),screw,SILVER)
        add(name+'_wire_clamp_'+str(i+1),box(x+1.6,yy-1.4,5.1,4.8,2.8,2.8),GOLD)
        add(name+'_pin_'+str(i+1),box(x+3.65,yy-.35,0,.7,.7,4.5),SILVER)
terminal('Control_DCplus_DCminus_IN',.8,9,-1)
terminal('Load_NO_COM_NC',40.2,4,1)

# Photo shows the optocoupler next to the control terminal and relay.
add('Optocoupler_SOP4_black_body',box(9.5,20.1,3.75,3.7,4.6,1.8),BLACK)
for j,y in enumerate((20.85,23.15)):
    for i,x in enumerate((8.8,13.2)):
        add('Optocoupler_lead_'+str(j*2+i),box(x,y,3.6,.7,.6,.3),SILVER)
text('Optocoupler_mark','817',9.8,21.7,5.56,.85)
add('Optocoupler_pin1_dot',cyl(10,24,5.55,.18,.025),WHITE)

def jumper(name,x,y,n):
    add(name+'_header_base',box(x,y,3.6,n*2.54,2.54,2.4),BLACK)
    for i in range(n):
        add(name+'_gold_pin_'+str(i),box(x+.95+i*2.54,y+.95,5.8,.64,.64,3.6),GOLD)
    cap=box(x+.17,y-.1,6,n*2.54-.34,2.74,2.8)
    for i in range(n): cap=cap.cut(box(x+.75+i*2.54,y+.65,7.3,1.04,1.1,1.6))
    add(name+'_removable_shunt',cap,BLACK)
jumper('High_Low_select',.8,26.1,3)
jumper('JD_power_link_1',3.7,5.1,2)
jumper('JD_power_link_2',3.7,2.6,2)

def smd(name,x,y,l=2,w=1,mark=None):
    add(name+'_body',box(x,y,3.64,l,w,.6),BLACK)
    for i,xx in enumerate((x-.3,x+l-.15)):
        add(name+'_termination_'+str(i),box(xx,y,3.6,.45,w,.55),SILVER)
    if mark: text(name+'_mark',mark,x+.12,y+.12,4.25,.48)
for n,x,y,m in [('R1',10.7,26.5,'222'),('R2',10.7,17.2,'102'),('R3',11,2.5,'102'),('R4',9.4,7.6,'102')]: smd(n,x,y,2,1,m)
add('Driver_transistor_SOT23',box(10.2,10.1,3.65,2,2.8,1.1),BLACK)
for i,(x,y) in enumerate([(9.65,10.4),(9.65,12),(12.2,11.2)]): add('Transistor_lead_'+str(i),box(x,y,3.6,.55,.5,.25),SILVER)
smd('Flyback_diode',14.1,7.8,1.2,2.4)
add('Diode_cathode_band',box(14.1,9.6,4.25,1.2,.2,.025),WHITE)
for name,x,y,color in [('Power_LED',5.6,30.3,(.1,.65,.25)),('Status_LED',5.6,.8,(.8,.13,.05))]:
    add(name+'_ceramic',box(x,y,3.6,2.6,1.25,.35),WHITE)
    add(name+'_lens',box(x+.65,y+.15,3.95,1.3,.95,.55),color)
    for i,xx in enumerate((x-.25,x+2.4)): add(name+'_pad_'+str(i),box(xx,y-.15,3.6,.5,1.55,.06),SILVER)

# Geometric silkscreen, no invented safety/certification marks.
for i,(label,x,y,size) in enumerate([('DC+',.4,7.4,.85),('DC-',.4,5.9,.85),('IN',.4,4.2,.85),('H / L',.7,29,.8),('NO',48.3,16.2,.85),('COM',47.1,11.1,.8),('NC',48.3,6,.85),('FC-65',17,30.7,1.0)]): text('PCB_legend_'+str(i),label,x,y,3.61,size)

# Backside solder joints: visible control/load terminals and relay pins.
for i,(x,y) in enumerate([(4.8,11.54),(4.8,16.62),(4.8,21.7),(44.2,6.54),(44.2,11.62),(44.2,16.7),(18,5),(20,28),(35,5),(35,28)]):
    ring=cyl(x,y,1.35,1.25,.65).cut(cyl(x,y,1.3,.4,.8))
    add('Backside_solder_joint_'+str(i),ring,SILVER)
text('Backside_model_legend','FC-65',22,14,1.97,1.5)

step=OUT/'Relay_FC65_5V_30A_Detailed.step'
A.export(str(step))
reimport=cq.importers.importStep(str(step)).val()
bb=reimport.BoundingBox()
report={'valid':reimport.isValid(),'components':len(parts),'solids_after_import':len(reimport.Solids()),'overall_mm':[bb.xlen,bb.ylen,bb.zlen], 'pcb_mm':[50,33,1.6], 'mounting_holes':{'diameter_mm':3,'centers_mm':[[3,2.5],[47,2.5],[3,30.5],[47,30.5]],'pitch_mm':[44,28]},'source':'https://prom.ua/ua/p3188130280-odnokanalnyj-relejnyj-modul.html','status':'Photo-based approximation; mounting pitches from seller; component geometry estimated'}
assert report['valid']
(OUT/'validation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')

# Render actual exported geometry via triangulation; no generated artwork.
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
fig=plt.figure(figsize=(13,8),facecolor='#eeeeee')
ax=fig.add_subplot(111,projection='3d',computed_zorder=True)
all_tris=[]; all_colors=[]
for name,s,color in parts:
    v,t=s.tessellate(.12,.2)
    tris=[[(v[j].x,v[j].y,v[j].z) for j in tri] for tri in t]
    all_tris.extend(tris); all_colors.extend([color]*len(tris))
ax.add_collection3d(Poly3DCollection(all_tris,facecolors=all_colors,shade=True,linewidths=0))
ax.set_xlim(0,50); ax.set_ylim(0,33); ax.set_zlim(0,27)
ax.set_box_aspect((50,33,27)); ax.view_init(elev=38,azim=-125)
ax.set_axis_off()
ax.set_xlim(0,50);ax.set_ylim(0,33);ax.set_zlim(0,25)
ax.set_box_aspect((50,33,25));ax.view_init(elev=53,azim=-138)
ax.set_axis_off()
fig.suptitle('FC-65 | 5V 30A | Photo-based CAD reconstruction',fontsize=16)
fig.text(.5,.04,'PCB 50 x 33 mm | mounting 44 x 28 mm, dia. 3 mm | geometry estimated from seller photos',ha='center',fontsize=10)
fig.savefig(OUT/'Relay_FC65_preview.png',dpi=160,bbox_inches='tight')
print(json.dumps(report,indent=2))
