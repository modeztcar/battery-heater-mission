from pathlib import Path
import json,math,sys,csv
import cadquery as cq,vtk
from PIL import Image,ImageDraw,ImageFont
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill,Alignment
R=Path(__file__).resolve().parents[2];D=R/'02_Assembly_Wiring_Images';V=R/'08_Instructions_Service/validation'
items=json.loads((V/'placed_parts.json').read_text());wires=json.loads((R/'03_Wires_Harnesses/wire_routes.json').read_text());inside=[w for w in wires if w['inside_case']]
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf';pdfmetrics.registerFont(TTFont('UA',font));pdfmetrics.registerFont(TTFont('UAB',bold));F=ImageFont.truetype(font,25)
colors={'red':(.85,.08,.08),'black':(.08,.08,.1),'yellow':(.95,.7,.05),'green':(.05,.6,.2),'blue':(.05,.3,.9),'white':(.75,.75,.75),'orange':(.95,.35,.05),'purple':(.65,.15,.7),'brown':(.4,.2,.08),'gray':(.5,.5,.5)}
materials=json.loads((V/'RevJ/materials.json').read_text())
meshes={}
for p in items:
 shape=cq.Shape.importBrep(str(R/'04_3D_Assembly_STEP/parts_BREP'/(p['name']+'.brep')))
 cols=materials.get(p['name'],[p['color']])
 meshes[p['name']]=[(so.tessellate(.2,.3),cols[min(i,len(cols)-1)]) for i,so in enumerate(shape.Solids())]
def actor_mesh(vs,ts,col,opacity):
 pts=vtk.vtkPoints()
 for v in vs:pts.InsertNextPoint(v.x,v.y,v.z)
 cells=vtk.vtkCellArray()
 for t in ts:
  cells.InsertNextCell(3)
  for k in t:cells.InsertCellPoint(k)
 poly=vtk.vtkPolyData();poly.SetPoints(pts);poly.SetPolys(cells);m=vtk.vtkPolyDataMapper();m.SetInputData(poly);a=vtk.vtkActor();a.SetMapper(m);a.GetProperty().SetColor(*col);a.GetProperty().SetOpacity(opacity);return a
for mode in ['overview','power58','signals','top']:
 ren=vtk.vtkRenderer();ren.SetBackground(.96,.97,.98);win=vtk.vtkOSOpenGLRenderWindow();win.SetOffScreenRendering(1);win.SetSize(2000,1400);win.AddRenderer(ren)
 for p in items:
  n=p['name'];i=int(n[:2]);opacity=.20 if i==30 else .12 if i in [1,2,5,6,7,8,9,20] else 1
  if mode=='top' and i==1:continue
  for (vs,ts),col in meshes[n]:ren.AddActor(actor_mesh(vs,ts,col,opacity))
 for w in wires:
  if mode=='power58' and w['AWG']=='26':continue
  if mode=='signals' and w['AWG']=='20':continue
  pts=vtk.vtkPoints()
  for p in w['points_mm']:pts.InsertNextPoint(*p)
  line=vtk.vtkPolyLine();line.GetPointIds().SetNumberOfIds(pts.GetNumberOfPoints())
  for j in range(pts.GetNumberOfPoints()):line.GetPointIds().SetId(j,j)
  cells=vtk.vtkCellArray();cells.InsertNextCell(line);poly=vtk.vtkPolyData();poly.SetPoints(pts);poly.SetLines(cells)
  tube=vtk.vtkTubeFilter();tube.SetInputData(poly);tube.SetRadius(w['outer_diameter_mm']/2);tube.SetNumberOfSides(10);tube.CappingOn();m=vtk.vtkPolyDataMapper();m.SetInputConnection(tube.GetOutputPort());a=vtk.vtkActor();a.SetMapper(m);a.GetProperty().SetColor(*colors.get(w['color'],(.4,.4,.4)));ren.AddActor(a)
 cam=ren.GetActiveCamera();cam.SetPosition(95,40,500) if mode=='top' else cam.SetPosition(310,-370,350);cam.SetFocalPoint(75,35,13);cam.SetViewUp(0,1,0) if mode=='top' else cam.SetViewUp(0,0,1);cam.ParallelProjectionOn();ren.ResetCamera();cam.Zoom(1.05);ren.ResetCameraClippingRange();win.Render();cap=vtk.vtkWindowToImageFilter();cap.SetInput(win);cap.ReadFrontBufferOff();cap.Update();writer=vtk.vtkPNGWriter();writer.SetFileName(str(D/(mode+'.png')));writer.SetInputConnection(cap.GetOutputPort());writer.Write();
 anchors={}
 for hid in sorted({w['harness'] for w in inside}):
  ww=[w for w in inside if w['harness']==hid];pp=ww[len(ww)//2]['points_mm'];pt=pp[len(pp)//2];ren.SetWorldPoint(*pt,1);ren.WorldToDisplay();xp,yp,zp=ren.GetDisplayPoint();anchors[hid]=(int(xp),1400-int(yp))
 win.Finalize()
 im=Image.open(D/(mode+'.png'));d=ImageDraw.Draw(im);titles={'overview':'JK BMS RevJ — компоненти та кабельні траси','power58':'Силові кола 58 В / TPS54560 / реле / нагрівач','signals':'Живлення 5 В / 3,3 В та сигнальні кабелі','top':'Монтажний вигляд зверху — кришку знято'};d.rectangle((0,0,2000,80),fill='white');d.text((30,20),titles[mode],font=F,fill='black');d.rectangle((0,1310,2000,1400),fill='white');d.text((30,1320),'Траси орієнтовні; довжини відрізання — у відомості кабелів. Кришка прозора для огляду.',font=F,fill='black');d.text((30,1355),'STEP містить точні тіла дротів; на ілюстрації показані осьові монтажні траси.',font=F,fill='black');im.save(D/(mode+'.png'))
 if mode=='overview':
  annotated=im.copy();ad=ImageDraw.Draw(annotated)
  for i,(hid,xy) in enumerate(anchors.items()):
   yy=120+i*105;ww=[w for w in inside if w['harness']==hid];txt=hid+': '+', '.join(str(w['cut_length_mm']) for w in ww)+' мм';ad.line((470,yy+15,*xy),fill=(80,80,80),width=2);ad.rectangle((10,yy-5,650,yy+32),fill='white');ad.text((20,yy),txt,font=ImageFont.truetype(font,21),fill='black')
  annotated.save(D/'Assembly_wire_lengths.png')
 print('render',mode,flush=True)
# Separate, editable length workbook.
headers=['ID','Збірка','Коло','Звідки','Куди','Колір','AWG','Траса, мм','Сервіс, мм','Кінці, мм','Відрізок, мм']
rows=[[w['id'],w['harness'],w['net'],w['from'],w['to'],w['color'],w['AWG'],w['route_mm'],w['service_allowance_mm'],w['termination_allowance_total_mm'],w['cut_length_mm']] for w in inside]
wb=Workbook();ws=wb.active;ws.title='Внутрішні дроти';ws.append(headers)
for r in rows:ws.append(r)
ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
for c in ws[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='244B67')
for col,width in zip('ABCDEFGHIJK',[26,22,20,32,32,15,10,15,15,15,18]):ws.column_dimensions[col].width=width
s=wb.create_sheet('Підсумок');s.append(['AWG','Сума відрізків, мм','Закупити мінімум із запасом, м'])
for g in ['20','24','26']:
 n=sum(w['cut_length_mm'] for w in inside if w['AWG']==g);s.append([g,n,math.ceil(n*1.25/1000*2)/2])
s.append(['Датчик','Зовнішній заводський кабель окремо; не обрізати до внутрішнього відрізка'])
entry=wb.create_sheet('Безперервний вхід');entry.append(['Коло','Повний відрізок, мм','Примітка']);entry.append(['XT90 АКБ+ → FU1',120,'Через PG7 одним проводом; замінює H01-01, не дублювати']);entry.append(['XT90 АКБ− → SP_GND',115,'Через PG7 одним проводом; замінює H01-02, не дублювати']);entry.append(['Оцінка після примірки','','Внутрішній відрізок + ~31 мм через PG7 + ~26 мм зовні; не входить у внутрішні 660 мм']);entry.column_dimensions['A'].width=30;entry.column_dimensions['B'].width=24;entry.column_dimensions['C'].width=105
wb.save(R/'03_Wires_Harnesses/Wire_lengths_RevJ.xlsx')
def text(c,x,y,s,size=10):c.setFont('UA',size);c.drawString(x,y,str(s))
def title(c,t,sub='JK BMS • RevJ • 30.11.2026'):
 c.setFillColorRGB(.12,.25,.35);c.rect(0,790,595,52,fill=1,stroke=0);c.setFillColorRGB(1,1,1);c.setFont('UAB',16);c.drawString(25,814,t);c.setFont('UA',9);c.drawString(25,798,sub);c.setFillColorRGB(0,0,0)
def lines(c,seq,y=770,size=10):
 for st in seq:text(c,25,y,st,size);y-=17
 return y
# Nine illustrated cable assembly cards.
for hid in sorted({w['harness'] for w in inside}):
 ww=[w for w in inside if w['harness']==hid];im=Image.new('RGB',(1600,350+len(ww)*110),'white');d=ImageDraw.Draw(im);d.text((35,25),hid+' — кабельна збірка',font=F,fill='black')
 for i,w in enumerate(ww):
  y=100+i*110;col=tuple(int(255*k) for k in colors.get(w['color'],(.5,.5,.5)));d.line((430,y+40,1100,y+40),fill=col,width=12);d.text((30,y),w['from'],font=ImageFont.truetype(font,19),fill='black');d.text((1120,y),w['to'],font=ImageFont.truetype(font,19),fill='black');d.text((440,y),f"{w['net']} / AWG{w['AWG']} / {w['cut_length_mm']} мм",font=F,fill='black');d.text((440,y+55),f"траса {w['route_mm']} + сервіс {w['service_allowance_mm']} + кінці {w['termination_allowance_total_mm']} мм",font=ImageFont.truetype(font,18),fill='black')
 d.text((35,im.height-100),'Приміряти перед обрізанням. Нумерація контактів — за схемою та квадратним pad 1.',font=ImageFont.truetype(font,22),fill='black');im.save(R/'03_Wires_Harnesses'/hid/(hid+'_assembly.png'))
 c=canvas.Canvas(str(R/'03_Wires_Harnesses'/hid/(hid+'_assembly.pdf')),pagesize=(595,842));title(c,hid);c.drawImage(str(R/'03_Wires_Harnesses'/hid/(hid+'_assembly.png')),15,250,width=565,height=min(500,565*im.height/1600),preserveAspectRatio=True,anchor='c');lines(c,['Довжини попередні: перевірити по фактичних модулях у корпусі.','JST XA: серія 2,50 мм; номери контактів звіряти з KiCad.','Зовнішні лінії датчика й термозахисту не входять у цю відомість.'],y=200);c.save()
c=canvas.Canvas(str(R/'03_Wires_Harnesses/Wire_lengths_RevJ.pdf'),pagesize=(595,842))
for start in range(0,len(inside),12):
 title(c,'Відомість внутрішніх дротів');y=lines(c,['Відрізок = траса + сервісний запас + запас кінців, округлено до 5 мм.','Геометрична траса без сервісної петлі; петлю сформувати при монтажі.'],size=9)
 for w in inside[start:start+12]:
  text(c,25,y,f"{w['id']}   {w['net']}   AWG{w['AWG']}   {w['cut_length_mm']} мм",10);y-=16;text(c,25,y,w['from']+' → '+w['to'],8);y-=30
 c.showPage()
title(c,'Безперервні дроти входу АКБ');lines(c,['PG7 не є електричним роз’ємом: не робити стику в умовній точці H01.','Для показаної компоновки: XT90 АКБ+ → FU1 близько 120 мм;','XT90 АКБ− → SP_GND близько 115 мм. Перед нарізанням приміряти.','Ці повні відрізки замінюють внутрішні H01 60/55 мм, не дублювати.','Оцінка: H01 з припусками + ~31 мм через PG7 + ~26 мм зовні.','Зовнішня частина не входить у внутрішній підсумок 660 мм AWG20.','Полярність звірити за маркуванням реальних XT90 і прозвонюванням.']);c.showPage();c.save()
# Compact pictorial mounting instructions.
c=canvas.Canvas(str(D/'Assembly_wiring_RevJ_UA.pdf'),pagesize=(595,842))
for mode,t in [('overview','Загальне складання'),('top','Розташування в корпусі'),('power58','Підключення 58 В'),('signals','Підключення електроніки')]:
 title(c,t);c.drawImage(str(D/(mode+'.png')),10,310,575,402.5);notes={'overview':['У збірці: корпус, кришка, носій, WeAct, TFT, 3 кнопки, FC65,','TPS54560 у ніші верхнього корпуса, NTC 5 Ω / 5 A, запобіжник,','роз’єми, зонд DS18B20 та термозахист NC 60 °C.','Датчик і термозахист показані зовні; нагрівач і АКБ — зовнішні.'],'top':['Перевірити висоту кнопок і TFT перед друком чистового корпусу.','Усі вузли — на upper case; нижня кришка встановлюється останньою.','Номери деталей та координати — placed_parts.json і STEP.','Усі габарити допоміжних моделей позначені в реєстрі припущень.'],'power58':['АКБ+ → FU1 → вузол SP_58V.','Гілка DC/DC: SP_58V → NTC 5 Ω / 5 A → TPS54560 VIN+.','Гілка підігріву: SP_58V → COM; NO → NC 60 °C → нагрівач+.','Нагрівач− / TPS VIN− / TPS OUT− / АКБ− → спільний GND.','Реле не живить ESP32: електроніка отримує 5 В від TPS54560.'],'signals':['TPS OUT 5 В → J3 носія; D1 SS14 → WeAct 5V.','J4 → TFT; J5 → DS18B20; J7 → модуль трьох кнопок.','J6 → DC+, DC−, IN реле FC65. Реле має живлення 5 В.','TFT і DS18B20 живляться 3,3 В; не подавати на GPIO 5 В.','Кольори дротів — монтажна домовленість, номери pin — за KiCad.']}[mode];lines(c,notes,y=270);c.showPage()
title(c,'Збірка з довжинами відрізків дротів');c.drawImage(str(D/'Assembly_wire_lengths.png'),10,280,575,402.5);lines(c,['Підписи H01–H09 містять довжини відрізання кожного дроту, мм.','Порядок дротів у підписі відповідає окремій картці джгута.','Петлі сервісного запасу формуються під час фактичного монтажу.'],y=220);c.showPage();title(c,'Послідовність монтажу та перевірка');lines(c,['1. Надрукувати RevJ: корпус, кришку, тримач кнопок та U-утримувач ESP32.','2. Приміряти фактичні модулі; звірити габарити й отвори.','3. До upper case встановити роз’єми, вводи, TFT і модуль кнопок.','4. Попередньо зібрати носій + WeAct + U-утримувач; закріпити зверху.','5. Підключити реле й DC/DC; закріпити у нішах крайовими притисками.','6. Зібрати H01–H09; перевірити прозвонювання, полярність і відсутність КЗ.','7. Без ESP32 і нагрівача перевірити TPS54560: вихід 5,0 В.','8. Підключити електроніку й перевірити 3,3 В, дисплей, датчик, кнопки.','9. Перевірити керування реле на знеструмленому силовому колі.','10. Після тестів встановити нижню кришку; електроніка на upper case.','','Довжини: 28 внутрішніх дротів, 9 джгутів; окремий XLSX/CSV/PDF.','Заводський кабель зонда не обрізати до внутрішніх довжин H07.','Пробна механічна примірка й стендовий тест ще не виконані.']);c.save()
print('DOCUMENTS_COMPLETE',flush=True)
