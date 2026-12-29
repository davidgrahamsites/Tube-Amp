"""Measure the upright board in a consistent component-side frame. No CAD export."""
from dataclasses import dataclass
from shapely.geometry import Point,box
from shapely.affinity import translate
import native as n

PK=n.read(n.D/'inputs.json')


@dataclass(frozen=True)
class Pose:
    name:str
    u:int
    v:int
    normal:int
    lift:float=0.
    slide:float=0.


TRIALS=(Pose('reflected',1,-1,1),Pose('outward',1,-1,-1),
        Pose('reverse',-1,-1,1),Pose('forward',1,1,1),
        Pose('raised',1,1,1,2.45),Pose('shift5',1,1,1,2.45,5),
        Pose('shift7',1,1,1,2.45,7))


PREFERRED=Pose('center7',1,1,1,1.70,7)

def height(ref):
    h=PK['height']
    if ref in h:key=ref
    elif ref in ('C610','C611','C612','C613','C614','C615'):key='C604'
    elif ref=='C617':key='C616'
    elif ref.startswith('RV'):key='trim_trial'
    elif ref in ('U10','U11','U12','U631'):key='socket_trial'
    else:key='other_trial'
    return key,h[key][0]


def interval(a,b):
    return min(a[1],b[1])-max(a[0],b[0])


def closest(rect,rows):
    result=sorted((rect.distance(box(*q['yard'])),name)for name,q in rows.items()if q['yard'])
    return list(result[0]),[k for val,k in result if val<1.e-8]


def geometry(pose,setup):
    x,y,z=setup['reverb']
    y+=pose.slide
    z+=pose.lift
    def point(u,v,a=0.):
        return x+pose.normal*a,y+(u if pose.u==1 else 100-u),z+(v if pose.v==1 else 72-v)
    return point


def shell_fit(pose,setup,frame):
    project=geometry(pose,setup)
    outer=frame['outer_xyz']
    wall=frame['wall']
    corners=[project(u,v,w)for u in (0,100)for v in (0,72)for w in (0,-setup['thickness'])]
    spans=[[min(q),max(q)]for q in zip(*corners)]
    return dict(spans=spans,origin=project(0,0),face_normal=[pose.normal,0,0],
        determinant=pose.u*pose.v*pose.normal,
        board_axis_u=[0,pose.u,0],board_axis_v=[0,0,pose.v],
        inner_gaps=[[a-wall,w-wall-b]for (a,b),w in zip(spans,outer)],
        face_to_deck=setup['main'][0]-project(0,0)[0],
        generic_tail_to_wall=project(0,0,-setup['thickness']-setup['tail_below_board'])[0]-wall)


def plugs(pose,maps,setup,frame):
    project=geometry(pose,setup)
    rv=maps['reverb']
    floor=frame['wall']
    roof=frame['outer_xyz'][2]-floor
    result={}
    for ref,pins in sorted(rv['pins'].items()):
        center=[sum(a)/len(a)for a in zip(*pins.values())]
        x,y,z=project(*center)
        if ref in ('JR1','JR5'):
            rec=PK['gmstb']
            index=int(ref=='JR5')
            assert str(rec['headers'][index])==rv['parts'][ref]['value']
            width=rec['body_width'][index]
            depth=rec['body_height']
            front=rec['header_depth']
            end=front+rec['plug_axis']
            condition='Plug at header entrance, centered on pins'
        elif ref=='JR6':
            rec=PK['molex']
            width,depth=2*rec['trial_half_width'],rec['housing_ref']
            front=rec['pin']-rec['board_tail']
            end=front+rec['wire_end']
            condition='Housing at pin tips. Transverse span uses local courtyard.'
        else:
            assert ref in ('JR2','JR3','JR7')
            front=0.
            end=PK['jst']['EH'if ref=='JR2'else 'PH']
            a,b,c,d=rv['parts'][ref]['yard']
            width=2*max(center[0]-a,c-center[0])
            depth=2*max(center[1]-b,d-center[1])
            condition='Mated height. Pin-centered box covers native courtyard. Lead exits excluded.'
        yz=box(center[0]-width/2,center[1]-depth/2,center[0]+width/2,center[1]+depth/2)
        x0,x1=sorted([project(*center,w)[0]for w in (front,end)])
        zspan=(z-depth/2,z+depth/2)
        rect=box(x0,y-width/2,x1,y+width/2)
        out=dict(center=[x,y,z],z=zspan,xy=rect.bounds,front=front,reach=end,condition=condition,
            to_floor=zspan[0]-floor,to_top=roof-zspan[1],above_main=zspan[0]-setup['main'][2],
            to_left_wall=x0-floor,to_board_edge=setup['power'][0]-x1,
            pins={k:project(*q)for k,q in pins.items()})
        for role in ('power','main'):
            u,v,w=setup[role]
            h1=Point(*maps[role]['mounts']['H1'])
            local=translate(rect,-u,-v)
            nearest,hits=closest(local,maps[role]['parts'])
            overlap_z=interval(zspan,(w-setup['thickness'],w))
            out[role]=dict(overlap_z=overlap_z,nearest_yard=nearest,box_hits=hits,
               disk_H1=local.distance(h1)-3.45,full_X_to_H1=max(0.,abs(h1.y+v-y)-width/2)-3.45,
               bare_intersection=overlap_z>0 and x1>u,
               area_R17_mm2=(local.intersection(box(*maps['power']['parts']['R17']['body'])).area
                             if role=='power' else None))
        out['neighbors']={}
        for name,part in rv['parts'].items():
            if name==ref or not part['body']:continue
            area=yz.intersection(box(*part['body'])).area
            if area>1.e-7:
                k,h=height(name)
                out['neighbors'][name]=dict(plan_area_mm2=area,body_height=h,
                       installed_height_source=k,air_to_entrance=front-h)
        result[ref]=out
    return result


def posts(pose,maps,setup):
    project=geometry(pose,setup)
    rv=maps['reverb']
    result={}
    for ref,(u,v)in sorted(rv['mounts'].items()):
        x,y,z=project(u,v)
        nearest=min((Point(u,v).distance(box(*p['yard']))-3.45,k)
                    for k,p in rv['parts'].items()if k!=ref and p['yard']is not None)
        decks={}
        for key in ('power','main'):
            x0,y0,z0=setup[key]
            decks[key]=dict(center_to_top=z-z0,
                     disk_overlaps_height=interval((z-3.45,z+3.45),(z0-setup['thickness'],z0))>0,
                     plan_control_Y=abs(y-(y0+maps[key]['mounts']['H1'][1]))-6.90)
        result[ref]=dict(local=[u,v],tray=[x,y,z],nearest=nearest,projected=decks)
    return result


def compare(maps,setup,frame):
    return {p.name:dict(shell=shell_fit(p,setup,frame),plugs=plugs(p,maps,setup,frame),
                 mounts=posts(p,maps,setup))for p in TRIALS}
