from pathlib import Path
import json,html,math,collections,textwrap,csv
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill,Alignment,Border,Side
from openpyxl.drawing.image import Image as XLImage
from openpyxl.comments import Comment
from openpyxl.worksheet.datavalidation import DataValidation
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor
P=Path(__file__).resolve().parents[2];R=P/'09_Procurement_UA';rows=json.loads((R/'document_rows.json').read_text());sections=['Виготовлення','Компоненти плати','Покупні компоненти'];blue='244C67';gray='EEF3F7'
assert len(rows)==52 and all((P/r['image']).exists() for r in rows)
assert sum(r['need'] for r in rows if r['section']=='Компоненти плати')==15
# Note active source uncertainties exactly, rather than treating every linked card as stock.
for r in []:
 if r['id']=='P05':r['note']+=' На картці очікується надходження; термін погодити.'
 if r['id']=='P11':r['note']+=' Основна пропозиція продавця має мінімум 20 шт.; на один виріб потрібен 1 шт.'
 if r['id']=='P20':r['note']+=' Для J4 встановити 7 контактів; позиція 8 NC порожня. Разом 17 робочих контактів, 30 — із запасом.'
wb=Workbook();start=wb.active;start.title='Почати тут';start.column_dimensions['A'].width=30;start.column_dimensions['B'].width=110;start.sheet_view.showGridLines=False
start.merge_cells('A1:B1');start['A1']='JK BMS — закупівля в Україні / RevH';start['A1'].font=Font(name='Calibri',size=20,bold=True,color=blue);start.row_dimensions[1].height=38
intro=[('Розрахунок','Один контролер. Нагрівач виключено за вказівкою власника. Плата-носій RevD, механіка та проводка RevH.'),('Перевірка','27.11.2026. Перевірені відкриті картки українських продавців. Наявність, MOQ та ціна можуть змінюватися.'),('Що виготовити','5 позицій: гола друкована плата й 4 друковані деталі: корпус, кришка, опора кнопок, лоток TPS54560.'),('Комплектування PCB','12 закупівельних позицій, разом 15 деталей на одну плату. Відокремлено від готових модулів і кабельних корпусів.'),('Покупні компоненти','35 позицій: готові модулі, захисти, кабельні частини JST, роз’єми, кріплення, дроти за кольорами, термоусадка.'),('Як читати кількості','«Потрібно» — витрата на один виріб. «Замовити» — рекомендована кількість або запас. MOQ/фасування та об’єднані партії — у примітці.'),('Спільні партії','P24: 10 мкФ / 16 В / X7R / 0805, 10 шт. на C1+C3. P25: 100 нФ / 50 В / X7R / 0805, 10 шт. на C2+CS1. P26 і P28 не замовляти повторно.'),('Дроти','28 внутрішніх дротів: AWG20 — 0,550 м; AWG24 — 0,320 м; AWG26 — 1,150 м. Розбиті на 11 кольорових позицій з урахуванням продажу по 0,5 м.'),('Виготовлення плати','Замовити НЕукомплектовану PCB за Gerber ZIP. FR-4, 2 шари, 70×54 мм, 1,6 мм, 35 мкм міді, маска, маркування, PTH. Список пайки — окремий аркуш.'),('Критичні варіанти','NTC 5 Ом / 5 А: 5D13. Термозахист 60 °C NC: …-5A060-B, без K. JST XA 2,50 мм: не XH/PH. Дисплей GMT020-02 7 pin.'),('Підтвердити перед покупкою','TPS54560 очікується; частина JST під замовлення; для R2 є фасування від 100 шт. Довжину M2.5 і саморізів, фактичні кнопки та габарити TFT приміряти.'),('Зображення','Зображення вбудовані й доступні офлайн. Фото продавця може бути типовим; артикул і характеристики звіряти обов’язково. Тип зображення підписаний для кожного рядка.'),('Посилання','Клацніть назву магазину. Посилання на українських продавців або виконавців; жодних замовлень чи оплат не здійснювалося.'),('Файли для виконавця','Точні імена Gerber/STL — на аркуші «Виготовлення». Файли включено до цього архіву; посилання ведуть у папки проєкту.'),('Перевірки виробу','Це файл комплектування прототипу. Друк, фізична примірка й стендові випробування ще не виконані. Вибрані компоненти силового кола збережені за проєктом.')]
for i,(a,b) in enumerate(intro,3):start.cell(i,1,a).font=Font(bold=True,color=blue);start.cell(i,2,b);start.row_dimensions[i].height=47 if len(b)>190 else 35
for row in start:
 for c in row:c.alignment=Alignment(vertical='top',wrap_text=True);c.font=Font(name='Calibri',size=c.font.sz or 11,bold=c.font.bold,color=c.font.color if c.font.color and c.font.color.type=='rgb' else '20303C')
start['A1'].font=Font(name='Calibri',size=20,bold=True,color=blue)
for si,sec in enumerate(sections,1):
 ws=wb.create_sheet(sec);ws.sheet_view.showGridLines=False;ws.sheet_view.zoomScale=80;ws.merge_cells('A1:L1');ws['A1']='JK BMS / '+sec+' / 27.11.2026';ws['A1'].font=Font(size=17,bold=True,color='FFFFFF');ws['A1'].fill=PatternFill('solid',fgColor=blue);ws.row_dimensions[1].height=34
 ws.merge_cells('A2:L2');ws['A2']='На один виріб • фото вбудовані • магазин — активне посилання • дивіться наявність і фасування • нагрівач виключено';ws['A2'].font=Font(size=11,color=blue);ws.row_dimensions[2].height=26
 headers=['ID','Зображення','Позначення','Товар / артикул','Потрібно','Одиниця','Замовити','Наявність / фасування','Де купити в Україні','Примітка для замовлення','Файл проєкту','Мій статус']
 for j,t in enumerate(headers,1):c=ws.cell(4,j,t);c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor=blue);c.alignment=Alignment(wrap_text=True,vertical='center')
 ws.row_dimensions[4].height=32
 for col,width in zip('ABCDEFGHIJKL',[8,26,18,44,11,10,12,34,24,77,60,19]):ws.column_dimensions[col].width=width
 group=[r for r in rows if r['section']==sec]
 for rownum,r in enumerate(group,5):
  vals=[r['id'],r['image_kind'],r['ref'],r['item']+'\n'+r['mpn'],r['need'],r['unit'],r['buy'],r['status']+('\n'+r['pack'] if r['pack'] else ''),r['shop'],r['note'],r['files'],'Не замовлено']
  for j,v in enumerate(vals,1):c=ws.cell(rownum,j,v);c.font=Font(name='Calibri',size=11,color='20303C');c.alignment=Alignment(wrap_text=True,vertical='top');c.fill=PatternFill('solid',fgColor='FFFFFF' if rownum%2 else 'F2F6FA');c.border=Border(bottom=Side(style='hair',color='CCD7E0'))
  ws.row_dimensions[rownum].height=143;ws.cell(rownum,4).font=Font(name='Calibri',size=11,bold=True,color=blue);ws.cell(rownum,9).hyperlink=r['url'];ws.cell(rownum,9).style='Hyperlink';ws.cell(rownum,9).alignment=Alignment(wrap_text=True,vertical='top');ws.cell(rownum,2).alignment=Alignment(vertical='bottom',horizontal='center');ws.cell(rownum,2).font=Font(size=8,italic=True,color='49616F')
  ws.cell(rownum,2).comment=Comment('Зображення: '+r['image_kind']+'\nДжерело: '+r['image_source_url']+'\nПеревірено: '+r['checked'],'Джерело зображення')
  ws.cell(rownum,9).comment=Comment(r['url']+'\nНазва картки: '+r['vendor_title']+'\nДата: '+r['checked'],'Перевірка посилання')
  pic=XLImage(str(P/r['image']));pic.width=178;pic.height=129;ws.add_image(pic,'B'+str(rownum))
  if any(k in r['status'].lower() for k in ['немає','очікується','під замовлення','підтвердити','уточнити']):ws.cell(rownum,8).fill=PatternFill('solid',fgColor='FFF0CF')
  if r['buy']==0:ws.cell(rownum,7).comment=Comment('Цю кількість беруть зі спільної партії, описаної у примітці. Потрібно на виріб: '+str(r['need']),'Не дублювати закупівлю')
  if r['files']:
   path=P/r['files'];assert path.exists(),path;ws.cell(rownum,11).hyperlink='../'+r['files'];ws.cell(rownum,11).font=Font(color='1263A0',underline='single',size=10)
  ws.cell(rownum,12).fill=PatternFill('solid',fgColor='E0F0E5')
 ws.auto_filter.ref=f'A4:L{4+len(group)}';ws.freeze_panes='E5';ws.print_title_rows='1:4';ws.page_setup.orientation='landscape';ws.page_setup.paperSize=ws.PAPERSIZE_A3;ws.page_setup.fitToWidth=1;ws.page_setup.fitToHeight=0;ws.sheet_properties.pageSetUpPr.fitToPage=True
 dv=DataValidation(type='list',formula1='"Не замовлено,Замовлено,Отримано,Потрібне уточнення"');ws.add_data_validation(dv);dv.add(f'L5:L{4+len(group)}')
 start.cell(20+si,1,sec).hyperlink=f"#'{sec}'!A1";start.cell(20+si,1).font=Font(color='1263A0',bold=True,underline='single');start.cell(20+si,2,f'{len(group)} позицій — перейти до аркуша')
file=R/'JK_BMS_Закупівля_Україна_RevH.xlsx';wb.save(file)
# Readable companion: four illustrated cards per page, with live hyperlinks.
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';pdfmetrics.registerFont(TTFont('UA',font));pdfmetrics.registerFont(TTFont('UAB',font.replace('Sans.ttf','Sans-Bold.ttf')))
pdf=R/'JK_BMS_Закупівля_Україна_RevH.pdf';c=canvas.Canvas(str(pdf),pagesize=(595,842));c.setTitle('JK BMS — закупівля в Україні / RevH')
style=ParagraphStyle('text',fontName='UA',fontSize=8.5,leading=11);title_style=ParagraphStyle('head',fontName='UAB',fontSize=10,leading=12,textColor=HexColor('#244C67'));small=ParagraphStyle('small',fontName='UA',fontSize=7.5,leading=9.5)
def para(t,x,y,w,sty=style):
 p=Paragraph(html.escape(str(t)).replace('\n','<br/>'),sty);_,h=p.wrap(w,1000);p.drawOn(c,x,y-h);return y-h
def head(t):
 c.setFillColor(HexColor('#244C67'));c.rect(0,794,595,48,fill=1,stroke=0);c.setFillColor(HexColor('#FFFFFF'));c.setFont('UAB',15);c.drawString(24,818,t);c.setFont('UA',8);c.drawString(24,801,'JK BMS • RevH • 29.11.2026 • на один виріб');c.setFillColor(HexColor('#20303C'))
def foot():
 c.setFont('UA',7);c.setFillColor(HexColor('#506575'));c.drawString(24,22,'Картки та наявність перевірено 27.11.2026; MOQ і терміни підтвердити перед оплатою.');c.drawRightString(571,22,str(c.getPageNumber()));c.setFillColor(HexColor('#20303C'))
head('Закупівля в Україні');y=772
for a,b in intro:
 y=para(a,24,y,547,title_style)-3;y=para(b,24,y,547,style)-9
 if y<120:break
foot();c.showPage()
for sec in sections:
 group=[r for r in rows if r['section']==sec]
 for start in range(0,len(group),4):
  head(sec)
  for i,r in enumerate(group[start:start+4]):
   top=781-i*184;c.setStrokeColor(HexColor('#CCD7E0'));c.line(24,top-177,571,top-177);title_bottom=para(r['id']+' / '+r['ref']+' — '+r['item'],24,top,547,title_style)
   c.drawImage(str(P/r['image']),24,top-153,width=131,height=95,preserveAspectRatio=True,anchor='c');para(r['image_kind'],24,top-157,131,small)
   yy=min(title_bottom-5,top-29);yy=para(r['mpn'],171,yy,400,small)-3;yy=para(f"Потрібно: {r['need']} {r['unit']}   |   Замовити: {r['buy']} {r['unit']}",171,yy,400,style)-3;yy=para(r['status']+(' / '+r['pack'] if r['pack'] else ''),171,yy,400,small)-3
   c.setFillColor(HexColor('#1263A0'));c.setFont('UA',8.5);label='Купити / замовити: '+r['shop'];c.drawString(171,yy-9,label);c.linkURL(r['url'],(170,yy-12,568,yy+1),relative=0);c.setFillColor(HexColor('#20303C'));yy-=17
   yy=para(r['note'],171,yy,400,small)-3
   if r['files']:yy=para('Передати: '+r['files'],171,yy,400,small)
   if yy<top-176:print('CARD_OVERFLOW',r['id'],top-176-yy)
  foot();c.showPage()
c.save()
# Preserve transparent source/quantity mapping separately for validation and later revision.
(R/'document_rows.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2));print('SAVED',file.name,pdf.name,'ROWS',len(rows),'IMAGES',len(rows))
