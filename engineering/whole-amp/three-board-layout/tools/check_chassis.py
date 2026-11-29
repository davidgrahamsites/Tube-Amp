"""Check tray arithmetic, native connector direction and HV-pad projections against trial metal."""
import json
import re
from pathlib import Path
import pcbnew as k

ROOT=Path(__file__).resolve().parents[1]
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
hv_clear={}
for name,(ox,oy) in origins.items():
    prefix=files/('Renegade_'+name)
    rules=prefix.with_suffix('.kicad_dru').read_text()
    hv=set(re.findall(r"A.NetName == '([^']+)'",rules))
    b=k.LoadBoard(str(prefix.with_suffix('.kicad_pcb')))
    near=[]
    for pad in b.GetPads():
        if pad.GetNetname() not in hv:continue
        box=pad.GetBoundingBox()
        x0,x1=ox+box.GetLeft()/1e6,ox+box.GetRight()/1e6
        y0,y1=oy+box.GetTop()/1e6,oy+box.GetBottom()/1e6
        dx=max(0,left-t-x1,x0-right-t)
        dy=max(0,d-t-step-y1)
        clearance=min(x0-t,w-t-x1,y0-t,d-t-y1,(dx*dx+dy*dy)**.5)
        near.append((round(clearance,3),pad.GetParentFootprint().GetReference(),pad.GetNumber(),pad.GetNetname()))
    hv_clear[name]=min(near)
u4=plan['sink_xywh']['SK624']
shared=plan['sink_xywh']['SK426']
assert u4[0]+u4[2]<w-t and shared[0]>right+t
res=dict(Main_front_edge_gap_mm=origins['Main'][1]-t,
         Main_recess_edge_gap_mm=d-t-step-origins['Main'][1]-dims['Main'][1],
         Power_rear_edge_gap_mm=d-t-origins['PowerControl'][1]-dims['PowerControl'][1],
         horizontal_board_gap_mm=origins['PowerControl'][0]-origins['Main'][0]-dims['Main'][0],
         Reverb_solder_face_to_inner_wall_mm=r['face_x']-r['board_thickness']-t,
         JR4_mated_body_to_Main_edge_mm=origins['Main'][0]-r['face_x']-r['mated_height'],
         JR4_straight_restraint_to_inner_rear_wall_mm=d-t-r['front_y']-dims['Reverb'][0]-r['restraint_beyond_edge'],
         JR4_peg_direction='toward increasing tray depth',
         gap_between_sink_bodies_mm=u4[0]-shared[0]-shared[2],
         sink_vertical_surplus_mm=h-2*t-plan['sink_height'],
         closest_HV_pad_box_to_vertical_wall_xy_mm=hv_clear)
assert all(v>0 for value,v in res.items() if isinstance(v,(int,float)))
assert all(row[0] >= 5.5 for row in hv_clear.values())
(ROOT/'review/tray-checks.json').write_text(json.dumps(res,indent=2)+'\n')
