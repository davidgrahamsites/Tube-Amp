"""Screen detachable supports at the actual board holes. All hardware remains unselected."""
from shapely.geometry import box,Point
from shapely.affinity import translate
from horizontal import envelope


RADIUS=3.45


def spacing(board,ref,shape,r=0.):
    yard=min((shape.distance(box(*q['yard']))-r,k)
        for k,q in board['parts'].items() if k!=ref and q['yard'])
    land=min((shape.distance(o)-d-r,name,net)for name,net,o,d in board['metal'])
    tracks={k:min((shape.distance(line)-r-half,net) for line,half,net in items)
            for k,items in board['traces'].items()}
    return dict(courtyard=yard,land_or_via=land,track_or_fill=tracks)


def study(maps,setup,frame,pose,rv):
    wall=frame['wall']
    w,d,_=frame['outer_xyz']
    t=setup['thickness']
    x,y,z=setup['main']
    r=RADIUS
    thickness=3.
    px,py,pz=setup['power']
    assert (px,py)==(x,y)
    _,pocket,sinks=envelope(setup,frame)
    rows={}
    for role,board in maps.items():
        rows[role]={}
        for ref,xy in sorted(board['mounts'].items()):
            local=Point(xy)
            row=spacing(board,ref,local,r)
            rows[role][ref]=row
            if role!='main': continue
            u,v=local.x+x,local.y+y
            # Reserve the complete tab width from the wall to the far edge of the support disk.
            if ref in ('H1','H2'):
                tab=box(u-r,wall,u+r,v+r)
                origin='front'
            elif ref=='H3':
                tab=box(u-r,v-r,w-wall,v+r)
                origin='right'
            else:
                assert ref=='H4'
                tab=box(u-r,v-r,u+r,d-wall)
                origin='rear'
            local_tab=translate(tab,-x,-y)
            row['tab']=dict(wall=origin,xy=tab.bounds,z=[z-t-thickness,z-t],
                main=spacing(board,ref,local_tab),sink=min(tab.distance(a)for a in sinks.values()),
                nearest_power_component=min((local_tab.distance(box(*q['yard'])),k)
                   for k,q in maps['power']['parts'].items()if q['yard'] and not k.startswith('H')),
                pocket=tab.distance(pocket),
                housing_xy={k:tab.distance(box(*q['xy']))for k,q in rv.items()},
                gap_y_to_rear_tab=tab.bounds[1]-(setup['reverb'][1]+pose.slide+100) if ref=='H4'else None)
    aperture=3.2
    shank=2.5
    head_d=6.
    offsets=(aperture-shank)/2
    return dict(hardware_radius=r,rows=rows,tab_thickness=thickness,
        power_post=pz-t-wall,side_post=setup['reverb'][0]-t-wall,
        main_tab_top=z-t,front_wall_reach=setup['main'][1]+maps['main']['mounts']['H1'][1]-wall,
        thread_trial=dict(shank=shank,bore=aperture,head_d=head_d,shank_free_radius=offsets,
           head_disk_residual=r-head_d/2-offsets,length=4.,engagement=4.-t,blind_room=thickness-(4.-t)))
