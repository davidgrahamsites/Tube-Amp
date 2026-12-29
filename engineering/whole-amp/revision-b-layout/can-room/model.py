"""Compare physical walls and proposed reserves separately from ambient conductance."""
import math
from shapely import box,Point,Polygon
CANS=['C29','C30']


def center(part):
    a,b=[p['xy']for p in part['pads']]
    return tuple(round((v+w)/2,6)for v,w in zip(a,b))


def outlines(rows,pad):
    return {r:box(a-pad,b-pad,c+pad,e+pad)for r,t in rows.items()for a,b,c,e in [t['court']]}


def vertical(d):
    a=d['tray']
    mx=d['parts']['mxh']
    height=mx['nominal_length_mm']+mx['length_tol_mm']
    seat=a['power'][2]
    underside=a['main'][2]-a['thickness']
    tail=underside-a['tail_below_board']
    free=tail-seat
    assert abs(free-d['fit']['z']['bare_space_above_power_to_main_tails_mm'])<1e-8
    gap=free-height
    projection=mx['SN_projection_mm']+mx['projection_tol_mm']
    floor=seat-a['thickness']-a['tail_below_board']-d['fit']['z']['floor_to_power_tail_mm']
    return dict(seat=seat,main_bottom=underside,main_tail=tail,max_can=height,top_z=seat+height,
       vent_to_tail=gap,vent_to_board=underside-seat-height,over_maker=gap-d['parts']['vent']['min_clear_mm'],
       over_tray_rule=gap-a['required_vertical_trial'],library_40_to_tail=free-40,
       max_pin_below_board=projection-a['thickness'],floor_z=floor,floor_to_pin=seat-projection-floor,
       above_main=d['fit']['z']['above_main_mm'])


def heat(d):
    q=d['trials']
    g=q['groups']['shielded/0.5/102-drive-64']
    assert not q['release'] and not q['hardware_verified']
    assert d['sha256']['paired']==q['sources']['review-can-sides.json']
    assert q['labels']['102-drive-64']=='132 V Drive'
    model=g['model']
    assert d['port']['source']=='loss-drive-132-64.json' and d['port']['response']['land_matrix_K_W']==model['theta']
    assert model['G_W_K']==d['base']['surface_W_K'] and model['air_C']==70
    rows=g['checks']['rated_test_current']
    cases={}
    for name,entry in rows.items():
        f=q['paths'][name]
        assert f==d['paired']['paths'][name] and ('%.2f'%entry['max_C'])in d['heat']
        cases[name]=dict(scale=f,limiting=entry['limit_part'],maximum=entry['max_C'],
                         lead_K_W=entry['lead_K_W'],C29_share=entry['C29_fraction'],ESR_ohm=entry['esr_ohm'])
    G=model['G_W_K']
    tests=[v[1]for v in g['separate']]
    return dict(cases=cases,air=model['air_C'],reference=q['reference_C'],model_mW_K=1000*G,
                crossing_fraction=tests,equal_coupling_crossing=g['joint'][1],
                extra_mW_K_from_half=[1000*G*(x-.5)for x in tests])


def geometry(d):
    p,m,s=d['power'],d['main'],d['settings']
    pc,mc=[outlines(t,s['courtyard_box_allowance_mm'])for t in (p,m)]
    x0,y0=d['tray']['power'][:2]
    assert [x0,y0]==d['tray']['main'][:2] and d['parts']['mpn']=='600MXH56MEFCSN22X35'
    offsets={k:center(p[k])for k in CANS}
    spec=d['parts']['mxh']
    radius=(spec['nominal_OD_mm']+spec['OD_tol_mm'])/2
    drift=s['placement_trial_each_mm']
    keep=radius+s['clear_upper_band_mm']+drift
    small=d['parts']['bias']['OD_max_mm']/2
    bias=center(p['C28'])
    diode=d['parts']['diodes']['body_OD_max_mm']/2
    bodies={}
    for key in ['D510','D511']:
        x,y=center(p[key]);l=s['diode_max_length_mm']/2
        assert p[key]['value']=='UF4007' and len({a['xy'][0]for a in p[key]['pads']})==1
        bodies[key]=box(x-diode,y-l,x+diode,y+l)
    results={}
    walls=Polygon(d['fit']['tray']).boundary
    for ref,axis in offsets.items():
        other=CANS[1-CANS.index(ref)]
        origin=Point(axis)
        pads=p[ref]['pads']
        assert [a['net']for a in pads]==['B_RAW','GND'] and all(a['drill']==2 for a in pads)
        assert math.dist(pads[0]['xy'],pads[1]['xy'])==10. and 'height=40mm'in p[ref]['descr']
        cut=d['cuts'][axis]
        wide=d['vents']['openings'][ref]
        assert list(axis)==wide['xy'] and cut==wide['radius']==2
        gap={k:origin.distance(sh)-radius for k,sh in bodies.items()}
        gap.update({other:math.dist(axis,offsets[other])-2*radius,'C28':math.dist(axis,bias)-radius-small})
        bounds=sorted((origin.distance(sh)-radius,k)for k,sh in pc.items()if k not in CANS)
        intersect=[k for v,k in bounds if v+radius<keep+drift and k in ('D510','D511','C28')]
        pole=next((v,k)for v,k in bounds if k not in intersect)
        plug=next((v,k)for v,k in bounds if k.startswith('J'))
        opening=min((origin.distance(sh)-cut,k)for k,sh in mc.items())
        assert abs(opening[0]-wide['boxes'][0][0])<1e-5 and opening[1]==wide['boxes'][0][1]
        tails={k+'.'+a['number']:a['xy']for k,t in m.items()for a in t['pads']if a['drill']and math.dist(axis,a['xy'])<=radius}
        pos=(axis[0]+x0,axis[1]+y0)
        results[ref]=dict(axis=axis,tray_xy=pos,nearest_tray_wall=walls.distance(Point(pos))-radius,
            body_gap=gap,after_drift={k:v-2*drift for k,v in gap.items()},low_neighbors=intersect,
            upper_box=[pole[1],pole[0]],upper_spare=pole[0]-(keep-radius)-drift,
            closest_header=[plug[1],plug[0]],header_spare=plug[0]-(keep-radius)-drift,
            main_leads=tails,cut_radius=cut,nearest_top_box=[opening[1],opening[0]],
            remaining_box=opening[0]-s['main_cut_trial_mm'],copper_margin=wide['budgets']['0.5']['copper'],
            max_centered_exit_radius=cut-drift-s['main_cut_trial_mm'])
    # A trial cable runs across the rear of both cans. Check the entire rectangular sweep.
    lane=s['service_lane']
    a,b=lane['x_mm']
    rho=lane['diameter_mm']/2
    low=max(y for x,y in offsets.values())+keep
    high=min(pc[k].bounds[1]for k in ('R501','R544','R545','R502'))-drift
    cy=(low+high)/2
    extent=rho+drift
    sweep=box(a-extent,cy-extent,b+extent,cy+extent)
    nearest=min((sweep.distance(sh)-drift,k)for k,sh in pc.items()if k not in CANS)
    side=min(sweep.distance(Point(o))-keep for o in offsets.values())
    z=vertical(d)
    lane_data=dict(y=cy,limits=[low,high],x=[a,b],cable_diameter=2*rho,projection=list(sweep.bounds),
       gap_to_reserve=side,gap_to_boxes=nearest[0],max_trial_OD=high-low-2*drift,
       gap_to_tail=z['main_tail']-z['seat']-lane['z_above_power_mm']-extent)
    upper=s['lower_obstruction_limit_mm']
    return dict(cans=results,vertical=z,radius=radius,keep=keep,band_start=upper,
       pair_gap=math.dist(*offsets.values())-2*radius,upper_height_min=spec['nominal_length_mm']-spec['length_tol_mm']-upper,
       nominal_upper_cm2=math.pi*spec['nominal_OD_mm']*(spec['nominal_length_mm']-upper)/100,
       cable=lane_data,bias_center=bias,bias_radius=small,diodes={k:v.bounds for k,v in bodies.items()},
       boxes={k:sh.bounds for k,sh in pc.items()if sh.intersects(box(164,34,235,91))and k not in CANS},
       checked_boxes={'Power':len(pc),'Main':len(mc)},thermal=heat(d))
