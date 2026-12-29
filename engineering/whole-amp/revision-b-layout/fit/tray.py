"""Check bare board extents, rear pocket and metal in the dimensioned tray trial."""
from pathlib import Path
import sys
from shapely import Point,box,Polygon,LineString
from shapely.affinity import translate
from shapely.ops import unary_union

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'constraints'))
from domain import entry
from paths import W,E,OLD,dump,read,sha,pcb

TRAY=OLD/'chassis.json'
REGISTER=W/'mechanical/fit-register.json'
DESIGN=HERE/'trial.json'


def face(profile,xy):
    return translate(Polygon(profile),xoff=xy[0],yoff=xy[1])


def arrangement(config,plan):
    w,d,h=plan['outer_xyz']
    t=plan['wall']
    pocket=(w-plan['rear_pocket_width'])/2-t
    back=d-t-plan['rear_step']
    cut=box(pocket,back,w-pocket,d)
    tray=box(t,t,w-t,d-t).difference(cut)
    blocks={k:box(x,config['thermal_faces_y'],x+a,config['thermal_faces_y']+b)
            for k,(x,_,a,b) in plan['sink_xywh'].items()}
    hardware=unary_union([tray.boundary]+list(blocks.values()))
    return tray,cut,blocks,hardware


def facing(geometry,plan,config,blocks):
    out={}
    for sink,names in config['sink_assignment'].items():
        x0,y0,x1,y1=blocks[sink].bounds
        for ref in names:
            part=geometry['parts'][ref]
            u,v,_=config['power']
            a,b,c,d=part['box']
            assert part['origin'][2]==180
            row=max(y for _,_,x,y,*_ in part['pads'])
            left,right=a+u,c+u
            axis=part['pads'][3 if ref in ('U4','U6') else 1][2]+u
            assert x0<left<right<x1 and d+v<y0
            previous=read(E/'recess-trial.json')['tabs'][ref]
            previous_axis=previous[0]+config['initial_xy']['power'][0]+axis-u-(a+c)/2
            (old_sink,)=[k for k,(x,_,w,_) in plan['sink_xywh'].items() if x<=previous_axis<=x+w]
            out[ref]=dict(sink=sink,axis_mm=round(axis,4),previous_axis_mm=round(previous_axis,4),
                previous_sink=old_sink,
                hole_row_to_face_mm=round(y0-v-row,4),
                previous_row_to_face_mm=round(plan['sink_xywh'][old_sink][1]-config['initial_xy']['power'][1]
                                      -previous[1]-row+(b+d)/2,4),
                court_to_face_mm=round(y0-v-d,4),
                side_room_mm=round(min(left-x0,x1-right),4))
    return out


def objects(tag,geom):
    for ref,f in geom['parts'].items():
        for num,net,x,y,w,h,r,*_ in f['pads']:
            if net:
                # A bounding rectangle gives a conservative corner distance.
                yield net,ref+'.'+num,box(x-w/2,y-h/2,x+w/2,y+h/2),0.
    p=read(E/(tag+'-routing.json'))
    for i,(net,layer,x,y,u,v,w) in enumerate(p['tracks']):
        yield net,'trace '+str(i),LineString([(x,y),(u,v)]),w/2
    for i,(net,x,y,width,_) in enumerate(p['vias']):
        yield net,'via '+str(i),Point(x,y),width/2


def metal(tag,geom,config,bounds):
    classes=entry(tag)
    u,v,z=config[tag]
    by={}
    for net,label,g,r in objects(tag,geom):
        demand=classes[net]['air']
        if demand<2.5:continue
        clearance=translate(g,xoff=u,yoff=v).distance(bounds)-r
        prev=by.get(str(demand))
        if not prev or clearance<prev['nearest_mm']:
            by[str(demand)]=dict(item=label,net=net,nearest_mm=round(clearance,5),screen_mm=demand)
    return by


def vertical(config,frame):
    tray=frame['outer_xyz']
    tail=config['tail_below_board']
    t=frame['wall']
    reg=read(REGISTER)
    cap=reg['power_film_cap_max_height']
    power=config['power'][2]
    main=config['main'][2]
    board=config['thickness']
    rise=main-board-tail-power
    rev=config['reverb']
    top=tray[2]-config['top_reserve']
    w,h=map(max,zip(*read(E/'reverb-geometry.json')['outline']))
    mate=min(config['main'][0],config['power'][0])-rev[0]
    assert [w,h]==[100,72]
    return dict(floor_to_power_tail_mm=round(power-board-tail-t,4),max_film_mm=cap,
        bare_space_above_power_to_main_tails_mm=round(rise,4),above_film_mm=round(rise-cap,4),
        above_main_mm=round(top-main,4),above_12mm_header_mm=round(top-main-12,4),
        rear_restraint_end_mm=round(rev[1]+w+frame['reverb']['restraint_beyond_edge'],4),
        reverb_y_end_mm=round(rev[1]+w,4),reverb_z_max_mm=round(rev[2]+h,4),
        reverb_top_gap_mm=round(top-rev[2]-h,4),reverb_tail_to_wall_mm=round(rev[0]-board-tail-t,4),
        reverb_face_to_deck_mm=round(mate,4),assumed_clearance_mm=config['required_vertical_trial'],
        keep_free_above_power_mm=round(rise-config['required_vertical_trial'],4))


def run():
    s=read(DESIGN)
    plan=read(TRAY)
    tray,notch,blocks,limits=arrangement(s,plan)
    out=dict(inputs={p.name:sha(p) for p in (DESIGN,REGISTER,TRAY)},settings=s,
             tray=list(tray.exterior.coords),pocket=notch.bounds,sink_boxes={k:b.bounds for k,b in blocks.items()},
             z=vertical(s,plan),boards={},hardware_verified=False,clearance_certified=False,release=False)
    for tag in ('main','power'):
        g=read(E/(tag+'-geometry.json'))
        assert g['pcb_hash']==sha(pcb(tag))
        piece=face(g['outline'],s[tag])
        old=face(s['initial_profiles'][tag],s['initial_xy'][tag])
        hit=notch.intersection(old)
        assert hit.area>0 and tray.contains(piece) and piece.distance(limits)>0
        v=dict(pcb_hash=g['pcb_hash'],before_overlap_mm2=round(hit.area,3),
               before_overlap_depth_mm=round(hit.bounds[3]-hit.bounds[1],4),
               outline_area_mm2=round(piece.area,3),projected_overlap_mm2=piece.intersection(notch).area,
               wall_mm=round(piece.distance(tray.boundary),4),recess_mm=round(piece.distance(notch),4),
               sink_mm={k:round(piece.distance(b),4) for k,b in blocks.items()},
               projected_air=metal(tag,g,s,limits))
        if tag=='power':out['tabs']=facing(g,plan,s,blocks)
        out['boards'][tag]=v
        print(tag,v)
    out['sink_to_wall_mm']={k:round(tray.boundary.distance(b),4) for k,b in blocks.items()}
    assert all(tray.contains(b) for b in blocks.values())
    print('tab locations',out['tabs'])
    print('vertical allowances',out['z'])
    dump(E/'fit.json',out)


if __name__=='__main__':run()
