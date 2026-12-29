"""Check the sealed KiCad candidate with two independent readers and the actual zone fills."""
from pathlib import Path
from collections import Counter,defaultdict
import json,math,sys
import sexpdata
from shapely import box,LineString,Point,union_all
import protected

D=protected.D
sys.path.insert(0,str(D.parent/'revision-b-layout/current'))
import adapter
BASE='T05_Return'


def children(q,k):
    return [x for x in q[1:]if isinstance(x,list)and str(x[0])==k]


def child(q,k):
    a,=children(q,k)
    return a


def load(p):
    return json.loads(p.read_text())


def geometry(board):
    a=sexpdata.loads(board.read_text())
    labels=[]
    for fp in children(a,'footprint'):
        ref,=[t for t in children(fp,'property') if t[1]=='Reference']
        assert child(ref,'layer')[1]=='F.SilkS' and not children(ref,'hide')
        labels.append(ref[2])
        if ref[2]!='U2':continue
        p={x[1]:x for x in children(fp,'pad')}
        assert len(p)==len(children(fp,'pad'))==34
        assert child(p[''],'layers')[1:]==['F.Mask','F.Paste'] and child(p[''],'size')[1:]==[4.11,4.36]
        assert child(p['33'],'layers')[1:]==['F.Cu'] and child(p['33'],'size')[1:]==[5.2,11]
        assert child(p['33'],'net')[1]=='GND'and child(p['33'],'zone_connect')[1]==2
        assert child(p[''],'at')[1:]==child(p['33'],'at')[1:]==[0,0]
        for n in range(1,33):
            q=p[str(n)]
            assert child(q,'size')[1:]==[1.8,.3] and child(q,'solder_mask_margin')[1]==.07
            assert set(child(q,'layers')[1:])=={'F.Cu','F.Paste','F.Mask'}
    assert len(labels)==len(set(labels))==59
    vias=children(a,'via')
    for q in vias:
        t=child(q,'tenting')
        assert all(str(child(t,k)[1])=='yes'for k in ('front','back'))
    texts=[q[1]for q in children(a,'gr_text')]
    assert all(texts.count(k)==2 for k in ('SIGNAL','LO +','LO -','+15 V','ENABLE','PLAY'))
    return labels,len(vias),len(texts)


def exposed(b):
    p=[v for v in b.vias if v.drill==.2]
    grid={(x,y)for x in (-1.95,-.65,.65,1.95)for y in (-5.05,-4.25,-3.45,-2.65,2.65,3.45,4.25,5.05)}
    assert len(p)==32 and {(round(v.x-154,5),round(v.y-97,5))for v in p}==grid
    assert all(v.net=='GND' and v.diameter==.60 for v in p)
    fills={k:x for z in b.zones for k,x in z.fills.items()}
    assert set(fills)=={'In1.Cu','In2.Cu','B.Cu'} and all(w.is_valid for w in fills.values())
    spread=box(151.4,91.5,156.6,102.5)
    window=box(151.945,94.82,156.055,99.18)
    assert window.equals(next(q.geom for q in b.pads()if q.ref=='U2' and not q.number))
    assert spread.equals(next(q.geom for q in b.pads()if q.ref=='U2'and q.number=='33'))
    for side in ('B.Cu','In1.Cu'):assert fills[side].covers(spread)
    inner=fills['In2.Cu']
    rings=union_all([q.geom for q in p])
    assert spread.covers(rings)
    cut=[]
    for y in sorted(set(q.y for q in p)):
        xs=LineString([(151,y),(157,y)]).difference(inner)
        assert xs.geom_type=='LineString'
        a,_,z,_=xs.bounds
        assert a<152.05 and z>155.95
        cut.append([round(i,6)for i in (y-65,a-90,z-90)])
    annulus=min((q.diameter-q.drill)/2 for q in p)
    mask=min(Point(q.x,q.y).distance(window)-q.drill/2 for q in p)
    assert abs(annulus-.2)<1.e-6 and abs(mask-.37)<1.e-6
    assert inner.distance(rings)>.249
    return dict(count=len(p),diameter_mm=.6,drill_mm=.2,ring_mm=round(annulus,5),
        nearest_hole_edge_to_opening_mm=round(mask,5),nearest_antipad_gap_mm=round(inner.distance(rings),6),
        via_rows_y_start_x_end_x_mm=cut,between_column_supply_paths=0,ground_via_direct_faces=['In1.Cu','B.Cu'],
        spreader_mm2=round(spread.area,6),solder_area_mm2=round(window.area,6),
        plane_overlap_before_drill_mm2={n:round(sh.intersection(spread).area,6)for n,sh in sorted(fills.items())})


def verify(folder,proof):
    rev=adapter.version()
    board=folder/(BASE+'.kicad_pcb')
    erc,drc,ident=[load(proof/(s+'.json')) for s in ('erc','drc','identity')]
    assert len(erc['sheets'])==5 and all(not q['violations']for q in erc['sheets'])
    assert not erc['ignored_checks'] and not drc['ignored_checks']
    assert all(not drc[k]for k in ('violations','schematic_parity','unconnected_items'))
    assert drc['kicad_version']==erc['kicad_version']
    assert sorted(erc['included_severities'])==['error','exclusion','warning']
    assert drc['source']==board.name
    assert all(adapter.sha(folder/n)==h for n,h in ident['schematic_hashes'].items())
    pro=load(board.with_suffix('.kicad_pro'))
    assert not pro['erc']['erc_exclusions']and not pro['board']['design_settings']['drc_exclusions']
    labels,nvia,inscriptions=geometry(board)
    b=adapter.load_board(board)
    assert not b.warnings and not b.stackup.defaults_used
    assert len(b.footprints)==len(labels) and len(b.vias)==nvia
    assert b.edge.is_valid and abs(b.edge.area-6904)<1.e-5 and not b.arcs
    foil=[q.thickness_mm for q in b.stackup.copper]
    assert foil==[.070,.018,.018,.070] and abs(b.stackup.board_thickness_mm-1.6)<1.e-6
    assert set(labels)==set(ident['components'])
    req={(r,n):v for r,x in ident['components'].items()for n,v in x['pins'].items()}
    actual={(p.ref,p.number):p.net.split('/')[-1] for p in b.pads()if p.number}
    assert len(actual)==sum(bool(p.number)for p in b.pads())==len(req)==141
    for key,name in req.items():
        if name:assert actual[key]==name
        else:assert key==('U2','16')and actual[key].startswith('unconnected-')
    assert len(set(actual.values()))==31
    assert [actual['J3',n]for n in ('1','2')]==['LO_P','LO_N']
    assert all(actual['U2',n]=='GND' for n in ('4','5','9','22','25','28','33'))
    assert all(t.layer=='F.Cu' for t in b.tracks)
    mounts=[Point(p.x,p.y)for p in b.pads() if p.kind=='np_thru_hole']
    assert len(mounts)==4
    all_cu=union_all([q.geom for q in b.pads()if q.number]+[q.geom for q in b.tracks+b.vias]+
        [s for z in b.zones for s in z.fills.values()])
    bosses=[round(pt.distance(all_cu),6)for pt in mounts]
    assert min(bosses)>=4.35,bosses
    metrics={}
    for net in sorted({t.net for t in b.tracks}):
        tracks=[x for x in b.tracks if x.net==net]
        widths=defaultdict(float)
        for t in tracks:widths[t.width]+=math.dist(t.start,t.end)
        metrics[net.split('/')[-1]]=dict(width_length_mm=[[w,round(d,6)]for w,d in sorted(widths.items())],
            length_mm=round(sum(widths.values()),6),segments=len(tracks))
    return dict(board_sha256=adapter.sha(board),kicad=erc['kicad_version'],loopviz=rev,
        layers=foil,thickness_mm=b.stackup.board_thickness_mm,native_area_mm2=b.edge.area,
        drc=0,erc=0,ignored_checks=[],open_connections=0,parity=0,visible_front_references=len(labels),
        terminal_and_board_text=inscriptions,pins=len(actual),nodes=len(set(actual.values())),required_links=110,
        mounting_clear_radius_mm=bosses,tracks=len(b.tracks),vias=nvia,via_drills_mm=dict(Counter(str(q.drill) for q in b.vias)),
        pad33=exposed(b),copper=metrics,release=False,hardware_verified=False)


if __name__=='__main__':
    folder=Path(sys.argv[1])
    proof=Path(sys.argv[2])if len(sys.argv)>2 else folder
    result=verify(folder,proof)
    if len(sys.argv)>2:assert result==load(proof/'native.json')
    else:(proof/'native.json').write_text(json.dumps(result,indent=1)+'\n')
    print('native_audit.py',result['tracks'],result['vias'],result['mounting_clear_radius_mm'],result['pad33']['plane_overlap_before_drill_mm2'])
