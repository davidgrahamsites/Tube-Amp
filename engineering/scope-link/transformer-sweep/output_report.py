"""Summarize separately recorded output-only screens. Never infer input gain here."""
from pathlib import Path
from collections import defaultdict
import csv
import json
import math
import statistics
import sys
import hashlib
from PIL import Image
from fit_output import analyze


def save_rows(path,rows):
    with path.open('w',newline='') as out:
        w=csv.DictWriter(out,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)


def summarize(root):
    frames=analyze(root)
    groups=defaultdict(list)
    unique=set()
    for row in frames:
        digest=hashlib.sha256(Image.open(root/row['file']).convert('RGB').tobytes()).hexdigest()
        row['duplicate']=digest in unique
        unique.add(digest)
        groups[row['step']].append(row)
    save_rows(root/'screen-fits.csv',frames)
    result=[]
    for key,group in groups.items():
        picks=[r for r in group if not r['duplicate'] and r['flag']=='ok']
        v=[r['vpp'] for r in picks]
        lines=' '.join(r['file'] for r in picks)
        result.append(dict(step=key,hz=float(group[0]['hz']),us_per_div=int(group[0]['us_per_div']),
            distinct_used=len(picks),vpp=statistics.mean(v) if v else None,
            rms=statistics.mean(v)/math.sqrt(8) if v else None,
            spread_pct=100*(max(v)-min(v))/statistics.mean(v) if len(v)>1 else None,
            residual_mV=1000*statistics.mean(r['residual_rms'] for r in picks) if v else None,
            files=lines))
    save_rows(root/'output-levels.csv',result)
    return result


def graph(data):
    main=data[1:-1]
    valid=[p for p in main if p['vpp'] is not None]
    top=math.ceil(max(p['vpp'] for p in valid)*2+0.2)/2
    def x(hz): return 90+980*math.log10(hz/20)/3
    def y(v): return 504-369*v/top
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 610" width="1120" height="610" role="img"><title>Loaded P1 to B+ voltage by frequency</title>',
         '<rect width="1120" height="610" fill="#0b1523"/><g font-family="Arial, sans-serif" fill="#eff7ff">',
         '<text x="48" y="42" font-size="16" letter-spacing="2" fill="#8fcdff" font-weight="bold">MABLE MATR0206   /   LOADED OUTPUT   /   1 kHz CHECKS INCLUDED</text>',
         '<text x="47" y="88" font-size="34" font-weight="bold">P1 to B+ voltage</text>',
         '<text x="1070" y="84" font-size="19" text-anchor="end" fill="#bcd1e5">Rigol CH1  ·  200 mVpp  ·  High Z  ·  0 V offset</text>']
    for i in range(round(2*top)+1):
        t=i/2
        svg.append(f'<path d="M90 {y(t)}H1070" stroke="#354458"/><text x="73" y="{y(t)+6}" text-anchor="end" font-size="17">{t:.1f}</text>')
    svg.append('<text x="34" y="120" font-size="15" fill="#9fbfdf">Vpp</text>')
    for t in [20,50,100,200,500,1000,2000,5000,10000,20000]:
        name=str(t) if t<1000 else str(t//1000)+'k'
        svg.append(f'<path d="M{x(t)} 135V504" stroke="#354458"/><text x="{x(t)}" y="535" text-anchor="middle" font-size="17">{name}</text>')
    pen='M'
    path=''
    for p in main:
        if p['vpp'] is None:
            pen='M'
            continue
        path+=f'{pen}{x(p["hz"]):.2f},{y(p["vpp"]):.2f} '
        pen='L'
    svg.append(f'<path stroke="#68d8ed" stroke-width="3.5" fill="none" d="{path}"/>')
    for p in valid:
        color='#ffce76' if p['distinct_used']==1 else '#69d9ec'
        svg.append(f'<circle id="s{p["step"]}" cx="{x(p["hz"])}" cy="{y(p["vpp"])}" r="5.8" fill="{color}" stroke="#0b1523" stroke-width="2"><title>{p["hz"]:g} Hz • {p["vpp"]:.3f} Vpp</title></circle>')
    svg.extend(['<circle cx="90" cy="577" r="5" fill="#ffce76"/><text x="106" y="583" font-size="17" fill="#cfdaea">One distinct screen</text>',
                '<text x="580" y="583" text-anchor="middle" font-size="18">Frequency (Hz)</text>',
                '<text x="1070" y="583" text-anchor="end" font-size="16" fill="#cfdaea">Gain needs the input sweep</text></g></svg>'])
    return ''.join(svg)


if __name__=='__main__':
    base=Path(sys.argv[1])
    data=summarize(base)
    for p in data:
        print(p['step'],p['hz'],p['distinct_used'],round(p['vpp'] or 0,4))
    if len(data)==33:
        assert len(list(base.glob('??-?.png')))==99
        assert [r['outputOn'] for r in json.loads((base/'after.json').read_text())]==[False,False]
        assert [r['outputOn'] for r in json.loads((base/'independent.jsonl').read_text())['reading']]==[False,False]
        svg=graph(data)
        (base/'output.svg').write_text(svg)
        page=Path(__file__).with_name('reader.html').read_text()
        (base/'index.html').write_text(page.replace('<!--chart-->',svg).replace('/*records*/',json.dumps(data)))

