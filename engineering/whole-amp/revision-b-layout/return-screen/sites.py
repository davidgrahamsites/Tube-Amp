"""Search for possible extra ground barrels near a change of reference. No new holes in released files."""
from math import dist
from shapely import union_all,Point
from landmarks import rules,changing
from sheet import read,planes

def candidates(b,key,pins,targets,maxradius=3):
    limits,_=rules(key)
    # Require a spare radius around the hole and positive outer copper clearance.
    avoid=[x.geom.buffer(max(limits.get(x.net,.35),.35)+.5)
           for x in [*b.tracks,*b.vias,*list(b.pads())]if x.net!='GND' and x.geom.area]
    safe=b.edge.buffer(-1.55).difference(union_all(avoid))
    for pl in pins.values():
        safe=safe.intersection(pl.buffer(-.50))
    drill=[Point(v.x,v.y).buffer(v.drill/2+.70)for v in [*b.vias,*list(b.pads())] if v.drill]
    safe=safe.difference(union_all(drill))
    from shapely import prepare
    prepare(safe)
    grid=[(i,j)for i in range(-30,31)for j in range(-30,31)if i*i+j*j<=(maxradius*10)**2]
    for idx,t in enumerate(targets):
        if t['net']not in ('DB_CH','COIL_CH','RESET_RAW_N','CH_ALLOW','STOP_GATE','BRK_UV','BRK_OV',
                          'BRK_RTN','REV_CATCH_B','FX_TRIM','U4_ENABLE','FIVE_FB','U4_SAFE'):continue
        x,y=t['center']
        choices=[(round(x+i*.1,4),round(y+j*.1,4))for i,j in grid]
        pts=[(dist([x,y],z),z)for z in choices if safe.covers(Point(z))]
        yield idx,t,min(pts,default=None)

if __name__=='__main__':
    for k in ('main','power'):
        b,h=read(k);P=planes(b)
        for idx,q,z in candidates(b,k,P,list(changing(b,P))):
            print(k,idx,q['net'],q['center'],round(q['distance'],2),z)
