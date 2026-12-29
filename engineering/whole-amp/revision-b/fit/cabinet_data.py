"""Read the frozen cabinet dimensions. Keep received dimensions and drawing references separate."""
import json
from pathlib import Path
from hashlib import sha256
from math import isclose

R=Path(__file__).resolve().parents[1]
W=R.parent
M=W.parent/'component-selection'/'current-build'
E=R/'evidence'
MECH=W/'mechanical'
files={'fit':MECH/'fit-register.json','frame':W/'three-board-layout'/'chassis.json',
       'mable':M/'mable-supplier-2026-12-07.json','review':W/'design-review'/'evidence'/'fit.json'}
for name in ('372jx-enclosure-heater','rear-cover-sink','reservoir-shelf','reservoir-fuse-blocks','reservoir-stud-bank'):
    files[name]=MECH/'review'/(name+'.json')


def load():
    report={name:json.loads(p.read_text()) for name,p in files.items()}
    fit=report['fit']
    cab=fit['cabinet']['user_measurements']
    b=fit['baffle']
    adapter=fit['speaker_adapter_option']
    alt=fit['speaker_reference']
    f=report['frame']
    trial=report['rear-cover-sink']
    tf=report['372jx-enclosure-heater']['dimensions']
    h=fit['output_transformer_trial']['body_in']
    r=fit['tank_received']['mechanical_measurements']
    assert cab['A_front_clear_width_mm']==cab['A_rear_clear_width_mm']==467
    assert cab['B_rear_edge_depth_mm']==160 and cab['upper_cover_installed_AB']['distance_mm']==155
    assert cab['P3_obstruction_report']['P3_inside_height_mm']==383
    assert cab['S1_aperture']['diameter_mm']==270
    assert b['width_mm']==468 and b['height_mm']==380
    assert b['width_mm']-b['speaker_center_x_from_left_as_drawn_mm']==264
    assert b['speaker_center_y_from_top_inferred_mm']==190
    assert [r[x] for x in ('T1_max_length_mm','T2_max_width_mm','T3_max_height_mm')]==[149.5,60,36.5]
    assert f['outer_xyz']==[440,130,85] and f['rear_step']==15 and f['rear_pocket_width']==121.4
    assert adapter['adapter_thickness_mm']==6 and adapter['frame_diameter_mm']==256.8
    assert (adapter['depth_current_mm'],adapter['depth_earlier_mm'])==(96.5,109.2)
    assert alt['outer_diameter_mm']==309 and alt['depth_mm']==119
    assert isclose(trial['stack_mm']['need_with_cover_gap'],29.88)
    assert report['review']['Mable_floor']['Mable_source_dims_mm']==[80,63,68]
    assert '80mm × 63mm × 68mm' in str(report['mable']['supplier_fields'])
    a,bb,c=(tf[k]['max_mm'] for k in 'ABC')
    ot=tuple(h[k]*25.4 for k in ('front_width','depth_over_bells','height'))
    assert all(isclose(a,b) for a,b in zip(ot,(79.375,100.33,97.155),strict=True))
    return dict(t1=(a,bb,c),ot=ot,frame=f['outer_xyz'],adapter=adapter,celestion=alt,
                shelves=dict(clamp={**report['reservoir-shelf']['bounds_xyzxyz_mm'],**report['reservoir-fuse-blocks']['blocks_xyzxyz_mm']},
                  stud_in=report['reservoir-stud-bank']['transverse_terminals_toward_holder']['bounds_xyzxyz_mm'],
                  stud_out=report['reservoir-stud-bank']['transverse_terminals_away']['bounds_xyzxyz_mm']),
                ref=report['review']['Mable_floor']['trials'],
                sha256={str(p.relative_to(W.parent)):sha256(p.read_bytes()).hexdigest() for p in files.values()})
