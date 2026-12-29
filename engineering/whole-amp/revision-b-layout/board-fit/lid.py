"""Evaluate the screw-side offset and access across the entire unchanged Main assembly."""
from collections import defaultdict
from itertools import combinations
from math import hypot
from shapely.geometry import box
from shapely.affinity import translate
import native as n
import orient as a


R=n.W/'revision-b'
HARNESS=R/'evidence/wire-map.json'
MICRO=n.W/'harness-integration/mating-geometry.json'
SOCKET=n.D/'section.json'
BASE=n.D/'review.json'


def pads(path):
    b=n.load_board(path)
    out=defaultdict(dict)
    locators={}
    for pin in b.pads():
        if not pin.ref.startswith('J'):continue
        if pin.kind=='thru_hole':out[pin.ref][pin.number]=(pin.x,pin.y)
        if pin.kind=='np_thru_hole' and pin.drill==3.:locators[pin.ref]=(pin.x,pin.y)
    return out,locators


def inputs():
    old=n.read(BASE)
    defs=n.read(SOCKET)
    checks=n.read(n.NATIVE)
    alt=n.read(n.ENTRY)
    assert alt['replay'] and not alt['release'] and alt['parent']==n.sha(n.NATIVE)
    main=n.board(checks,'main')
    rv=n.board(alt,'reverb',n.PROPOSAL)
    power=n.board(checks,'power')
    assert old['native']['proposed']['hash']==rv['hash']
    assert old['native']['power']['hash']==power['hash']
    assert old['native']['main']['hash']==main['hash']
    pins,loc=pads(next((n.P/'main').glob('*.kicad_pcb')))
    return dict(base=old,defs=defs,main=main,reverb=rv,power=power,pins=pins,loc=loc,
                cfg=n.read(n.TRIAL),shell=n.read(n.SHELL),micro=n.read(MICRO))


def physical(pins,row,small=3.7,extra=0.):
    # The lipped header side reaches +4.8. The opposite wall reaches 3.8.
    (x,y),(u,v)=pins['1'],pins['2']
    assert abs(hypot(x-u,y-v)-7.62)<1.e-5
    assert (abs(u-x)<1.e-6)^(abs(v-y)<1.e-6)
    du,dv=(v-y)/7.62,(x-u)/7.62
    c,d,e,f=row['body']
    span=max(du*(i-x)+dv*(j-y)for i in (c,e)for j in (d,f))
    assert abs(span-4.8)<1.e-5,(span,row)
    low=small+extra
    high=15-small+extra
    points=[(i+du*a+dv*b,j+dv*a-du*b)for i,j in pins.values()
               for a in (-low,high)for b in (-2.81,2.81)]
    xs,ys=zip(*points)
    return [round(du),round(dv)],box(min(xs),min(ys),max(xs),max(ys))


def summary(case):
    cfg=case['cfg']
    defs=case['defs']
    off=defs['short_side']
    s=case['shell'];g=a.PK['gmstb']
    main=case['main'];pins=case['pins']
    delta=cfg['main'][:2]
    roof=s['outer_xyz'][2]-s['wall']
    space=roof-cfg['main'][2]
    stack=g['header_depth']+g['plug_axis']-defs['nose']
    moving=case['micro'];h= moving['header'];mate=moving['mate']
    assert h['part']=='430450402'and mate['part']=='430250400'
    assert h['peg_y_mm']==-4.32 and h['front_to_peg_nominal_mm']==4.6
    over=mate['right_angle_mated_length_mm']-h['front_to_rear_body_nominal_mm']
    parts=main['parts'];allgm={};mf={};xh={};shapes={}
    for ref,p in sorted(pins.items()):
        q=parts[ref]
        if 'Micro-Fit'in q['name']:
            u,v=case['loc'][ref]
            assert abs(v-p['1'][1]-h['peg_y_mm'])<1.e-6
            assert ('43045-0400'in q['name'] and v<=h['edge_to_peg_max_mm'])
            y=v+delta[1]-h['front_to_peg_nominal_mm']
            mf[ref]=dict(peg_to_pcb_edge=v,header_front_y=y,housing_end_y=y-over,
                inside_margin=y-over-s['wall'],roof=space-mate['right_angle_mated_height_mm'])
        elif 'XH_'in q['name']:
            xh[ref]=dict(installed=defs['XH'],wire_room=space-defs['XH'])
        else:
            assert ('GMSTBVA'in q['name']or 'G6_S'in q['name'] or 'G2_S'in q['name']),ref
            axis,r=physical(p,q,off)
            a0,b0=zip(*p.values())
            ri=translate(r,*delta)
            allgm[ref]=dict(screw=axis,x_y_pin_average=[sum(a0)/len(p)+delta[0],sum(b0)/len(p)+delta[1]],
                     size=len(p),xy_tray=ri.bounds,nearest_wall=min(ri.bounds[0],ri.bounds[1],
                     s['outer_xyz'][0]-ri.bounds[2],s['outer_xyz'][1]-ri.bounds[3])-s['wall'])
            shapes[ref]=ri
    assert len(pins)==len(allgm)+len(mf)+len(xh)==25
    overlaps={}
    for k,l in combinations(shapes,2):
        o=shapes[k].intersection(shapes[l])
        if o.area>1.e-6:overlaps[k+' / '+l]=dict(area=o.area,box=o.bounds)
    non_plug={k:translate(box(*r['yard']),*delta)for k,r in parts.items()if r['yard']and k not in shapes}
    for k,v in shapes.items():
        allgm[k]['projected_other_yards']=[j for j,p in sorted(non_plug.items())if p.intersection(v).area>1.e-6]
    wire=defs['trial_wire']
    trial=wire['bottom']
    cf=dict(header=g['header_depth'],length=g['plug_axis'],entry=g['header_depth']+g['plug_axis'],
        flush=stack,available=space,margin=space-stack,
        overlap_needed=g['header_depth']+g['plug_axis']-space,
        extra_overlap_1=space-(stack-1.),
        lid_outer_min_before_wire=cfg['main'][2]+stack+s['wall'],
        lid_outer_with_bend=cfg['main'][2]+stack+wire['straight']+wire['radius']+wire['diameter']/2+s['wall'],
        same_bend_on_XH=space-defs['XH']-wire['straight']-wire['radius']-wire['diameter']/2)
    rv=case['reverb']
    jobs={}
    for z in (7.70,trial):
        pose=a.Pose('corrected',1,1,1,z-6.,7.)
        view=a.shell_fit(pose,cfg,s)
        plugs=a.plugs(pose,case,cfg,s)
        contacts={}
        for k,original in plugs.items():
            p=rv['pins'][k]
            if k in ('JR1','JR5'):
                axis,r=physical(p,rv['parts'][k],off)
                assert axis==[0,1]
                mn=z+r.bounds[1]
                mx=z+r.bounds[3]
                b=cfg['reverb'][0]
                yr=cfg['reverb'][1]+pose.slide
                front=box(b+g['header_depth'],yr+r.bounds[0],b+stack,yr+r.bounds[2])
                c=rv['parts']['C601']['body']
                clearance=r.bounds[1]-(c[3]+.50)
                contacts[k]=dict(axis=axis,z=[mn,mx],above_main=mn-cfg['main'][2],to_roof=roof-mx,
                    min_B_with_bias=cfg['main'][2]-r.bounds[1]+defs['split_test'],
                    max_B_with_bias=roof-r.bounds[3]-defs['split_test'],
                    full_xy=front.bounds,entry_xy=original['xy'],nearest_main=original['main']['nearest_yard'],
                    to_C601_extended=clearance if k=='JR1'else None,
                    worst_mouth_neighbor=min((r.distance(box(*q['body'])),j)for j,q in rv['parts'].items()
                         if j!=k and q['body']),pin_y={j:yr+u for j,(u,v)in p.items()})
            else:
                gap=original['to_board_edge']
                stress=gap-wire['straight']-wire['radius']-wire['diameter']/2
                contacts[k]=dict(z=original['z'],floor=original['to_floor'],gap_to_deck=gap,
                   lower_native_yard_margin=rv['parts'][k]['yard'][1]+z-s['wall'],
                   bend_trial_margin=stress if k!='JR6'else None,
                   above_power=original['z'][0]-cfg['power'][2],
                   to_main_tails=cfg['main'][2]-cfg['thickness']-cfg['tail_below_board']-original['z'][1])
        jobs[str(z)]=dict(shell=view,plugs=contacts,post=a.posts(pose,case,cfg))
    return dict(gmstb=allgm,overlaps=overlaps,microfit=mf,xh=xh,stacks=cf,side=jobs)


def mirror(case):
    # Back-face mirror of the header only, about the original pin line.
    result={}
    for ref in ('JM901','JM036'):
        part=case['main']['parts'][ref]
        pins=case['pins'][ref]
        axis,f=physical(pins,part)
        x=pins['1'][0]
        a0,b0,a1,b1=f.bounds
        obj=box(2*x-a1,b0,2*x-a0,b1)
        hits=[k for k,r in case['power']['parts'].items()if r['yard']and obj.intersection(box(*r['yard'])).area>0.]
        result[ref]=dict(axis=[-q for q in axis],xy=translate(obj,*case['cfg']['main'][:2]).bounds,
                       power_projection=sorted(hits))
    return result

def body_hits(c,summary):
    main=c['main']['parts']
    result={}
    for ref,row in summary['gmstb'].items():
        if not row['projected_other_yards']:continue
        r={}
        for key in row['projected_other_yards']:
            actual=main[key]
            body=translate(box(*actual['body']),*c['cfg']['main'][:2])
            trial=c['defs']['height']
            label=key if key in trial else 'chip' if 'Resistor_SMD:'in actual['name']else 'axial'
            high=trial[label][0]
            assert label not in ('axial','chip')or key.startswith('R')
            def measure(sign):
                _,shape=physical(c['pins'][ref],main[ref],c['defs']['short_side']+sign)
                u,v,w,h=body.bounds
                x,y,X,Y=translate(shape,*c['cfg']['main'][:2]).bounds
                return [min(w,X)-max(u,x),min(h,Y)-max(v,y)]
            delta=c['defs']['split_test']
            r[key]=dict(x_y_overlap=measure(0.),shifted_split=[measure(-delta),measure(delta)],
                name=actual['name'],height_case=label,height=high,mouth_remaining=12.-high,body=body.bounds)
        result[ref]=r
    return result
