"""Measure joined KiCad track, via and pad paths on the supply board."""
from collections import defaultdict
from heapq import heappop, heappush
import math

import pcbnew as k
from check_bank_interface import RHO_20C

TIE_OHM=1e-6


def joined_copper(board,nets,foil,plating_um):
    """Centre-line graph of the named nets that also joins copper which meets away from a shared end point.

    The trial routes land on existing tracks and lands part-way along them. A track end, via or pad centre that lies
    within the half width of another segment of its net and layer is joined to that segment at the nearest
    centre-line point. A track end or via inside a pad land is joined to the pad centre. Pad metal is a tie.
    Returns edges (node, node, length mm, ohm) with pad terminals named ('pin', ref, number).
    """
    thickness=board.GetDesignSettings().GetBoardThickness()/1e6
    edges=[]
    points=defaultdict(list)   # (net, layer) -> [(x, y, width nm)]
    segments=[]
    def rho(length,width):
        return max(TIE_OHM,RHO_20C*length/(width*foil))
    for t in board.GetTracks():
        net=t.GetNetname()
        if net not in nets: continue
        assert not isinstance(t,k.PCB_ARC),'arcs are not measured by this check'
        if isinstance(t,k.PCB_VIA):
            p=t.GetPosition()
            drill=t.GetDrillValue()/1e6
            wall=plating_um/1000
            edges.append(((net,p.x,p.y,k.F_Cu),(net,p.x,p.y,k.B_Cu),thickness,RHO_20C*thickness/(math.pi*(drill*wall-wall*wall))))
            for layer in (k.F_Cu,k.B_Cu):
                points[net,layer].append((p.x,p.y,t.GetWidth(layer)))
        else:
            a,b=t.GetStart(),t.GetEnd()
            segments.append((net,t.GetLayer(),a.x,a.y,b.x,b.y,t.GetWidth()))
            for p in (a,b):
                points[net,t.GetLayer()].append((p.x,p.y,t.GetWidth()))
    for f in board.GetFootprints():
        for p in f.Pads():
            net=p.GetNetname()
            if net not in nets: continue
            terminal=('pin',f.GetReference(),p.GetNumber())
            c=p.GetPosition()
            for layer in (k.F_Cu,k.B_Cu):
                if not p.IsOnLayer(layer): continue
                edges.append((terminal,(net,c.x,c.y,layer),0,TIE_OHM))
                for x,y,_ in set(points[net,layer]):
                    if (x,y)!=(c.x,c.y) and p.HitTest(k.VECTOR2I(x,y)):
                        edges.append(((net,c.x,c.y,layer),(net,x,y,layer),math.hypot(x-c.x,y-c.y)/1e6,TIE_OHM))
                points[net,layer].append((c.x,c.y,min(p.GetSize().x,p.GetSize().y)))
    for net,layer,ax,ay,bx,by,width in segments:
        dx,dy=bx-ax,by-ay
        length=math.hypot(dx,dy)
        stops={0.0:(ax,ay),1.0:(bx,by)}
        if length:
            for x,y,other in set(points[net,layer]):
                if (x,y) in ((ax,ay),(bx,by)): continue
                t=max(0.0,min(1.0,((x-ax)*dx+(y-ay)*dy)/(length*length)))
                qx,qy=round(ax+t*dx),round(ay+t*dy)
                away=math.hypot(x-qx,y-qy)
                if away<=width/2:
                    stops.setdefault(t,(qx,qy))
                    qx,qy=stops[t]
                    if (qx,qy)!=(x,y):
                        edges.append(((net,x,y,layer),(net,qx,qy,layer),away/1e6,rho(away/1e6,min(width,other)/1e6)))
        ordered=sorted(stops.items())
        for (t0,p0),(t1,p1) in zip(ordered,ordered[1:]):
            piece=(t1-t0)*length/1e6
            edges.append(((net,*p0,layer),(net,*p1,layer),piece,rho(piece,width/1e6)))
    return edges


def route_length(edges,a,b):
    """Shortest centre-line length in millimetres between two terminals, or None when they are not joined."""
    near=defaultdict(list)
    for m,n,length,_ in edges:
        near[m].append((n,length)); near[n].append((m,length))
    queue=[(0.0,0,a)]
    seen=set()
    count=0
    while queue:
        length,_,node=heappop(queue)
        if node==b: return round(length,3)
        if node in seen: continue
        seen.add(node)
        for target,cost in near[node]:
            if target not in seen:
                count+=1
                heappush(queue,(length+cost,count,target))
    return None
