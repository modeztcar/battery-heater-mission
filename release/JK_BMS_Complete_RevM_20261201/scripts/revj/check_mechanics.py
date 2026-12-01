from pathlib import Path
import json,itertools,math,hashlib
import cadquery as cq
R=Path(__file__).resolve().parents[2];V=R/'08_Instructions_Service/validation';O=V/'RevJ'
rows=json.loads((V/'placed_parts.json').read_text());parts={x['name']:cq.Shape.importBrep(str(R/'04_3D_Assembly_STEP/parts_BREP'/(x['name']+'.brep'))) for x in rows}
par=json.loads((O/'design_parameters.json').read_text());aliases=json.loads((O/'aliases.json').read_text())
targets=set(aliases.values())|{n for n in parts if n.startswith(('30_','31_'))};checks=[];intentional=[]
def overlap(a,b):
 # Clip large enclosing shell geometry once; avoid repeating the whole shell
 # Boolean for every tiny component body inside its mostly empty bounding box.
 if len(a.Faces())>100 and len(b.Faces())<len(a.Faces()):
  bb=b.BoundingBox();a=a.intersect(cq.Solid.makeBox(bb.xlen+.02,bb.ylen+.02,bb.zlen+.02,cq.Vector(bb.xmin-.01,bb.ymin-.01,bb.zmin-.01)))
 elif len(b.Faces())>100 and len(a.Faces())<len(b.Faces()):
  bb=a.BoundingBox();b=b.intersect(cq.Solid.makeBox(bb.xlen+.02,bb.ylen+.02,bb.zlen+.02,cq.Vector(bb.xmin-.01,bb.ymin-.01,bb.zmin-.01)))
 return sum(max(0,x.intersect(y).Volume()) for x in a.Solids() for y in b.Solids() if boxhit(x,y))
def boxhit(a,b):
 a=a.BoundingBox();b=b.BoundingBox()
 return not(a.xmin>b.xmax or b.xmin>a.xmax or a.ymin>b.ymax or b.ymin>a.ymax or a.zmin>b.zmax or b.zmin>a.zmax)
scopehash=hashlib.sha256(b''.join((R/'04_3D_Assembly_STEP/parts_BREP'/(n+'.brep')).read_bytes() for n in parts)).hexdigest()
cp=O/'fit_checkpoint.json';previous=json.loads(cp.read_text()) if cp.exists() else {}
done={(c['a'],c['b']):c for c in previous.get('checks',[]) } if previous.get('sourceHash')==scopehash else {}
for n,s in parts.items():assert s.isValid(),n
for a,b in itertools.combinations(parts,2):
 if not ({a,b}&targets) or not boxhit(parts[a],parts[b]):continue
 thread=(a.startswith('31_') and b=='01_Upper_case_RevJ') or (b.startswith('31_') and a=='01_Upper_case_RevJ')
 if (a,b) in done:checks.append(done[a,b]);continue
 vol=overlap(parts[a],parts[b])
 if thread:
  intentional.append(dict(a=a,b=b,intersection_mm3=vol,reason='M2 nominal thread engagement in 1.6 mm tap pilot; tap before installation.'));continue
 checks.append(dict(a=a,b=b,intersection_mm3=vol,pass_=vol<.001));print('FIT',a,b,round(vol,6),flush=True)
 cp.write_text(json.dumps(dict(sourceHash=scopehash,checks=checks)))
fail=[c for c in checks if not c['pass_']]
# Verify every bore against cylinders: empty at nominal radius and solid directly outside.
case=parts['01_Upper_case_RevJ'];L=par['case_length'];bores=[]
for x,y,z,sign in [(L,29,14.460558784,1),(L,45.5,14.460558784,1),(0,51,15.5,-1)]:
 c=cq.Solid.makeCylinder(6,2.3,cq.Vector(L-2.4 if sign==1 else .1,y,z),cq.Vector(1,0,0))
 full=overlap(case,c);assert full<.001,(y,full)
 # A probe at radius 6.1 in a direction clear of neighbouring apertures.
 p=cq.Vector(L-1.2 if sign==1 else 1.2,y,z+6.1)
 assert case.isInside(p,1e-5),('hole enlarged',y)
 bores.append(dict(center=[x,y,z],diameter_mm=12,empty_volume_mm3=full,wall_probe_outside_radius_mm=6.1))
# Check the exact mounting holes in the PCB at the measured center coordinates.
lcd=parts['05_TFT_GMT02002_58x28_RevJ'];pcb=lcd.Solids()[0]
for x,y in par['lcd_holes']:
 assert not pcb.isInside(cq.Vector(x,y,23.5),1e-5)
 assert pcb.isInside(cq.Vector(x+1.35,y,23.5),1e-5)
assert len(case.Solids())==len(parts['02_Lower_cover_RevJ'].Solids())==len(parts['29_TPS54560_tray_Lplus0p5_RevJ'].Solids())==1
glass=parts['30_Protective_glass_52x36x2_RevJ'];gb=glass.BoundingBox();assert all(abs(a-b)<1e-5 for a,b in zip([gb.xlen,gb.ylen,gb.zlen],[52,36,2]))
assert overlap(case,glass)<.001
xt=parts['14_XT60E_M_Inside_RevJ'];assert overlap(case,xt)<.001 and overlap(parts['02_Lower_cover_RevJ'],xt)<.001
gap=parts['16_XT90_pair_Detailed_RevH'].distance(parts['24_SK1_KSD9700_NC_external']);assert gap>25
# Negative control: a deliberately undersized glass pocket must be detected.
bad=cq.Solid.makeBox(53,37,2,cq.Vector(gb.xmin-.5,gb.ymin-.5,28.45));negative=overlap(case,bad);assert negative>1
out=dict(status='PASS' if not fail else 'FAIL',valid_placed_shapes=len(parts),checks=checks,failures=fail,intentional_thread_engagement=intentional,pg7_bore_checks=bores,lcd_hole_pitch_mm=[58,28],lcd_holes_verified=4,glass_mm=[52,36,2],glass_side_clearance_mm=.2,negative_control_glass_overlap_mm3=negative,xt60_inside_flange_plane_x=L-2.5,xt90_sk1_clearance_mm=gap,case_lid_tray_each_one_solid=True,physical_fit='not_tested',scope='All changed placed parts against the saved placed assembly, by solid pairs; M2 thread engagement excluded. Wire-to-wire and full electrical acceptance are separate.')
(O/'mechanical_acceptance.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));assert not fail,fail
print('MECHANICAL_ACCEPTANCE_PASS',len(checks),'bores',len(bores),'negative',negative,flush=True)
