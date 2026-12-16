from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
css=(ROOT/'ui/styles.css').read_text();js=(ROOT/'ui/app.js').read_text()+'\n'+(ROOT/'ui/access.js').read_text()+'\nboot();';drawing=(ROOT/'ui/drawing.svg').read_text()
def html(live):
 return '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Electra | Operations platform</title><style>'+css+'</style><div id="root"></div><div id="overlay"></div><div id="flash" aria-live="polite"></div><script>window.ELECTRA_LIVE='+str(live).lower()+';const drawing='+json.dumps(drawing)+';\n'+js+'</script></html>'
(ROOT/'static/index.html').write_text(html(True))
(ROOT/'docs/Electra-Platform-V2.html').write_text(html(False))
print('Built authenticated UI and standalone design prototype')
