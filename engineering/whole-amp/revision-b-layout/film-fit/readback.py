"""Compare an independent native netlist and every physical pad after the film bank move."""
from collections import Counter
from math import radians,cos,sin
from pathlib import Path
import sys
from trial import M,BOARD,L,LOCK,sha
from place import placements,gaps
import pincheck
import sexpdata as sx
from fit_native import one,children,footprint
from place import where

def land_map(board,old=None):
    seats=placements()
    result=[]
    for p in board.pads():
        x,y=p.x,p.y
        if old and p.ref in seats:
            a,b,angle=old[p.ref][:3]
            u,v,turn=seats[p.ref]
            q=radians(angle-turn)
            x,y=u+(x-a)*cos(q)-(y-b)*sin(q), v+(x-a)*sin(q)+(y-b)*cos(q)
        result.append((p.ref,p.number,p.net,round(x,6),round(y,6)))
    return Counter(result)

def rows(raw,ref,at):
    out={}
    for p in children(sx.loads(footprint(raw,ref)),'pad'):
        key=one(p,'uuid')[1]
        assert key not in out
        net=one(p,'net')[1] if children(p,'net') else ''
        out[key]=[p[1],net,*where(at,one(p,'at')[1:3])]
    return out

def untouched(board):
    tracks=Counter((s.net,s.layer,s.width,s.start,s.end) for s in board.tracks
                   if s.net in ('BRK_OUT','U5_FEED_MID','U5_FILTERED_IN','+5V','+12V'))
    return tracks

def inspect(cli,root,work):
    a,b=[pincheck.load_board(p/BOARD) for p in (M,root)]
    assert not a.warnings and not b.warnings and not b.arcs
    before=pincheck.export(cli,M,work,"before")
    after=pincheck.export(cli,root,work,"after")
    assert before==after
    pins,specs=after
    old,now=map(pincheck.placements,(a,b))
    assert old.keys()==now.keys() and len(old)==215
    moved={k for k in old if old[k]!=now[k]}
    assert moved==placements().keys(),moved^placements().keys()
    for k in moved:assert now[k]==(*placements()[k],*old[k][3:]),(k,now[k])
    assert now["H4"][:2]==(3.7,72.2)
    assert pincheck.lands(a)==pincheck.lands(b)
    assert land_map(a,old)==land_map(b)
    assert untouched(a)==untouched(b) and len(untouched(a))
    assert len(a.edge.interiors)==2 and len(b.edge.interiors)==len(gaps())
    assert a.edge.exterior.equals(b.edge.exterior)
    sites=[p for p in b.pads()if p.number]
    assert len(sites)==546 and len({(p.ref,p.number)for p in sites})==525
    assert all(pins[p.ref,p.number]==p.net for p in sites)
    nc={f"{ref}.{n}":net for (ref,n),net in pins.items() if net.startswith('unconnected-')}
    assert {'J1106.2','J1106.4','J1107.2','J1104.2','J1104.4'}<=set(nc)
    assert len(a.vias)==len(b.vias)+3
    assert len(b.zones)==len(a.zones)==5
    changes={}
    source,target=(M/BOARD).read_text(),(root/BOARD).read_text()
    for ref in sorted(moved):
        src,dst=rows(source,ref,old[ref][:3]),rows(target,ref,now[ref][:3])
        assert src.keys()==dst.keys()
        assert all(src[key][:2]==dst[key][:2] for key in src)
        keys=sorted(src,key=lambda k:(src[k],k))
        changes[ref]={'from':old[ref][:3],'to':now[ref][:3],
            'land_ids':keys,'pads':[[*src[key],*dst[key][-2:]] for key in keys]}
    bad=0
    for p in {k:k for k in pins if k[0] in moved}:
        assert ({**pins,p:'FAULT'},specs)!=before
        bad+=1
    return dict(parent=LOCK,candidate=sha(root/BOARD),units="mm and degrees",schematic_pins=len(pins),
                schematic_parts=len(specs),physical_lands=len(sites),unique_pins=525,
                moved_lands=sum(1 for p in sites if p.ref in moved),moved_footprints=len(moved),
                moved_openings=sum(1 for p in b.pads() if p.ref in moved and not p.number),
                fixed_h4=now['H4'][:2],moves=changes,unchanged_outer_edge=True,
                inner_cuts=[len(a.edge.interiors),len(b.edge.interiors)],
                unchanged_protected_traces=dict(Counter(key[0] for key in untouched(a).elements())),
                no_connects=nc,footprints=len(b.footprints),tracks=[len(a.tracks),len(b.tracks)],
                vias=[len(a.vias),len(b.vias)],zones=len(b.zones),pin_faults_detected=bad)

