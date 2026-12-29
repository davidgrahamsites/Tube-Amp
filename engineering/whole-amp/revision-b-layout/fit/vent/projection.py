"""Draw one local plan from the saved Main footprints and aperture results."""
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
L=HERE.parents[1]
DEST=HERE/'evidence/axes.svg'


def draw():
    g=json.loads((L/'evidence/main-geometry.json').read_text())
    r=json.loads((HERE/'evidence/checks.json').read_text())
    assert r['main']==g['pcb_hash']
    a=['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 546" font-family="system-ui,sans-serif">
<title>Where both vents face Main</title><desc>Top view. Main component boxes interfere with both projected centerlines. The two dashed holes are offset trials, not approved openings.</desc>
<rect width="900" height="546" fill="black"/>
<g fill="#fff" font-size="19" font-weight="600">
<text x="26" y="32">Main component side • toward rear ↓</text>
<text x="876" y="32" text-anchor="end">B1 • mm • study only</text></g>
<svg x="0" y="48" width="900" height="450" viewBox="166 40 60 34">
<g stroke="#6388ae" fill="#162b41" stroke-width="0.10">''']
    labels={'C10':(180.5,46),'C14':(210.6,46),'R16':(187.5,56),'R19':(203.6,56),
            'R20':(217.6,56),'R18':(187.4,66.1),'C11':(173.5,68.5)}
    for name in labels:
        left,top,right,bottom=g['parts'][name]['box']
        a.append(f'<rect x="{left}" y="{top}" width="{right-left:.4f}" height="{bottom-top:.4f}"/>')
    a.append('</g><g fill="#82c9ff">')
    for name in labels:
        for _,_,x,y,w,*rest in g['parts'][name]['pads']:
            a.append(f'<circle cx="{x}" cy="{y}" r="{w/2}"/>')
    a.append('</g><g fill="#dcf0ff" text-anchor="middle" font-size="1.02">')
    for name,(x,y) in labels.items():
        a.append(f'<text x="{x}" y="{y}">{name}</text>')
    a.append('</g><path d="M 180.45 61.65 H187.05 L187.5 62.1" fill="none" stroke="#82c9ff" stroke-width=".3"/>')
    for ref, row in r['parts'].items():
        x,y=row['board_xy']
        u,v=row['hole_trials']['0.25'][1]['location']
        a.append(f'''<g stroke="#ffae65" stroke-width=".17" fill="none">
<circle cx="{x}" cy="{y}" r="{r['stack']['diameter']/2}"/>
<path d="M{x-1.5} {y}h3 M{x} {y-1.5}v3" stroke-width=".25"/></g>
<text x="{x+6.5}" y="48.6" text-anchor="middle" font-size="1.20" fill="#ffae65">{ref}</text>
<circle cx="{u}" cy="{v}" r="2" fill="none" stroke="#f5abda" stroke-width=".18" stroke-dasharray=".5 .24"/>''')
    a.append('''</svg><g font-size="17">
<text x="26" y="527" fill="#ffae65">+  Case axis and Ø23 limit</text>
<text x="342" y="527" fill="#82c9ff">Main parts and pads</text>
<text x="606" y="527" fill="#f5abda">Dashed Ø4 offset trials</text></g></svg>''')
    return '\n'.join(a)+'\n'


if __name__=='__main__':
    svg=draw()
    if '--write' in sys.argv:
        DEST.write_text(svg)
    assert DEST.read_text()==svg
    print('B1 projections match the saved diagram.')
