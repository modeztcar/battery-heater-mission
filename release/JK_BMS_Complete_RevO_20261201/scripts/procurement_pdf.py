from pathlib import Path
import json,textwrap
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
R=Path('/home/adom/project/JK_BMS_Complete_RevF_20261127');S=R/'08_Instructions_Service';rows=json.loads((S/'procurement_RevF.json').read_text());pdfmetrics.registerFont(TTFont('UA','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'));pdfmetrics.registerFont(TTFont('UAB','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'));c=canvas.Canvas(str(S/'Procurement_RevF.pdf'),pagesize=(595,842));y=790
for r in rows:
 desc=textwrap.wrap(r['Компонент'],82);note=textwrap.wrap(r['Примітка'],105);height=45+len(desc)*14+len(note)*12+(16 if r.get('Посилання') else 0)
 if y-height<40:c.showPage();y=790
 if y==790:c.setFont('UAB',15);c.drawString(25,810,'Закупівля JK BMS — RevF');c.setFont('UA',8);c.drawString(25,794,'Актуальний артикул NTC — KLS6-MF72-5D13, 5 Ом / 5 А');y=770
 c.setFont('UAB',10)
 for d in desc:c.drawString(25,y,r['ID']+'  '+d if d==desc[0] else d);y-=14
 c.setFont('UA',9);c.drawString(25,y,str(r['Артикул'])+';  до закупівлі: '+str(r['До закупівлі']));y-=14
 c.setFont('UA',8)
 for d in note:c.drawString(25,y,d);y-=12
 if r.get('Посилання'):c.setFillColorRGB(.1,.3,.65);c.drawString(25,y,'Посилання на товар / джерело');c.linkURL(r['Посилання'],(25,y-2,220,y+10),relative=0);c.setFillColorRGB(0,0,0);y-=14
 y-=15
c.save()
