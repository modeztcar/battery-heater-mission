from pathlib import Path
import json,uuid,math
R=Path('/home/adom/project/JK_BMS_TPS54560_Schematic_RevE_20261127');R.mkdir(exist_ok=True)
NAME='JK_BMS_Power_RevE';ROOT=str(uuid.uuid4());U=lambda:str(uuid.uuid4());Q=lambda x:json.dumps(str(x),ensure_ascii=False)
eff='(effects (font (size 1.15 1.15)))'
def prop(k,v,x,y,hide=False):return f'(property {Q(k)} {Q(v)} (at {x} {y} 0) (effects (font (size 1.3 1.3))'+(' (hide yes)' if hide else '')+'))'
def ln(a,b,w=.25):return f'(polyline (pts (xy {a[0]} {a[1]}) (xy {b[0]} {b[1]})) (stroke (width {w}) (type default)) (fill (type none)))'
def symtext(t,x,y,size=1.2):return f'(text {Q(t)} (at {x} {y} 0) (effects (font (size {size} {size}))))'
def rect(a,b):return f'(rectangle (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) (stroke (width .25) (type default)) (fill (type background)))'
# Pins are (number,name,dx,dy,angle,type), in symbol coordinates; y is upward.
defs={
 'Battery':([('1','+58V',8,5,180,'passive'),('2','B-',8,-5,180,'passive')],rect((-5,10),(3,-10))),
 'Fuse':([('1','',-8,0,0,'passive'),('2','',8,0,180,'passive')],rect((-4,2),(4,-2))+ln((-4,0),(4,0))),
 'NTC':([('1','',-8,0,0,'passive'),('2','',8,0,180,'passive')],rect((-4,2),(4,-2))+ln((-5,-3),(4,3))+ln((-7,-3),(-5,-3))),
 'TPS54560':([('1','VIN+',-24,8,0,'passive'),('2','VIN-',-24,-8,0,'passive'),('3','5V+',24,8,180,'power_out'),('4','5V-',24,-8,180,'passive')],rect((-20,15),(20,-15))+symtext('58 V → 5 V',0,0,2)),
 'Diode':([('1','A',-8,0,0,'passive'),('2','K',8,0,180,'passive')],ln((-4,3),(-4,-3))+ln((-4,-3),(3,0))+ln((3,0),(-4,3))+ln((3,-3),(3,3))),
 'Controller':([('1','5V',-30,42,0,'passive'),('2','GND',-30,30,0,'passive'),('3','3V3',30,42,180,'power_out'),('4','GPIO24 / RELAY',30,15,180,'output'),('5','GPIO6 / SCK',30,0,180,'output'),('6','GPIO8 / MOSI',30,-5,180,'output'),('7','GPIO5 / RST',30,-10,180,'output'),('8','GPIO4 / DC',30,-15,180,'output'),('9','GPIO10 / CS',30,-20,180,'output'),('10','GPIO1 / DQ',30,-30,180,'bidirectional'),('11','GPIO0 / UP',-30,5,0,'input'),('12','GPIO9 / DOWN',-30,-5,0,'input'),('13','GPIO23 / OK',-30,-15,0,'input')],rect((-25,48),(25,-38))+symtext('WeAct ESP32-C5-A',0,25,1.7)+symtext('+ плата-основа',0,19,1.4)+symtext('3.3 V: регулятор WeAct',0,-29,1.1)),
 'RelayModule':([('1','DC+ / 5V',-30,20,0,'power_in'),('2','DC- / GND',-30,5,0,'passive'),('3','IN / HIGH',-30,-10,0,'input'),('4','COM',30,5,180,'passive'),('5','NO',30,-10,180,'passive'),('6','NC',30,-25,180,'passive')],rect((-25,32),(25,-32))+ln((3,28),(3,-28),.15)+symtext('Оптопара',-12,-18,1.1)+symtext('+ драйвер',-12,-23,1.1)+ln((18,5),(10,5))+ln((10,5),(17,-7))+ln((18,-10),(25,-10))+ln((18,-25),(25,-25))+symtext('H',-12,7,2)),
 'ThermostatNC':([('1','',-8,0,0,'passive'),('2','',8,0,180,'passive')],ln((-4,0),(4,0))+ln((-8,0),(-4,0))+ln((4,0),(8,0))+ln((-1,0),(-3,3))+symtext('NC',0,-5)),
 'Heater':([('1','+',-8,0,0,'passive'),('2','-',8,0,180,'passive')],rect((-4,5),(4,-5))),
 'TFT':([(str(i+1),n,-24,15-i*5,0,'power_in' if i==1 else 'passive') for i,n in enumerate(['GND','3V3','SCK','MOSI','RST','DC','CS'])],rect((-20,21),(20,-21))+symtext('ST7789 / SPI',0,0,1.5)),
 'DS18B20':([('1','GND',-20,7,0,'passive'),('2','DQ',-20,0,0,'bidirectional'),('3','3V3',-20,-7,0,'power_in')],rect((-16,14),(16,-14))+symtext('Ø6 × 50',0,0,1.5)),
 'Buttons':([('1','COM / GND',-24,10,0,'passive'),('2','UP',-24,3,0,'passive'),('3','DOWN',-24,-4,0,'passive'),('4','OK',-24,-11,0,'passive')],rect((-20,17),(20,-17))+symtext('3 незалежні NO',0,0,1.3)),
 'Resistor':([('1','',-8,0,0,'passive'),('2','',8,0,180,'passive')],rect((-4,2),(4,-2)))
}
parts=[]
def part(ref,key,x,y,value,nets):parts.append(dict(ref=ref,key=key,x=x,y=y,value=value,nets=nets))
part('X1','Battery',25,75,'АКБ / JK BMS',{'1':'BAT58','2':'GND'})
part('FU1','Fuse',55,70,'10 A / 5×20',{'1':'BAT58','2':'58V_FUSED'})
part('RT1','NTC',75,82,'5 Ом / 5 А',{'1':'58V_FUSED','2':'DCDC_VIN'})
part('PS1','TPS54560',110,90,'TPS54560, модуль',{'1':'DCDC_VIN','2':'GND','3':'+5V','4':'GND'})
part('D1','Diode',153,88,'SS14',{'1':'+5V','2':'+5V_WEACT'})
part('A1','Controller',195,130,'ESP32-C5 + carrier',{'1':'+5V_WEACT','2':'GND','3':'+3V3','4':'RELAY_IN','5':'TFT_SCK','6':'TFT_MOSI','7':'TFT_RST','8':'TFT_DC','9':'TFT_CS','10':'ONEWIRE','11':'BTN_UP','12':'BTN_DOWN','13':'BTN_OK'})
part('K1','RelayModule',285,105,'FC-65 / 5 V / оптопара',{'1':'+5V','2':'GND','3':'RELAY_IN','4':'58V_FUSED','5':'58V_HEAT','6':None})
part('SK1','ThermostatNC',343,115,'60 °C / NC',{'1':'58V_HEAT','2':'58V_AFTER_THERMAL'})
part('EH1','Heater',380,115,'58 В / 3 А ≈ 174 Вт',{'1':'58V_AFTER_THERMAL','2':'GND'})
part('LCD1','TFT',72,239,'TFT 2.0″ / 240×320',{'1':'GND','2':'+3V3','3':'TFT_SCK','4':'TFT_MOSI','5':'TFT_RST','6':'TFT_DC','7':'TFT_CS'})
part('TS1','DS18B20',195,234,'DS18B20, 3 дроти',{'1':'GND','2':'ONEWIRE','3':'+3V3'})
part('SW1','Buttons',315,230,'Tact Switch Module 3 bit',{'1':'GND','2':'BTN_UP','3':'BTN_DOWN','4':'BTN_OK'})
part('R1','Resistor',185,267,'4.7 кОм, на carrier',{'1':'+3V3','2':'ONEWIRE'})
part('R2','Resistor',285,166,'10 кОм, на carrier',{'1':'RELAY_IN','2':'GND'})
symbols={}
for name,(pins,graphics) in defs.items():
 s=f'(symbol "System:{name}" (pin_names (offset .5)) (in_bom yes) (on_board no) '+prop('Reference','U',0,10)+prop('Value',name,0,-10)
 s+=f'(symbol "{name}_0_1" {graphics}) (symbol "{name}_1_1" '
 for num,n,px,py,angle,typ in pins:s+=f'(pin {typ} line (at {px} {py} {angle}) (length 4) (name {Q(n)} {eff}) (number {Q(num)} {eff}))'
 symbols[name]=s+'))'
s=f'(kicad_sch (version 20250114) (generator "eeschema") (uuid {ROOT}) (paper "A3") (title_block (title "JK BMS: TPS54560 58V to 5V / heater switched at 58V") (date "2026-11-27") (rev "E")) (lib_symbols '+''.join(symbols.values())+')'
def wire(points,width=.25):
 global s
 for a,b in zip(points,points[1:]):s+=f'(wire (pts (xy {a[0]} {a[1]}) (xy {b[0]} {b[1]})) (stroke (width {width}) (type default)) (uuid {U()}))'
def label(t,x,y,left=True):
 global s
 s+=f'(label {Q(t)} (at {x} {y} 0) (effects (font (size 1.15 1.15)) (justify {"left" if left else "right"} bottom)) (uuid {U()}))'
def note(t,x,y,size=1.5):
 global s
 s+=f'(text {Q(t)} (at {x} {y} 0) (effects (font (size {size} {size})) (justify left)) (uuid {U()}))'
manual={'X1.1','X1.2','FU1.1','FU1.2','RT1.1','RT1.2','PS1.1','PS1.2','PS1.3','PS1.4','D1.1','D1.2','A1.1','A1.2','A1.4','K1.1','K1.2','K1.3','K1.4','K1.5','SK1.1','SK1.2','EH1.1','EH1.2'}
pinmap={}
for p in parts:
 ref=p['ref'];key=p['key'];x=p['x'];y=p['y'];uid=U();pins=defs[key][0]
 h=48 if key=='Controller' else 32 if key=='RelayModule' else 21 if key=='TFT' else 17 if key=='Buttons' else 15 if key=='TPS54560' else 14 if key=='DS18B20' else 6
 s+=f'(symbol (lib_id "System:{key}") (at {x} {y} 0) (unit 1) (in_bom yes) (on_board no) (dnp no) (uuid {uid})'+prop('Reference',ref,x,y-h-7)+prop('Value',p['value'],x,y-h-3)+prop('Footprint','',x,y,True)+prop('Datasheet','',x,y,True)
 for num,*_ in pins:s+=f'(pin {Q(num)} (uuid {U()}))'
 s+=f'(instances (project "{NAME}" (path "/{ROOT}" (reference {Q(ref)}) (unit 1)))))'
 for num,pn,dx,dy,a,typ in pins:
  px=x+dx;py=y-dy;net=p['nets'][num];pinmap[ref+'.'+num]=dict(at=[px,py],net=net)
  if net is None:s+=f'(no_connect (at {px} {py}) (uuid {U()}))';continue
  if ref+'.'+num in manual:continue
  ex=px-7 if a==0 else px+7
  wire([(px,py),(ex,py)]);label(net,ex,py,left=a!=0)
wire([(33,70),(47,70)],.5)
wire([(63,70),(65,70),(65,40),(325,40),(325,100),(315,100)],.5);label('58V_FUSED',170,40)
wire([(65,70),(65,82),(67,82)],.5)
wire([(83,82),(86,82)],.5)
wire([(33,80),(38,80),(38,195),(397,195),(397,115),(388,115)],.5);label('GND',90,195)
wire([(86,98),(80,98),(80,195)])
wire([(134,98),(140,98),(140,195)])
wire([(134,82),(141,82),(141,88),(145,88)])
wire([(161,88),(165,88)])
wire([(141,82),(141,55),(240,55),(240,85),(255,85)]);label('+5V',175,55)
wire([(165,100),(153,100),(153,195)])
wire([(225,115),(255,115)]);label('RELAY_IN',232,115)
wire([(255,100),(246,100)]);label('GND',246,100,False)
wire([(315,115),(335,115)],.5)
wire([(351,115),(372,115)],.5)
for x,y in [(65,70),(141,82),(38,195),(80,195),(140,195),(153,195)]:s+=f'(junction (at {x} {y}) (diameter 1) (color 0 0 0 0) (uuid {U()}))'
note('ЖИВЛЕННЯ ЕЛЕКТРОНІКИ ТА СИЛОВЕ КОЛО ПІДІГРІВУ',16,18,2.5)
note('58 В → NTC 5 Ом / 5 А → TPS54560 → 5 В. Реле комутує окрему гілку 58 В через COM–NO.',16,27,1.7)
note('Нагрівач НЕ живиться від виходу 5 В.',280,151,1.6)
note('K1: перемичка H; RELAY_ACTIVE_HIGH=true.\n5 В — живлення модуля; GPIO24 — лише керування IN.\nGND контролера, DC/DC та входу реле спільний.',246,178,1.35)
note('ПЕРИФЕРІЯ: ЖИВЛЕННЯ 3.3 В ВІД WEACT, СИГНАЛЬНІ РОЗ’ЄМИ JST XA',16,208,1.7)
note('TS1: R1 підтяжка DQ до 3V3; 100 нФ біля зонда між VDD/GND.\nКнопки UP / DOWN / OK замикаються на GND.\nPS1 — готовий модуль TPS54560; перемичка виходу 5 В.',240,264,1.2)
note('Схема з’єднань готових модулів. Рейтинг реле для 58 В DC не підтверджено паспортом; силове коло потребує перевірки.',16,279,1.1)
s+=')\n';(R/(NAME+'.kicad_sch')).write_text(s)
(R/'System.kicad_sym').write_text('(kicad_symbol_lib (version 20241209) (generator "kicad_symbol_editor") '+''.join(v.replace('"System:','"',1) for v in symbols.values())+')')
(R/'sym-lib-table').write_text('(sym_lib_table (version 7) (lib (name "System") (type "KiCad") (uri "${KIPRJMOD}/System.kicad_sym") (options "") (descr "Ready-made module interfaces")))')
(R/(NAME+'.kicad_pro')).write_text(json.dumps({'meta':{'filename':NAME+'.kicad_pro','version':1}},indent=2))
(R/'connections.json').write_text(json.dumps(pinmap,ensure_ascii=False,indent=2))
print(R)
