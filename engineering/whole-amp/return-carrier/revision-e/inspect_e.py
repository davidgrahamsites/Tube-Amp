"""Compare T05-E copper and apertures. Confirm a true series interruption at the midpoint input."""
from pathlib import Path
from collections import Counter
import sys,json
from shapely import Point,box,union_all
import lands_e as e
from lands_e import read,D,PARENT,BIAS
import seal_d
from inspect_c import PCB,PLOTS,plot_rects,foil,digest,audit,number,bounds


def check_tracks(current,old):
    def short(name):return name.rsplit('/',1)[-1]
    def tracks(board):
        return Counter((short(t.net),t.layer,t.width,t.start,t.end) for t in board.tracks)
    a,b=tracks(old),tracks(current)
    segment=lambda net,x,y:(net,'F.Cu',.27,x,y)
    first=(128.475,97.905)
    second=(130.25,97.905)
    third=(131.,98.655)
    last=(131.,105.325)
    remove=Counter([segment('MID_RAW',x,y)for x,y in [(first,second),(second,third),(third,last)]])
    insert=Counter([segment(BIAS,x,y)for x,y in [(first,second),(second,third),(third,(131.,99.9))]])
    insert[segment('MID_RAW',(131.,101.9),last)]+=1
    assert a-b==remove and b-a==insert
    assert sum((a&b).values())==201
    for prop,fields in [('footprints','ref value x y angle side'),('vias','x y diameter drill net via_type layers')]:
        group=lambda board:Counter(tuple(str(getattr(x,k))for k in fields.split())for x in getattr(board,prop)
                               if getattr(x,'ref',None)!='R17')
        assert group(old)==group(current),prop
    for zone in current.zones:
        prior,=[q for q in old.zones if q.name==zone.name]
        assert prior.net==zone.net and prior.outline.equals(zone.outline)
        assert prior.fills.keys()==zone.fills.keys()
        assert all(prior.fills[k].equals(z) for k,z in zone.fills.items())
    def describe(changes):
        return [dict(net=k,layer=layer,width_mm=w,start_mm=list(p),end_mm=list(q))
                for k,layer,w,p,q in sorted(changes)]
    return dict(unchanged=201,former=describe(remove),new=describe(insert))


def geometry(board,before):
    assert not board.warnings and not board.stackup.defaults_used
    assert [q.thickness_mm for q in board.stackup.copper]==[.070,.018,.018,.070]
    assert (len(board.footprints),len(board.tracks),len(board.vias),len(board.zones))==(62,205,63,3)
    assert audit.exposed(board)==read(D/'evidence/native.json')['pad33']
    pads=lambda z:{p.ref+'.'+p.number:p for p in z.pads()if p.number}
    a,b=pads(before),pads(board)
    assert b.keys()-a.keys()=={'R17.1','R17.2'} and len(b)==147
    assert all(q.geom.equals(b[k].geom)for k,q in a.items())
    assert {k for k,q in a.items()if q.net!=b[k].net}=={'U1.5'}
    assert len({p.net for p in b.values()})==32
    endpoints=lambda key:{k for k,t in b.items()if t.net.endswith('/'+key)}
    assert endpoints(BIAS)=={'U1.5','R17.2'} and endpoints('MID_RAW')=={'R1.2','R2.1','R17.1','C2.1'}
    assert b['R17.1'].geom.equals(box(130.4,101.4,131.6,102.4))
    assert b['R17.2'].geom.equals(box(130.4,99.4,131.6,100.4))
    links=check_tracks(board,before)
    front=foil(board)
    geom=lambda key:union_all([g for n,g,_ in front if n.endswith('/'+key)])
    raw,bias=geom('MID_RAW'),geom(BIAS)
    assert raw.geom_type==bias.geom_type=='Polygon'
    assert number(raw.distance(bias))==1.0
    assert raw.intersection(bias).is_empty
    gap=box(130.4,100.40001,131.6,101.39999)
    assert not union_all([g for _,g,_ in front]).intersects(gap)
    assert not [v for v in board.vias if v.net.endswith(('/'+BIAS,'/MID_RAW'))]
    holes=[(Point(p.x,p.y),p.drill/2)for p in list(board.vias)+[t for t in board.pads()if t.drill]]
    lands={}
    for ref in e.REFERENCES:
        for i in (1,2):
            name=ref+'.'+str(i)
            p=b[name]
            assert p.shape=='rect' and p.size==(1.,1.2) and p.layers==['F.Cu'] and p.kind=='smd'
            route=union_all([t.geom for t in board.tracks if t.net==p.net and t.layer=='F.Cu'])
            gap=min(g.distance(p.geom)for net,g,_ in front if net!=p.net)
            hole=min(o.distance(p.geom)-r for o,r in holes)
            lap=route.intersection(p.geom).area
            assert lap>.02 and gap>=.2-1.e-6 and hole>=.245-1.e-6
            lands[name]=dict(net=p.net.split('/')[-1],bounds_mm=bounds(p.geom),gap_mm=number(gap),
                             drill_gap_mm=number(hole),trace_overlap_mm2=number(lap))
    area=lambda z: union_all([g for _,g,_ in foil(z)]).area
    return dict(lands=lands,net_delta=links,unbroken_segments=2,interruption_mm=number(raw.distance(bias)),
        front_copper_change_mm2=number(area(board)-area(before)),prior_pad_shapes_unchanged=len(a))


def measure(home,proof,plots):
    d=read(proof/"drc.json")
    assert set(d["included_severities"])=={"error","warning","exclusion"}
    assert all(d[k]==[] for k in ["violations","unconnected_items","ignored_checks","schematic_parity"])
    assert d["source"]==PCB and d["kicad_version"]=="10.0.6"
    erc=read(proof/"erc.json")
    assert len(erc["sheets"])==5 and all(not z["violations"] for z in erc["sheets"])
    expected=e.base.native_map(e.target())
    ident=read(proof/"identity.json")
    assert ident["components"]==expected==read(proof/"intent.json")
    assert ident["revision"]=="T05-E" and len(ident["checks"])==14
    assert all(digest(home/p)==v for p,v in ident["schematic_hashes"].items())
    rules=read(home/"T05_Return.kicad_pro")
    assert not rules["erc"]["erc_exclusions"] and "ignore" not in rules["erc"]["rule_severities"].values()
    assert not rules["board"]["design_settings"]["drc_exclusions"]
    board=audit.adapter.load_board(home/PCB)
    assert {q.ref:q.value for q in board.footprints}=={k:r["value"] for k,r in expected.items()}
    assert (home/PCB).read_text().count('"T05_Study:'+e.LAND+'"')==6
    info=geometry(board,audit.adapter.load_board(PARENT/"board"/PCB))
    windows={}
    for layer in PLOTS:
        shapes=plot_rects(plots/("T05_Return-"+layer+".svg"))
        windows[layer]={name:shapes[tuple(row["bounds_mm"])] for name,row in info["lands"].items()}
        assert list(windows[layer].values())==[1]*12,windows
    return dict(**info,apertures=windows,board_sha256=digest(home/PCB),drc_sha256=digest(proof/"drc.json"),
        parent_sha256=digest(PARENT/"board"/PCB),references=62,pins=147,nets=32,required_links=115,
        tracks=205,vias=63,zones=3,release=False,hardware_verified=False)


if __name__=="__main__":
    assert __debug__
    seal_d.validate()
    h=Path(sys.argv[1]).resolve()
    assert D.parents[2] not in h.parents and h.name=="carrier-e"
    report=measure(h,h,h/"foil")
    if "--check" in sys.argv:assert report==read(h/"geometry.json")
    else:(h/"geometry.json").write_text(json.dumps(report,indent=1)+"\n")
    print("inspect_e.py",len(report["lands"]),"pads, 36 plot checks. Net front copper change",
        report["front_copper_change_mm2"],"mm². Minimum foreign copper gap",min(r["gap_mm"] for r in report["lands"].values()))
