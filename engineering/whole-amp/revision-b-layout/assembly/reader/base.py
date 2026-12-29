"""Common structure for the offline assembly reports. Keep the word list close to the data."""
from html import escape as esc
from pathlib import Path
from catalog import BASE, E
from urllib.parse import quote
import json, re
ASSETS='../../../../docs/engineering-reader/assets'
TABS={'index':'Assembly','packages':'Find a part','harness':'Harness','fit':'Fit review','print':'Board checks'}
def link(href,title,tag=''):
    return f'<a class="{tag}" href="{esc(href,quote=True)}">{esc(str(title))}</a>'
def table(head,rows,tag=''):
    return f'<div class="scroll {tag}" tabindex="0" role="region" aria-label="{esc(head[0])}"><table><thead><tr>'+''.join(f'<th scope="col">{esc(c)}</th>'for c in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{c}</td>'for c in row)+'</tr>'for row in rows)+'</tbody></table></div>'
def heading(tag,name,sub):
    return f'<div class="lead"><div class="eyebrow">{esc(tag)}</div><h1>{esc(name)}</h1><p>{esc(sub)}</p></div>'
def math(formula):
    return r'<div class="eq">\['+esc(formula)+r'\]</div>'
def glossary(rows):
    return '<details class="words" id="terms"><summary>Vocabulary key</summary><dl>'+''.join(f'<dt>{esc(key)}</dt><dd>{esc(definition)}</dd>'for key,definition in rows.items())+'</dl></details>'
def system(page,title,body,terms,js=''):
    tabs=''.join(f'<a href="{k}.html"'+(' aria-current="page"'if k==page else '')+'>'+v+'</a>'for k,v in TABS.items())
    gloss={'P1':'The first board and panel assembly trial. It has no fabrication approval.',
          'STEP':'A file that stores the three-dimensional shape of a part.',**terms}
    return f'''<!doctype html>
<html lang="en-US"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · Renegade</title>
<link rel="icon" href="view/tube.svg" type="image/svg+xml">
<link rel="stylesheet" href="{ASSETS}/katex/katex.min.css">
<link rel="stylesheet" href="reader/design.css">
<script defer src="{ASSETS}/katex/katex.min.js"></script><script defer src="{ASSETS}/katex/auto-render.min.js"></script><script defer src="{ASSETS}/math.js"></script>{js}
</head><body>
<header><div class="frame top"><a class="brand" href="index.html"><img width="40" height="40" src="view/tube.svg" alt="">RENEGADE</a><nav aria-label="Assembly">{tabs}</nav><a class="dark" href="view/gallery.html">3D boards <span aria-hidden="true">↗</span></a></div></header>
<main class="frame {page}"><div class="line"><span>Electric amplifier &nbsp; / &nbsp; December 28, 2026</span><b>Engineering hold</b></div>
{body}
{glossary(gloss)}
</main><footer class="frame"><div><b>Review only.</b> Do not order, cut, wire, fabricate or energize from these studies.</div><div><a href="#terms">Vocabulary key</a> · <a href="../../../../docs/engineering-reader/index.html">Engineering reader</a></div></footer></body></html>'''
def payload(value):
    return json.dumps(value,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
def render_links(path,keys,save):
    """Reserve URL fragments for the same targets used by the viewer's hash navigation."""
    value=path.read_text()
    remove=re.sub(r'\n?<div hidden aria-hidden="true" id="part-links">.*?</div>', '',value)
    section='<div hidden aria-hidden="true" id="part-links">'+''.join('<i id="'+esc(k)+'"></i>' for k in keys)+'</div>'
    current=remove.replace('<body>','<body>\n'+section,1)
    assert 'id="part-links"'in current
    if save and current!=value:path.write_text(current)
    assert path.read_text()==current
