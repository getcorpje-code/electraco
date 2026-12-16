from pathlib import Path
import re
R=Path(__file__).resolve().parents[1];out=R/'dist';out.mkdir(exist_ok=True)
parts=[]
for name in ['core.mjs','seed.mjs','ui.mjs','app.mjs']:
 text=(R/'worker'/name).read_text();text=re.sub(r'^import .*?;\n','',text,flags=re.M);text=text.replace('export const ','const ').replace('export function ','function ');parts.append(text)
(out/'index.js').write_text('\n'.join(parts))
print('Built direct Cloudflare Worker: cloudflare/dist/index.js')
