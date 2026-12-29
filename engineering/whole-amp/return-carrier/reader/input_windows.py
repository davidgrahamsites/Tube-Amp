"""Show the two physical changes on the front layer of the sealed KiCad projects."""
from pathlib import Path
import sys,json
from shapely import Point,box,union_all
import xml.etree.ElementTree as ET
HERE=Path(__file__).resolve().parent
D=HERE.parent
sys.path.insert(0,str(D/'revision-e'))
import seal_e,inspect_e
import land_views as views
from inspect_e import read,audit,PCB,foil
OUT=D/'revision-e/analysis/evidence'


def detail(board,trial):
    area=box(126.5,96.5,134.5,104.5)
    label='E' if trial else 'D'
    title='T05-'+label+(' R17 connects MID_RAW to BIAS5.' if trial else ' MID_RAW feeds U1 pin 5 directly.')
    pieces=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8" width="800" height="800" role="img" aria-labelledby="title">',
       f'<title id="title">{title} Copper window 8 mm by 8 mm.</title>',
       '<rect width="8" height="8" fill="#102536"/><g transform="translate(-126.5 -96.5)">']
    focus={'MID_RAW':'#49d0cf','BIAS5':'#ffb665'}
    copper=list(foil(board))
    for key,color in [('', '#38546c'),*focus.items()]:
        group=union_all([p for net,p,_ in copper if p.intersects(area) and (net.rsplit('/',1)[-1] if net.rsplit('/',1)[-1] in focus else '')==key])
        pieces.append(views.shape(group,area,color))
    for t in [*board.vias,*board.pads()]:
        if t.drill:pieces.append(views.shape(Point(t.x,t.y).buffer(t.drill/2),area,'#071420'))
    pins={p.ref+'.'+p.number:p for p in board.pads() if p.number}
    names=['U1.5']+(['R17.1','R17.2']if trial else [])
    assert pins['U1.5'].net.rsplit('/',1)[-1]==('BIAS5' if trial else 'MID_RAW')
    for key in names:
        p=pins[key]
        text='5' if key=='U1.5' else key[-1]
        pieces.append(f'<text x="{p.x}" y="{p.y+.108:.5f}" font-family="Arial" font-size=".3" font-weight="700" text-anchor="middle" fill="#122738">{text}</text>')
    pieces.append('</g><g fill="white" font-family="Arial" font-size=".25" font-weight="700">')
    pieces.append(f'<text x=".3" y=".48">T05-{label}</text><text x="1.9" y=".97" text-anchor="middle">U1</text>')
    if trial:
        assert abs(pins['R17.2'].geom.distance(pins['R17.1'].geom)-1.)<1.e-8
        pieces.append('<path d="M5.35 3.9 H5.51 V4.9 H5.35" stroke="white" stroke-width=".024" fill="none"/><text x="5.72" y="4.47">1.00 mm</text><text x="4.5" y="4.47" text-anchor="middle">R17</text>')
    pieces.append('<path d="M.3 7.4 V7.54 H1.3 V7.4" stroke="white" stroke-width=".03" fill="none"/><text x=".8" y="7.25" text-anchor="middle">1 mm</text></g></svg>')
    return '\n'.join(pieces)+'\n'


if __name__=='__main__':
    assert __debug__
    seal_e.validate()
    a,b,c=[audit.adapter.load_board(D/('revision-'+k)/'board'/PCB) for k in ('e','d','c')]
    assert not any(board.warnings for board in (a,b,c))
    info=read(D/'revision-d/evidence/geometry.json')['delta_from_C']
    for name,data in [('d-r5',views.window('R5',b,c,info)),('d-bias',detail(b,False)),('e-bias',detail(a,True))]:
        path=OUT/(name+'.svg')
        ET.fromstring(data)
        if '--check' in sys.argv:assert data==path.read_text()
        else:path.write_text(data)
        print('input_windows.py',name,len(data),flush=True)
