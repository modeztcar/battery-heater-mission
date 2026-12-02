"""Procurement pictures for parts that only have a 3D model (no vendor photo): offscreen VTK render, 620x450,
grey background like the KiCad renders of P13-P16.  Used for the XHP plug housings (P17, P17a, P18, P19).
Run: <venv with cadquery + vtk> tools/render_part_images.py [RevN|RevO]
"""
import sys
from pathlib import Path

import cadquery as cq
import vtk

ROOT = Path(__file__).resolve().parents[1]
REV = sys.argv[1] if len(sys.argv) > 1 else "RevN"
OUT = ROOT / f"release/JK_BMS_Complete_{REV}_20261201"
LIB = OUT / "04_3D_Assembly_STEP/Component_Library"
IMG = OUT / "09_Procurement_UA/images"
PARTS = {"P17": "JST_XHP-08", "P17a": "JST_XHP-02", "P18": "JST_XHP-03", "P19": "JST_XHP-04"}
W, H = 620, 450


def polydata(shape):
    verts, tris = shape.tessellate(0.01, 0.15)
    pts = vtk.vtkPoints()
    for v in verts:
        pts.InsertNextPoint(*v.toTuple())
    cells = vtk.vtkCellArray()
    for t in tris:
        cells.InsertNextCell(3)
        for k in t:
            cells.InsertCellPoint(k)
    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetPolys(cells)
    nrm = vtk.vtkPolyDataNormals()
    nrm.SetInputData(pd)
    nrm.SetFeatureAngle(30)
    nrm.SplittingOn()
    nrm.Update()
    return nrm.GetOutput()


def render(step, out):
    shape = cq.importers.importStep(str(step)).val()
    pd = polydata(shape)
    ren = vtk.vtkRenderer()
    ren.SetBackground(196 / 255, 196 / 255, 196 / 255)
    m = vtk.vtkPolyDataMapper()
    m.SetInputData(pd)
    a = vtk.vtkActor()
    a.SetMapper(m)
    p = a.GetProperty()
    p.SetColor(0.95, 0.94, 0.88)                    # natural (white) PA66
    p.SetAmbient(0.25)
    p.SetDiffuse(0.75)
    p.SetSpecular(0.15)
    p.SetSpecularPower(20)
    ren.AddActor(a)
    fe = vtk.vtkFeatureEdges()                       # crisp outline like a CAD render
    fe.SetInputData(pd)
    fe.BoundaryEdgesOn()
    fe.FeatureEdgesOn()
    fe.SetFeatureAngle(30)
    fe.ManifoldEdgesOff()
    fe.NonManifoldEdgesOff()
    em = vtk.vtkPolyDataMapper()
    em.SetInputConnection(fe.GetOutputPort())
    em.ScalarVisibilityOff()
    ea = vtk.vtkActor()
    ea.SetMapper(em)
    ea.GetProperty().SetColor(0.35, 0.35, 0.33)
    ea.GetProperty().SetLineWidth(1.2)
    ren.AddActor(ea)
    b = shape.BoundingBox()
    c = ((b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2, (b.zmin + b.zmax) / 2)
    cam = ren.GetActiveCamera()
    cam.SetFocalPoint(*c)
    cam.SetPosition(c[0] - 0.9 * 60, c[1] - 1.4 * 60, c[2] + 1.0 * 60)   # mating face (-Y) towards the viewer, from above
    cam.SetViewUp(0, 0, 1)
    ren.ResetCamera()
    cam.Zoom(1.25)
    light = vtk.vtkLight()
    light.SetLightTypeToCameraLight()
    light.SetPosition(-0.4, 0.6, 1)
    ren.AddLight(light)
    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.SetMultiSamples(8)
    win.AddRenderer(ren)
    win.SetSize(W, H)
    win.Render()
    grab = vtk.vtkWindowToImageFilter()
    grab.SetInput(win)
    grab.Update()
    wr = vtk.vtkJPEGWriter()
    wr.SetQuality(92)
    wr.SetFileName(str(out))
    wr.SetInputConnection(grab.GetOutputPort())
    wr.Write()


def main():
    made = {}
    for pid, name in PARTS.items():
        out = IMG / f"item_{pid}_xhp_{name.split('-')[-1]}.jpg"
        render(LIB / name / f"{name}.step", out)
        made[pid] = f"09_Procurement_UA/images/{out.name}"
        print(pid, out.name)
    return made


if __name__ == "__main__":
    sys.exit(main() and 0)
