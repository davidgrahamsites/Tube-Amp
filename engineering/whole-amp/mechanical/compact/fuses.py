"""Fit SCHURTER FUL bodies, terminal allowances and wrench envelopes."""
from math import dist,cos,pi
from geometry import spans, inside


def rack(box,pair):
    size=spans(box)
    length=max(size)
    n=size.index(length)
    i,j=sorted([k for k in range(3) if k!=n],key=lambda k:-size[k])
    w,h=size[i],size[j]
    if pair:
        assert 50<=w<=51 and h==36
        # Stagger the centers in the cross section. The larger clearance is
        # between nuts. Check circumscribed circles, including tool clocking.
        marks=[[13.2,13.2],[w-13.2,h-13.2]]
    else:
        assert min(w,h)>=27
        marks=[[w/2,h/2]]
    r=11/cos(pi/6)
    err=.25
    gaps=[min(a,b,w-a,h-b)-r-err for a,b in marks]
    between=None
    if pair:
        between=dist(*marks)-2*(r+err)
        assert between>0,between
    parts=[]
    for a,b in marks:
        pt=list(box[:3])
        pt[i]+=a
        pt[j]+=b
        direction=[float(k==n) for k in range(3)]
        if not pair:
            pt[n]=box[n+3]
            direction[n]=-1.
        parts.append(dict(center=pt,axis=direction))
    assert min(gaps)>0 and length>=86
    return dict(parts=parts,wrench_flats=22,nut_radius=r,shell=min(gaps),between=between,
                placement=err,length=63.5,connection=length-63.5,tool_service_in_place=False)


def check(plan):
    return dict(line=rack(plan['boxes']['line'],True),supply=rack(plan['boxes']['branch'],False),
                current_qualified=False,installed_tool=False)
