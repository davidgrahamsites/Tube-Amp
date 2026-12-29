"""Plot the five changed electrical paths and the two real slots from the installed KiCad project."""
from pathlib import Path
from html import escape
import sys,json,hashlib
from shapely import box
from loopviz.io.base import load_board
HERE=Path(__file__).resolve().parent
E=HERE/'evidence'
L=HERE.parent
R=L/'boards-review'
SHEET=L/'early-feed/evidence/filter.svg'
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
NAMES=dict(power='PowerControl_B',main='Main_B',reverb='Reverb_B')
COLOR={'B_PRE':'#ad3920','B_EARLY':'#1364c0','EARLY_A':'#a02b76','EARLY_B':'#a02b76','HREF':'#6540a6','GND':'#337378'}
PANEL=box(0,0,100,82)
NETS=tuple(COLOR)


def canonical(net):return net.split('/')[-1]


def path(points):
    return 'M'+' L'.join(f'{x:.4f} {y:.4f}'for x,y in points)+'Z'


def draw(board,geo):
    assert len(board.edge.interiors)==2
    holes=' '.join(path(r.coords)for r in board.edge.interiors)
    items=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 -2 104 86" role="img" aria-labelledby="feed-title feed-desc">',
        '<title id="feed-title">Power and Control from H1 to the C12 backup and heater reference</title>',
        '<desc id="feed-desc">C12, C13 and C25 run across the top. R17 stands at left. The added string runs from R550 to R552 above two routed slots. Front view. Only selected copper paths appear.</desc>',
        '<defs><clipPath id="feed-cut"><rect width="100" height="82" rx=".1"/></clipPath></defs>',
        '<rect x="-2" y="-2" width="104" height="86" rx="1.5" fill="#e2ebf4"/>',
        '<g clip-path="url(#feed-cut)" font-family="Arial, sans-serif" text-anchor="middle">',
        '<rect width="100" height="82" fill="#f9fcff"/>',
        '<path d="M0 82V0H100" stroke="#2b445c" stroke-width=".35" fill="none"/>']
    for i in range(10,100,10):
        items.append(f'<path d="M{i} 0v1" stroke="#8396a4" stroke-width=".15"/><text x="{i}" y="3" font-size="1.45" fill="#526982">{i}</text>')
    refs=[]
    for k,q in geo['parts'].items():
        if not any(0<x<100 and 0<y<81 for _,_,x,y,*_ in q['pads']):continue
        refs.append(k)
        a,b,c,d=q['box']
        x,y=(a+c)/2,(b+d)/2
        if k.startswith('C'):
            items.append(f'<rect x="{a}" y="{b}" width="{c-a}" height="{d-b}" rx="1" fill="#e7eff7" stroke="#95aec3" stroke-dasharray="1 .45" stroke-width=".14"/>')
        elif k=='R17':
            items.append(f'<rect x="3.15" y="24.78" width="7.5" height="26" rx=".85" fill="#f5e4da" stroke="#b87356" stroke-width=".15"/>')
        elif k.startswith('R'):
            added=k in ('R550','R551','R552')
            width,h=(6.8,2.6)if added else(6.3,2.4)
            color='#f4c9dc'if added else '#dcd3f2'
            items.append(f'<rect x="{x-width/2}" y="{y-h/2}" width="{width}" height="{h}" rx=".45" fill="{color}"/>')
    for poly in board.edge.interiors:
        items.append(f'<path d="{path(poly.coords)}" fill="#203d57"><title>1.30 mm routed slot</title></path>')
    counts={}
    for layer in ('In1.Cu','In2.Cu','In3.Cu','In5.Cu','F.Cu'):
        items.append(f'<g class="feed-trace" data-net-layer="{layer}" stroke-linecap="round" fill="none">')
        total=0
        for trace in board.tracks:
            k=canonical(trace.net)
            if k not in COLOR or trace.layer!=layer or not PANEL.intersects(trace.geom):continue
            if k=='GND'and layer!='In1.Cu':continue
            x,y=trace.start
            u,v=trace.end
            items.append(f'<path d="M{x:g} {y:g}L{u:g} {v:g}" stroke="{COLOR[k]}" stroke-width="{trace.width:g}"><title>{k} · {layer} · {trace.width:g} mm</title></path>')
            total+=1
        items.append('</g>')
        counts[layer]=total
    assert min(counts.values())>0
    for part in ('R550','R551','R552','R17'):
        pair=geo['parts'][part]['pads']
        (x,y),(u,v)=[p[2:4]for p in pair]
        items.append(f'<path d="M{x} {y}L{u} {v}" stroke="#885e77" stroke-width=".19" stroke-dasharray=".42 .36"/>')
    for k in refs:
        q=geo['parts'][k]
        a,b,c,d=q['box']
        x,y=(a+c)/2,(b+d)/2
        for number,net,u,v,w,h,r,s,t,_ in q['pads']:
            key=canonical(net)
            if not number:
                items.append(f'<circle cx="{u}" cy="{v}" r="3.45" fill="#ede4d6" stroke="#9e5928" stroke-width=".16" stroke-dasharray=".6 .32"/>')
            else:
                items.append(f'<rect x="{u-w/2}" y="{v-h/2}" width="{w}" height="{h}" rx="{r}" fill="{COLOR.get(key,"#5b7187")}"><title>{escape(k+"."+number+" · "+key)}</title></rect>')
            if s:items.append(f'<circle cx="{u}" cy="{v}" r="{s/2}" fill="#fff" stroke="#28415b" stroke-width=".08"/>')
        angle=0
        size=1.69
        if k.startswith('C'):size=3.6
        elif k.startswith('H'):x,y=q['origin'][:2];y+=5.5;size=1.8
        elif k=='R17':size=2.65;angle=-90
        elif k.startswith('R'):
            size=1.73 if k in ('R550','R551','R552')else 1.54
            if x>99:continue
        items.append(f'<text transform="translate({x:g} {y:g}) rotate({angle})" y="{size*.34:g}" font-size="{size}" font-weight="bold" fill="#142f4c" stroke="#fff" stroke-width=".34" paint-order="stroke">{k}</text>')
    for x,y,t,c in [(26.85,41,'B_EARLY','#1364c0'),(55.15,41,'B_PRE','#ad3920'),(83.45,41,'B_PRE','#ad3920')]:
        items.append(f'<text x="{x}" y="{y}" fill="{c}" font-size="1.9" font-weight="bold">{t}</text>')
    items.extend(['<path d="M14 60.2L19.3 53.7H31" stroke="#315375" stroke-width=".16" fill="none"/>',
        '<circle cx="13.94" cy="60.2" r="1.32" fill="none" stroke="#163e60" stroke-width=".15"/>',
        '<text x="25.2" y="53" font-size="2.1" fill="#164e90" font-weight="bold">0.40 mm</text>',
        '<text x="84" y="22" font-size="1.7" fill="#4a5e74">Front view · mm</text>',
        '<path d="M79 25v1M79 25.5H89M89 25v1" fill="none" stroke="#274c6f" stroke-width=".23"/>',
        '</g></svg>'])
    return '\n'.join(items)+'\n',counts


def run(check):
    doc=read(E/'project.json')
    assert not doc['release']
    assert all(sha(R/f)==v for f,v in doc['candidate'].items())
    data={}
    for tag,stem in NAMES.items():
        path=R/tag/(stem+'.kicad_pcb')
        ver=doc['boards'][tag]
        assert sha(path)==ver['board_hash']
        board=load_board(path)
        assert not board.warnings and not board.stackup.defaults_used
        q=dict(layers=len(board.stackup.copper),tracks=len(board.tracks),vias=len(board.vias),parts=len(board.footprints),
            sheets=ver['checks']['sch']['sheets'],pins=sum(bool(t.number)for t in board.pads()),hash=sha(path))
        if tag=='power':
            geo=read(L/'board-heat/evidence/power-geometry.json')
            assert geo['pcb_hash']==sha(path)
            svg,q['visible']=draw(board,geo)
        data[tag]=q
    assert sum(x['sheets']for x in data.values())==55
    assert sum(x['tracks']for x in data.values())==2210
    assert sum(x['parts']for x in data.values())==449
    outputs={'feed.svg':svg}
    for k,v in outputs.items():
        if not check:(E/k).write_text(v)
        assert (E/k).read_text()==v
    proof=dict(boards=data,code=sha(Path(__file__)),project=sha(E/'project.json'),diagram=sha(E/'feed.svg'),
        sheet=sha(SHEET),release=False,hardware_verified=False,operation_authorized=False)
    path=E/'overview.json'
    if not check:path.write_text(json.dumps(proof,indent=1,allow_nan=False)+'\n')
    assert read(path)==proof
    print('board_map.py',data)


if __name__=='__main__':
    assert __debug__
    run('--check'in sys.argv)
