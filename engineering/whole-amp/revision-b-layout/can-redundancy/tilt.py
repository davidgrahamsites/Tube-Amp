"""Optional 1.8 degree trial. Apply only to the exact staged 0.40 mm branch before refilling."""
from bank import *
from fit import frame,offset,guards
from math import radians,sin,cos,tan
from shapely import LineString,Point,Polygon

BASE='6333b3b85185530fe5e09de763ef68098f805ba7eb81f0786c6f11416c95cfda'
TILT=1.8
ORIGIN=(198.4105,75.,90+TILT)
ANCHOR=frame(*ORIGIN)(15.24,0)
CANS=[(184.67,61.50126),(211.53,61.50126)]


def rotated_path():
    x,y=ANCHOR
    dx,dy=206.68-x,61.50126-y
    r=1.15+5.5+W/2+(math.hypot(dx,dy)-(1.15+5.5+.65+1+W))/2
    ang=math.atan2(dy,dx)
    def meet(a,b):
        c=(a+b)/2
        radius=r/cos((b-a)/2)
        return x+radius*cos(c),y+radius*sin(c)
    h=x+r
    shoulder=202.15
    xy=path()[:3]+[(h,58.65+205.875-h),meet(0,ang),meet(ang,radians(30)),meet(radians(30),radians(45)),
               (shoulder,x+y+r*math.sqrt(2)-shoulder),(shoulder,75.25),(shoulder-2.25,77.5)]+path()[-3:]
    return [tuple(round(p,6)for p in q)for q in xy]


def ground_route():
    x,y=frame(*ORIGIN)(8.25,0)
    # Keep the old normal distance to each pad by turning this short section with the diode.
    def witness(k):return (k,round(y-(k-x)*tan(radians(TILT)),6))
    return [(190.5,66.75),witness(194.5),witness(201.75),(211.25,66.75)]


def changes(old):
    lines=[('B_RAW','In3.Cu',W,path()if old else rotated_path()),
           ('B_RAW','In3.Cu',.9,[(179.25,75.),(198.1 if old else ORIGIN[0],75.)]),
           ('GND','In1.Cu',.35,[(190.5,66.75),(211.25,66.75)]if old else ground_route())]
    for n,l,w,pts in lines:
        for a,b in zip(pts,pts[1:]):yield n,l,w,a,b


def shift(out):
    native=out/PCB
    assert native.resolve().is_relative_to(CACHE)and digest(native)==BASE
    verify()
    previous={overlay.key(t)for t in changes(True)}
    def wire(m):
        row=m[0]
        def field(k):return re.search(r'\('+k+r' ([^)]+)\)',row)[1].strip('"')
        def xy(k):return tuple(map(float,field(k).split()))
        key=overlay.key((field('net'),field('layer'),float(field('width')),xy('start'),xy('end')))
        if key not in previous:return row
        previous.remove(key)
        return ''
    board=re.sub(r'\n\t\(segment\b[\s\S]*?\n\t\)',wire,native.read_text())
    assert not previous
    confirmed=[]
    def angle(m):
        s=m[0]
        if '(property "Reference" "D510"'not in s:return s
        assert s.count('(at 198.1 75.0 90)')==1
        s=s.replace('(at 198.1 75.0 90)','(at 198.4105 75.0 91.8)')
        s,n=re.subn(r'(\(at [\d\.]+ [\d\.]+ )90\)',r'\g<1>91.8)',s)
        assert n==7
        confirmed.append(n)
        return s
    board=re.sub(r'\n\t\(footprint "[\s\S]*?\n\t\)',angle,board)
    assert confirmed==[7]
    start=board.index('\n\t(segment')
    board=board[:start]+''.join(overlay.render(t)for t in changes(False))+board[start:]
    native.write_text(board)


def prepare(out):
    separate.apply(out)
    apply(out)
    shift(out)


def exact(pose,line,ground):
    origin=frame(*pose)
    anode=Point(origin(15.24,0))
    cathode=Polygon([origin(a,b)for a,b in [(-1.15,-1.15),(-1.15,1.15),(1.15,1.15),(1.15,-1.15)]])
    slot=LineString([(206.68,61.50126),(216.38,61.50126)])
    route=LineString(line)
    ret=LineString(ground)
    return dict(axis=pose,anode=[anode.x,anode.y],slot_mm=route.distance(slot)-.65-W/2,
        anode_mm=route.distance(anode)-1.15-W/2,cathode_mm=route.distance(cathode)-W/2,
        anode_to_ground_mm=ret.distance(anode)-1.15-.175,cathode_to_ground_mm=ret.distance(cathode)-.175,
        centered_mm=[offset(pose,q,11.5)for q in CANS],guide_mm=[offset(pose,q,11.5,5.4,2.9)for q in CANS],
        harness_plan_mm=77.05313-guards(pose,.045).bounds[3]-.25,
        length=route.length,track=line,ground_route=ground)


def screen():
    before=exact((198.1,75,90),path(),[(190.5,66.75),(211.25,66.75)])
    after=exact(ORIGIN,rotated_path(),ground_route())
    for k in ['anode_mm','slot_mm','cathode_mm','anode_to_ground_mm','cathode_to_ground_mm']:
        assert after[k]+1e-6>=before[k],(k,before[k],after[k])
    assert min(after['centered_mm'])>=min(before['centered_mm'])and min(after['guide_mm'])>=min(before['guide_mm'])and after['harness_plan_mm']>0
    return dict(fixed=before,tilt=after)
