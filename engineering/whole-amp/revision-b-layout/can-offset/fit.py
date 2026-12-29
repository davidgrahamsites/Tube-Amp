"""Bound the nearest diode cases by rotated rectangles. All dimensions are in mm."""
from math import radians,sin,cos,hypot,sqrt
from shapely import box,Polygon,Point,LineString
from staging import HERE,L,digest,read,guard
from overlay import MOVES

ROOM=L/'can-room/evidence/room.json'


def frame(x,y,angle):
    co,si=cos(radians(angle)),sin(radians(angle))
    return lambda a,b:(x+co*a+si*b,y-si*a+co*b)


def shape(pose,length,width):
    xy=frame(*pose)
    return Polygon([xy(7.62+a*length/2,b*width/2)for a,b in [(-1,-1),(-1,1),(1,1),(1,-1)]])


def offset(pose,axis,r,l=5.2,d=2.7):
    x,y,angle=pose
    dx,dy=axis[0]-x,axis[1]-y
    co,si=cos(radians(angle)),sin(radians(angle))
    u=max(0,abs(dx*co-dy*si-7.62)-l/2)
    v=max(0,abs(dx*si+dy*co)-d/2)
    return hypot(u,v)-r


def guards(pose,allow):
    x=frame(*pose)
    # Enclose the rotated 18.6 x 4 courtyard plus the same plan allowance as the earlier check.
    points=[x(a,b)for a,b in [(-1.68,-2),(-1.68,2),(16.92,2),(16.92,-2)]]
    a,b,c,d=Polygon(points).bounds
    return box(a-allow,b-allow,c+allow,d+allow)


def rejected(c,sweep,allow,drift):
    axis=c['cans']['C29']['axis']
    r=c['radius']
    # At X=198.1, preserve 10 mm to the 8.40 mm HV_MID_B route ending at X=199.22.
    forward_limit=53.88-37.9-sqrt((10+4.2+1.15)**2-(199.22-198.1)**2)
    needed=axis[1]+2.6+sqrt((r+1)**2-(198.1-axis[0]-1.35)**2)-(69.12-7.62)
    available=sweep.bounds[1]-allow-drift-1.68-69.12
    ok=[round(i/100,2)for i in range(-700,701) if -forward_limit<=i/100<=available and
        offset((198.1,69.12+i/100,90),axis,r)>1]
    # Rounded right top corner of J1111.1, with fixed D511.1 lower left corner.
    corner=2.1*.119048
    left=171.25-1.15
    top=71-1.8
    right=158.915+1.05
    dy=top+corner-(68.07+1.15)
    slide=left-(right-corner)-sqrt((10+corner)**2-dy**2)
    return dict(D510_front_limit_mm=forward_limit,rear_strict_min_mm=needed,rear_limit_mm=available,
        sweep_mm=[-7,7,.01],tested=1401,retained_mm=ok,D511_left_limit_mm=slide,
        D511_left_needed_mm=1-c['cans']['C29']['body_gap']['D511'],straight_trial_mm=.625,
        straight_predicted_gap_mm=hypot(left-.625-(right-corner),dy)-corner)


def check():
    guard()
    c=read(ROOM)
    assert not c['release']and not c['hardware_verified']
    assert not any(p.name.endswith(('.lck','.lock'))for p in (L/'wide-review').rglob('*'))
    for rel,h in c['files'].items():
        if rel.endswith('.kicad_pcb')or rel.startswith(('fit/','can-parts/','can-room/limits','evidence/fit.')):
            assert digest(L/rel)==h,rel
    s=read(L/'can-room/limits.json')
    sources=read(L/'can-parts/sources.json')
    assert sources['diodes']['mpn']=='UF4007-E3/54'and sources['diodes']['body_OD_max_mm']==2.7
    assert s['diode_max_length_mm']==5.2 and c['radius']==11.5 and c['keep']==14.75
    allow=s['courtyard_box_allowance_mm']
    drift=s['placement_trial_each_mm']
    r=c['radius']
    sweep=box(*c['cable']['projection'])
    rows={}
    for diode,(old,pose)in MOVES.items():
        original=(*old,90)
        body=shape(pose,5.2,2.7)
        lead=LineString([frame(*pose)(x,0)for x in (0,15.24)])
        cort=guards(pose,allow)
        assert abs(lead.length-15.24)<1e-8
        gap={}
        for can,info in c['cans'].items():
            axis=info['axis']
            before=offset(original,axis,r)
            after=offset(pose,axis,r)
            assert abs(before-info['body_gap'][diode])<1e-8
            assert abs(after-(body.distance(Point(axis))-r))<1e-8
            assert after>1
            gap[can]=dict(original=before,centered=after,drift=after-2*drift,
                fab_guide=offset(pose,axis,r,5.4,2.9),lead_envelope=lead.distance(Point(axis))-r-.43)
        rows[diode]=dict(old_pose=original,pose=pose,body=list(body.exterior.coords),prior=list(shape(original,5.2,2.7).exterior.coords),
            pads=list(lead.coords),clearances=gap,guard=list(cort.bounds),lane_after_drift=cort.distance(sweep)-drift,
            header_gap=cort.distance(box(*c['boxes']['J1106'])))
    assert all(t['lane_after_drift']>0 for t in rows.values())
    return dict(source_hash=digest(ROOM),wall_radius=r,upper_radius=c['keep'],placement_each=drift,
        same_axis={r:info['axis']for r,info in c['cans'].items()},vent_to_tail=c['vertical']['vent_to_tail'],
        cable=c['cable']['projection'],under_cable=s['service_lane']['z_above_power_mm']-3-drift-c['band_start'],
        cable_to_tail=c['cable']['gap_to_tail'],low_height=c['band_start'],lead_radial_budget=(1.25-.86)/2,
        diode=rows,screen=rejected(c,sweep,allow,drift))
