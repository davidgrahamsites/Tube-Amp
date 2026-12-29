"""Compute conditional insertion and motion limits. Report signed boxes separately."""
from collections import defaultdict
from shapely.geometry import box,Point
import orient as a
from horizontal import envelope


def placements(maps,cfg,frm,pose):
    board=maps['reverb']
    shell=a.shell_fit(pose,cfg,frm)
    assert shell['determinant']==1 and pose.u==pose.v==pose.normal==1
    face,y,z=shell['origin']
    offset=face-cfg['reverb'][0]
    assert offset==0
    plugs=a.plugs(pose,maps,cfg,frm)
    groups=defaultdict(list)
    for ref,q in board['parts'].items():
        if ref.startswith(('JR','H'))or ref=='NT630':continue
        label,h=a.height(ref)
        groups[label].append(ref)
    parts={k:dict(refs=sorted(rows),height=a.PK['height'][k][0],
                edge=shell['face_to_deck']-a.PK['height'][k][0])
                   for k,rows in sorted(groups.items())}
    dimensions={k:board['parts'][k]for k in ('JR1','JR5','C601','R612','JR6','H4')}
    r=board['parts']
    distances={ref:sorted((box(*r[ref]['yard']).distance(box(*q['yard'])),k)
               for k,q in r.items()if k!=ref and q['yard'])[:5]for ref in ('JR1','C601')}
    j1=plugs['JR1']
    c60=r['C601']['body']
    assert round(c60[3]-c60[1],5)==12 and round(c60[2]-c60[0],5)==5.5
    cap_nom=j1['z'][0]-z-c60[3]
    cap_max=cap_nom-0.5
    clearance=[]
    for key in ('JR1','JR5'):
        c=plugs[key]
        clearance.extend((c['to_top'],c['above_main']))
    m=plugs['JR6']
    pinrow_top=cfg['power'][2]
    above=m['z'][0]-pinrow_top
    pac_box=box(*maps['power']['parts']['R17']['body'])
    pac_top_trial=7.5+3.
    p=box(*m['xy'])
    from shapely.affinity import translate
    pac_tray=translate(pac_box,*cfg['power'][:2])
    wall=frm['wall']
    _,pocket,sinks=envelope(cfg,frm)
    xy=box(face-cfg['thickness'],y,face,y+100)
    post=cfg['power'][1]+maps['power']['mounts']['H1'][1]
    reach=cfg['reverb'][1]
    half=a.PK['molex']['trial_half_width']
    min_slide=post+3.45+half-(m['center'][1]-pose.slide)
    max_slide=cfg['main'][1]+maps['main']['mounts']['H4'][1]-3.45-100-reach
    aperture_low=max(cfg['main'][2]+z-plugs[k]['z'][0]for k in ('JR1','JR5'))
    aperture_high=min(z+plugs[k]['to_top']for k in ('JR1','JR5'))
    # Height for crossing the upper board only. This ignores installed offsets and wiring.
    limit=min(clearance)
    return dict(shell=shell,plugs=plugs,mounts=a.posts(pose,maps,cfg),heights=parts,
           critical_native=dimensions,nearest_yards=distances,
           front_boxes={k:q['body']for k,q in sorted(r.items())if q['body'] and not k.startswith(('H','JR'))},
           window=dict(min_slide=min_slide,max_slide_with_rear_tab=max_slide,
               board_above_inside_floor=z-wall,board_below_inside_roof=frm['outer_xyz'][2]-wall-z-72,
               min_bottom=aperture_low,max_bottom=aperture_high,projection_reserve=limit,
               reserve_at_0p5_error=limit-.5,
               cap_nominal=cap_nom,cap_length_limit=cap_max,
               cap_and_centered_plug_reserve=min(cap_max,limit),cap_and_plug_at_0p5_error=min(cap_max,limit)-.5,
               gmstb_tail=face-a.PK['gmstb']['solder_pin']-wall,
               jr6_to_power=above,jr6_to_r17_body_xy=p.distance(pac_tray),
               jr6_to_r17_top=above-pac_top_trial,jr6_to_main_tail=cfg['main'][2]-cfg['thickness']-cfg['tail_below_board']-m['z'][1],
               rear_to_pocket=xy.distance(pocket),sink=min(xy.distance(t)for t in sinks.values()),
               upper_applicable_main_clearance=frm['outer_xyz'][2]-wall-cfg['main'][2],
               overlap_needed_at_main=plugs['JR1']['reach']-(frm['outer_xyz'][2]-wall-cfg['main'][2])))


def alternatives(maps,cfg,frm):
    all_cases=a.compare(maps,cfg,frm)
    cases={}
    for name,q in all_cases.items():
        p=q['plugs']
        out={key:{k:p[key][k]for k in ('center','z','above_main','to_top','to_left_wall')}
             for key in ('JR1','JR5')}
        for key,rec in out.items():
            rec.update(power_z_overlap=p[key]['power']['overlap_z'],
              power_hit=p[key]['power']['bare_intersection'],main_hit=p[key]['main']['bare_intersection'])
        out['JR6']=dict(finite_H1=p['JR6']['power']['disk_H1'],
                          stroke_H1=p['JR6']['power']['full_X_to_H1'])
        out['transform']=q['shell']
        cases[name]=out
    return cases
