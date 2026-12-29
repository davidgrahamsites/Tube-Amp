"""Publish a local source index from the channel register and engineering judgments."""
import csv,json,sys,re
from html import escape
from pathlib import Path
from collections import Counter
BASE=Path(__file__).resolve().parent
ROOT='../../engineering/whole-amp/revision-b-layout/assembly'
def watch(t):
    return f'{t//60}:{t%60:02d}'

def records():
    log=json.loads((BASE/'manifest.json').read_bytes())
    with (BASE/'applications.tsv').open() as f:items=list(csv.DictReader(f,delimiter='\t'))
    index={row['id']:row for row in items}
    videos=log['items']
    assert len(index)==len(items)==len(videos)==39 and len({v['id']for v in videos})==39
    assert sum(v['cues']for v in videos)==1895 and sum(v['duration_s']for v in videos)==4087
    assert Counter(q['tab']for q in videos)=={'videos':5,'shorts':34}
    for i,video in enumerate(videos,1):
        task=index[video['id']]
        assert video['available_tracks']and video['cues']>0 and re.fullmatch('[a-f0-9]{64}',video['caption_sha256'])
        assert 0<=video['start_s']<=video['last_s']<=video['duration_s']+1
        assert video['url']=='https://www.youtube.com/watch?v='+video['id']
        ts=[int(x)for x in task['seconds'].split()]
        assert ts==sorted(set(ts))and ts[0]>=0 and ts[-1]<video['duration_s']
        yield video,task,ts,i

def link(href,label):return f'<a href="{escape(href,quote=True)}">{escape(label)}</a>'
def section(group,data):
    rows=[]
    for v,q,seconds,i in data:
        if v['tab']!=group:continue
        href=v['url']
        jumps=' · '.join(link(href+'&t='+str(t)+'s',watch(t))for t in seconds if t)
        meta=watch(v['duration_s'])+' · '+('English captions' if 'English'in v['available_tracks']else 'Automatic captions')
        if jumps:meta+=' &nbsp; / &nbsp; '+jumps
        rows.append(f'''<tr id="item-{i}"><td>{i:02d}</td><td>{link(href,v['title'])}<small>{meta}</small></td><td><strong>{q['result']}</strong>{escape(q['application'])}</td></tr>''')
    return '<table><thead><tr><th>No.</th><th>Source and time</th><th>Use on this amplifier</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table>'

def page():
    data=list(records())
    return f'''<!doctype html><html lang="en-US"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GerberFiles · Renegade source review</title><link rel="icon" href="{ROOT}/view/tube.svg"><link rel="stylesheet" href="{ROOT}/reader/design.css">
<style>main.frame,header .frame,footer.frame{{max-width:1190px}}.catalog table{{table-layout:fixed;width:100%;min-width:0}}.catalog th:first-child{{width:6%}}.catalog th:nth-child(2){{width:41%}}.catalog td{{white-space:normal;vertical-align:top;padding:18px 13px}}.catalog small{{display:block;margin-top:.35rem;color:var(--quiet)}}.catalog strong{{display:block;margin-bottom:3px;font:700 12px/1.5 var(--mono);color:var(--rust);text-transform:uppercase}}.catalog tr:target{{background:#e4eff2}}.catalog h1{{max-width:900px}}.catalog .lead p{{max-width:830px}}.catalog .card{{min-height:0}}.catalog section{{margin:36px 0}}.catalog .actions{{gap:18px}}.catalog table a{{white-space:normal}}.catalog .split{{align-items:stretch}}@media(max-width:780px){{.catalog th:first-child{{width:11%}}.catalog td{{padding:9px 5px}}}}</style></head>
<body><header><div class="frame top"><a class="brand" href="{ROOT}/index.html"><img width="40" height="40" src="{ROOT}/view/tube.svg" alt="">RENEGADE</a><nav><a href="#videos">5 videos</a><a href="#shorts">34 Shorts</a><a href="#terms">Vocabulary key</a></nav><a class="dark" href="{ROOT}/print.html">Board checks ↗</a></div></header>
<main class="frame catalog">
<div class="line"><span>Source review &nbsp; / &nbsp; December 28, 2026</span><b>Engineering hold</b></div>
<div class="lead"><div class="eyebrow">GerberFiles &nbsp; / &nbsp; PCB assembly</div><h1>Two changes before the first build</h1>
<p>The placement check caught an extra resistor on the assembly list. The hole check caught narrow copper rings at a panel connector. Keep the four-board trial. Check the print, stencil and plug fit before making boards.</p></div>
<section class="split"><div class="card"><div class="eyebrow">01 &nbsp; / &nbsp; Reverb B</div><h2>Fit R605 once</h2><p>The old file listed 89 placements. The corrected file lists 88. Retain the two contact pads for the one external resistor. Leave the footprint empty.</p><div class="actions">{link('#item-5','Placement lesson')}{link(ROOT+'/print.html#r605','See the comparison')}</div></div>
<div class="card"><div class="eyebrow">02 &nbsp; / &nbsp; Panel P1</div><h2>Give J902 more copper</h2><p>The narrow side of each pad grew from 1.20 to 1.39 mm. Keep the three 0.75 mm holes and 2.00 mm pitch. Verify the finished holes and actual plug.</p><div class="actions">{link('#item-16','Copper ring lesson')}{link(ROOT+'/print.html#j902','See the dimensions')}</div></div></section>
<section><h2>How to use this review</h2><p>I read the public listings, descriptions and English captions for 39 uploads on {link('https://www.youtube.com/@GerberFiles','GerberFiles')}. Their listed running time totals 68 minutes and 7 seconds. I checked 1,895 timed caption entries. I did not review continuous audio or verify each frame. Automatic captions can misstate part names and units.</p>
<p>The links use watch-page titles. One listing used a different title for the same video ID. Time links open the relevant passage. The right column gives the Renegade decision. The channel supplies ideas for checks. Manufacturer drawings and the selected process control the design.</p>
<div class="actions">{link('manifest.json','Caption records')}{link(ROOT+'/view/gallery.html','Four proposed boards')}{link(ROOT+'/../return-screen/index.html','Earlier return path study')}{link(ROOT+'/harness.html','Harness review')}</div></section>
<section id="videos"><div class="eyebrow">01 – 05 &nbsp; / &nbsp; Videos</div><h2>Start with the placement and hole checks</h2>{section('videos',data)}</section>
<section id="shorts"><div class="eyebrow">06 – 39 &nbsp; / &nbsp; Shorts</div><h2>Use the production tips that fit this design</h2>{section('shorts',data)}</section>
<details class="words" id="terms"><summary>Vocabulary key</summary><dl><dt>PCB</dt><dd>A printed circuit board.</dd><dt>Gerber</dt><dd>A drawing file for a board layer or profile.</dd><dt>Pad</dt><dd>A copper area that receives a lead or solder joint.</dd><dt>Annular ring</dt><dd>Copper around a plated hole.</dd><dt>Via</dt><dd>A plated connection between copper layers.</dd><dt>Stencil</dt><dd>A thin sheet with openings that control solder paste placement.</dd><dt>Mask</dt><dd>The coating that covers copper outside exposed contacts.</dd><dt>Trial</dt><dd>A change checked on a model or temporary file. Check the linked report for its limits.</dd><dt>Reserve</dt><dd>An option to consider if the present design fails.</dd></dl></details></main>
<footer class="frame"><b>Review only. Keep fabrication on hold.</b>{link('../../docs/engineering-reader/index.html','Engineering reader')}</footer></body></html>'''

if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in ([],['--save'])
    text=page()
    path=BASE/'index.html'
    if '--save'in sys.argv:path.write_text(text+'\n')
    assert path.read_text()==text+'\n' and text.count('id="item-')==39
    print(Counter(t['result'] for v,t,s,i in records()))
