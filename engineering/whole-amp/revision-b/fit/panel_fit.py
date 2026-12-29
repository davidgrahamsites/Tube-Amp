"""Flat opening, swept knobs and three insulated lug envelopes per control.

This is a clearance comparison. Coordinates are local to the measured opening.
The rear view is a projection through the face. No chassis or drill datum is set.
"""
from itertools import combinations,product
from hashlib import sha256
from math import dist,sin,cos,radians,hypot
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
E=HERE.parent/'evidence'
CASE=HERE.parents[1]/'mechanical'/'fit-register.json'
ENDS=E/'panel-ends.json'
def load(p):return json.loads(p.read_text())
P=load(CASE)['control_panel_study']
W,H=P['screen_frame_mm']
EAR=P['reserved_end_bands_mm']
KNOB,CASE_R=P['knob_swept_diameter_mm']/2,P['pot_body_diameter_mm']/2
LUG=P['pot_lug_reach_from_shaft_mm']
ORIGINAL={p['reference']:p['xy_mm'] for p in P['controls']}


def point_line(p,a,b):
    u,v=b[0]-a[0],b[1]-a[1]
    d=u*u+v*v
    t=min(1,max(0,((p[0]-a[0])*u+(p[1]-a[1])*v)/d)) if d else 0
    return dist(p,(a[0]+t*u,a[1]+t*v))


def line_line(a,b,c,d):
    def cross(p,q,r):
        return (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
    if cross(a,b,c)*cross(a,b,d)<0 and cross(c,d,a)*cross(c,d,b)<0:return 0
    return min(point_line(a,c,d),point_line(b,c,d),point_line(c,a,b),point_line(d,a,b))


def location(step,row_gap):
    if not step:return dict(ORIGINAL)
    keys=sorted(ORIGINAL,key=lambda k:ORIGINAL[k][0])
    return {k:[W/2+(i-4.5)*step,H/2+(row_gap/2 if i%2 else -row_gap/2)]
            for i,k in enumerate(keys)}


def check(step,gap,angle,extra=0,width=4,error=.5,rotation=2,knob_diameter=26):
    pos=location(step,gap)
    radius=knob_diameter/2
    reach=LUG+extra
    # Overbound motion of a tip when the panel mounting angle changes.
    swing=2*reach*sin(radians(rotation/2))
    tube=width/2+swing
    pairs=[]
    xy=[]
    sticks=[]
    for k,(x,y) in pos.items():
        for lug,shift in [(1,30),(2,0),(3,-30)]:
            tilt=angle if y>H/2 else -angle
            # Turn the shaft-side, lugs-down view to put the center lug on the right.
            r=radians(tilt+shift)
            start=[x+CASE_R*cos(r),y+CASE_R*sin(r)]
            end=[x+reach*cos(r),y+reach*sin(r)]
            sticks.append((k,lug,start,end))
        xy.append((min(x,W-x,y,H-y)-radius-error,k))
    for a,b in combinations(pos,2):
        pairs.append((dist(pos[a],pos[b])-2*radius-2*error,a,b))
    rim=min((min(q[0],q[1],W-q[0],H-q[1])-tube-error,k,i)
            for k,i,a,b in sticks for q in (a,b))
    other=min((point_line(p,a,b)-tube-CASE_R-2*error,k,i,op)
              for k,i,a,b in sticks for op,p in pos.items() if op!=k)
    separate=min((line_line(a,b,c,d)-2*tube-2*error,k,i,h,j)
        for (k,i,a,b),(h,j,c,d) in combinations(sticks,2) if k!=h)
    own=min((line_line(a,b,c,d)-width,k,i,j)
        for (k,i,a,b),(h,j,c,d) in combinations(sticks,2) if k==h)
    edge=min(x[0] for x in xy)
    band=min(min(x,W-x)-EAR-radius-error for x,y in pos.values())
    criteria={'knob_gap':min(pairs)[0],'knob_edge':edge,'end_band':band,'lug_to_rim':rim[0],
              'lug_to_body':other[0],'lug_to_lug':separate[0],'same_pot':own[0]}
    return dict(parameters=dict(step=step,gap=gap,angle=angle,extra=extra,width=width,
            error=error,rotation=rotation,knob_diameter=knob_diameter),limits_mm=criteria,
            nearest_knobs=min(pairs),nearest_edge=min(xy),limiting_lug=rim,near_body=other,
            near_other=separate,own=own,smallest_mm=min(criteria.values()),
            pos=pos,segments=sticks,rotation_loss_mm=swing)


def run():
    assert (W,H,EAR,KNOB,CASE_R,LUG)==(307,53,31,13,12,18.8)
    rows=load(ENDS)['contacts']
    assert {a['control'] for a in rows}==set(ORIGINAL)
    details={q['control']:dict(label=q['function'],part=q['part']) for q in rows}
    assert details['RV602']['part'].endswith('B10K-3LA')
    compare={}
    for name,step,gap,angle in [('original',0,22,0),('wide',24,22,0),('tilted',24,22,6),
                                ('candidate',23.5,22,6)]:
        for ext in (0,6):
            for stressed in (False,True):
                v=check(step,gap,angle,extra=ext,error=.5 if stressed else 0,rotation=2 if stressed else 0)
                compare[f'{name}-{ext}-{int(stressed)}']=v
    best={}
    for extra,width in product((0,3,6),(3,4,5)):
        grid=[]
        for step,gap,angle in product((21,22,23,23.5,24),(20,21,22,23),range(0,15)):
            v=check(step,gap,angle,extra,width)
            grid.append(v)
        v=max(grid,key=lambda g:(g['smallest_mm'],g['limits_mm']['knob_gap']))
        best[f'{extra}-{width}']=dict(best=v,passed=sum(z['smallest_mm']>0 for z in grid),checked=len(grid))
        print(extra,width,v['parameters']['step'],v['parameters']['gap'],v['parameters']['angle'],v['smallest_mm'],best[f'{extra}-{width}']['passed'],flush=True)
    result=dict(hardware_verified=False,drill_release=False,origin='Shaft side, upper left of conservative 307 x 53 opening. Clockwise in the projection is positive. The metal boundary is unknown. No drilling or cutting coordinates.',
        units='mm and degrees',part_info=details,angle_model='Assume each outer contact at 30 degrees either side. Represent insulated solder joints as capsules. Treat a straight extension as radial. Verify actual insulated width, depth, and direction. Use physical clockwise end 3.',
        sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (CASE,ENDS,Path(__file__))},
        comparisons=compare,grid=best)
    (E/'panel-fit.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    for k in ['original-0-0','original-6-0','original-0-1','wide-0-1','candidate-0-1','tilted-0-1','tilted-6-1']:
        print(k,[round(v,4) for v in compare[k]['limits_mm'].values()])


if __name__=='__main__':run()
