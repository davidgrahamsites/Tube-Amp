"""Quick pad, slot and trace geometry screen before KiCad. Surface distances still need the native solver."""
import re, sys
from pathlib import Path
from collections import defaultdict, namedtuple
from itertools import combinations
from math import dist
import sexpdata as sx
from shapely.geometry import Point, LineString, box
from shapely import affinity
from shapely.strtree import STRtree
from place import placements,gaps,where,r
V=Path(__file__).resolve().parent
L=V.parent
sys.path[:0]=[str(L/"power-fit"),str(L/"board-fit")]
from fit_native import footprint,children,one,BOARD
import native as adapter

M=L/"mated-review"
S=M/BOARD
BULK = ("B_RAW","B_RECT","B_SCREEN","SCREEN_LIMITED","SCREEN_MON")
PLATE = ("B_PRE","B_EARLY")
Object = namedtuple("Object","name net g layer")

def family(n):
    if n in BULK or n.startswith("BLEED_"): return 'bulk'
    if n in PLATE or 'EARLY_' in n: return 'plate'
    if n=='HREF' or n.startswith(('MID_','PRE_HEAT_','HTR_')):return 'elevation'
    return None

def clearance(n,m):
    if n==m: return 0
    if any(family(i) for i in [n,m]):return 5.5
    return .25

def surface(n,m):
    if n==m:return 0
    a,b = family(n),family(m)
    if not a or not b:
        return 8 if 'bulk' in [a,b] else clearance(n,m)
    return 10 if 'bulk' in [a,b] else 8

def shape(points, w):
    return LineString(points).buffer(w/2,quad_segs=48)

def positions(raw,new):
    old={}
    for k in new:
        data = one(sx.loads(footprint(raw,k)),'at')[1:]
        old[k] = (*data[:2],data[2] if len(data)>2 else 0)
    return old

def geometry(raw, source, seats):
    old = positions(raw,seats)
    def shift(k,g):
        if k not in seats:return g
        x,y,a = old[k]
        u,v,b = seats[k]
        return affinity.translate(affinity.rotate(g,a-b,(x,y)),u-x,v-y)
    pads,slots,yards,parts=[],[],[],{}
    for ref,data in adapter.footprints(raw).items():
        if not data['yard']:continue
        y=shift(ref,box(*data['yard']))
        if y.bounds[0]>235:continue
        parts[ref]=(shift(ref,box(*data['body'] or data['yard'])),y)
        yards.append(Object(ref,"",y,None))
    for p in adapter.load_board(source).pads():
        if p.x>238: continue
        obj=Object(p.ref+'.'+str(p.number),p.net,shift(p.ref,p.geom),None)
        (pads if p.number else slots).append(obj)
    return pads,slots,yards,parts

def candidates(items,span):
    g=[o.g for o in items]
    ids=STRtree(g)
    for a,o in enumerate(items):
        for b in ids.query(o.g,predicate='dwithin',distance=span):
            if b>a:yield o,items[b]

def moved(o,seats):
    return o.name.split(".")[0] in seats or o.name.startswith(("slot","new"))

def check(pads,slots,yards,seats,tracks=(),verbose=True):
    fails=[]
    for a,b in candidates(yards,.1):
        if not (moved(a,seats) or moved(b,seats)):continue
        if a.g.intersection(b.g).area>1e-5:fails.append(('yard',a.name,b.name,r(a.g.intersection(b.g).area)))
    allc = pads+list(tracks)
    allg = STRtree([s.g for s in slots])
    for a in allc:
        for k in allg.query(a.g,predicate='dwithin',distance=.99999):
            b=slots[k]
            if moved(a,seats) or moved(b,seats):
                fails.append(('slot',a.name,b.name,r(a.g.distance(b.g))))
    for a,b in candidates(allc,10.01):
        if not (moved(a,seats) or moved(b,seats)) or a.net==b.net:continue
        if a.layer and b.layer and a.layer!=b.layer:continue
        d = a.g.distance(b.g)
        need=clearance(a.net,b.net)
        if d<need-1e-4:
            fails.append(('air',a.name,b.name,round(d,4),need))
        elif a.layer in [None,'F','B'] and b.layer in [None,'F','B']:
            need=surface(a.net,b.net)
            if d<need-1e-4:
                from shapely.ops import nearest_points
                path=LineString(nearest_points(a.g,b.g))
                if not len(allg.query(path,predicate='intersects')):
                    fails.append(('surface',a.name,b.name,round(d,4),need))
    if verbose:
        for row in sorted(fails):print(*row)
        print(len(fails),'geometry alerts')
    return fails

def main():
    raw=S.read_text()
    seats=placements()
    pads,slots,yards,parts=geometry(raw,S,seats)
    for j,(x,z,y) in enumerate(gaps()):
        slots.append(Object('slot'+str(j+1),'',shape([(x,y),(z,y)],1.30),None))
    tracks=[]
    if '--routes' in sys.argv:
        from trace import changes
        import fit_native as it
        c=changes(raw)
        for j,s in enumerate(c.pending):
            n=sx.loads(s)
            if str(n[0])=='via':
                tracks.append(Object(f'new{j}.via',one(n,'net')[1],Point(*one(n,'at')[1:]).buffer(one(n,'size')[1]/2),None))
                continue
            a,b=[one(n,k)[1:] for k in ('start','end')]
            name=one(n,'net')[1]
            layer=one(n,'layer')[1].split('.')[0]
            tracks.append(Object(f'new{j}.{layer}.{name}({a[0]},{a[1]}->{b[0]},{b[1]})',name,
                                 shape((a,b),one(n,'width')[1]),layer))
        for (name,l,a),pairs in c.sections.items():
            if min(a)>250:continue
            for src,b in pairs:
                if (min(a[0],b[0])>235 or src not in c.board):continue
                n=sx.loads(src)
                layer=l.split('.')[0]
                tracks.append(Object(f'old.{layer}.{name}({a[0]},{a[1]}->{b[0]},{b[1]})',name,
                                     shape((a,b),one(n,'width')[1]),layer))
    findings=check(pads,slots,yards,seats,tracks)
    if findings:raise SystemExit(1)

if __name__=='__main__':main()

