"""Evaluate the support positions and fixed copper. Use drawing dimensions only."""
from math import dist
from collections import Counter
from dataclasses import replace
import re
from shapely.geometry import Point
from loopviz.io.kicad.sexpr import parse,child,children
import reader as src
from reader import reserve,v,p,PLAN

MAIN=src.L/'boards-review/main/Main_B.kicad_pcb'


def main_mounts():
    centers={}
    for item in re.findall(r'\n\t\(footprint .+?\n\t\)',MAIN.read_text(),re.S):
        if 'MountingHole:'not in item:continue
        block=parse(item)
        name=next(t[2]for t in children(block,'property')if t[1]=='Reference')
        x,y=map(float,child(block,'at')[1:3])
        centers[name]=(x,y)
    assert len(centers)==4
    return centers


def tray(front):
    _,setup,chassis,mechanical=map(src.load,src.INPUTS)
    x0,y0,z=setup['power']
    assert setup['main'][:2]==setup['power'][:2] and setup['thickness']==1.60
    tails=setup['tail_below_board']
    air=setup['required_vertical_trial']
    head=setup['main'][2]-setup['thickness']-tails-z
    lower=z-setup['thickness']-chassis['wall']
    film=mechanical['power_film_cap_max_height']
    holes=main_mounts()
    mounts={}
    for ref in ('H1','H4'):
        x,y=front[ref]['x'],front[ref]['y']
        near=min(holes,key=lambda k:dist((x,y),holes[k]))
        mounts[ref]=dict(board_xy=[x,y],tray_xy=[x+x0,y+y0],main_near=near,
                         main_plan_gap=dist((x,y),holes[near]))
    return dict(mounts=mounts,post_to_power_underside=lower,clear_to_power_tails=lower-tails,
        power_top=z,main_tail_z=z+head,body_budget=head-air,film=film,
        remaining_above_film=head-air-film,
        H4_post_shift=mounts['H4']['board_xy'][1]-v.TRIAL.h4_y,
        hypothetical_3mm_shank_center_play=(3.2-3.)/2)


def choices(data):
    _,_,parts,front=data
    copper=v.pads(parts)
    r=front['H4']['yard'][1]
    a,b=front['R523']['yard']
    result=[]
    for y in (71.90,72.20,72.38):
        center=Point(3.70,y)
        def gap(pin):
            q=copper[pin]
            return center.distance(q.core)-r-q.radius
        result.append(dict(y=y,disk_to_plate=gap('R552.2'),disk_to_ground=gap('R523.2'),
                  to_yard=center.distance(a)-b-r,edge_mm=center.x-r,
                  to_slot=min(center.distance(s)-r-PLAN.width/2 for s in v.slots(PLAN))))
    return result


def sweep(classes,parts):
    counts=Counter(q.where for q in parts if q.kind=='pad')
    parts=[replace(q,where=q.where+f' ({q.key[2]:g},{q.key[3]:g})')
           if q.kind=='pad'and counts[q.where]>1 else q for q in parts]
    fixed=reserve.pair_inventory(classes,parts,PLAN,details=True)
    rows=[]
    for loss in (0.,.1,.15,.16,.17,.20):
        pairs=reserve.pair_inventory(classes,parts,PLAN,contract=loss,combined=loss,details=True)
        assert len(fixed)==len(pairs)
        faces=[q for q in pairs if q['surface_mm'] is not None]
        cut=[q for q in faces if q['cross_x_mm'] is not None]
        gnd=[q for q in faces if q['surface_mm']==5.5 and 'GND 'in q['first']+q['second']]
        rows.append(dict(loss=loss,direct=pairs[0]['gap_mm'],
              surface_to_ground=min(q['path_bound_mm']for q in gnd),
              slot_low=min(q['path_bound_mm']for q in cut),cut_pairs=len(cut),
              direct_fail=sum(q['spare_mm']<0 for q in pairs),
              surface_fail=sum(q['path_bound_mm']<q['surface_mm']for q in faces),
              min_width_if_both_walls_change=PLAN.width-2*loss))
        if loss in (.10,.15):
            ix={(q['first'],q['second'],q['common_layers']):q for q in pairs}
            assert len(ix)==len(pairs)
            for q in fixed:
                linked=ix[(q['first'],q['second'],q['common_layers'])]
                for key in ('gap_mm','path_bound_mm'):
                    q[key+'_loss_'+str(int(100*loss))]=linked[key]
    return rows,fixed


def nearby(fixed):
    # Direct distance minima named by the two narrow control points and the heater route.
    jobs={'feed_R17':('B_EARLY 14.385,58–13.4,62.85','R17.1'),
       'feed_C12':('B_EARLY 14.385,58–13.4,62.85','C12.2'),
       'near_HREF_GND':('HREF 37.5,67.68–40.1,65.08','C12.2'),
       'near_HREF_R551':('HREF 37.5,67.68–40.1,65.08','R551.1'),
       'near_HREF_R521':('37.5,73.3','R521.1'),
       'far_HREF_R533':('82.675,70.25','R533.1'),
       'feed_R551_to_C12':('R551.2','C12.2'),'row_R551_to_R522':('R551.2','R522.1')}
    values={}
    for key,tokens in jobs.items():
        match=lambda t:all(u in t['first']+' '+t['second']for u in tokens)
        row=min(filter(match,fixed),key=lambda r:r['gap_mm'])
        values[key]=row['gap_mm']
    return values


def projections(old,new):
    assert old[0].stackup==new[0].stackup
    panels=[src.overlap.faces(q[0],q[2])for q in (old,new)]
    changes=src.overlap.changes(*panels)
    direct=[]
    for side in panels:
        rows=side['pairs']
        crossing,=[q for q in rows if q['top']=='B_PRE'and q['base']=='HREF'
                   and q['upper']=='In2.Cu'and q['lower']=='In5.Cu']
        common=sum(q['visible_mm2']for q in rows if {q['top'],q['base']}=={'B_EARLY','B_PRE'})
        direct.append(dict(plate_heater=crossing,plate_earlier=common,
            pairs=len(rows),error=side['view_error_mm2']))
    return dict(previous=direct[0],final=direct[1],changes=changes)
