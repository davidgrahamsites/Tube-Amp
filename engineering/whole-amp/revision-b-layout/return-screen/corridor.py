"""Route trial paths in a small window. Preserve clearance and 45 degree turns."""
import heapq,math
import numpy as np
from shapely import box,LineString,Point,union_all,get_parts,intersects_xy,prepare
from sheet import read
from landmarks import rules

NETS={'CH_ALLOW':('power',(307.625,13.625),(308.5,12.75),(312.875,16.5)),
      'RESET_RAW_N':('power',(305.625,27.5),(306.625,26.25),(293.875,29.875)),
      'FX_TRIM':('main',(302.25,60.75),(303.45,60.75),(285.45,76.5))}

def room(b,net,layer,margin=.04,surface=True):
    k,source,via,end=NETS[net]
    start=via if layer=='In2.Cu'else source
    x,y,X,Y=LineString([source,via,end]).bounds
    roi=box(x-6,y-6,X+6,Y+6)
    gaps=rules(k)[0]
    blocks=[]
    for v in [*b.tracks,*b.vias,*list(b.pads())]:
        if v.net==net:continue
        if layer not in ([v.layer]if hasattr(v,'layer')else v.layers):continue
        d=max(.25,gaps.get(v.net,0))+.15+margin
        if surface and net=='FX_TRIM' and layer=='F.Cu':
            # Use a conservative planar bound for these exposed plate and dry paths.
            d=max(d,{5.50:8.0,2.50:4.0}.get(gaps.get(v.net),0)+.15+margin)
        if v.geom.distance(roi)<=d:
            blocks.append(v.geom.buffer(d,quad_segs=16))
    domain=b.edge.buffer(-1.15-margin).intersection(roi).difference(union_all(blocks))
    land=next((p for p in get_parts(domain)if p.covers(Point(start))),None)
    if not land or not land.covers(Point(end)):return
    return start,end,land


def find(b,n,layer,margin=.04,surface=True):
    reply=room(b,n,layer,margin,surface)
    if not reply:return None
    a,z,g=reply
    unit=.125 if n!='FX_TRIM'else .15
    i,j=map(lambda q:round(q/unit),a);ix,iy=map(lambda q:round(q/unit),z)
    x,y,X,Y=[round(s/unit) for s in g.bounds]
    prepare(g)
    allowed=intersects_xy(g,np.arange(x,X+1)[None,:]*unit,np.arange(y,Y+1)[:,None]*unit)
    directions=[(1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1),(0,-1),(1,-1)]
    def heuristic(i,j):
        p,q=sorted((abs(i-ix),abs(j-iy)))
        return q+.41421356237*p
    visits={};parents={}
    queue=[(0.,0.,i,j,-1)]
    while queue:
        _,d,i,j,k=heapq.heappop(queue)
        if d>visits.get((i,j,k),float('inf')):continue
        if (i,j)==(ix,iy):
            path=[z];cur=(i,j,k)
            while cur in parents:
                u=parents[cur]
                if u[2]!=cur[2]:path.append([round(u[0]*unit,4),round(u[1]*unit,4)])
                cur=u
            nodes=list(reversed(path))
            assert g.covers(LineString(nodes)),nodes
            return nodes
        for p in range(8)if k<0 else [(k+t)%8 for t in (0,1,-1)]:
            u,v=directions[p]
            xx,yy=i+u,j+v
            if not(x<=xx<=X and y<=yy<=Y and allowed[yy-y,xx-x]):continue
            cost=d+math.hypot(u,v)+(4 if k>=0 and k!=p else 0)
            key=xx,yy,p
            if cost>=visits.get(key,float('inf')):continue
            parents[key]=i,j,k
            visits[key]=cost
            heapq.heappush(queue,(cost+heuristic(xx,yy),cost,xx,yy,p))

if __name__=='__main__':
    for net,(k,*_)in NETS.items():
        b,h=read(k)
        for layer in ('F.Cu','In2.Cu'):
            p=find(b,net,layer)
            print(net,layer,p,None if not p else LineString(p).length,flush=True)
