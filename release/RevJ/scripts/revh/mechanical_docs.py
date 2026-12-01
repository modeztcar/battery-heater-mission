from pathlib import Path
import json,hashlib,textwrap,html
import cadquery as cq
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
R=Path(__file__).resolve().parents[2];S=R/'08_Instructions_Service';D=R/'02_Assembly_Wiring_Images';V=S/'validation/RevH';SRC=S/'sources/RevH_CAD'
source_list=[
 ('PG7, офіційна модель Weidmüller','Weidmuller_1909760000_PG7.stp','https://assets.dam.weidmueller.com/assets/api/ba0a4901-b145-4392-b4cc-5f9012f512c2/original/1909760000.stp'),
 ('PG7, паспорт виробника','PG7_gland_manufacturer.pdf','https://datasheet.weidmueller.com/pdf/en/1909760000/scope/2/'),
 ('Гайка PG7 AF15×2,8, паспорт','PG7_nut_manufacturer.pdf','https://datasheet.weidmueller.com/pdf/en/1694070000/scope/2/'),
 ('Шайба PG7 Ø16,5/12,5×2, паспорт','PG7_washer_manufacturer.pdf','https://datasheet.weidmueller.com/pdf/en/1719440000/scope/2/'),
 ('XT60E-M, громадська CAD-модель','XT60E-M_PedroS235.step','https://github.com/PedroS235/perceptron_bot/blob/main/CAD/Components/XT60E-M.step'),
 ('XT60E-M, креслення AMASS','XT60E-M_official.pdf','https://www.china-amass.net/uploads/36.XT60E-M%EF%BC%88V04%EF%BC%89-SPEC-2025V0.pdf'),
 ('XT90 female, громадська CAD-модель','XT90_F_ZINKTiti.step','https://github.com/ZINKTiti/30-bibliotheque-Modelisme/blob/7c3f384b877e8f63d8c6bcadda583b8e16325fe6/00%20Modelisme/Accessoires/Connecteur/XT/xt90_female.STEP'),
 ('XT90 male, оригінал IGES','XT90_M_ZINKTiti.igs','https://github.com/ZINKTiti/30-bibliotheque-Modelisme/blob/7c3f384b877e8f63d8c6bcadda583b8e16325fe6/00%20Modelisme/Accessoires/Connecteur/XT/XT90%20male.igs')]
sources=[]
for title,file,url in source_list:
 p=SRC/file;assert p.exists(),p;sources.append({'title':title,'file':str(p.relative_to(R)),'url':url,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size})
(V/'cad_sources.json').write_text(json.dumps(sources,ensure_ascii=False,indent=2))
clear=json.loads((V/'mechanical_clearance.json').read_text());gap=clear['checks'][0]['clearance_mm'];changes=json.loads((V/'wire_changes.json').read_text())
md=f'''# Механіка RevH — 29.11.2026

Оновлення до повного пакета RevG. Схема живлення RevE, плата-носій RevD та прошивка v4.3.0 збережені.

## Що змінено

- Три габаритні моделі PG7 замінені детальним офіційним STEP Weidmüller VG PG7-K67, 1909760000. Додані окрема монтажна гайка AF15×2,8 мм і ущільнювальна шайба Ø16,5/12,5×2 мм. Гайка і шайба побудовані за паспортами 1694070000 / 1719440000; гвинтова різьба гайки спрощена до монтажного діаметра. Стяжні пальці, корпус, кришка й кабельне ущільнення — із вихідного CAD.
- XT60E-M замінений детальним STEP з геометрією фланця, поляризованої порожнини, кріплення та контактів. Модель громади, не офіційний STEP AMASS. Габарити 27,18×12,00×16,60 мм звірено з офіційним кресленням 27,1±0,3 × 12,1±0,3 × 16,7±0,3 мм; міжосьовий розмір отворів 20,5 мм. Візуальне розділення матеріалів зроблено без зміни сумарної геометрії.
- XT90 замінений двома деталізованими моделями кабельної пари. Це моделі громади з незалежного репозиторію. Чоловіча модель IGES зшита у 3 тіла та виправлена ShapeFix; вихідний IGES збережено. Масштаб не змінювався. Через відмінність CAD-джерел модель не підтверджує сумісність довільної пари різних виробників.
- XT90 показаний роз’єднаним у сервісному положенні: торці половин розділяє 5 мм. Перед встановленням звірити маркування полярності на фактичних деталях. Тіла не використовуються як калібр контактів.
- SK1 KSD9700 NC 60 °C перенесений на +30 мм по Y: центр Y=80 мм, корпус X=212…232 мм, Z=12…15,7 мм. Нагрівач залишається зовнішнім і в закупівлю не включений.
- Гайку FU1 повернуто на 30° навколо його осі, зазор до PG7-1 — 0,832 мм; клеми не переміщені. У довідковій моделі виправлено положення фланця відносно панельної площини: він зміщений назовні на 1,8 мм у межах попереднього зовнішнього габариту. Усунено внутрішнє дублювання об’ємів корпусу/ковпачка. Посадка перевірена по окремих тілах; форма друкованого корпусу збережена.
- Перебудовано зовнішні кабелі до XT90 та дві лінії SK1, зворотну лінію нагрівача й кінці H05 до нових контактів XT60E-M. Оціночні довжини оновлені в XLSX/CSV/PDF та STEP-джгутах.

## Перевірка геометрії

До оновлення XT90/SK1 мали спільний об’єм 198,8595 мм³. У RevH спільний об’єм дорівнює 0 мм³, мінімальна відстань між тілами {gap:.3f} мм.

Три PG7 не перетинають корпус, кришку та плату; PG7-2/XT60E-M мають номінальний зазор 1,388 мм. PG7-3/компонування плати — 0,330 мм: це малий номінальний зазор, перевірити фактичні деталі при примірці. Зовнішні кабелі до XT90 не перетинаються (зазор 6,199 мм). Ущільнювальні шайби двох сусідніх PG7 номінально дотикаються при кроці осей 16,5 мм. Контакт фланців і шайб зі стінкою є навмисним монтажним дотиком.

Вводи встановлені без масштабування. Мінімальний допуск тесселяції / CAD не є допуском виготовлення. Числова перевірка не підтверджує IP-захист, натяг, міцність, момент затягування чи фізичну посадку. Пробна збірка ще не виконана.

## Закупівля PG7

Картка українського продавця в рядку P32 є аналогом, а не гарантією точного збігу з еталонним Weidmüller CAD. Потрібно 3 комплекти: PG7 Ø12,5, різьбова частина 8 мм, корпус L30 / AF15, кабель 3–6,5 мм, гайка PG7 AF15×2,8 та шайба Ø16,5/12,5×2. Якщо продавець дає широку пластикову гайку AF19, вона не замінює змодельовану AF15 без перевірки компоновки. Розміри підтвердити перед оплатою; наявність і ціна не перевірялися повторно для всіх старих позицій.

## Довжини

28 внутрішніх дротів: AWG20 — 550 мм, AWG24 — 320 мм, AWG26 — 1150 мм (сума рекомендованих відрізків). Це оцінка з сервісними й кінцевими припусками, перед нарізанням приміряти. Зовнішні відрізки не входять у цей підсумок. Для SK1 довжина до нагрівача визначається фактичною установкою.

## Актуальні файли

- `04_3D_Assembly_STEP/JK_BMS_RevH_Wired.step`
- `02_Assembly_Wiring_Images/Assembly_wiring_RevH_UA.pdf`
- `03_Wires_Harnesses/Wire_lengths_RevH.xlsx` / `.pdf` / `Wire_lengths_inside.csv`
- `START_HERE.html` — обертання, рознесення, описи, шляхи, документи та закупівля офлайн.
- `validation/RevH/` — джерела, числові зазори та зміни дротів.

## Джерела

'''
for s in sources:md+=f"- [{s['title']}]({s['url']}) — `{s['file']}`; SHA256 `{s['sha256']}`.\n"
(S/'Mechanical_RevH_UA.md').write_text(md)
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';pdfmetrics.registerFont(TTFont('UA',font));pdfmetrics.registerFont(TTFont('UAB',font.replace('Sans.ttf','Sans-Bold.ttf')));sty=ParagraphStyle('body',fontName='UA',fontSize=9,leading=13);c=canvas.Canvas(str(S/'Mechanical_RevH_UA.pdf'),pagesize=(842,595));c.setTitle('JK BMS — механіка RevH')
def page(title):
 c.setFillColorRGB(.1,.2,.3);c.rect(0,550,842,45,fill=1,stroke=0);c.setFillColorRGB(1,1,1);c.setFont('UAB',17);c.drawString(25,566,title);c.setFillColorRGB(0,0,0)
def para(t,x,y,width):
 p=Paragraph(html.escape(t),sty);_,h=p.wrap(width,1000);p.drawOn(c,x,y-h);return y-h-8
page('JK BMS RevH — оновлена повна збірка');c.drawImage(str(D/'overview.png'),20,135,802,402,preserveAspectRatio=True,anchor='c');para(f'XT90 / SK1: перетин 0 мм³; зазор {gap:.2f} мм. XT90 роз’єднаний, проміжок торців 5 мм. Корпус прозорий для огляду монтажу.',25,112,792);para('Візуалізація отримана з CAD. Фізична посадка, пробний друк та стендові випробування не виконані.',25,69,792);c.showPage()
page('Монтажний вигляд зверху');c.drawImage(str(D/'top.png'),20,100,802,435,preserveAspectRatio=True,anchor='c');para('SK1 переміщено на +30 мм по Y. Електричне послідовне включення у гілці підігріву збережене.',25,80,792);c.showPage()
page('Зміни та контрольні зазори');y=530
for t in [
 'PG7: офіційний STEP VG PG7-K67 / 1909760000; три встановлені вузли з гайками AF15×2,8 та шайбами Ø16,5/12,5×2 мм. Масштаб деталей збережено.',
 'XT60E-M: детальна громадська модель. Габарити та крок кріплення 20,5 мм звірені з кресленням AMASS. Нові паяльні кінці H05 узгоджені з положенням контактів.',
 'XT90: детальна кабельна пара; джерела громади. IGES чоловічої частини зшито й виправлено без масштабування. Вигляд роз’єднаний; сумісність різних виробників не підтверджена.',
 f'SK1 / XT90: перетин до оновлення 198,8595 мм³; тепер 0 мм³, зазор {gap:.3f} мм. SK1: центр Y=80 мм, X=212…232 мм, Z=12…15,7 мм.',
 'PG7-2 / XT60E-M: зазор 1,388 мм. PG7-3 / компонування плати: 0,330 мм, потрібна фізична примірка. Шайби PG7-1 і PG7-2 номінально дотикаються. Зовнішні кабелі XT90: перетин 0 мм³, зазор 6,199 мм.',
 'FU1: гайка повернута на 30°. У довідковій моделі фланець поставлено зовні панелі, усунено внутрішнє дублювання тіл. Корпус і друковані STL збережено. Перетини FU1/корпус, FU1/запобіжник, FU1/PG7 перевірено по окремих тілах: 0 мм³.',
 'Картка продавця PG7 у закупівлі — аналог. Перед оплатою звірити корпус L30/AF15, різьбу PG7 Ø12,5×8, кабель 3–6,5, гайку AF15×2,8 і шайбу Ø16,5/12,5×2. Потрібно 3 повних комплекти.',
 '28 внутрішніх дротів: AWG20 550 мм; AWG24 320 мм; AWG26 1150 мм. Це сума відрізків із припусками; зовнішні відрізки не враховані. Приміряти перед нарізанням.'
 ]:y=para(t,25,y,792)
c.showPage();page('CAD-джерела та походження моделей');y=532
for s in sources:
 y=para(s['title']+' — '+Path(s['file']).name,25,y,792);c.setFont('UA',8);c.setFillColorRGB(.08,.3,.6);c.drawString(25,y-2,'Відкрити джерело');c.linkURL(s['url'],(25,y-5,200,y+10),relative=0);c.setFillColorRGB(0,0,0);y-=22
para('Точні URL, SHA256 і пояснення спрощень включені в Mechanical_RevH_UA.md та validation/RevH/cad_sources.json. Гайка змодельована за паспортом; її гвинтова поверхня спрощена. Для PG7 збережено мінімальний допуск OCCT 0,00001 мм без зміни габаритів.',25,y-5,792);c.save()
print('MECHANICAL_DOCS_READY',len(sources),'sources',flush=True)
