"""Translate the KiCad plots and the actual LoopViz conductors into small offline viewer data."""
from pathlib import Path
from xml.etree import ElementTree as ET
from collections import defaultdict
from tempfile import TemporaryDirectory
import sys,subprocess,re,json
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'current'))
from cables import E,BOARD,build,read,sha

def path(poly):
    def ring(x):
        return 'M'+' '.join(f'{a-90:.4f},{b-65:.4f}'for a,b in list(x.coords)[:-1])+'Z'
    if poly.geom_type=='MultiPolygon':return ''.join(path(p)for p in poly.geoms)
    return ring(poly.exterior)+''.join(map(ring,poly.interiors))


def ink(kicad,side):
    color={'F':'#F2EDA1','B':'#E8B2A7'}[side]
    with TemporaryDirectory() as tmp:
        name=Path(tmp)/'ink.svg'
        subprocess.run([kicad,'pcb','export','svg','--mode-single','--fit-page-to-board','--page-size-mode','2',
            '--exclude-drawing-sheet','--layers',side+'.Silkscreen,Edge.Cuts','-o',name,BOARD],
            stdout=subprocess.DEVNULL,check=True)
        groups=defaultdict(list)
        for g in ET.parse(name).getroot():
            style=g.get('style','')
            if 'stroke:'+color not in style:continue
            width=float(re.search(r'stroke-width:([.\d]+)',style)[1])
            for s in g.iter():
                kind=s.tag.split('}')[-1]
                if kind=='path':
                    assert not s.get('transform')
                    groups[width].append(' '.join(s.get('d').split()))
                if kind=='circle':
                    cx,cy,r=(float(s.get(k))for k in ['cx','cy','r'])
                    groups[width].append(f'M{cx-r:g} {cy:g}a{r:g} {r:g} 0 1 1 {2*r:g} 0a{r:g} {r:g} 0 1 1 {-2*r:g} 0')
        assert len(groups)>=3
    return [[w,''.join(rows)]for w,rows in sorted(groups.items())]


def paths():
    data=defaultdict(dict)
    pairs=read(E/'junctions.json')
    for variant in ('nominal','thin'):
        for fn in ['signal-'+variant]+[f'rail-{k}-{variant}-80' for k in ['GND','BENCH_15V']]:
            case=read(E/(fn+'.json'))
            assert case['board']==pairs['board']==sha(BOARD)
            for k,row in case['groups'].items():data[k][variant]=row
        trial,=[r for r in pairs['rows']if r['mode']==variant and r['pitch_mm']==.035]
        for s in 'PN':data['LO_'+s][variant]=trial['legs'][s]['junction']
    assert len(data)==30
    result={}
    for key,models in data.items():
        q=models['nominal']
        assert q['anchor']==models['thin']['anchor'] and q['sinks']==models['thin']['sinks']
        result[key]=[q['anchor'],q['sinks'],*[np.round(1.e3*np.diag(models[k]['terminal_ohm']),5).tolist()for k in ('nominal','thin')]]
    return result


def render(kicad):
    b,names,contacts=build(False)
    lay=b.copper_layers
    xy=lambda x,y:[round(x-90,5),round(y-65,5)]
    net=lambda p:p.net.split('/')[-1] if not p.net.startswith('unconnected-')else 'NC'
    pads=[]
    holes=[]
    for p in b.pads():
        if p.number:
            pads.append([net(p),p.ref+'.'+p.number,[lay.index(k)for k in p.layers],*xy(p.x,p.y),path(p.geom)])
        if p.drill:holes.append([*xy(p.x,p.y),p.drill])
    tracks=[[net(q),lay.index(q.layer),*xy(*q.start),*xy(*q.end),q.width] for q in b.tracks]
    vias=[[net(q),*xy(q.x,q.y),q.diameter,q.drill]for q in b.vias]
    zones=[[net(z),lay.index(k),path(p)]for z in b.zones for k,p in z.fills.items()]
    assert len(pads)==141 and len(tracks)==202 and len(vias)==61 and len(zones)==3 and not b.arcs
    doc=dict(board=sha(BOARD),layers=lay,edge=path(b.edge),pads=pads,tracks=tracks,vias=vias,zones=zones,
       holes=holes,contacts={k:sorted(q)for k,q in contacts.items()},paths=paths(),
       parts={f.ref:[f.value,*xy(f.x,f.y)]for f in b.footprints},legend=[ink(kicad,side)for side in 'FB'])
    assert set(doc['paths'])==set(doc['contacts'])
    return 'window.T05_BOARD='+json.dumps(doc,separators=(',',':'),ensure_ascii=False,allow_nan=False)+';\n'


if __name__=='__main__':
    out=E/'board-view.js'
    doc=render(sys.argv[1])
    if '--check'in sys.argv:assert doc==out.read_text()
    else:out.write_text(doc)
    print('vectors.py',len(doc),'characters',sha(out)[:14])
