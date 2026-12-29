"""Build bounded driver sections. A basket profile is a fit gauge, not a manufacturing tolerance."""
from math import cos, sin, radians, hypot, sqrt
from geometry import driver, grow, flat_clearance


def steps(spec, rear=None):
    y=spec['rim_rear'] if rear is None else rear
    rings=[[spec.get('rim_radius',129.5),y-spec.get('flange_mm',7),y]]
    for r,end in spec['rear_profile']:
        rings.append([r,rings[-1][-1],y+end])
    return rings


def radial(axis,r,angle):
    a=radians(angle)
    return [axis[0]+r*sin(a),axis[1]+r*cos(a)]


def fixings(spec):
    # Cover the two bolt patterns and an unverified fastener diameter and rear projection.
    outer=147
    projected=210/sqrt(2)
    circle=(outer+projected)/2
    bolts={}
    for i in range(4):
        bolts[f'Cabinet {i+1}']=(radial(spec['axis'],circle,45+i*90),[11,2,16])
    for i in range(8):
        bolts[f'Driver {i+1}']=(radial(spec['axis'],spec.get('bolt_radius',122.5),spec['mount_offset_deg']+i*45),
                                 [spec.get('driver_nut_radius',6.5),spec['rim_rear'],spec['rim_rear']+9])
    return bolts


def terminals(spec,i):
    # Bound both tabs and the start of the lead. Keep the lead inside this width.
    space=spec.get('terminals',dict(radii=[60,102],half_width=19,depth=[30,69]))
    h=space['half_width']
    corners=[radial(spec['axis'],r,spec['mount_offset_deg']+45*i) for r in space['radii']]
    a=radians(spec['mount_offset_deg']+45*i)
    points=[(x+w*cos(a),z-w*sin(a)) for x,z in corners for w in (-h,h)]
    x,z=zip(*points)
    return [min(x),spec['rim_rear']+space['depth'][0],min(z),max(x),spec['rim_rear']+space['depth'][1],max(z)]


def adapter(spec,measure):
    """Separate absolute movement of the assembly from relative registration."""
    measured=measure['C1_opposite_hole_centres_mm']
    assert measured==measure['C2_opposite_hole_centres_mm']==294
    edge=measure['speaker_top_adjacent_centres_mm']
    assert edge==measure['speaker_bottom_adjacent_centres_mm']==measure['speaker_right_vertical_centres_mm']==210
    assert measure['S1_aperture']['diameter_mm']==270
    patterns=[measured/2,edge/sqrt(2)]
    center=sum(patterns)/2
    residual=max(abs(center-x) for x in patterns)
    # Slot length 12, width 9 and maximum shank 6. Test a 0.75 mm radial error
    # plus a 0.25 mm machining error at the round ends, including diagonal error.
    slot_run=(12-9)/2
    allowed=(9-6)/2
    error=.75+.25
    slot_room=allowed-error-max(residual-slot_run,0)
    washer=9
    inner=min(patterns)-washer-135-error
    outer=160-max(patterns)-washer-error
    assert residual+error+washer<=11
    assert min(slot_room,inner,outer)>0
    # The speaker to ring allowance is tighter than the whole cabinet placement.
    radius=spec['bolt_radius']
    assert radius==98.45 and spec['rim_radius']==104.6
    def tangential(deg):
        return (5.5-4)/2-2*radius*sin(radians(deg/2))-.25
    assert tangential(.5)<0 and tangential(.2)>0
    return dict(patterns=patterns,center=center,nominal_mismatch=2*residual,
                square_error=4*residual,absolute_axis_box=3,
                plate=dict(bore_radius=89,seat_radius=116,collar_radius=118,
                           outer_radius=160,seat_face=0,step=2),
                case=dict(slot=[12,9],shank_max=6,washer_diameter=18,
                          slot_room=slot_room,bore_side=inner,outer_edge=outer,
                          fit_budget=error,shoulder_margin=135-118-error),
                driver=dict(stud=4,registration_budget=.25,slot_width=5.5,
                            clock_limit_deg=.2,slot_margin=tangential(.2),
                            slot_at_half_degree=tangential(.5),
                            inside_edge=radius-89-5.5-.25,
                            collar_gap=116-104.6-.25,
                            washer_edge=104.6-radius-5.5-.25),
                drill_authorized=False)


def evaluate(boxes, spec, tol=1, shift=3, rear=None, clock_motion=0):
    rim=spec['rim_rear'] if rear is None else rear
    sections=steps(spec,rim)
    fixture=fixings(dict(spec,rim_rear=rim))
    gaps={}
    for k,v in boxes.items():
        q=grow(v,tol)
        gaps[k+'/Driver']=flat_clearance(q,spec['axis'],sections,shift)[0]
        gaps[k+'/Flange']=driver(q,spec['axis'],[160,0,2],shift)
        for name,(axis,part) in fixture.items():
            gaps[k+'/'+name]=driver(q,axis,part,shift+(clock_motion if name.startswith('Driver ') else 0))
    return gaps


def terminal_gaps(boxes,spec,i):
    from geometry import gap
    a=terminals(spec,i)
    b=[n+(-3 if j<3 else 3) if j%3!=1 else n for j,n in enumerate(a)]
    return {k:gap(grow(q),b) for k,q in boxes.items()}
