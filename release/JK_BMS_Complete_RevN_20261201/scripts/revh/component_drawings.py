from pathlib import Path
import math,cadquery as cq
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
R=Path(__file__).resolve().parents[2];out=R/'08_Instructions_Service/Updated_part_drawings';font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';pdfmetrics.registerFont(TTFont('UA',font));pdfmetrics.registerFont(TTFont('UAB',font.replace('Sans.ttf','Sans-Bold.ttf')))
models=[('KLS5-254-2_Holder','FU1_Holder_RevH','FU1 / KLS5-254-2 reference',['Панельна площина X=0; фланець розташований зовні панелі.','Гайка повернута на 30°; габаритний контур та клеми збережено.','Довідкова геометрія за каталогом; форма контактів спрощена.']),('PG7_cable_gland','PG7_Detailed_RevH','PG7 / VG PG7-K67 + AF15 nut + washer',['PG7 Ø12,5; різьбова частина 8 мм; корпус L30 / AF15.','Гайка AF15 × 2,8; шайба Ø16,5 / 12,5 × 2.','Корпус — STEP виробника; гайка/шайба — за паспортами. Різьба гайки спрощена.']),('XT60E_M','XT60E_M_Detailed_RevH','XT60E-M / AMASS',['Крок кріпильних отворів 20,5 мм; дві M2.5.','CAD 27,18 × 12,00 × 16,60; допуски за офіційним кресленням AMASS.','Модель громади; матеріали контактів виділені без зміни загальної геометрії.']),('XT90_pair_REFERENCE','XT90_pair_Detailed_RevH','XT90 / cable pair, disconnected',['Дві кабельні половини; проміжок між торцями 5 мм.','Геометрія громади; виконання контактів і полярність звіряти на виробах.','Положення сервісне. Креслення не задає допуски сполучення пари.'])]
for folder,file,title,notes in models:
 s=cq.importers.importStep(str(R/'04_3D_Assembly_STEP/Component_Library'/folder/(folder+'.step'))).val();b=s.BoundingBox();mins=[b.xmin,b.ymin,b.zmin];sizes=[b.xlen,b.ylen,b.zlen];c=canvas.Canvas(str(out/(file+'.pdf')),pagesize=(842,595));c.setTitle(title+' RevH');c.setFont('UAB',16);c.drawString(22,568,title+' — RevH');c.setFont('UA',9);c.drawString(22,547,'Габаритні види з CAD, мм. Контрольна компоновка; не креслення для виготовлення купованої деталі.')
 for (a,d),x,y,label in [((0,1),25,300,'XY'),((0,2),300,165,'XZ'),((1,2),570,165,'YZ')]:
  scale=min(220/max(sizes[a],1),300/max(sizes[d],1),6)
  c.setLineWidth(.28)
  for edge in s.Edges():
   try:pts=edge.discretize(40)
   except Exception:pts=[edge.startPoint(),edge.endPoint()]
   for p,q in zip(pts,pts[1:]):
    pp=p.toTuple();qq=q.toTuple();c.line(x+(pp[a]-mins[a])*scale,y+(pp[d]-mins[d])*scale,x+(qq[a]-mins[a])*scale,y+(qq[d]-mins[d])*scale)
  c.setFont('UA',9);c.drawString(x,y-20,label+f' / {scale:.2f}:1');c.drawString(x,y-34,f'{sizes[a]:.2f} × {sizes[d]:.2f} мм')
 c.setFont('UA',10)
 for i,note in enumerate(notes):c.drawString(22,100-i*17,note)
 c.setFont('UA',8);c.drawString(22,32,'Джерела та перевірки: Mechanical_RevH_UA.pdf; sources/RevH_CAD; validation/RevH. Фізична примірка не виконана.');c.save();print(file,flush=True)
