"""Evaluate hand clearance against unchanged hardware records at different service stages."""
from hashlib import sha256
from itertools import product
import json
from math import hypot,isclose,sqrt,tan,radians,sin,cos
from pathlib import Path
import access_geometry as geo

R=Path(__file__).resolve().parents[1]
W=R.parent
E=R/'evidence'


def distance(axis,box):
    x,y=axis
    return hypot(max(box[0]-x,0,x-box[2]),max(box[1]-y,0,y-box[3]))


def ranked(board,axis,side):
    pts=[]
    for ref,ft in board['parts'].items():
        for layer,b in ft['drawing'].items():
            if layer[0]==side:
                pts.append((distance(axis,b),ref,layer[2:]))
        for land in ft['lands']:
            if side in land['sides']:
                pts.append((distance(axis,land['box']),ref,'pad'))
    pts.sort()
    def closest(tags):
        rec=next(((g,k,t) for g,k,t in pts if t in tags),None)
        if rec is None:return None
        g,k,t=rec
        return dict(mm=g,name=k,feature=t,footprint=board['parts'][k]['name'])
    return dict(Fab=closest({'Fab'}),courtyard=closest({'CrtYd'}),pad=closest({'pad'}),
          closest=closest({'Fab','CrtYd','pad'}),
          inside_chuck=sorted({r for d,r,f in pts if d<25.25}),
          inside_hex=sorted({r for d,r,f in pts if d<6.35/sqrt(3)+2}))


def access():
    fitdir=W/'mechanical'
    bench=json.loads((fitdir/'fit-register.json').read_text())
    t=bench['drill_tool_measurements']
    study=json.loads((fitdir/'tool-access-study.json').read_text())
    small=json.loads((fitdir/'precision-driver-candidate.json').read_text())
    old=json.loads((W/'design-review'/'evidence'/'fit.json').read_text())
    history=json.loads((W/'design-review'/'evidence'/'native.json').read_text())['inputs']
    wire=json.loads((E/'wire-map.json').read_text())['original_labels']
    radial=t['provisional_radial_allowance_mm']
    axial=study['axial_handling_allowance_mm_assumed']
    assert radial==axial==2 and t['bit_projection_beyond_chuck_mm']==28
    assert t['motor_body_width_mm']==51 and t['chuck_diameter_mm']==46.5 and t['bit_tip_to_tool_back_mm']==210
    assert t['chuck_axial_length_mm'] is None and t['motor_body_offset_from_axis_mm'] is None
    assert small['body_diameter_mm_published']==16.4 and small['exposed_bit_length_mm'] is None
    assert old['top_bound_mm']==42 and old['trial_projection_mm']==44
    radii={'chuck':23.25,'motor_width':25.5,'precision_body':8.2,'quarter_hex':6.35/sqrt(3),
           'neck':2.25,'manual_shaft':2.,'trial_head_6':3.,'trial_washer_7':3.5,'trial_washer_8':4.}
    structure=geo.run()
    named=set()
    result={}
    for title,b in structure.items():
        source='engineering/whole-amp/three-board-layout/boards/Renegade_'+title+'.kicad_pcb'
        assert history[source]==b['sha256']
        for ref in b['unknown']:
            f=b['parts'][ref]
            assert f['name']=='Renegade_Whole:WirePad_1.3mm' and len(f['lands'])==1
            named.add(ref)
        holes={}
        for name,axis in sorted(b['holes'].items()):
            front=ranked(b,axis,'F')
            back=ranked(b,axis,'B')
            holes[name]=dict(axis=axis,front=front,back=back)
            if title=='PowerControl':
                ref=old['holes'][name]
                assert list(axis)==ref['axis_mm']
                for k,box in old['case_xyxy_mm'].items():
                    f=b['parts'][k]
                    assert len(f['lands'])==4
                    assert all(isclose(x,y,abs_tol=1e-6) for x,y in zip(box,f['drawing']['F.Fab'],strict=True))
                    assert isclose(ref['distances_mm'][k],distance(axis,box))
                body=min(ref['distances_mm'].values())
                holes[name]['film']=dict(distance=body,margin={k:body-r-radial for k,r in radii.items()},
                    lower_chuck_at_28=body-23.25,maximum_round_diameter=2*(body-radial))
            for view in (front,back):
                nearest=view['closest']['mm']
                view['margin']={k:nearest-r-radial for k,r in radii.items()}
        result[title]=dict(sha256=b['sha256'],unknown=b['unknown'],parts=len(b['parts']),
              holes=holes,graphic_types=b['graphics'],full_circle_for_arcs=b['arc_bounds'])
    assert named==set(wire) and len(named)==62
    flat=[dict(board=b,location=k,**q) for b,w in result.items() for k,q in w['holes'].items()]
    assert len(flat)==14
    checks={side:{k:[q['board']+' '+q['location'] for q in flat if q[side]['margin'][k]<0] for k in radii}
            for side in ('front','back')}
    assert checks['front']['neck']==[]
    closest=min(q['front']['closest']['mm'] for q in flat)
    assert isclose(closest,4.575)
    # A test tilt and a lateral shift are added in the least favorable direction at the highest point.
    tests=[]
    for projection,head,uncertainty,angle,feature,neck in product((28,44,50,60,75),(0,2),(.0,.25,.5,1.),(0,.25,.5,1.,2.),('body','drawing'),(4.,4.5)):
        depth=42+axial+head
        space=5.575 if feature=='body' else closest
        theta=radians(angle)
        shoulder=9. if neck==4. and projection==60 else 23.25
        reach=projection*cos(theta)-shoulder*sin(theta)
        need=radial+neck/(2*cos(theta))+uncertainty+(42+head)*tan(theta)
        previous_margin=space-(radial+neck/2+uncertainty+(42+head)*tan(theta))
        tests.append(dict(reach=projection,neck_diameter=neck,head_engagement=head,offset=uncertainty,tilt_deg=angle,bound=feature,
                         shoulder_radius=shoulder,radial_margin=space-need,axial_margin=reach-depth,
                         former_straight_approximation=projection>=depth and previous_margin>=0,passes=reach>=depth and space>=need))
    assert len(tests)==800
    for trial in tests:
        if trial['bound']=='drawing' and trial['tilt_deg']==.25 and trial['offset']==.25 and trial['reach']==60:
            assert trial['passes']==(trial['neck_diameter']==4)
        if trial['reach']==44 and trial['tilt_deg']>0:
            assert trial['axial_margin']<0
    changed=sum(q['passes']!=q['former_straight_approximation'] for q in tests)
    assert changed>0 and all(not q['passes'] or q['former_straight_approximation'] for q in tests)
    assert changed==26 and sum(q['passes'] for q in tests)==247
    assert sum(q['passes'] and q['bound']=='drawing' for q in tests)==59
    print('tilt boundary corrections',changed,sum(q['passes'] for q in tests))
    gap=(bench['cabinet']['user_measurements']['A_rear_clear_width_mm']-440)/2
    assert gap==13.5
    rails={k:dict(radius=r+radial,axis_span=gap-2*(r+radial),
        extra_after_edge_reserve=gap-(r+radial)-5) for k,r in radii.items()}
    # Different heights may put the cover edge or a cleat at a different position.
    setbacks=[dict(plane=y,edge=edge,required_reach=edge-y+2+2,standard_margin=28-(edge-y+2+2),
       long_margin=50-(edge-y+2+2)) for y,edge in product((118,133),(155,160))]
    summary=dict(hardware_verified=False,drill_release=False,layout_changed=False,
        scope='14 existing axes only. Reference board files unchanged. Native drawing centers, full pad boxes and artwork, no contact heights except the four large film capacitors. H5 on PowerControl gives the neck limit. The existing wire pads have no approved connection.',
        unknowns='New headers, retainer hardware, mating leads, clamps, angle, shaft shoulders, tool-body offset, tray rails, grounded hardware and actual tolerances.',
        nominal_radius_mm=radii,allowance_mm=radial,axial_mm=axial,nearest_front=closest,
        body_tip_to_rear_minus_projection=210-28,original=old['board_sha256'],
        variant=small['model'],accepted_setback=None,boards=result,not_enough=checks,
        film_tilt=tests,changed_by_tilt_correction=changed,rails=rails,setbacks=setbacks,side_channel=gap,
        wire_map_sha256=sha256((E/'wire-map.json').read_bytes()).hexdigest())
    (E/'service.json').write_text(json.dumps(summary,allow_nan=False,indent=1)+'\n')
    print('14 holes',len(tests),'tilt and reach tests',checks['front']['quarter_hex'],checks['front']['trial_head_6'])
    return summary


if __name__=='__main__':access()
