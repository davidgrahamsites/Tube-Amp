"""Bound the stud-mounted auxiliary bank, enclosed fuse holder and service space in tray coordinates."""
import json
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1]
REVIEW = MODULE / 'review'
SOURCES = {
    'can': 'https://search.kemet.com/download/specsheet/ALS31A473KE040',
    'family': 'https://content.kemet.com/datasheets/KEM_A4031_ALS30_31.pdf',
    'stud_kit': 'https://content.kemet.com/datasheets/KEM_A4048_MOUNTING_KITS.pdf',
    'holder': 'https://www.littelfuse.com/assetdocs/powr-gard-catalog?assetguid=85d36235-a32b-4608-bfed-f9878aa43af0',
    'flag_candidate': 'https://www.te.com/en/product-2299280-2.html',
}


def rear_gap(tray, box):
    width, depth, _ = tray['outer_xyz']
    left = (width-tray['rear_pocket_width'])/2
    right = width-left
    overlaps_step = box[0] < right and box[3] > left
    rear_plane = depth-tray['wall']-(tray['rear_step'] if overlaps_step else 0)
    return round(rear_plane-box[4], 3)


def layout(tray, shelf, old_fuses, *, transformer_shift, hardware_depth, terminal_space):
    """X from left, Y from front, Z up from tray underside. Dimensions are millimetres."""
    width, depth, _ = tray['outer_xyz']
    wall = tray['wall']
    can = shelf['can_dimensions_mm']
    diameter, length = can['diameter_max'], can['overall_to_terminal_max']
    t = shelf['bounds_xyzxyz_mm']['transformer']
    boxes = {'transformer': [t[0]-transformer_shift, *t[1:3], t[3]-transformer_shift, *t[4:]]}
    for name, x in [('positive can', 270), ('negative can', 331)]:
        radius = diameter/2
        boxes[name] = [x-radius, 22, -31-radius, x+radius, 22+length, -31+radius]
        # Reserve the complete insulated nut, washer and folded mounting plate stack at the closed end.
        boxes[name+' mount'] = [x-17, 22-hardware_depth, -48, x+17, 22, -14]
        boxes[name+' terminal space'] = [x-radius, 22+length, -57, x+radius, 22+length+terminal_space, -5]
    # 35 by 7.5 trial rail. Count full rail height, without deducting engagement.
    rail, holder_h, holder_w, holder_l = 7.5, 59.7, 71.2, 80
    x, y = 364, (depth-holder_l)/2
    boxes['fuse holder'] = [x, y, -rail-holder_h, x+holder_w, y+holder_l, -rail]
    boxes['DIN rail'] = [x-2, depth/2-17.5, -rail, x+holder_w+2, depth/2+17.5, 0]
    # A trial 6 mm lane for a shield/support is distinct from the 18 mm free terminal volume.
    septum_x = boxes['negative can'][3] + 3
    boxes['side partition'] = [septum_x, y-4, -60, septum_x+2, depth-wall, 0]
    clearances = {
        'transformer to positive can': boxes['positive can'][0]-boxes['transformer'][3],
        'can to can': boxes['negative can'][0]-boxes['positive can'][3],
        'negative can to side partition': septum_x-boxes['negative can'][3],
        'side partition to fuse body': x-boxes['side partition'][3],
        'holder to outer right edge': width-boxes['fuse holder'][3],
        'rail to right inner-wall plane': width-wall-boxes['DIN rail'][3],
        'mount to front inner-wall plane': boxes['positive can mount'][1]-wall,
        'positive terminal space to local recessed rear plane': rear_gap(tray,boxes['positive can terminal space']),
        'terminal space to rear inner-wall plane': depth-wall-boxes['positive can terminal space'][4],
        'holder body to front inner-wall plane': y-wall,
        'holder body to rear inner-wall plane': depth-wall-(y+holder_l),
    }
    fixed = -min(box[2] for box in boxes.values())
    pull = 40
    return dict(bounds_xyzxyz_mm=boxes, gaps_mm={k: round(v,3) for k,v in clearances.items()},
                negative_gaps=[k for k,v in clearances.items() if v < 0],
                fixed_projection_mm=fixed, fuse_service_trial_mm=pull,
                projection_with_service_mm=fixed+pull, previous_projection_mm=old_fuses['projection_below_tray_before_guard_mm'],
                fixed_projection_reduction_mm=round(old_fuses['projection_below_tray_before_guard_mm']-fixed,3))


def transverse(tray, shelf, prior, *, terminal_left):
    """Place a pair of horizontal cans across the tray, with their vents facing the same direction."""
    width, depth, _ = tray['outer_xyz']
    wall = tray['wall']
    diameter = shelf['can_dimensions_mm']['diameter_max']
    length = shelf['can_dimensions_mm']['overall_to_terminal_max']
    previous = shelf['bounds_xyzxyz_mm']['transformer']
    slide = 51
    t = [previous[0]-slide, *previous[1:3], previous[3]-slide, *previous[4:]]
    x, y = 218, (depth-80)/2
    boxes = {'transformer':t, 'fuse holder':[x,y,-67.2,x+71.2,y+80,-7.5],
             'DIN rail':[x-2,depth/2-17.5,-7.5,x+73.2,depth/2+17.5,0]}
    mount, free = 26, 25
    # The partition stays on the terminal side, beyond the full free volume.
    lo = 296
    body_start = lo + (free if terminal_left else mount)
    body_end = body_start+length
    stud_span = (body_end,body_end+mount) if terminal_left else (lo,body_start)
    vent_span = (lo,body_start) if terminal_left else (body_end,body_end+free)
    panel_x = lo-2 if terminal_left else vent_span[1]
    boxes['vent partition'] = [panel_x,6,-61,panel_x+2,depth-6,0]
    for name, cy in [('positive can',35),('negative can',95)]:
        boxes[name] = [body_start,cy-diameter/2,-31-diameter/2,body_end,cy+diameter/2,-31+diameter/2]
        boxes[name+' mount'] = [stud_span[0],cy-17,-48,stud_span[1],cy+17,-14]
        boxes[name+' terminal space'] = [vent_span[0],cy-diameter/2,-57,vent_span[1],cy+diameter/2,-5]
    gap = {'transformer to DIN rail':boxes['DIN rail'][0]-t[3],
           'fuse rail to nearest bank or partition':min(lo,panel_x)-boxes['DIN rail'][3],
           'can to can':boxes['negative can'][1]-boxes['positive can'][4],
           'front can to inner-wall plane':boxes['positive can'][1]-wall,
           'rear can to inner-wall plane':depth-wall-boxes['negative can'][4],
           'rightmost part or reserve to inner-wall plane':width-wall-max(b[3] for b in boxes.values())}
    projection = -min(b[2] for b in boxes.values())
    gap['minimum local rear-plane clearance'] = min(rear_gap(tray, box) for box in boxes.values())
    assert min(gap.values()) > 0
    return dict(bounds_xyzxyz_mm=boxes,gaps_mm={k:round(v,3) for k,v in gap.items()},
                transformer_shift_left_mm=slide, hardware_zone_mm=mount, terminal_zone_mm=free,
                terminal_to_fuse_body_x_difference_at_max_LT_mm=round((body_start if terminal_left else body_end)-boxes['fuse holder'][3],3),
                fixed_projection_mm=projection, fixed_projection_reduction_mm=round(prior['projection_below_tray_before_guard_mm']-projection,3),
                trial_downward_service_projection_mm=projection+40)


def study():
    tray = json.loads((MODULE.parent/'three-board-layout/chassis.json').read_text())
    shelf = json.loads((REVIEW/'reservoir-shelf.json').read_text())
    before = json.loads((REVIEW/'reservoir-fuse-blocks.json').read_text())
    deck = shelf['can_dimensions_mm']['lug_and_vent_space_trial']
    def check(shift, hardware, terminals):
        return layout(tray, shelf, before, transformer_shift=shift, hardware_depth=hardware, terminal_space=terminals)
    candidate = check(27, 20, deck)
    # Conservative 2 mm plate, one 2.5 mm plain washer, full maximum nut length.
    actual_stack = 2+2.5+18.1
    installed = check(27, actual_stack, deck)
    controls = {name: attempt['gaps_mm'][gap] for name, attempt, gap in (
        ('old transformer centre overlaps first can',check(0,20,deck),'transformer to positive can'),
        ('22 mm mount crosses front inner plane',check(27,22,deck),'mount to front inner-wall plane'),
        ('21 mm terminal zone crosses rear inner plane',check(27,20,21),'terminal space to rear inner-wall plane'))}
    assert candidate['negative_gaps'] == ['positive terminal space to local recessed rear plane'] and all(v < 0 for v in controls.values())
    side = transverse(tray, shelf, before, terminal_left=True)
    reverse = transverse(tray, shelf, before, terminal_left=False)
    assert side['terminal_to_fuse_body_x_difference_at_max_LT_mm'] < reverse['terminal_to_fuse_body_x_difference_at_max_LT_mm']
    return dict(transverse_terminals_toward_holder=side, transverse_terminals_away=reverse,
                checkpoint='CB-151', tray_xy_mm=tray['outer_xyz'][:2], hardware_verified=False,
                pocket_x_mm=[(tray['outer_xyz'][0]+sign*tray['rear_pocket_width'])/2 for sign in (-1,1)],
                rear_step_mm=tray['rear_step'],
                sources=SOURCES, can='KEMET ALS31A473KE040', kit='KEMET 2741, insulated M12',
                holder='Littelfuse LPSM004QCID', longitudinal_mount_bound_mm=actual_stack,
                longitudinal_bound_front_gap_mm=installed['gaps_mm']['mount to front inner-wall plane'], comparison=candidate, rejected_controls_mm=controls,
                assumptions={'transformer_shift_left_mm':27,'mount_stack_reserved_mm':20,
                             'terminal_zone_mm':deck,'case_axis_y_direction':'+Y','case_axis_z_mm':-31,
                             'side_partition_thickness_mm':2,'tray_frame':'Matches chassis.json. Plane tests at outer edge minus wall.'},
                open=['The longitudinal trial has no nominal mount clearance. Check complete fasteners, tolerances and metalwork for the transverse trial.',
                      'Check support of the far end, fastening and vibration with a populated tray. Tray fastener, tool and board overlap remain open.',
                      'Check plug and wire bends, actual fuse carrier swing, service travel and indication leakage across a blown fuse.',
                      'Keep conductive vent discharge away from other poles, the cabinet and the speaker. No pressure-flow or assembly fault rating inferred.',
                      'Check installed tray height, speaker, tubes, main transformers, earthing and hum. No holes or cut template released.'])


if __name__ == '__main__':
    (REVIEW/'reservoir-stud-bank.json').write_text(json.dumps(study(), indent=2)+'\n')
