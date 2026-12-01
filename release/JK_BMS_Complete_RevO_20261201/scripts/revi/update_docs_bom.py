from pathlib import Path
import json,hashlib,math,html,csv
import cadquery as cq
from PIL import Image,ImageDraw,ImageFont
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
R=Path(__file__).resolve().parents[2];B=R.parent/'JK_BMS_Complete_RevH_Offline_20261129'
S=R/'08_Instructions_Service';V=S/'validation/RevI';D=S/'Updated_part_drawings';P=R/'09_Procurement_UA'
par=json.loads((V/'design_parameters.json').read_text());aliases=json.loads((V/'aliases.json').read_text());wires=json.loads((R/'03_Wires_Harnesses/wire_routes.json').read_text());totals=json.loads((R/'03_Wires_Harnesses/length_summary.json').read_text())['cut_totals_mm_by_AWG']
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';pdfmetrics.registerFont(TTFont('UA',font));pdfmetrics.registerFont(TTFont('UAB',font.replace('Sans.ttf','Sans-Bold.ttf')))
def text(c,x,y,s,size=10,bold=False):c.setFont('UAB' if bold else 'UA',size);c.drawString(x,y,str(s))
def head(c,s):c.setFillColorRGB(.12,.25,.35);c.rect(0,550,842,45,fill=1,stroke=0);c.setFillColorRGB(1,1,1);text(c,22,568,s,16,True);c.setFillColorRGB(0,0,0)
def para(c,t,y=525):
 p=Paragraph(html.escape(t),ParagraphStyle('x',fontName='UA',fontSize=10,leading=15));_,h=p.wrap(795,1000);p.drawOn(c,24,y-h);return y-h-10
notes=[
 'RevI створено окремо з перевіреного архіву RevH. Схема RevE, KiCad/Gerber RevD і прошивка v4.3.0 збережені. Змінено корпус, нижню кришку, монтаж TFT/XT60, лоток TPS54560 та чотири джгути.',
 'PG7: три отвори в корпусі точно Ø12,0 мм за вказівкою власника. Установча CAD-модель має окремо позначений довідковий шийковий варіант Ø12,0. Кришка, ущільнення й основний корпус не масштабувалися. Це НЕ точна модель серійного Weidmüller 1909760000: його штатна різьба Ø12,5 у такий отвір не входить. Вибрати фактичний ввід під Ø12,0 та приміряти; штатний Ø12,5 не замовляти як гарантовано сумісний.',
 'XT60E-M: фланець перенесено всередину на 6,5 мм; передня площина фланця прилягає до внутрішньої стінки X=153,360 мм. Розмір отвору під носик 8,5×16,0 мм, крок кріплення 20,5 мм, два отвори Ø2,8 під M2,5. Два гвинти M2,5×6 заходять ззовні. Локальна внутрішня вибірка звільняє фланець; відповідна вибірка зроблена в нижній кришці. Зовнішній уступ у цій зоні має верх Z=30,5 мм.',
 'TFT GMT020-02 7P: міжцентрові 58×28 мм; чотири отвори Ø2,5 за кресленням виробника. Плата 62×37,25×1,2 мм. Власник задав фактичний передній габарит 52×36,5 мм — він має пріоритет над меншим номінальним BL у каталозі. Внутрішня ніша 52,4×36,9 мм, номінальний зазор 0,2 мм з кожного боку. Чотири інтегровані стійки мають пілот Ø1,6 під нарізання M2×0,4. Кріплення — чотири M2×5 DIN 7985 знизу плати. Різьбові поверхні гвинтів спрощені.',
 'Захисне скло — окрема деталь 52×36×2 мм у базовій збірці. Зовнішня посадка 52,4×36,4 мм, дно Z=28,3, висота бортика Z=30,5 мм. Світлове вікно 50×34 мм залишає опорну полицю під краями скла й відкриває активну область TFT 40,8×30,6 мм. Під склом закладено 0,15 мм під тонкий клеєвий шар; клей не змодельований. Для скла 1 мм додано окрему опційну рамку 52×36×1 мм; вона не встановлена в базовій збірці зі склом 2 мм.',
 'Контактний ряд TFT виправлено на короткий край за кресленням виробника: 7 отворів Ø0,8 із кроком 2,54 мм, на 2,8 мм від короткого краю PCB. Розмір 5,6 мм стосується відступу BL, а не контактів. У цій збірці H06 припаюється безпосередньо до отворів. Прямий заводський штирьовий роз’єм із загальною висотою модуля до 12,1 мм не встановлюється: при наявності його демонтувати перед складанням. Порядок 1 GND, 2 VCC, 3 SCL, 4 SDA, 5 RST, 6 DC, 7 CS звірити з маркуванням фактичної плати.',
 'Лоток/ніша TPS54560: внутрішня довжина збільшена з 41,0 до 41,5 мм, зовнішня — з 42,6 до 43,1 мм; приріст 0,50 мм симетрично. Сам готовий модуль 40×20 мм не масштабувався. Бокові й висотні параметри лотка збережені; вибірки під стійки нижньої кришки збережені.',
 f'Кабелі H05, H06, EXT02 і EXT03 узгоджені з новими клемами XT60 та контактним рядом TFT. Внутрішні відрізки: AWG20 {totals["20"]} мм; AWG24 {totals["24"]} мм; AWG26 {totals["26"]} мм. XLSX/CSV/PDF, монтажні картки, STEP і SOLIDWORKS мають використовувати один wire_routes.json. Довжини попередні: приміряти до нарізання.',
 'Попереднє усунення перетину XT90/SK1 збережено: SK1 NC 60 °C зовні, центр Y=80 мм; XT90 роз’єднаний на 5 мм у сервісному вигляді. Відстань між тілами понад 27 мм. Нагрівач виключений із закупівлі за вказівкою власника.',
 'Перевірки CAD виконуються по кожній парі окремих тіл: валідність, відсутність небажаних перетинів, три Ø12 отвори, чотири координати кріплення TFT, габарити скла, внутрішній монтаж XT60, один зв’язний об’єм корпусу/кришки/лотка. Врізання номінального M2 у пілот Ø1,6 є навмисним різьбовим зачепленням. Пілот перед встановленням нарізати M2×0,4. Повна перевірка взаємних перетинів гнучких кабелів не замінює фізичного монтажу.',
 'Фізична примірка, пробний друк, випробування герметичності та стендові електричні випробування не виконані. FDM-усадка й точність отворів залежать від матеріалу/принтера; робочі посадки перевірити на пробних фрагментах. Зовнішній контур корпусу в XY збережений; нові місцеві уступи під скло та XT60 додають 1,5 мм по висоті.'
]
sources=[dict(title='GoldenMorning GMT020-02 manufacturer mounting drawing',file='08_Instructions_Service/sources/RevI_CAD/GoldenMorning_GMT02002_drawing.webp',url='https://goldenmorninglcd.com/wp-content/uploads/2023/08/Drawing2.0-inch-TFT.webp'),dict(title='GoldenMorning 7 pin assignment',file='08_Instructions_Service/sources/RevI_CAD/GoldenMorning_GMT02002_7P_pinout.webp',url='https://goldenmorninglcd.com/wp-content/uploads/2023/08/Pin-Assignment2.0-inchTFTPins-7P.webp')]
for s in sources:s.update(sha256=hashlib.sha256((R/s['file']).read_bytes()).hexdigest(),retrieved='2026-11-30')
sources.append(dict(title='Community CAD candidate, not downloaded: HTTP 403',url='https://grabcad.com/library/gmt020-02-1',included=False))
(V/'cad_sources.json').write_text(json.dumps(sources,ensure_ascii=False,indent=2))
(S/'Mechanical_RevI_UA.md').write_text('# Механіка JK BMS RevI — 30.11.2026\n\n'+'\n\n'.join(notes)+'\n\n## Інтернет-джерела\n\n'+'\n'.join('- ['+s['title']+']('+s['url']+')' for s in sources)+'\n')
c=canvas.Canvas(str(S/'Mechanical_RevI_UA.pdf'),pagesize=(842,595));c.setTitle('JK BMS RevI — зміни та монтажні розміри');head(c,'Механіка RevI — що змінено');y=525
for n in notes:
 if y<150:c.showPage();head(c,'RevI — монтажні уточнення');y=525
 y=para(c,n,y)
c.showPage();head(c,'TFT — оригінальне креслення виробника');c.drawImage(str(S/'sources/RevI_CAD/GoldenMorning_GMT02002_drawing.webp'),40,100,width=740,height=410,preserveAspectRatio=True,anchor='c');text(c,25,65,'58×28 мм підтверджено виробником. Габарит передньої частини 52×36,5 мм заданий власником.',10);c.linkURL(sources[0]['url'],(25,25,800,50),relative=0);text(c,25,30,'Джерело: GoldenMorning — відкрити оригінал креслення',9);c.save()

# Readable orthographic CAD sheets for every changed mechanical interface.
specs=[('01_Upper_case_RevI','Корпус RevI',['3 отвори PG7 Ø12,0; не плутати з різьбою типового PG7 Ø12,5.','TFT: крок 58×28, підірізна ніша 52,4×36,9. Скло: посадка 52,4×36,4.','Світлове вікно 50×34; уступи зверху Z=30,5. XT60 монтується зсередини.']),('02_Lower_cover_RevI','Нижня кришка RevI',['Внутрішня вибірка під фланець XT60E-M.','Основний зовнішній контур, отвори кріплення та ущільнювальний кант збережені.']),('05_TFT_GMT02002_58x28_RevI','TFT: 58×28 мм',['PCB 62×37,25×1,2; 4 отвори Ø2,5 на прямокутнику 58×28.','Передній габарит 52×36,5 — фактичний розмір власника.','H06 припаяний безпосередньо, 7 отворів кроком 2,54 на короткому краї.']),('29_TPS54560_tray_Lplus0p5_RevI','Лоток TPS54560 +0,50 мм',['Внутрішня довжина 41,5; зовнішня 43,1; приріст +0,50.','Модуль 40×20; довжина збільшена симетрично відносно центра.']),('30_Protective_glass_52x36x2_RevI','Скло 52×36×2 мм',['Окрема прозора деталь; контур прямокутний. Кромку притупити.','Габарит 52,0×36,0; товщина 2,0 у базовій збірці; допуск контуру +0/−0,1.','Для скла 1 мм встановити додаткову рамку 1 мм. Скло не друкувати.']),('11_PG7_1_D12_reference_RevI','PG7: довідковий варіант Ø12',['Модель адаптована лише по шийці до заданого отвору Ø12.','Це не артикул Weidmüller 1909760000: штатний серійний діаметр 12,5.','Постачальник має підтвердити фактичну посадку у Ø12,0.']),('14_XT60E_M_Inside_RevI','XT60E-M: внутрішній монтаж',['Монтажна передня площина фланця X=153,360; фланець усередині.','Крок кріплення 20,5; 2×Ø2,8 у корпусі; M2,5×6 ззовні.','Отвір носика 8,5 по Y ×16,0 по Z. Геометрія роз’єму не масштабована.'])]
for name,title,lines in specs:
 s=cq.Shape.importBrep(str(R/'04_3D_Assembly_STEP/parts_BREP'/(name+'.brep')));b=s.BoundingBox();mins=[b.xmin,b.ymin,b.zmin];sz=[b.xlen,b.ylen,b.zlen]
 c=canvas.Canvas(str(D/(name+'.pdf')),pagesize=(842,595));head(c,title)
 for (a,d),x,y,lab in [((0,1),25,310,'XY'),((0,2),302,180,'XZ'),((1,2),576,180,'YZ')]:
  scale=min(235/max(sz[a],1),205/max(sz[d],1),6)
  c.setLineWidth(.30)
  for edge in s.Edges():
   pts=[edge.startPoint(),edge.endPoint()] if edge.geomType()=='LINE' else edge.sample(40)[0]
   for p,q in zip(pts,pts[1:]):
    p=p.toTuple();q=q.toTuple();c.line(x+(p[a]-mins[a])*scale,y+(p[d]-mins[d])*scale,x+(q[a]-mins[a])*scale,y+(q[d]-mins[d])*scale)
  text(c,x,y-18,f'{lab} / {scale:.2f}:1 / {sz[a]:.2f}×{sz[d]:.2f} мм',8)
 for j,line in enumerate(lines):text(c,24,120-j*17,line,9)
 text(c,24,31,'RevI • 30.11.2026 • CAD-види; деталі для друку — STL/STEP. Пробна примірка не виконана.',8);c.save()
# Exact rectangular glass drawing as DXF for a glass workshop.
dxf='0\nSECTION\n2\nHEADER\n9\n$INSUNITS\n70\n4\n0\nENDSEC\n0\nSECTION\n2\nENTITIES\n'
for (x,y),(xx,yy) in zip([(0,0),(52,0),(52,36),(0,36)],[(52,0),(52,36),(0,36),(0,0)]):dxf+=f'0\nLINE\n8\nGLASS_52x36_mm\n10\n{x}\n20\n{y}\n30\n0\n11\n{xx}\n21\n{yy}\n31\n0\n'
dxf+='0\nENDSEC\n0\nEOF\n';(D/'Protective_glass_52x36_RevI.dxf').write_text(dxf)

rows=json.loads((B/'09_Procurement_UA/document_rows.json').read_text());by={r['id']:r for r in rows}
for r in rows:
 for k in ['model','files']:
  for old,new in aliases.items():r[k]=r.get(k,'').replace(old,new)
  r[k]=r.get(k,'').replace('Wire_lengths_RevH','Wire_lengths_RevI')
by['P03']['note']='GMT020-02 7P; PCB 62×37,25×1,2; кріплення 58×28, 4×Ø2,5. Передня частина 52×36,5 за виміром власника. Прямий pin-header не ставити: H06 припаюється до отворів короткого краю. Креслення/розпіновка виробника збережені в sources/RevI_CAD.'
by['P32']['note']='3 комплекти PG7 з фактичною посадкою у Ø12,0 за вимогою власника. CAD — довідковий варіант шийки Ø12,0; штатний Weidmüller PG7 Ø12,5 НЕ сумісний. Поточна картка — аналог, діаметр підтвердити до оплати. Гайка AF15×2,8; шайба Ø16,5/12,1×2; ширшу гайку приміряти.'
by['P32']['status']='Посадку Ø12,0 підтвердити продавцем';by['P32']['mpn']='PG7 / виконання під фактичний отвір Ø12,0'
by['P38'].update(buy=10,pack='Мінімум 10 шт. за карткою Rozetka',checked='30.11.2026',vendor_title='Гвинт DIN912, M2,5*6',status='Картка заявляє наявність; підтвердити',image_kind='Схема за CAD RevI / DIN912',item='Гвинт M2,5×6 для XT60E-M, монтаж ззовні',mpn='M2.5×6, циліндрична головка',note='2 шт. XT60E-M має внутрішній фланець; гвинти заходять ззовні. У CAD головка Ø4,5×2,5; довжина 6 мм під головкою. Відповідність фактичній різьбі/довжині звірити до затягування.')
by['M05'].update(mpn='TPS54560 bay 41.5 mm / RevI',note='Ніша/лоток довші на 0,50 мм: внутрішня 41,5; зовнішня 43,1. Вирізи під стійки кришки враховані. Надрукувати 1 шт., приміряти плату 40×20 без масштабування.')
for rid in ['P29','P30']:by[rid]['mpn']='RevI / 30.11.2026';by[rid]['note']='Друкувати саме STL RevI. '+('PG7 Ø12; TFT 58×28; скло 52×36; XT60 зсередини; місцеві уступи +1,5 мм.' if rid=='P29' else 'Внутрішня вибірка під фланець XT60E-M; старий STL RevD не використовувати.')
base=dict(unit='шт.',buy=1,status='На замовлення за кресленням',pack='',files='',checked='30.11.2026',http=200,image_source_url='',image_kind='Ілюстрація CAD / розміри проєкту')
glass=dict(base,id='M06',section='Виготовлення',ref='CG1',item='Захисне прозоре скло 52×36×2 мм',mpn='52×36×2 mm / RevI',need=1,url='https://kzs.com.ua/rezka-stekla-i-zerkal/',shop='Київський завод скла',note='Базова збірка зі склом 2 мм; контур 52×36 (+0/−0,1). Притупити кромки. Можливість виготовити таку малу деталь, матеріал та допуск погодити з виконавцем. Якщо скло вже є — повторно не замовляти.',model='04_3D_Assembly_STEP/parts_STEP/30_Protective_glass_52x36x2_RevI.step',files='08_Instructions_Service/Updated_part_drawings/30_Protective_glass_52x36x2_RevI.pdf',vendor_title='Послуга різання скла за розмірами',image='09_Procurement_UA/images/item_M06.jpg')
shim=dict(base,id='M07',section='Виготовлення',ref='CG1-S',item='Опційна рамка під скло товщиною 1 мм',mpn='52×36×1, TPU / RevI',need=0,buy=0,url=by['P29']['url'],shop=by['P29']['shop'],note='Потрібна тільки для скла 1 мм. Для базової збірки зі склом 2 мм не друкувати й не встановлювати. Зовнішній контур 52×36, вікно 50×34, товщина 1 мм.',model='04_3D_Assembly_STEP/Component_Library/Glass_spacer_52x36x1_RevI/Glass_spacer_52x36x1_RevI.step',files='05_Print_STL/Glass_spacer_52x36x1_RevI.stl',vendor_title='Послуга 3D-друку деталі за STL',image='09_Procurement_UA/images/item_M07.jpg')
screw=dict(base,id='P40',section='Покупні компоненти',ref='SC4',item='Гвинт дисплея M2×5, напівкругла головка',mpn='M2X5/D7985-A4',need=4,buy=10,url='https://smdua.in.ua/m2x5-d7985-a4_id246173',shop='SMDua',status='Наявність і фасування уточнити',note='4 шт. на один дисплей; 10 із запасом. DIN7985, M2×5, головка Ø4×1,6; різьба M2×0,4. У чотирьох стійках корпусу нарізати M2 по пілоту Ø1,6; не переплутати із саморізами кнопок.',model='04_3D_Assembly_STEP/parts_STEP/31_TFT_M2x5_1_RevI.step',vendor_title='M2X5/D7985-A4 Винт M2x5 DIN7985',image='09_Procurement_UA/images/item_P40.jpg',image_source_url='https://smdua.in.ua/image/cache/catalog/product/59706-100x75.jpg',image_kind='Типове креслення продавця')
rows.extend([glass,shim,screw])
for rr in rows:
 if rr['id'].startswith('W'):
  gauge=rr['mpn'].split(' / ')[0][3:];ua=rr['mpn'].split(' / ')[1];col={'чорний':'black','червоний':'red','синій':'blue','зелений':'green','білий':'white','жовтий':'yellow','помаранчевий':'orange'}[ua]
  mm=sum(w['cut_length_mm'] for w in wires if w['inside_case'] and w['AWG']==gauge and w['color']==col);rr['need']=mm/1000;rr['note']=f'Внутрішні відрізки RevI із сервісним запасом: {mm} мм цього кольору. Зовнішні кабелі окремо. Для JST XA перевірити Ø ізоляції 0,8–1,9 мм.'
for r,label,ring in [(glass,'52 x 36 x 2 mm',False),(shim,'52 x 36 x 1 mm / OPTION',True)]:
 im=Image.new('RGB',(700,460),'#f3f6f8');dr=ImageDraw.Draw(im);f=ImageFont.truetype(font,24)
 dr.polygon([(110,125),(520,100),(600,300),(185,335)],fill='#bee1e7' if not ring else '#778899',outline='#2d6077',width=4)
 if ring:dr.polygon([(130,136),(506,114),(578,288),(200,318)],fill='#f3f6f8',outline='#2d6077',width=2)
 dr.text((90,380),label,font=f,fill='#153445');dr.text((90,30),'JK BMS RevI / CG1'+('-S' if ring else ''),font=f,fill='#153445');im.save(R/r['image'],quality=90)
(P/'document_rows.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
(R/'05_Print_STL/README_UA.txt').write_text('RevI — друкувати 01_Upper_case_RevI.stl, 02_Lower_cover_RevI.stl, 09_Button_cradle_RevD.stl та 29_TPS54560_tray_Lplus0p5_RevI.stl.\nGlass_spacer_52x36x1_RevI.stl — тільки для скла 1 мм; базова збірка має скло 2 мм і без цієї рамки.\nОдиниці — мм. Масштаб 100%. Корпус/кришка/лоток: PETG або інший погоджений матеріал; рамка-опція: TPU.\n4 пілоти Ø1,6 для дисплея нарізати M2×0,4; 4 гвинти M2×5. Отвори PG7 Ø12,0 звірити з фактичними вводами. Пробна примірка обов’язкова.\n')
(S/'sources/RevI_CAD/README_UA.md').write_text('Креслення та розпіновка TFT завантажені з сайту GoldenMorning 30.11.2026. URL і SHA256 — ../../validation/RevI/cad_sources.json.\nГотову громадську CAD-кандидатуру знайдено на https://grabcad.com/library/gmt020-02-1, але завантаження повертає HTTP403; цей файл НЕ включено і не видається за завантажений. Модель TFT RevI побудована за кресленням виробника та уточненими розмірами власника.\nPG7 D12 — явно позначена установча довідкова модифікація, не заводська модель Weidmüller. Оригінал заводського PG7 Ø12,5 збережений у сусідній RevH_CAD.\n')
print('REV_I_DOCS_BOM_READY',len(rows),totals,flush=True)
