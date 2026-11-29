"""Check tray arithmetic, native connector direction and HV-pad projections against trial metal."""
import math
import json
import os
import re
from pathlib import Path
import pcbnew as k
from header_fit import header_fit, main_xh_fit
import main_selector

ROOT=Path(os.environ.get('RENEGADE_LAYOUT',Path(__file__).resolve().parents[1])).resolve()
plan=json.loads((ROOT/'chassis.json').read_text())
checks=json.loads((ROOT/'review/placement-checks.json').read_text())
w,d,h=plan['outer_xyz']
t=plan['wall']
step=plan['rear_step']
left=(w-plan['rear_pocket_width'])/2
right=w-left
origins=plan['horizontal_board_origins']
dims={n:v['size_mm'] for n,v in checks['boards'].items()}
r=plan['reverb']
files=ROOT/'boards'
b=k.LoadBoard(str(files/'Renegade_Reverb.kicad_pcb'))
f=next(f for f in b.GetFootprints() if f.GetReference()=='JR4')
pins={p.GetNumber():p.GetPosition() for p in f.Pads()}
assert abs((pins[''].x-pins['1'].x)/1e6-4.32)<.001
assert abs(pins['1'].x/1e6+9.5-dims['Reverb'][0])<.001
header_results=header_fit(plan,b,k.LoadBoard(str(files/'Renegade_Main.kicad_pcb')))
hv_clear={}
edge_pads={}
dry_wall=[]
raw_wall=[]
def wall_gap(box, ox, oy):
    x0,x1=ox+box.GetLeft()/1e6,ox+box.GetRight()/1e6
    y0,y1=oy+box.GetTop()/1e6,oy+box.GetBottom()/1e6
    dx=max(0,left-t-x1,x0-right-t)
    dy=max(0,d-t-step-y1)
    return min(x0-t,w-t-x1,y0-t,d-t-y1,(dx*dx+dy*dy)**.5)

def trace_clearance(track, x, y, radius):
    """Edge gap in mm between a round support and a finite straight copper trace."""
    a, b = track.GetStart(), track.GetEnd()
    ax, ay = a.x/1e6, a.y/1e6
    dx, dy = (b.x-a.x)/1e6, (b.y-a.y)/1e6
    squared = dx*dx + dy*dy
    position = min(1, max(0, ((x-ax)*dx+(y-ay)*dy)/squared)) if squared else 0
    return math.hypot(x-ax-position*dx, y-ay-position*dy)-radius-track.GetWidth()/2e6


def support_clearances(board, hv, dry, raw, spec):
    reserves=spec['centres']
    radius=spec['radius_mm']
    circles={(s.GetCenter().x/1e6,s.GetCenter().y/1e6,round(s.GetRadius()/1e6,3))
             for s in board.GetDrawings() if isinstance(s,k.PCB_SHAPE) and s.GetLayer()==k.Dwgs_User and s.GetShape()==k.SHAPE_T_CIRCLE}
    assert {(x,y,radius) for x,y in reserves}<=circles
    rows=[]
    for x,y in reserves:
        distances=[]
        def gap(box):
            dx=max(0,box.GetLeft()/1e6-x,x-box.GetRight()/1e6)
            dy=max(0,box.GetTop()/1e6-y,y-box.GetBottom()/1e6)
            return (dx*dx+dy*dy)**.5-radius
        shapes=[s for s in board.GetDrawings() if isinstance(s,k.PCB_SHAPE) and s.GetLayer() in (k.F_Cu,k.B_Cu)]
        for item in [*board.GetPads(),*board.GetTracks(),*shapes]:
            net=item.GetNetname()
            kind='HV' if net in hv else 'dry' if net in dry else 'raw' if net in raw else 'other'
            clearance = gap(item.GetBoundingBox())
            if type(item) is k.PCB_TRACK:
                clearance = trace_clearance(item, x, y, radius)
            distances.append((clearance,kind,net))
        nearest={kind:min((v,net) for v,k,net in distances if k==kind) for kind in ('HV','dry','raw','other') if kind!='raw' or raw}
        # A support stands under the board. Courtyards on both faces count.
        bodies=min((gap(f.GetCourtyard(layer).BBox()),f.GetReference()) for f in board.GetFootprints()
                   for layer in (k.F_CrtYd,k.B_CrtYd) if f.GetCourtyard(layer).OutlineCount())
        assert nearest['HV'][0]>=5.5 and nearest['dry'][0]>=2.5 and nearest['other'][0]>0 and bodies[0]>0,(nearest,bodies)
        assert not raw or nearest['raw'][0]>=raw_rule['creepage_mm'],nearest
        rows.append(dict(centre_xy_mm=[x,y],radius_mm=radius,nearest_copper_gap_mm=nearest,nearest_courtyard_gap_mm=bodies))
        if [x,y] == [114,116.35]:
            routes = [track for track in board.GetTracks()
                      if type(track) is k.PCB_TRACK and track.GetNetname() == 'SEL_SEND_CLEAN']
            if routes:
                actual = min(trace_clearance(track, x, y, radius) for track in routes)
                # Shift the support 1 mm toward the route in a fault calculation.
                shifted = min(trace_clearance(track, x, y-1, radius) for track in routes)
                assert actual > 0, actual
                rows[-1]['clean_send_trace_mm'] = dict(actual_gap=actual, support_1mm_forward_gap=shifted)
    return rows


for name,(ox,oy) in origins.items():
    prefix=files/('Renegade_'+name)
    rules=prefix.with_suffix('.kicad_dru').read_text()
    hv=set(re.findall(r"A.NetName == '([^']+)'", '\n'.join(line for line in rules.splitlines() if '(constraint clearance (min 5.5mm))' in line)))
    assert hv, name
    b=k.LoadBoard(str(prefix.with_suffix('.kicad_pcb')))
    # The CB-133 raw-node rule has the dry-rule distance. It is read by name and kept as its own class.
    dry=set(re.findall(r"A.NetName == '([^']+)'", '\n'.join(line for line in rules.splitlines()
            if '(constraint clearance (min 2.5mm))' in line and main_selector.RULE not in line)))
    if name=='Main':
        raw_rule=main_selector.rules(rules) if main_selector.present(b) else {}
        raw=set(main_selector.RAW) if raw_rule else set()
        xh_results=main_xh_fit(b)
        support_results=support_clearances(b,hv,dry,raw,plan['main_support_reserves'])
        for item in [*b.GetPads(), *b.GetTracks()]:
            if item.GetNetname() in raw:
                raw_wall.append((wall_gap(item.GetBoundingBox(),ox,oy),name,item.GetNetname()))
    for item in [*b.GetPads(), *b.GetTracks()]:
        if item.GetNetname() in dry:
            dry_wall.append((wall_gap(item.GetBoundingBox(),ox,oy),name,item.GetNetname()))
    near=[]
    edge_pads[name]=[]
    for pad in b.GetPads():
        box=pad.GetBoundingBox()
        x0,x1=ox+box.GetLeft()/1e6,ox+box.GetRight()/1e6
        y0,y1=oy+box.GetTop()/1e6,oy+box.GetBottom()/1e6
        edge_pads[name].append((pad.GetParentFootprint().GetReference(),pad.GetNumber(),
                                pad.GetNetname() in hv,(x0,y0,x1,y1)))
        if pad.GetNetname() not in hv:continue
        clearance=wall_gap(box,ox,oy)
        near.append((round(clearance,3),pad.GetParentFootprint().GetReference(),pad.GetNumber(),pad.GetNetname()))
    hv_clear[name]=min(near)
def hv_gap():
    candidates=[]
    for ar,ap,ah,(ax0,ay0,ax1,ay1) in edge_pads['Main']:
        for br,bp,bh,(bx0,by0,bx1,by1) in edge_pads['PowerControl']:
            if ah or bh:
                dx=max(0,ax0-bx1,bx0-ax1)
                dy=max(0,ay0-by1,by0-ay1)
                candidates.append(((dx*dx+dy*dy)**.5,ar,ap,br,bp))
    distance,*pair=min(candidates)
    return {'xy_mm':round(distance,3),'Main':pair[:2],'PowerControl':pair[2:]}


u4=plan['sink_xywh']['SK624']
shared=plan['sink_xywh']['SK426']
assert u4[0]+u4[2]<w-t and shared[0]>right+t
outline=plan['main_outline_xy']
main_x,main_y=origins['Main']
tab_x=max(x for x,y in outline if y==max(p[1] for p in outline))
over_pocket=[y for x,y in outline if main_x+x>=left-t]
res=dict(checkpoint=checks['checkpoint'], Main_front_edge_gap_mm=origins['Main'][1]-t,
         Main_recess_edge_gap_mm=d-t-step-main_y-max(over_pocket),
         Main_tab_to_rear_wall_mm=d-t-main_y-max(y for x,y in outline),
         Main_tab_to_pocket_side_mm=left-t-main_x-tab_x,
         Power_rear_edge_gap_mm=d-t-origins['PowerControl'][1]-dims['PowerControl'][1],
         horizontal_board_gap_mm=origins['PowerControl'][0]-origins['Main'][0]-dims['Main'][0],
         Reverb_solder_face_to_inner_wall_mm=r['face_x']-r['board_thickness']-t,
         JR4_mated_body_to_Main_edge_mm=origins['Main'][0]-r['face_x']-r['mated_height'],
         JR4_straight_restraint_to_inner_rear_wall_mm=d-t-r['front_y']-dims['Reverb'][0]-r['restraint_beyond_edge'],
         JR4_peg_direction='toward increasing tray depth',
         U4_fin_to_inner_rear_wall_mm=d-t-u4[1]-u4[3],
         U4_body_to_board_edge_mm=u4[1]-.075-4.572-origins['PowerControl'][1]-dims['PowerControl'][1],
         U4_sink_to_power_end_wall_mm=w-t-u4[0]-u4[2],
         gap_between_sink_bodies_mm=u4[0]-shared[0]-shared[2],
         sink_vertical_surplus_mm=h-2*t-plan['sink_height'],
         Main_support_construction_circles=support_results,
         Main_top_entry_XH=xh_results,
         GMSTB_approach=header_results,
         horizontal_HV_to_foreign_pad_box=hv_gap(),
         closest_dry_pad_or_track_box_to_vertical_wall_xy_mm=min(dry_wall),
         **(dict(closest_raw_channel_pad_or_track_box_to_vertical_wall_xy_mm=min(raw_wall),raw_channel_air_rule_mm=raw_rule['clearance_mm']) if raw_wall else {}),
         closest_HV_pad_box_to_vertical_wall_xy_mm=hv_clear)
assert all(v>0 for value,v in res.items() if isinstance(v,(int,float)))
assert res['horizontal_HV_to_foreign_pad_box']['xy_mm'] >= 5.5
assert min(dry_wall)[0] >= 2.5
assert not raw_wall or min(raw_wall)[0] >= raw_rule['clearance_mm']
assert all(row[0] >= 5.5 for row in hv_clear.values())
(ROOT/'review/tray-checks.json').write_text(json.dumps(res,indent=2)+'\n')
