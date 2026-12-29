"""Project the power transformer and tank onto the reference speaker's rear elevation."""
from pathlib import Path
from math import hypot
import json

ROOT = Path(__file__).resolve().parents[1]


def run():
    data = json.loads((ROOT/'fit-register.json').read_text())
    trial = data['floor_transformer_trial']
    body = json.loads((ROOT/trial['transformer_source']).read_text())['dimensions']
    baffle = data['baffle']
    width = baffle['width_mm']
    cx = width-baffle['speaker_center_x_from_left_as_drawn_mm']
    cz = baffle['height_mm']-baffle['speaker_center_y_from_top_inferred_mm']
    radius = data['speaker_reference']['outer_diameter_mm']/2
    wall = trial['offset_from_side_mm']
    tank = data['tank_received']['mechanical_measurements']

    def projection(side, span, height, base):
        left = wall if side=='left' else width-wall-span
        dx = max(left-cx,0.,cx-(left+span))
        dz = max(base-cz,0.,cz-(base+height))
        return dict(side=side,left_mm=left,base_mm=base,width_mm=span,height_mm=height,
                    signed_gap_to_speaker_projection_mm=hypot(dx,dz)-radius)

    rows = []
    for side in ('left','right'):
        for across,depth in (('A','B'),('B','A')):
            transformer = projection(side,body[across]['max_mm'],body['C']['max_mm'],
                                     trial['transformer_base_above_drawing_bottom_mm'])
            pan = projection('right' if side=='left' else 'left',tank['T1_max_length_mm'],
                             tank['T3_max_height_mm'],trial['tank_base_above_drawing_bottom_mm'])
            rows.append(dict(across=across,transformer=transformer,
                             transformer_depth_mm=body[depth]['max_mm'],tank=pan))
    return dict(checkpoint='CB-272',rear_drawing_width_mm=width,
                speaker_circle_x_z_radius_mm=[cx,cz,radius],rows=rows,
                physical_fit_verified=False)


if __name__=='__main__':
    (ROOT/'review/floor-transformer.json').write_text(json.dumps(run(),indent=2)+'\n')
