"""Draw the two local Main views from checked boxes, radii and pad locations."""
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
OUT=HERE/'evidence/centered.svg'


def view():
    g=json.loads((HERE/'../../evidence/main-vent-geometry.json').read_text())
    r=json.loads((HERE/'evidence/centered.json').read_text())
    assert r['subject']==g['pcb_hash']
    rows=['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 476" font-family="system-ui,sans-serif">
<title>Two centered trial cuts viewed from the component side of Main</title>
<desc>C29 lies between C10 and R18. C30 lies below C14. Each hole clears the nearest courtyard before tolerances.</desc>
<rect width="900" height="476" fill="black"/>''']
    names=[{'C10':(-6,-4),'R16':(2.83,-6.1),'R18':(2.8,4.53)},
           {'C14':(2.1,-4.4),'R20':(6.07,.3)}]
    for i,(can,row) in enumerate(r['openings'].items()):
        x,y=row['xy']
        left=i*440+20
        gap,ref=row['boxes'][0]
        rows.append(f'''<g text-anchor="middle" font-weight="600" font-size="21">
<text x="{left+210}" y="32" fill="#ffffff">{can}  •  X {x:.2f} mm</text>
<text x="{left+210}" y="408" fill="#ffe1c3">{gap:.3f} mm to {ref} courtyard</text></g>
<svg x="{left}" y="50" width="420" height="325" viewBox="-8.4 -7 16.8 13">
<rect x="-8.4" y="-7" width="16.8" height="13" fill="#0c192b"/>''')
        for name in names[i]:
            a,b,c,d=g['parts'][name]['box']
            rows.append(f'<rect x="{a-x:.5f}" y="{b-y:.5f}" width="{c-a:.5f}" height="{d-b:.5f}" stroke="#8ebfff" fill="#193e63" stroke-width=".065"/>')
            for _,_,u,v,w,h,*extra in g['parts'][name]['pads']:
                assert w==h
                rows.append(f'<circle cx="{u-x:.5f}" cy="{v-y:.5f}" r="{w/2}" fill="#94d7ff"/>')
        rows.append(f'''<circle r="{row['radius']+row['layers']['In1.Cu']['copper'][0]}" stroke="#70e1d8" stroke-width=".09" fill="none" stroke-dasharray=".25 .18"/>
<circle r="{row['radius']}" stroke="#ffac5e" stroke-width=".105" fill="#452821"/>
<path d="M-.48 0h.96M0 -.48v.96" stroke="#ffac5e" stroke-width=".08"/>
<g fill="white" text-anchor="middle" font-weight="600" font-size=".83">''')
        for n,(u,v) in names[i].items():
            rows.append(f'<text x="{u}" y="{v}">{n}</text>')
        rows.append('</g></svg>')
    rows.append('''<g font-size="18" font-weight="500">
<text x="28" y="454" fill="#ffac5e">Ø4 trial cut and can axis</text>
<text x="306" y="454" fill="#94d7ff">Courtyards and pads</text>
<text x="560" y="454" fill="#70e1d8">Dashed ground clearance ring</text>
</g></svg>''')
    return '\n'.join(rows)+'\n'


if __name__=='__main__':
    svg=view()
    if '--write' in sys.argv:
        OUT.write_text(svg)
    assert OUT.read_text()==svg
    print('Centered views match the reviewed trial.')
