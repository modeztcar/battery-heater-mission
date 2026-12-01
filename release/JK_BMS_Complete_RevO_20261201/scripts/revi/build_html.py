from pathlib import Path
import json,base64,shutil
R=Path(__file__).resolve().parents[2];V=R/'00_Viewer';template=(R/'scripts/revi/viewer.html').read_text();vendor=V/'vendor';three=vendor/'three-0.160.1.min.js';fonts=[]
for family,name in [('Satoshi','Satoshi-Regular.woff2'),('Familjen Grotesk','FamiljenGrotesk-SemiBold.woff2'),('JetBrains Mono','JetBrainsMono-Regular.woff2')]:
 p=vendor/name
 if p.exists():fonts.append("@font-face{font-family:'"+family+"';src:url(data:font/woff2;base64,"+base64.b64encode(p.read_bytes()).decode()+") format('woff2');font-display:swap}")
# Local Cyrillic glyph fallback, embedded to keep the interface fully offline.
p=Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf');fonts.append("@font-face{font-family:'DejaVu Sans';src:url(data:font/ttf;base64,"+base64.b64encode(p.read_bytes()).decode()+") format('truetype');font-display:swap}")
page=template.replace('__FONTS__','\n'.join(fonts)).replace('__THREE__',three.read_text().replace('</script','<\\/script')).replace('__DATA__',(V/'viewer_data.json').read_text().replace('</script','<\\/script'))
(R/'START_HERE.html').write_text(page);print('HTML',len(page.encode()),'bytes')
