from pathlib import Path
import json, cadquery as cq
R=Path(__file__).resolve().parents[1];P=R/'04_3D_Assembly_STEP/parts_BREP';out=R/'08_Instructions_Service/validation';parts={p.stem:cq.Shape.importBrep(str(p)) for p in P.glob('*.brep')}
new=[n for n in parts if n.startswith(('25_','29_'))];hits=[];tested=0
for n in new:
 a=parts[n];ab=a.BoundingBox()
 for k,b in parts.items():
  if k==n:continue
  bb=b.BoundingBox()
  if ab.xmax<bb.xmin or bb.xmax<ab.xmin or ab.ymax<bb.ymin or bb.ymax<ab.ymin or ab.zmax<bb.zmin or bb.zmax<ab.zmin:continue
  tested+=1
  try:
   v=a.intersect(b).Volume()
   if v>.02:hits.append({'part_a':n,'part_b':k,'intersection_mm3':v})
  except Exception as e:hits.append({'part_a':n,'part_b':k,'error':str(e)})
res={'scope':'New NTC 5D13 and printed TPS tray vs placed components; intentional shared joints are not wire-clearance validation','candidate_boolean_checks':tested,'intersections':hits}
(out/'new_parts_fit.json').write_text(json.dumps(res,indent=2));print(json.dumps(res))
# STL import closure check using VTK, signed volume and boundary edges.
import vtk
checks=[]
for p in (R/'05_Print_STL').glob('*.stl'):
 rd=vtk.vtkSTLReader();rd.SetFileName(str(p));rd.Update();edges=vtk.vtkFeatureEdges();edges.SetInputConnection(rd.GetOutputPort());edges.BoundaryEdgesOn();edges.NonManifoldEdgesOn();edges.FeatureEdgesOff();edges.ManifoldEdgesOff();edges.Update();mass=vtk.vtkMassProperties();mass.SetInputConnection(rd.GetOutputPort());mass.Update();checks.append({'file':p.name,'triangles':rd.GetOutput().GetNumberOfCells(),'boundary_or_nonmanifold_edges':edges.GetOutput().GetNumberOfCells(),'volume_mm3':mass.GetVolume()})
(out/'print_mesh_check.json').write_text(json.dumps(checks,indent=2));print(checks)
