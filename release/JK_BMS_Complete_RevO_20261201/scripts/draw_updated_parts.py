from pathlib import Path
import cadquery as cq
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
R=Path(__file__).resolve().parents[1];D=R/'08_Instructions_Service/Updated_part_drawings';D.mkdir(exist_ok=True);pdfmetrics.registerFont(TTFont('UA','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'))
for n,notes in [('29_TPS54560_printed_tray',['Лоток плати TPS54560 40×20 мм. Зазор до краю плати 0,5 мм.','Вирізи під стійки кришки із зазором 0,3 мм.','Одиниці: мм. Друкована деталь; контрольна примірка обов’язкова.']),('25_RT1_MF72_5D13_5ohm_5A',['NTC MF72-5D13, 5 Ом / 5 А. Установча модель диска.','Диск Ø13,5 × 6 мм — попередні габарити для компоновки.','Повна модель із виводами — у Component_Library; деталь купована.'])]:
 s=cq.Shape.importBrep(str(R/'04_3D_Assembly_STEP/parts_BREP'/(n+'.brep')));b=s.BoundingBox();origin=(b.xmin,b.ymin,b.zmin);c=canvas.Canvas(str(D/(n+'.pdf')),pagesize=(842,595));c.setFont('UA',15);c.drawString(25,565,n);c.setFont('UA',9)
 for i,((a1,a2),ox,oy,lab) in enumerate([((0,1),90,310,'Зверху XY'),((0,2),90,140,'Спереду XZ'),((1,2),540,310,'Збоку YZ')]):
  scale=6
  for edge in s.Edges():
   try:pts=edge.discretize(24)
   except Exception:pts=[edge.startPoint(),edge.endPoint()]
   for p,q in zip(pts,pts[1:]):
    p=p.toTuple();q=q.toTuple();c.setLineWidth(.45);c.line(ox+(p[a1]-origin[a1])*scale,oy+(p[a2]-origin[a2])*scale,ox+(q[a1]-origin[a1])*scale,oy+(q[a2]-origin[a2])*scale)
  c.drawString(ox,oy-20,lab)
 c.drawString(25,80,f'Габарити {b.xlen:.2f} × {b.ylen:.2f} × {b.zlen:.2f} мм; масштаб видів 6:1')
 for j,line in enumerate(notes):c.drawString(25,60-j*14,line)
 c.save()
print('UPDATED_DRAWINGS_READY')
