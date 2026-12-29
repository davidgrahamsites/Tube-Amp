"""Check the native mounting axes in each local board frame. Units are mm."""
from math import hypot, dist
from itertools import product
from geometry import inside, closest, gap, orientation, grow, block
from top_checks import to_edge

R_TOOL=3.45
R_PAD=3
R_HOLE=1.6


def along(pt,vector,s):
    return [round(x+y*s,7) for x,y in zip(pt,vector)]


def drill(board,ref):
    n=board['axes'][2]
    t=board['thickness']
    a=board['sites'][ref]
    return dict(center=a,normal=n,top=along(a,n,2.5),bottom=along(a,n,-t),
                mount=along(a,n,-4.6),hole_radius=R_HOLE,button_radius=R_PAD)


def check(plan,data):
    result,free,crowded,lands={},{},{},{}
    count=0
    for name,b in plan['boards'].items():
        k=name if name=='T05' else name.lower()
        src=data['parts'][k]
        n=b['axes'][2]
        i,j=[j for j,c in enumerate(n) if c==0]
        assert len(n)==3 and dist(n,[0,0,0])==1
        row={}
        for ref,pos in b['sites'].items():
            native=src['parts'][ref]
            assert native['part']=='MountingHole:MountingHole_3.2mm_M3'
            v=native['pads']
            assert len(v)==1
            local=[v[0][0],v[0][1],0]
            if name=='T05':
                local[0]-=90
                local[1]-=65
            assert dist(orientation(b['origin'],b['axes'],local),pos)<1e-6
            label=f'{name}/{ref}'
            s=src['tools'][ref]
            free[label]=s['distance']-R_TOOL
            d=drill(b,ref)
            # Check a seated button with the assembly out of the cabinet.
            # Do not put a conductive sheet under the through-hole tails.
            q=[abs(x)-1 for x in n]
            lo=[min(a,p)+t*R_PAD for a,p,t in zip(d['mount'],d['top'],q)]
            hi=[max(a,p)-t*R_PAD for a,p,t in zip(d['mount'],d['top'],q)]
            assert any(inside(lo+hi,gauge) for gauge in b['physical']),label
            poly=[(pt[i],pt[j]) for pt in b['outline']]
            edge=min(to_edge(pos[i],pos[j],a,c) for a,c in zip(poly,poly[1:]))
            lands[label]=edge-R_PAD
            for plug,part in b['ports'].items():
                sep=hypot(*(max(0,part[j]-pos[j],pos[j]-part[j+3])for j in (i,j)))-R_TOOL
                if sep<0:
                    crowded[label+'/'+plug]=sep
                count+=1
            row[ref]=dict(**d,bare_tool=free[label],nearest=s,edge=edge,button_edge=lands[label])
        result[name]=row
    assert len(free)==18 and min(free.values())>.77
    assert min(lands.values())>.69,closest(lands)
    assert set(crowded)=={'Main/H4/J1009'}
    return dict(buttons=result,axes=len(free),tool_radius=R_TOOL,nearest_tool=closest(free),
                nearest_land=closest(lands),plug_trials=count,install_first=crowded,
                mounted_driver_access=False,fastening_qualified=False)
