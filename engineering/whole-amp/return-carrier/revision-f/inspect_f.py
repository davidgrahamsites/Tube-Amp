"""Trace all three F series breaks. Compare E pin geometry and measure the actual front plots."""
from pathlib import Path
from collections import Counter
import sys,json
from shapely import Point,box,union_all
import lands_f as f
from lands_f import read,D,PARENT,prior as e
import seal_e
from inspect_c import PCB,PLOTS,plot_rects,foil,digest,audit,number,bounds


def check_tracks(board,old):
    def tracks(b):
        return Counter((t.net.split('/')[-1],t.layer,t.width,t.start,t.end) for t in b.tracks)
    a,b=tracks(old),tracks(board)
    assert sum((a&b).values())==195
    assert Counter(k[0]for k in (a-b).elements())==dict(BENCH_15V=1,GND=1,EQ_OUT=2,LINP=3,LINN=3)
    assert Counter(k[0]for k in (b-a).elements())==dict(GND=1,EQ_OUT=2,LINP=3,LINN=3,R1_TOP=3,AC_P=2,AC_N=2)
    assert {k[1]for k in (a-b)|(b-a)}=={'F.Cu'}
    vias=lambda x:Counter((v.net,v.x,v.y,v.diameter,v.drill)for v in x.vias)
    x,y=vias(old),vias(board)
    assert x-y==Counter([('BENCH_15V',129.5,102.32,.6,.3),('GND',143.73,95.,.6,.3)])
    assert y-x==Counter([('GND',144.02,95.,.6,.3)])
    for z in board.zones:
        parent,=[p for p in old.zones if p.name==z.name]
        assert parent.net==z.net and parent.outline.equals(z.outline) and z.fills.keys()==parent.fills.keys()
    def describe(changes):
        return [dict(net=k,layer=layer,width_mm=w,start_mm=list(p),end_mm=list(q))
                for k,layer,w,p,q in sorted(changes.elements())]
    return dict(unchanged=195,former=describe(a-b),new=describe(b-a))


def geometry(board,before):
    assert not board.warnings and not board.stackup.defaults_used
    assert [q.thickness_mm for q in board.stackup.copper]==[.070,.018,.018,.070]
    assert (len(board.footprints),len(board.tracks),len(board.vias),len(board.zones))==(65,211,62,3)
    assert audit.exposed(board)==read(D/'evidence/native.json')['pad33']
    pads=lambda z:{p.ref+'.'+p.number:p for p in z.pads()if p.number}
    a,b=pads(before),pads(board)
    assert b.keys()-a.keys()=={r+'.'+p for r in f.BREAKS for p in ('1','2')} and len(b)==153
    assert {k for k,p in a.items()if not p.geom.equals(b[k].geom)}=={'C10.1','C10.2','C11.1','C11.2'}
    assert {k for k,p in a.items()if p.net!=b[k].net}=={'R1.1','C10.2','C11.2'}
    expected=f.base.native_map(f.target())
    assert len({p.net for p in b.values()})==35
    for name,p in b.items():
        n=expected[p.ref]['pins'][p.number]
        assert (n==p.net.split('/')[-1] if n else p.net.startswith('unconnected'))
    links=check_tracks(board,before)
    front=foil(board)
    full=union_all([g for _,g,_ in front])
    geom=lambda key:union_all([g for n,g,_ in front if n.split('/')[-1]==key])
    split={'R17':('MID_RAW','BIAS5',1.),'R18':('AC_P','LINP',2.10),'R19':('AC_N','LINN',2.10),
           'J7':('R1_TOP','BENCH_15V',2.50)}
    breaks={}
    for ref,(n1,n2,gap)in split.items():
        w,z=geom(n1),geom(n2)
        assert w.geom_type=='Polygon' and (ref=='J7'or z.geom_type=='Polygon')
        assert number(w.distance(z))==gap and w.disjoint(z)
        for key in ((n1,)if ref=='J7'else (n1,n2)):
            assert not any(v.net.split('/')[-1]==key for v in board.vias)
            assert all(t.layer=='F.Cu' for t in board.tracks if t.net.split('/')[-1]==key)
        p,q=[b[ref+'.'+i]for i in ('1','2')]
        assert number(p.geom.distance(q.geom))==gap
        span=union_all([p.geom,q.geom]).envelope
        if ref!='J7':
            assert number(span.difference(p.geom.union(q.geom)).intersection(full).area)==0.
        breaks[ref]=dict(nets=[n1,n2],gap_mm=gap,bounds_mm=bounds(span))
    supply,sw=b['J7.1'],b['J7.2']
    assert supply.net=='BENCH_15V' and sw.net.endswith('/R1_TOP')
    assert supply.drill==sw.drill==.85 and supply.kind==sw.kind=='thru_hole'
    assert number(supply.x-sw.x)==4.5 and supply.y==sw.y
    overlaps={k:[number(g.intersection(p.geom).area)for p in (supply,sw)]for z in board.zones for k,g in z.fills.items()}
    assert overlaps['In2.Cu'][0]>1. and overlaps['In2.Cu'][1]==0
    assert overlaps['B.Cu']==overlaps['In1.Cu']==[0.,0.]
    holes=[(Point(p.x,p.y),p.drill/2)for p in list(board.vias)+[t for t in board.pads()if t.drill]]
    lands={}
    for ref in (*e.REFERENCES,'R18','R19'):
        added=ref in f.BREAKS
        one,two=[b[ref+'.'+i]for i in ('1','2')]
        span=union_all([one.geom,two.geom]).bounds
        assert number(one.geom.distance(two.geom))==(2.10 if added else 1.)
        assert sorted(map(number,[span[2]-span[0],span[3]-span[1]]))==([1.6,4.6]if added else [1.2,3.])
        for p in (one,two):
            name=ref+'.'+p.number
            assert p.shape=='rect' and p.size==((1.25,1.6)if added else (1.,1.2))
            assert p.layers==['F.Cu'] and p.kind=='smd'
            route=union_all([t.geom for t in board.tracks if t.net==p.net and t.layer=='F.Cu'])
            gap=min(g.distance(p.geom)for net,g,_ in front if net!=p.net)
            hole=min(o.distance(p.geom)-r for o,r in holes)
            lap=route.intersection(p.geom).area
            assert lap>.02 and gap>=.2-1.e-6 and hole>=.245-1.e-6
            lands[name]=dict(net=p.net.split('/')[-1],bounds_mm=bounds(p.geom),gap_mm=number(gap),
                             drill_gap_mm=number(hole),trace_overlap_mm2=number(lap))
    dr=number(full.area-union_all([g for _,g,_ in foil(before)]).area)
    paths={name:number(sum(Point(t.start).distance(Point(t.end))for t in board.tracks
                   if t.net.split('/')[-1]==name))for name in ('AC_P','AC_N','LINP','LINN','R1_TOP')}
    assert paths['LINP']==paths['LINN']
    return dict(lands=lands,net_delta=links,series_breaks=breaks,front_copper_change_mm2=dr,
                unchanged_pin_shapes=143,J7_pour_overlap_mm2=overlaps,centerline_mm=paths,J7_drill_mm=supply.drill)


def measure(home,proof,plots):
    d=read(proof/"drc.json")
    assert set(d["included_severities"])=={"error","warning","exclusion"}
    assert all(d[k]==[] for k in ["violations","unconnected_items","ignored_checks","schematic_parity"])
    assert d["source"]==PCB and d["kicad_version"]=="10.0.6"
    erc=read(proof/"erc.json")
    assert len(erc["sheets"])==5 and all(not z["violations"] for z in erc["sheets"])
    expected=f.base.native_map(f.target())
    ident=read(proof/"identity.json")
    assert ident["components"]==expected==read(proof/"intent.json")
    assert ident["revision"]=="T05-F" and len(ident["checks"])==29
    assert all(digest(home/p)==v for p,v in ident["schematic_hashes"].items())
    rules=read(home/"T05_Return.kicad_pro")
    assert not rules["erc"]["erc_exclusions"] and "ignore" not in rules["erc"]["rule_severities"].values()
    assert not rules["board"]["design_settings"]["drc_exclusions"]
    board=audit.adapter.load_board(home/PCB)
    assert {q.ref:q.value for q in board.footprints}=={k:r["value"] for k,r in expected.items()}
    assert (home/PCB).read_text().count('"T05_Study:'+e.LAND+'"')==6
    assert (home/PCB).read_text().count('"T05_Study:'+f.LAND+'"')==2
    info=geometry(board,audit.adapter.load_board(PARENT/"board"/PCB))
    windows={}
    for layer in PLOTS:
        shapes=plot_rects(plots/("T05_Return-"+layer+".svg"))
        windows[layer]={name:shapes[tuple(row["bounds_mm"])] for name,row in info["lands"].items()}
        assert list(windows[layer].values())==[1]*16,windows
    return dict(**info,apertures=windows,board_sha256=digest(home/PCB),drc_sha256=digest(proof/"drc.json"),
        parent_sha256=digest(PARENT/"board"/PCB),references=65,pins=153,nets=35,required_links=118,
        tracks=211,vias=62,zones=3,release=False,hardware_verified=False)


if __name__=="__main__":
    assert __debug__
    seal_e.validate()
    h=Path(sys.argv[1]).resolve()
    assert D.parents[2] not in h.parents and h.name=="carrier-f"
    report=measure(h,h,h/"foil")
    if "--check" in sys.argv:assert report==read(h/"geometry.json")
    else:(h/"geometry.json").write_text(json.dumps(report,indent=1)+"\n")
    print("inspect_f.py",len(report["lands"]),"pads, 48 plot checks. Net front copper change",
        report["front_copper_change_mm2"],"mm². Minimum foreign copper gap",min(r["gap_mm"] for r in report["lands"].values()))
