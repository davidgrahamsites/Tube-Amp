"""Draw selected changed paths over the exact saved In1 fill. No board writes."""
from pathlib import Path
import argparse
import shapely as sh
from wide import SOURCE, SUBJECT, HERE, adapter

OUT=HERE/'evidence/paths.svg'
COLORS={'COIL_CH':'#ffb16d','DR_TREBLE_TOP':'#f09eda','DR_BASS_BOTTOM':'#a9b8ff'}


def fill_path(shape):
    def ring(seq):
        return 'M'+' '.join(f'{x:.6f},{y:.6f}' for x,y in seq.coords)+'Z'
    return ''.join(ring(p.exterior)+''.join(map(ring,p.interiors)) for p in sh.get_parts(shape) if p.geom_type=='Polygon')


def drawing(source):
    board=source/'wider/main-wide.kicad_pcb'
    result=adapter.read(HERE/'evidence/wide.json')
    assert adapter.sha(board)==SUBJECT==result['subject']
    pcb=adapter.load_board(board)
    ground=next(z.fills['In1.Cu'] for z in pcb.zones if z.net=='GND' and 'In1.Cu' in z.fills)
    rows=['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 592" font-family="system-ui,sans-serif">
<title>Where the revised runs cross the inner ground fill</title>
<desc>Left, COIL_CH and DR_TREBLE_TOP pass between pads on the front. Right, DR_BASS_BOTTOM passes the edge of the large ground clearance around R23 pad 2. Dark cyan shows the actual ground fill on In1.</desc>
<rect width="940" height="592" fill="black"/>''']
    views=[(199.8,13.3,6.4,'F.Cu',['COIL_CH','DR_TREBLE_TOP'],['J1016.4','C16.2']),
           (193,26.8,10.8,'In2.Cu',['DR_BASS_BOTTOM'],['R23.2','C16.1','C17.1'])]
    for i,(x,y,size,layer,names,pads) in enumerate(views):
        left=20+i*460
        window=sh.box(x,y,x+size,y+size)
        rows.append(f'''<text x="{left+220}" y="34" text-anchor="middle" fill="white" font-size="22" font-weight="600">{layer} • {size:g} mm field</text>
<svg x="{left}" y="54" width="440" height="440" viewBox="{x} {y} {size} {size}">
<path d="{fill_path(ground.intersection(window))}" fill="#15465b" stroke="#74e4df" stroke-width="{size*.003}" fill-rule="evenodd"/>''')
        for n in names:
            p=result['projection'][n]
            assert p['layer']==layer
            for (a,b),(c,d) in p['new_centerlines']:
                rows.append(f'<path d="M{a} {b}L{c} {d}" stroke="{COLORS[n]}" stroke-width="{p["width"]}" stroke-linecap="round"/>')
        for p in pcb.pads():
            if p.id not in pads:continue
            assert p.size[0]==p.size[1] and p.shape=='circle'
            rows.append(f'''<circle cx="{p.x}" cy="{p.y}" r="{p.size[0]/2}" fill="#d6e7f9"/>
<text x="{p.x}" y="{p.y+.012*size}" font-size="{size*(.032 if i else .037)}" font-weight="700" fill="#0b2239" text-anchor="middle">{p.id}</text>''')
        rows.append(f'</svg><rect x="{left}" y="54" width="440" height="440" stroke="#699ab7" stroke-width="1" fill="none"/>')
        for j,n in enumerate(names):
            xx=left+220 if i else left+[90,310][j]
            rows.append(f'<text x="{xx}" y="531" text-anchor="middle" fill="{COLORS[n]}" font-size="20" font-weight="600">{n}</text>')
    rows.append('''<text x="470" y="570" text-anchor="middle" font-size="19" fill="#90e5e4">Blue field • In1 ground fill     /     Black • gap in the fill</text></svg>''')
    return '\n'.join(rows)+'\n'


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--source',type=Path,default=SOURCE)
    p.add_argument('--write',action='store_true')
    args=p.parse_args()
    svg=drawing(args.source)
    if args.write:
        OUT.write_text(svg)
    assert OUT.read_text()==svg
    print('wide_view.py • Selected paths and ground boundary matched.')
