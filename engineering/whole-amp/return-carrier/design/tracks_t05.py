"""Translate explicit T05 route points to KiCad tracks, tented vias and solid copper."""
from place import OX,OY,W,H
from assemble import k,mm,stamp

G='GND'
P='BENCH_15V'


def machine(pt):
    return mm((round(pt[0]+OX,6),round(pt[1]+OY,6)))


def around(poly):
    return [(x,y)for x,y in poly]+[(W-x,H-y)for x,y in poly]


class Copper:
    def __init__(self,board,lookup):
        self.b=board
        self.lookup=lookup
        self.ids=set()
        self.pins={}
        for f in board.GetFootprints():
            for p in f.Pads():
                if p.GetNumber():
                    pos=p.GetPosition()
                    key=f.GetReference()+'.'+p.GetNumber()
                    assert key not in self.pins
                    self.pins[key]=(p.GetNetname().split('/')[-1],(round(pos.x/1.e6-OX,6),round(pos.y/1.e6-OY,6)))

    def add(self,thing,key):
        assert key not in self.ids,key
        self.ids.add(key)
        thing.SetUuid(stamp('T05-A/'+key))
        self.b.Add(thing)

    def plane(self,net,layer,outline):
        z=k.ZONE(self.b)
        z.SetLayer(layer)
        z.SetNet(self.lookup[net])
        key=net+' '+self.b.GetLayerName(layer)
        z.SetZoneName(key)
        z.SetLocalClearance(k.FromMM(.25))
        z.SetMinThickness(k.FromMM(.35))
        # Keep all vias solid. Relieve through-hole component leads only.
        z.SetPadConnection(k.ZONE_CONNECTION_THT_THERMAL)
        z.SetThermalReliefGap(k.FromMM(.32))
        z.SetThermalReliefSpokeWidth(k.FromMM(.55))
        z.SetIslandRemovalMode(k.ISLAND_REMOVAL_MODE_ALWAYS)
        contour=z.Outline()
        contour.NewOutline()
        for pt in outline:contour.Append(machine(pt))
        self.add(z,'plane/'+key)

    def layers(self):
        rim=around([(1.35,9.4),(9.4,9.4),(9.4,1.35),(W-9.4,1.35),(W-9.4,9.4),(W-1.35,9.4)])
        self.plane(G,k.In1_Cu,rim)
        self.plane(P,k.In2_Cu,[(32,12),(42,2),(96,2),(96,11),(106,11),(106,53),(96,53),(96,62),(32,62)])
        self.plane(G,k.B_Cu,rim)

    def via(self,net,x,y,d=.6,h=.3):
        v=k.PCB_VIA(self.b)
        v.SetViaType(k.VIATYPE_THROUGH)
        v.SetLayerPair(k.F_Cu,k.B_Cu)
        v.SetWidth(k.FromMM(d))
        v.SetDrill(k.FromMM(h))
        v.SetPosition(machine((x,y)))
        v.SetNet(self.lookup[net])
        v.SetFrontTentingMode(k.TENTING_MODE_TENTED)
        v.SetBackTentingMode(k.TENTING_MODE_TENTED)
        self.add(v,'via/%s/%s/%s'%(net,x,y))
        return (x,y)

    def point(self,net,p):
        if not isinstance(p,str):return p
        name,pos=self.pins[p]
        assert name==net,(net,p,name)
        return pos

    def path(self,net,w,*pins,layer=k.F_Cu):
        pts=[self.point(net,p)for p in pins]
        assert w>=.2
        for a,b in zip(pts,pts[1:]):
            dx,dy=[abs(j-i)for i,j in zip(a,b)]
            assert max(dx,dy)>1.e-5 and (min(dx,dy)<1.e-5 or abs(dx-dy)<1.e-5),(net,a,b)
            seg=k.PCB_TRACK(self.b)
            seg.SetLayer(layer)
            seg.SetWidth(k.FromMM(w))
            seg.SetStart(machine(a))
            seg.SetEnd(machine(b))
            seg.SetNet(self.lookup[net])
            self.add(seg,'seg/%s/%s/%s/%s'%(net,layer,a,b))

    def jog(self,net,w,a,b,first=False,**kwargs):
        x,y=self.point(net,a)
        u,v=self.point(net,b)
        m=min(abs(u-x),abs(v-y))
        if m<.000001 or abs(abs(x-u)-abs(y-v))<.000001:
            return self.path(net,w,a,b,**kwargs)
        dx,dy=(m if u>x else -m),(m if v>y else -m)
        mid=(x+dx,y+dy)if first else (u-dx,v-dy)
        self.path(net,w,a,tuple(round(i,6)for i in mid),b,**kwargs)
