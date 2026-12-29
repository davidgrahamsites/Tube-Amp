"""Offline data figure from the nominal calculated copper temperatures."""
from collections import defaultdict
import itertools
import json
from pathlib import Path
import sys
import patterns

HERE=Path(__file__).resolve().parent
OUTPUT=HERE/'evidence/heat.svg'
COLORS=['#162e6a','#23518e','#277bb3','#2497bd','#43b3c5','#88d4dc','#e2e9e6',
        '#ffe1b2','#ffc778','#f5974f','#ec6847','#cb3a42','#a41f37']
TITLES=['TI · open','TI · capped','32 at ends','16 at ends']


def draw():
    data=json.loads((HERE/'evidence/results.json').read_text())
    plan=json.loads((HERE/'options.json').read_text())
    shapes=dict(patterns.layouts(plan))
    w,h=plan['ti']['extent']
    a,b=plan['ti']['aperture']
    text=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 552" role="img">',
          '<title>T05 top copper temperature rise at one watt. Four pad treatments.</title>',
          '<rect width="920" height="552" fill="black"/>',
          '<g fill="#f0f8ff" font-family="Arial,sans-serif" text-anchor="middle">']
    for n,(key,title)in enumerate(zip(['ti_open','ti_cap','selected','ends_16'],TITLES,strict=True)):
        r=data['cases']['normal'][key]
        shape=shapes[key]
        # Group squares by color. The first quadrant lies at the lower right.
        paths=defaultdict(list)
        for i,col in enumerate(r['front_quarter_K']):
            for j,k in enumerate(col):
                if not k:continue
                ink=COLORS[min(len(COLORS)-1,max(0,int(k-5)))]
                paths[ink].append(f'M{i},{j}h1v1h-1z')
        text.extend([f'<g transform="translate({115+n*230} 235)">',
                     f'<text y="-201" font-size="24" font-weight="bold">{title}</text>',
                     f'<g transform="scale(3)" shape-rendering="crispEdges"><g id="tile{n}">'])
        for ink,path in paths.items():text.append(f'<path fill="{ink}" d="{"".join(path)}"/>')
        text.append('</g>')
        for sx,sy in ((-1,1),(1,-1),(-1,-1)):
            text.append(f'<use href="#tile{n}" transform="scale({sx} {sy})"/>')
        text.append('</g><g transform="scale(30)" fill="none">')
        text.append(f'<rect x="{-w/2}" y="{-h/2}" width="{w}" height="{h}" stroke="#abc8df" stroke-width=".03"/>')
        for ink,line in [('#000',.10),('#fff',.048)]:
            text.append(f'<rect x="{-a/2}" y="{-b/2}" width="{a}" height="{b}" stroke="{ink}" stroke-width="{line}"/>')
        for x,y in shape['holes']:
            for m,p in itertools.product((-1,1),repeat=2):
                fill='#e3fbff'if shape['cap']else '#000'
                outline='#000'if shape['cap']else '#e3fbff'
                text.append(f'<circle cx="{m*x}" cy="{p*y}" r=".1" stroke-width=".03" stroke="{outline}" fill="{fill}"/>')
        text.extend(['</g>',f'<text y="201" font-size="22">{r["local_K_W"]:.2f} K/W</text>','</g>'])
    for i,color in enumerate(COLORS[:12]):
        text.append(f'<rect x="{100+i*60}" y="461" width="60" height="16" fill="{color}"/>')
    for i in range(0,13,2):
        text.append(f'<text x="{100+i*60}" y="502" font-size="20">{5+i}</text>')
    text.append('<text x="460" y="535" font-size="21">Copper rise above the ground edges · K</text></g></svg>')
    return '\n'.join(text)+'\n'


if __name__=='__main__':
    pic=draw()
    if '--save'in sys.argv:OUTPUT.write_text(pic)
    assert OUTPUT.read_text()==pic
    print('heat.svg',len(pic),'characters')
