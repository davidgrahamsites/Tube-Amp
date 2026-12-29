"""Widen only the dedicated C30 bleeder feed in the disposable rotated layout."""
from bank import *
import tilt
from shapely import Point,LineString,Polygon
from fit import frame

ROTATED_INPUT='99dbde28236fe2c56e11f13793b0136a4a8cd7d527c0e882b7c65691681bbc0c'
SELECTED=.32
WIDTHS=(.4,.32)


def segments(neck):
    assert neck in WIDTHS
    p=tilt.rotated_path()
    x=202.625
    # Enter the shoulder at 45 degrees. Preserve both the local tangent and the cathode space.
    joint=(x,round(sum(p[7])-x,6))
    narrow=[*p[:3],*p[3:7],joint,(x,65.75)]
    if neck==.32:
        narrow.insert(3,(205.125,59.4))
        narrow.insert(-1,(x,65.25))
    for j,(a,b)in enumerate(zip(narrow,narrow[1:])):
        w=neck if neck==.32 and j>=3 and j<len(narrow)-2 else .4
        yield 'B_RAW','In3.Cu',w,a,b
    tail=[narrow[-1],(x,75.375),(200.,78.),(169.5,78.),(155.625,91.875),(155.625,100.)]
    for a,b in zip(tail,tail[1:]):yield 'B_RAW','In3.Cu',1.,a,b


def description(neck):
    xy=frame(*tilt.ORIGIN)
    anode=Point(tilt.ANCHOR)
    cathode=Polygon([xy(a,b)for a,b in [(-1.15,-1.15),(-1.15,1.15),(1.15,1.15),(1.15,-1.15)]])
    slot=LineString([(206.68,61.50126),(216.38,61.50126)])
    gaps={}
    widths={}
    rho=.01724*(1+.00393*(80-20))
    records=[]
    for _,_,w,a,b in segments(neck):
        line=LineString([a,b])
        widths[str(w)]=widths.get(str(w),0)+line.length
        checks=dict(anode_mm=line.distance(anode)-1.15-w/2,slot_mm=line.distance(slot)-.65-w/2,
            cathode_mm=line.distance(cathode)-w/2,C30_neg_mm=line.distance(Point(211.53,66.50126))-2-w/2,
            R501_2_mm=line.distance(Point(170.92,87))-.9-w/2)
        for name,d in checks.items():gaps[name]=min(gaps.get(name,1e9),d)
        records.append([w,a,b,line.length,checks])
    trial=rho*sum(v/float(w)for w,v in widths.items())/(.8*.030)
    nominal=rho*sum(v/float(w)for w,v in widths.items())/.035
    spare=min(gaps['anode_mm']-5.5,gaps['slot_mm']-1)
    return dict(widths_mm=widths,length_mm=sum(widths.values()),segments=records,gaps=gaps,after_010_mm=spare-.10,
        rho_ohm_mm2_per_m=rho,nominal_35_mohm=nominal,thin_mohm=trial,
        reference_feed_mohm=67.,thin_total_estimate_mohm=trial+67.,remaining_to_185_mohm=185-trial-67.)


def apply(out,neck=SELECTED):
    verify()
    native=out/PCB
    assert native.resolve().is_relative_to(CACHE)and digest(native)==ROTATED_INPUT
    old={overlay.key(s)for s in tilt.changes(False)if s[:3]==('B_RAW','In3.Cu',.4)}
    assert len(old)==12
    def change(m):
        row=m[0]
        def field(k):return re.search(r'\('+k+r' ([^)]+)\)',row)[1].strip('"')
        def xy(k):return tuple(map(float,field(k).split()))
        key=overlay.key((field('net'),field('layer'),float(field('width')),xy('start'),xy('end')))
        if key not in old:return row
        old.remove(key)
        return ''
    s=re.sub(r'\n\t\(segment\b[\s\S]*?\n\t\)',change,native.read_text())
    assert not old
    i=s.index('\n\t(segment')
    native.write_text(s[:i]+''.join(overlay.render(row)for row in segments(neck))+s[i:])


def prepare(out,neck=SELECTED):
    tilt.prepare(out)
    apply(out,neck)
