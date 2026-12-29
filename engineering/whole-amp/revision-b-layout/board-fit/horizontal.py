"""Map the two horizontal boards to the tray, including each mount and both vents."""
from math import dist
from shapely.geometry import Point,Polygon,box
from shapely.affinity import translate
import native as n


def envelope(setup,shell):
    w,d,h=shell['outer_xyz']
    t=shell['wall']
    half=shell['rear_pocket_width']/2+t
    rear=d-shell['rear_step']-t
    recess=box(w/2-half,rear,w/2+half,d)
    inside=box(t,t,w-t,d-t).difference(recess)
    sy=setup['thermal_faces_y']
    sinks={k:box(x,sy,x+a,sy+b)for k,(x,_,a,b)in shell['sink_xywh'].items()}
    return inside,recess,sinks


def plane(rows,setup,frame):
    inside,pocket,sinks=envelope(setup,frame)
    out={}
    for k in ('power','main'):
        x,y,z=setup[k]
        b=translate(Polygon(rows[k]['outline']),x,y)
        assert inside.contains(b)
        posts={}
        for ref,(u,v)in sorted(rows[k]['mounts'].items()):
            center=Point(u+x,v+y)
            posts[ref]=dict(board_xy=(u,v),tray_xy=(x+u,y+v),edge=b.boundary.distance(center)-3.45,
              wall=inside.boundary.distance(center)-3.45,recess=pocket.distance(center)-3.45,
              sink=min(e.distance(center)-3.45 for e in sinks.values()))
        out[k]=dict(tray_outline=list(b.exterior.coords),area=b.area,edge=inside.boundary.distance(b),
              recess=b.distance(pocket),recess_overlap=pocket.intersection(b).area,
              sinks={key:s.distance(b)for key,s in sinks.items()},mounts=posts,board_z=z,
              thickness=setup['thickness'],footprints=rows[k]['footprints'])
    legacy=n.read(n.ROOM)
    for k,q in out.items():
        a=legacy['boards'][k]
        assert round(q['edge'],4)==a['wall_mm']
        assert round(q['recess'],4)==a['recess_mm']
        assert q['sinks']==a['sink_mm']
    return dict(outside=frame['outer_xyz'],wall=frame['wall'],inside=list(inside.exterior.coords),
        pocket=pocket.bounds,blocks={k:q.bounds for k,q in sinks.items()},
        sink_to_wall={k:q.distance(inside.boundary)for k,q in sinks.items()},
        old_h4=[dict(local=[u,v],tray=[u+setup['power'][0],v+setup['power'][1]])
                for u,v in n.former()],boards=out)


def columns(boards,maps):
    plate=Polygon(boards['main']['tray_outline'])
    top=boards['main']['mounts']
    bottom=boards['power']['mounts']
    rows={}
    for key,m in bottom.items():
        xy=m['tray_xy']
        center=Point(xy)
        nearest=min(top,key=lambda k:dist(xy,top[k]['tray_xy']))
        radial=dist(xy,top[nearest]['tray_xy'])
        to_edge=center.distance(plate.exterior)
        outside=-to_edge if plate.contains(center)else to_edge
        local=Point(m['board_xy'])
        assert boards['main']['tray_outline'][0]==boards['power']['tray_outline'][0]
        neighbor=min((local.distance(box(*q['yard']))-3.45,k)
                  for k,q in maps['main']['parts'].items()if not k.startswith('H')and q['yard'])
        rows[key]=dict(nearest=nearest,offset=radial,diameter_through_both=max(0,3.2-radial),
               distance_outside_profile=outside,room_to_projected_3mm_shank=outside-1.5,
               room_to_projected_6p9_disk=outside-3.45,
               post_to_main_yard=neighbor,axis_match=radial<1.e-7)
    return rows


def caps(maps,setup,frame):
    old=n.read(n.VENT)['stack']
    centers=maps['main']['circles']
    assert len(centers)==2
    result={}
    for ref,(xy,r)in zip(('C29','C30'),centers,strict=True):
        pinpair=maps['power']['pins'][ref]
        center=[sum(c)/2 for c in zip(*pinpair.values())]
        assert len(pinpair)==2
        assert r==2 and dist(center,xy)<1.e-6
        axis=[a+b for a,b in zip(center,setup['power'][:2])]
        support=min((dist(center,q)-old['diameter']/2-3.45,name+'.'+k)
             for name in ('main','power')for k,q in maps[name]['mounts'].items())
        result[ref]=dict(power=center,main=xy,axis=axis,r=r,
             registration_error=dist(center,xy),body_to_nearest_disk=support)
    z=setup['power'][2]
    gap=setup['main'][2]-setup['thickness']-setup['tail_below_board']-z
    fit=n.read(n.FILM)
    assert old['body']==37 and old['diameter']==23
    assert round(gap-old['body'],4)==old['headroom_to_tails']
    return dict(axes=result,body=old['body'],diameter=old['diameter'],height_to_tails=gap,
         clear_over_cans=gap-old['body'],clear_over_film=gap-fit['power_film_cap_max_height'],
         film_residual=gap-fit['power_film_cap_max_height']-setup['required_vertical_trial'],
         main_top_room=frame['outer_xyz'][2]-frame['wall']-setup['main'][2],
         power_tail_to_floor=z-setup['thickness']-setup['tail_below_board']-frame['wall'])
