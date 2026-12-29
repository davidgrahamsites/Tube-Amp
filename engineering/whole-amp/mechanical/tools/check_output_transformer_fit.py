"""Screen the output transformer at the two upper corners of the CB-273 assembly."""
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run():
    register = ROOT/'fit-register.json'
    floor = ROOT/'review/floor-transformer.json'
    fit = json.loads(register.read_text())
    base = json.loads(floor.read_text())
    trial = fit['output_transformer_trial']
    dims = {k: v*25.4 for k,v in trial['body_in'].items()}
    baffle = fit['baffle']
    cx,cz,radius = base['speaker_circle_x_z_radius_mm']
    plate_z = baffle['height_mm'] - trial['top_inset_mm']
    zlow = plate_z - dims['height']
    # The output transformer overlaps the CB-273 reference basket in depth.
    front = trial['front_inset_mm']
    floor_trial = fit['floor_transformer_trial']['depth_trial']
    assert 0 <= front < floor_trial['reference_basket_depth_including_gasket_mm']
    pt = next(r['transformer'] for r in base['rows']
              if r['across']=='A' and r['transformer']['side']=='left')
    t1_top = pt['base_mm'] + pt['height_mm']
    z_gap_to_t1 = zlow - t1_top
    tank = fit['tank_received']['mechanical_measurements']
    z_gap_to_tank = zlow - (fit['floor_transformer_trial']['tank_base_above_drawing_bottom_mm']
                            + tank['T3_max_height_mm'])
    rows = []
    for side, across in product(('left','right'),('front_width','depth_over_bells')):
        width = dims[across]
        depth = dims['front_width' if across=='depth_over_bells' else 'depth_over_bells']
        x0 = trial['side_inset_mm'] if side=='left' else baffle['width_mm']-trial['side_inset_mm']-width
        nearest_x = min(max(cx,x0),x0+width)
        nearest_z = min(max(cz,zlow),plate_z)
        gap = math.hypot(nearest_x-cx,nearest_z-cz)-radius
        rows.append(dict(side=side,across=across,box_xyz_min_mm=[x0,front,zlow],
                         box_xyz_max_mm=[x0+width,front+depth,plate_z],
                         signed_basket_projection_gap_mm=gap,
                         required_depth_with_trial_reserve_mm=front+depth+trial['rear_reserve_mm']))
    # Positive projected clearance bounds the nominal cylindrical basket. Its
    # magnet is smaller and coaxial. Negative gaps identify an unresolved overlap.
    assert all(r['signed_basket_projection_gap_mm']>0 for r in rows if r['side']=='left')
    assert all(r['signed_basket_projection_gap_mm']<0 for r in rows if r['side']=='right')
    assert z_gap_to_t1 > 0 and z_gap_to_tank > 0
    return dict(checkpoint='CB-361 mechanical screen',body_mm=dims,
                mounting_pitch_mm=[v*25.4 for v in trial['mount_slot_centres_in']],
                rows=rows,vertical_gap_to_floor_T1_mm=z_gap_to_t1,vertical_gap_to_tank_mm=z_gap_to_tank,
                source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (register,floor)},
                physical_fit_verified=False, scope=trial['assumptions'])


if __name__=='__main__':
    result = run()
    (ROOT/'review/output-transformer-fit.json').write_text(json.dumps(result,indent=1)+'\n')
    print([(r['side'],r['across'],round(r['signed_basket_projection_gap_mm'],2)) for r in result['rows']])
