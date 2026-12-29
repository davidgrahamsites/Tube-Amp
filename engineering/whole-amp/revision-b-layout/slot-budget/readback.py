"""Cross-check a refilled PowerControl_B by path or saved identity, without a native job."""
from collections import Counter
from pathlib import Path
import json,re
from shapely.geometry import Point,Polygon
from shapely.ops import nearest_points
from loopviz.io.kicad.sexpr import parse,child,children
import variant as v
import reserve
from variant import p


def get_path(provided,allowed):
    if provided:
        path=Path(provided).expanduser().resolve()
        assert path.name=='PowerControl_B.kicad_pcb'
        return path
    # The private trial may be retired once published. Accept only the saved content.
    paths=sorted(v.L.glob('*-review/'+p.NAME))
    for name in ('trial-Offset','trial-Disk'):
        paths.append(p.CACHE/name/'engineering/whole-amp/revision-b-layout/early-feed'/p.NAME)
    for path in paths:
        if path.is_file()and p.sha(path)==allowed:return path
    raise FileNotFoundError('Supply --board with the checked PowerControl_B.kicad_pcb')


def edge_and_zones(path,plan):
    raw=path.read_text()
    outer=json.loads((v.E/'guard.json').read_bytes())['outline']
    wanted=[tuple(tuple(pos)for pos in q)for q in outer]
    y=plan.y
    r=plan.width/2
    for a,b in plan.slot_x:
        lo,hi=round(y-r,6),round(y+r,6)
        wanted.extend([((a,lo),(b,lo)),((a,hi),(b,hi)),
                       ((a,lo),(round(a-r,6),y),(a,hi)),
                       ((b,lo),(round(b+r,6),y),(b,hi))])
    found=[]
    for record in re.findall(r'\n\t\(gr_(?:line|arc)\b.+?\n\t\)',raw,re.S):
        q=parse(record)
        if child(q,'layer')[1]!='Edge.Cuts':continue
        xy=lambda t:tuple(map(float,child(q,t)[1:]))
        item=tuple(xy(t)for t in (('start','end') if q[0]=='gr_line' else ('start','mid','end')))
        found.append(min(item,item[::-1]))
    assert sorted(found)==sorted(wanted)
    guards={}
    for record in re.findall(r'\n\t\(zone\b.+?\n\t\)',raw,re.S):
        if '(keepout' not in record:continue
        block=parse(record)
        name=child(block,'name')
        if not name or not name[1].startswith('C12'):continue
        keep=child(block,'keepout')
        assert child(keep,'copperpour')[1]=='not_allowed'
        assert all(child(keep,k)[1]=='allowed'for k in ('tracks','vias','pads'))
        points=child(child(block,'polygon'),'pts')
        area=Polygon([tuple(map(float,q[1:]))for q in children(points,'xy')])
        guards[name[1]]=dict(layer=child(block,'layer')[1],bounds=area.bounds)
    return dict(outline_and_slots=len(found),local_fill_exclusions=guards)


def compare(parts,other):
    def key(q):
        if q.kind=='track':
            _,_,layer,a,b,w=q.key
            return q.kind,q.net,layer,*sorted((a,b)),w
        if q.kind=='pad':return (*q.key[:2],round(q.key[2],9),round(q.key[3],9),*q.key[4:])
        return q.key
    a,b=[Counter(key(q) for q in f if q.kind!='fill')for f in (parts,other)]
    assert a==b, (a-b,b-a)
    return sum(a.values())


def planes(items,boxes,plan):
    records={}
    pads=v.pads(items)
    for f in [q for q in items if q.kind=='fill'and q.net=='GND']:
        layer,=f.layers
        mounts={}
        for ref in p.MOUNTS:
            if ref not in boxes:continue
            center,r=boxes[ref]['yard']
            distance=center.distance(f.core)
            clip=Point(center).buffer(r,quad_segs=128).intersection(f.core)
            mounts[ref]=dict(bore_gap=distance-1.60,under_rim_signed_gap=distance-r,
              nearest_mm=list(nearest_points(center,f.core)[1].coords[0]),
              projected_overlap_mm2=clip.area)
        records[layer]=dict(
           slot_clearances=[s.distance(f.core)-plan.width/2 for s in v.slots(plan)],
           mounting=mounts,
           pads={k:a.distance(f)for k,a in pads.items()if k.split('.')[0]in p.REFS})
    assert set(records)=={'In1.Cu','In6.Cu'}
    return records


def actual(path,raw,plan,limits):
    board,classes,parts,local=raw
    fixed,front=v.moved(parts,local,plan)
    hashes={ext:p.sha(path.with_suffix(ext))for ext in ('.kicad_pcb','.kicad_pro','.kicad_dru')}
    for ext in ('.kicad_pro','.kicad_dru'):
        assert hashes[ext]==p.sha(p.CANON.with_suffix(ext))
    upright=p.load_board(path)
    assert not upright.warnings and not upright.arcs and all(z.fills for z in upright.zones)
    assert upright.stackup==board.stackup and upright.edge.is_valid
    copper=list(p.features(upright))
    assert p.levels(path)==classes
    top=v.front.local(path)
    for name in front:
        for key in ('yard','body'):
            if key not in front[name]:continue
            a,r=front[name][key]
            b,s=top[name][key]
            assert r==s and a.equals_exact(b,1.e-6)
    def bores(board,move_h4):
        return Counter((q.ref,*( (plan.h4_x,plan.h4_y) if q.ref=='H4' and move_h4
                         else (q.x,q.y)),q.size)for q in board.pads()if q.kind=='np_thru_hole')
    before,after=bores(board,True),bores(upright,False)
    assert before==after,(before-after,after-before)
    return dict(hashes=hashes,matching_nonfill_objects=compare(fixed,copper),
       shape=edge_and_zones(path,plan),ground_planes=planes(copper,top,plan),
       checked=reserve.summarize((upright,classes,copper,top),plan,limits))

def tidy(raw):
    if isinstance(raw,dict):return {k:tidy(x)for k,x in raw.items()}
    if isinstance(raw,(list,tuple)):return [tidy(x)for x in raw]
    if isinstance(raw,float):return round(raw,8)
    return raw


def run(stage,provided=None,save=False):
    assert __debug__
    assert stage in ('offset','disk')
    path=v.D/(stage+'.json')
    existing=json.loads(path.read_bytes())if path.exists()else None
    asserted=existing['hashes']['.kicad_pcb']if existing else None
    board=get_path(provided,asserted)
    limits=json.loads((v.R/'early-discharge/compact-350.json').read_bytes())
    result=tidy(actual(board,v.original(),v.TRIAL,limits))
    result.update(stage=stage,release=False,hardware_verified=False,operation_authorized=False)
    if save:
        assert provided,'Specify --board to replace a checked record'
        path.write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=1)+'\n')
    assert json.loads(path.read_bytes())==result
    m=result['ground_planes']['In1.Cu']
    print('readback.py',stage,result['hashes']['.kicad_pcb'][:12],result['matching_nonfill_objects'],
        'fixed objects. Bore gaps',[row['bore_gap'] for row in m['mounting'].values()],
        'pad minimum',min(m['pads'].values()),'mm')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('stage',choices=['offset','disk'])
    parser.add_argument('--board',help='Checked PowerControl_B.kicad_pcb, from external stage or publication')
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    run(args.stage,args.board,args.write)
