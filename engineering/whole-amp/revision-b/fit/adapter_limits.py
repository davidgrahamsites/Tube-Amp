"""Resolve the adapter, inner hardware and tray lip as separate solids. No drilling geometry."""
from math import cos,sin,pi,sqrt,isclose
from hashlib import sha256
from pathlib import Path
import json
from cabinet_data import E,MECH,load


def outer(pattern,diag,pad,center):
    # This is a lower bound for a full circular part, with no edge allowance.
    circle=diag+pad
    return dict(pattern=pattern,diagonal_mm=diag,pad_diameter_mm=pad,min_round_diameter_mm=circle,
        margin_to_cutout_mm=diag/2-pad/2-135.,top_axis_mm=center+diag/(2*sqrt(2)))


def land(opening,bcd,frame,diameter,offset):
    # Radial projected widths only. No strength or gasket compression credit.
    inside=(bcd-opening-diameter)/2-offset
    outside=(frame-bcd-diameter)/2-offset
    return dict(diameter_mm=diameter,adverse_offset_mm=offset,opening_gap_mm=inside,
                outside_gap_mm=outside,inside_projection_clear=min(inside,outside)>0)


def build():
    base=load()
    adapter=base['adapter']
    register=MECH/'fit-register.json'
    d=json.loads(register.read_text())
    b=d['baffle']
    cab=d['cabinet']['user_measurements']
    center=b['height_mm']-b['speaker_center_y_from_top_inferred_mm']
    assert center==190 and cab['S1_aperture']['diameter_mm']==270
    direct=cab['C1_opposite_hole_centres_mm']
    side=cab['speaker_top_adjacent_centres_mm']
    assert cab['C2_opposite_hole_centres_mm']==direct==294
    assert side==cab['speaker_bottom_adjacent_centres_mm']==cab['speaker_right_vertical_centres_mm']==210
    assert b['speaker_hole_circle_mm']==312 and b['speaker_holes']==4
    assert not adapter['selected'] and adapter['adapter_opening'] is None
    ring=adapter['adapter_thickness_mm']
    assert ring==6 and adapter['frame_holes_visible']==8
    opening=adapter['cutout_diameter_mm']
    bcd=adapter['speaker_hole_bcd_mm']
    frame=adapter['frame_diameter_mm']
    hole=adapter['speaker_hole_diameter_mm']
    assert (opening,bcd,frame,hole)==(231.9,243.8,256.8,5.8)
    land_table=[land(opening,bcd,frame,diameter,error) for diameter in (hole,8.,10.,12.,14.) for error in (0.,.5,1.)]
    assert isclose(land_table[0]['opening_gap_mm'],3.05) and not land_table[9]['inside_projection_clear']
    assert isclose(land_table[6]['opening_gap_mm'],.95) and not land_table[8]['inside_projection_clear']
    alt=[('reported diagonal',direct),('square from adjacent spans',sqrt(2)*side)]
    stud=[outer(key,x,pad,center) for key,x in alt for pad in (10.,12.)]
    # Quantify the missing circular rim in the earlier full-cylinder driver test.
    h0=base['frame'][2]
    assert h0==85
    y0=3.
    g=5.
    tray_max=json.loads((E/'cabinet.json').read_text())['extra_space']['tray_front_limit']
    assert isclose(tray_max,10.12)
    heights=[]
    high=bcd/2*cos(pi/8)
    # Rotate an ideal regular pattern through one pitch in 0.025 degree increments.
    stops=[max(bcd/2*sin((j/40+45*n)*pi/180) for n in range(8)) for j in range(1801)]
    assert isclose(min(stops),high,abs_tol=1.e-8)
    for height in (b['height_mm'],cab['P3_obstruction_report']['P3_inside_height_mm']):
        lip=height-h0
        rise=lip-center
        assert rise<opening/2<bcd/2 and high>rise and lip>center
        assert 14<264-bcd/2 and 264+bcd/2<454
        values=[dict(pattern=p['pattern'],clearance_above_axis_mm=lip-p['top_axis_mm'],
                      clearance_above_pad_mm=lip-p['top_axis_mm']-p['pad_diameter_mm']/2) for p in stud]
        heights.append(dict(height_mm=height,lip_above_floor_mm=lip,rise_mm=rise,
            rim_start_above_lip_mm=opening/2-rise,best_highest_axis_above_lip_mm=high-rise,
            highest_axis_range_mm=[min(stops)+center,max(stops)+center],stud_checks=values))
    depths=[dict(driver_mm=u,adapter_mm=ring,projection_mm=u+ring) for u in
            (adapter['depth_current_mm'],adapter['depth_earlier_mm'])]
    evidence=[register,E/'cabinet.json',Path(__file__),Path(__file__).with_name('cabinet_data.py')]
    return dict(hardware_verified=False,release=False,quote=False,
        notes='Use two separate centered square hypotheses. Treat the ring as continuous at the specified opening and 6 mm thick. Pad diameter, radial offset and regular eight-hole clocking are sensitivity inputs. No material, strength, tolerance, gasket or axial hardware approval.',
        references={p.name:sha256(p.read_bytes()).hexdigest() for p in evidence},
        depths=depths,critical_front_mm=ring+g,cabinet_limit_mm=tray_max,maximum_stack_mm=tray_max-g,
        y_overlap_mm=ring-y0,missing_mm=ring+g-tray_max,radial_bolt_error_mm=(sqrt(2)*side-direct)/2,
        nominal_distance_to_cutout_mm=(bcd-opening)/2,lands=land_table,
        studs=stud,heights=heights,regular_positions=len(stops))


if __name__=='__main__':
    result=build()
    (E/'adapter-limits.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
    print(result['missing_mm'],result['radial_bolt_error_mm'],result['regular_positions'])
    print([(v['lip_above_floor_mm'],v['best_highest_axis_above_lip_mm']) for v in result['heights']])
