"""Screen the Wakefield 657 body at U5 and search fully board-supported alternatives."""
import hashlib
import json
import re
from pathlib import Path
import numpy as np
import pcbnew as k
from place import RESERVES

MODULE = Path(__file__).resolve().parents[1]
BOARD = MODULE/'boards/Renegade_PowerControl.kicad_pcb'

def box(area):
    return [v/1e6 for v in (area.GetLeft(),area.GetTop(),area.GetRight(),area.GetBottom())]

def check():
    board = k.LoadBoard(str(BOARD))
    fp = board.FindFootprintByReference('U5')
    assert fp.GetOrientationDegrees()==180 and fp.GetValue()=='L7805CV'
    center = fp.FindPadByNumber('2').GetPosition()
    # At this native orientation the back of the TO-220 tab is the maximum Fab Y.
    tab_y = max(box(g.GetBoundingBox())[3] for g in fp.GraphicalItems() if g.GetLayer()==k.F_Fab)-.05
    axis = (center.x/1e6,tab_y+1.6/2)
    width,depth = 41.9,25.4
    obstacles = {}
    for part in board.GetFootprints():
        if part.GetReference()=='U5':
            continue
        shell = part.GetCourtyard(k.F_CrtYd)
        area = shell.BBox() if shell.OutlineCount() else part.GetBoundingBox(False,False)
        obstacles[part.GetReference()] = box(area)
    # The T7 mounting/service areas are part of the active placement.
    for x,y,w,h,label in RESERVES['PowerControl']:
        obstacles[label]=[x,y,x+w,y+h]
    obstacles['U7 tab approach']=[106,89.5,118,93]
    for i,track in enumerate(board.GetTracks()):
        obstacles[f'copper {i}']=box(track.GetBoundingBox())
    for i,zone in enumerate(board.Zones()):
        obstacles[f'zone {i}']=box(zone.GetBoundingBox())
    def collisions(x,y,w,d):
        left,top,right,bottom = (x-w/2,y-d/2,x+w/2,y+d/2)
        return sorted(ref for ref,(a,b,c,e) in obstacles.items()
                      if left<c and right>a and top<e and bottom>b)
    existing = collisions(*axis,width,depth)
    outer = [axis[0]-width/2,axis[1]-depth/2,axis[0]+width/2,axis[1]+depth/2]
    # A relocation result is a reservation with 1 mm assembly space around the
    # maximum envelope. Use both XY orientations. Pins and lead form remain open.
    xs,ys = np.meshgrid(np.arange(0,249,.5),np.arange(0,94,.5))
    # Allow a dry run moving unrouted low-voltage passives. Treat all metal in
    # the envelope as conductive when checking the project 5.5 mm HV rule.
    rules = BOARD.with_suffix('.kicad_dru').read_text()
    hv = set(re.findall(r"A.NetName == '([^']+)'",' '.join(line for line in rules.splitlines() if 'min 5.5mm' in line)))
    assert hv
    hv_pads = [box(p.GetBoundingBox()) for p in board.GetPads() if p.GetNetname() in hv]
    hv_pads += [box(item.GetBoundingBox()) for item in [*board.GetTracks(),*board.Zones()] if item.GetNetname() in hv]
    fixed_copper = {p.GetNetname() for p in board.GetTracks()}
    movable = {f.GetReference() for f in board.GetFootprints()
               if re.fullmatch(r'[RC]\d+',f.GetReference()) and
               all(p.GetNetname() not in hv|fixed_copper for p in f.Pads())}
    def reservations(width,depth):
        sites=[]
        rearranged=[]
        for angle,(w,d) in enumerate(((width,depth),(depth,width))):
            l,t,r,b = xs-w/2-1,ys-d/2-1,xs+w/2+1,ys+d/2+1
            ok=(l>=0)&(r<=248)&(t>=0)&(b<=93)
            counts=np.zeros(xs.shape,dtype=int)
            for a,h,c,e in hv_pads:
                dx=np.maximum(np.maximum(a-(r-1),l+1-c),0)
                dy=np.maximum(np.maximum(h-(b-1),t+1-e),0)
                ok &= dx**2+dy**2>=5.5**2
            for ref,(a,h,c,e) in obstacles.items():
                hits=(r>a)&(l<c)&(b>h)&(t<e)
                if ref in movable:
                    counts += hits
                else:
                    ok &= ~hits
            if ok.any():
                minimum=int(counts[ok].min())
                score=np.where(ok&(counts==minimum),(xs-axis[0])**2+(ys-axis[1])**2,np.inf)
                j,i=np.unravel_index(np.argmin(score),score.shape)
                x,y=float(xs[j,i]),float(ys[j,i])
                rearranged.append(dict(rotation_deg=90*angle,body_center_xy_mm=[x,y],
                                       move_unrouted_parts=collisions(x,y,w+2,d+2)))
            ok &= counts==0
            if ok.any():
                dist=(xs-axis[0])**2+(ys-axis[1])**2
                j,i=np.unravel_index(np.argmin(np.where(ok,dist,np.inf)),ok.shape)
                sites.append(dict(rotation_from_native_deg=90*angle,body_center_xy_mm=[float(xs[j,i]),float(ys[j,i])],
                                  grid_centers_available=int(ok.sum())))
        return dict(existing_fit=sites,minimum_move_trials=rearranged)
    return dict(checkpoint='CB-135',native_board_sha256=hashlib.sha256(BOARD.read_bytes()).hexdigest(),
                mpn='657-10ABEP',source='https://wakefieldthermal.com/content/data_sheets/647%20%281%29.pdf',
                maximum_plan_mm=[width,depth],height_mm=25.4,through_hole_above_seated_base_mm=21.6,
                sink_pin_pitch_mm=25.4,native_axis_xy_mm=axis,native_envelope_xyxy_mm=outer,
                native_courtyard_overlaps=existing,nominal_rear_board_overhang_mm=outer[3]-93,
                track_and_via_count=len(list(board.GetTracks())),zone_count=board.GetAreaCount(),
                all_footprints_except_U5_checked=len(list(board.GetFootprints()))-1,
                fully_on_board_candidates=reservations(width,depth),
                compact_trial=dict(mpn='667-15ABPP',clip='330 SC or 285 SC',max_xy_mm=[34.9,12.7],
                                   height_mm=38.1,source='https://wakefieldthermal.com/content/data_sheets/292.pdf',
                                   fully_on_board_candidates=reservations(34.9,12.7)),
                screen='Maximum solid rectangular envelope. Recess around the central web and vertical separation are not credited. No check of screw access, finished holes, lead form, electrical isolation or heat transfer.')
if __name__=='__main__':
    result=check()
    (MODULE/'review/u5-sink-fit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
