"""Rescreen the six current PowerControl screws. Keep the earlier four-board analysis separate."""
from hashlib import sha256
from pathlib import Path
from math import hypot,sqrt
from itertools import permutations
import json
import re
import sys

from native_checks import OUT,WHOLE,PCB

MECH=WHOLE/'mechanical'
INPUTS=[MECH/'fit-register.json',MECH/'tool-access-study.json',
        WHOLE.parent/'component-selection/power-film/panasonic-contract.json',
        WHOLE/'three-board-layout/chassis.json',MECH/'review/bench-tool-access.json',
        WHOLE.parent/'component-selection/current-build/mable-supplier-2026-12-07.json',
        MECH/'review/floor-transformer.json']
sys.path.insert(0,str(MECH/'tools'))
from check_effects_transformer_fit import fit_interval,study


def floor_projection(supplier):
    # Reuse the same obstacles, front-plane depth and mains transformer position as CB-460.
    row=study()
    dims=list(map(int,re.findall(r'\d+',supplier['supplier_fields']['Dimensions'])))
    assert dims==[80,63,68]
    sx,sz=row['speaker_axis_xz_mm']
    floor=row['trial_yz_mm'][1]
    result=[]
    for radius in row['speakers_radius_mm'].values() if isinstance(row['speakers_radius_mm'],dict) else row['speakers_radius_mm']:
        for width,depth,height in permutations(dims):
            assert 0 < sz-floor-height < radius
            for side,wall,sign in [('mains',row['mains_right_x_mm'],1),('tank',row['cable_strip_left_x_mm'],-1)]:
                rec=fit_interval(wall,sign,sx,sz-floor-height,radius,width)
                result.append(dict(speaker_radius_mm=radius,side=side,box_mm=[width,depth,height],**rec))
    return dict(method='Repeat the CB-460 front-row projection with the three approximate supplier dimensions. All axis assignments are sensitivity cases. Use only the real upright orientation after measuring. No feet, wires, steel clearances, stray field or service margins included.',
                reference_1608A_mm=row['body_mm'],Mable_source_dims_mm=dims,depth_available_behind_mm=row['check_entire_body_behind_speaker']['available_mm'],
                trials=result)


def distance(pt,box):
    x,y=pt
    a,b,c,d=box
    return hypot(max(a-x,0,x-c),max(b-y,0,y-d))


def main(source):
    board=json.loads(source.read_text())['PowerControl']
    assert board['board_sha256']==sha256((PCB/'Renegade_PowerControl.kicad_pcb').read_bytes()).hexdigest()
    fit,study,film,tray,old,supplier,_=[json.loads(p.read_text()) for p in INPUTS]
    tool=fit['drill_tool_measurements']
    measured=fit['cabinet']['user_measurements']
    edge=tool['provisional_radial_allowance_mm']
    radius=tool['chuck_diameter_mm']/2
    bound=radius+edge
    projection=tool['bit_projection_beyond_chuck_mm']
    length,width,height=[a+b for a,b in zip(film['body_nominal_L_W_H_mm'],film['body_tolerance_plus_minus_mm'],strict=True)]
    top=height+study['additional_package_seating_mm_assumed']
    clear=top+study['axial_handling_allowance_mm_assumed']
    assert clear==old['projection_to_clear_known_heights_mm']
    boxes={}
    for ref in ('C12','C13','C25','C26'):
        f=board['features'][ref]
        assert film['mpn'] in f['footprint'] and f['rotation']==90 and len(f['pads'])==4
        x,y=[sum(p['xy'][i] for p in f['pads'])/4 for i in (0,1)]
        boxes[ref]=[x-width/2,y-length/2,x+width/2,y+length/2]
    pitch_gaps=[boxes[r][0]-boxes[l][2] for l,r in zip(('C12','C13','C25'),('C13','C25','C26'))]
    holes={}
    for ref,f in board['features'].items():
        if not ref.startswith('H'):
            continue
        distances={k:distance(f['position'],b) for k,b in boxes.items()}
        holes[ref]=dict(axis_mm=f['position'],distances_mm=distances,
                        below_radius=[k for k,d in distances.items() if d<radius],
                        below_trial_allowance=[k for k,d in distances.items() if d<bound],
                        min_margin_mm=min(distances.values())-bound)
    speaker=fit['speaker_adapter_option']
    opening=fit['baffle']['cutout_diameter_mm']
    x,y,z=tray['outer_xyz']
    sides=[measured[k+'_adjacent_centres_mm'] for k in ('speaker_top','speaker_bottom')]
    diagonals=[measured[k+'_opposite_hole_centres_mm'] for k in ('C1','C2')]
    assert sides[0]==sides[1]==measured['speaker_right_vertical_centres_mm']
    assert diagonals[0]==diagonals[1]
    old_pose=fit['effects_transformer_floor_trial']
    result=dict(inputs={p.name:sha256(p.read_bytes()).hexdigest() for p in INPUTS},
        board_sha256=board['board_sha256'],case_xyxy_mm=boxes,adjacent_film_gaps_mm=pitch_gaps,
        top_bound_mm=top,bit_projection_mm=projection,chuck_radius_mm=radius,radial_allowance_mm=edge,
        overlap_height_mm=top-projection,trial_projection_mm=clear,
        tool_scope='Component-side normal approach on the withdrawn, populated board. Flat head plane at PCB. Maximum film cases centred on their pins. Cylindrical chuck screen. No swept body, offset, taper, flex, fastener, lead shift, tolerance stack or case contact inferred.',
        holes=holes,screw_access_proven=False,hardware_verified=False,
        speaker=dict(approx_cutout_mm=opening,candidate_outer_mm=speaker['frame_diameter_mm'],
            unsupported_radius_mm=(opening-speaker['frame_diameter_mm'])/2,
            earlier_and_current_depth_mm=[speaker['depth_earlier_mm'],speaker['depth_current_mm']],
            side_mm=sides[0],opposite_mm=diagonals[0],square_mismatch_mm=sqrt(2)*sides[0]-diagonals[0]),
        tray=dict(outer_mm=[x,y,z],nominal_total_width_left_mm=measured['A_rear_clear_width_mm']-x,
            rear_depth_difference_mm=measured['B_rear_edge_depth_mm']-y,
            top_gap_mm=measured['P2_clear_opening_mm'],inside_height_mm=measured['P3_obstruction_report']['P3_inside_height_mm'],
            limit='Different datums. Does not verify insertion, bends, cabinet sides, speaker, cables or withdrawal.'),
        Mable_floor=floor_projection(supplier),transformer_fit_trial=old_pose['part'],accepted_pose=old_pose['accepted_pose'])
    print([(k,round(min(v['distances_mm'].values()),3),v['below_radius'],v['below_trial_allowance']) for k,v in holes.items()])
    cases=result['Mable_floor']['trials']
    for r in sorted(set(k['speaker_radius_mm'] for k in cases)):
        for side in ['mains','tank']:
            subset=[k for k in cases if k['speaker_radius_mm']==r and k['side']==side]
            print(r,side,sum(x['body_clears'] for x in subset),
                  [(x['box_mm'][:2],round(x.get('best_equal_gap_mm',0),1)) for x in subset if x['box_mm'][2]==68])
    (OUT/'fit.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]))
