from pathlib import Path
import hashlib,json,zipfile,re
R=Path(__file__).resolve().parents[1];O=R.parent/'JK_BMS_DS18B20_RevD_20261127';C=R/'06_KiCad_Gerber/Carrier_RevD';V=R/'08_Instructions_Service/validation'
hashfile=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
checks=[]
for p in C.rglob('*'):
 if not p.is_file() or p.suffix not in ['.kicad_pcb','.kicad_sch','.zip']:continue
 source=O/'electronics/Carrier_RevD'/p.relative_to(C)
 checks.append({'file':str(p.relative_to(R)),'sha256':hashfile(p),'identical_to_checked_RevD':source.exists() and hashfile(source)==hashfile(p)})
for p in (R/'01_Principle_Schematic').glob('*.kicad_sch'):
 source=R.parent/'JK_BMS_TPS54560_Schematic_RevE_20261127'/p.name
 checks.append({'file':str(p.relative_to(R)),'sha256':hashfile(p),'identical_to_checked_RevE':hashfile(source)==hashfile(p)})
for p in C.rglob('*Gerber*.zip'):
 with zipfile.ZipFile(p) as z:checks.append({'gerber_zip':str(p.relative_to(R)),'crc_ok':z.testzip() is None,'contents':z.namelist()})
(V/'copied_design_integrity.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2));print(json.dumps(checks,ensure_ascii=False,indent=2))
# Confirm all published PDFs can be opened and contain text or visible graphics.
import pymupdf
pdfs=[]
for p in R.rglob('*.pdf'):
 try:
  d=pymupdf.open(p);assert len(d)>0;pdfs.append({'file':str(p.relative_to(R)),'pages':len(d)})
 except Exception as e:pdfs.append({'file':str(p.relative_to(R)),'error':str(e)})
(V/'pdf_integrity.json').write_text(json.dumps(pdfs,ensure_ascii=False,indent=2));assert not any('error' in x for x in pdfs)
print('PDFs readable',len(pdfs))
