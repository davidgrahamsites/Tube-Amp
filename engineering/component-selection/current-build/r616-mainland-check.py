"""Read the frozen PCB and compare one Yageo FMP200 with the recorded fault tests.

Run with KiCad's Python. With a saved evidence JSON present, the default checks
its calculations. --print emits the calculated section for source capture.
"""
import argparse
import hashlib
import json
import math
import sys
from itertools import product
from pathlib import Path

import numpy as np
import pcbnew

HERE = Path(__file__).resolve().parent
AMP = HERE.parents[1] / "whole-amp"
sys.path.insert(0, str(AMP / "tools"))
import check_wet_resistor_part as wet

def geometry():
    board = pcbnew.LoadBoard(str(wet.BOARD))
    fp = board.FindFootprintByReference("R616")
    pads = sorted(fp.Pads(), key=lambda pad: pad.GetNumber())
    points = [(p.GetPosition().x / 1e6, p.GetPosition().y / 1e6) for p in pads]
    assert [p.GetNetname() for p in pads] == ["OUT_BUF", "OUT_AC"]
    assert all(p.GetDrillSize().x == p.GetDrillSize().y == 900000 for p in pads)
    ((x1, y1), (x2, y2)) = points
    assert abs(x1 - x2 - 12.7) < 1e-8 and y1 == y2
    x, y = (x1 + x2) / 2, y1
    body_max, diameter_max, wire_max = 9.5, 4.2, .6
    upper_pitch, center_radius, axis_height = 13.9, .9, 5.1
    # Two 30-degree turns in the lead below each top quarter-circle bring
    # the lead back to a vertical PTH entry. The central body stays horizontal.
    angle = math.radians(30)
    jog = (upper_pitch - 12.7) / 2
    diagonal = (jog - 2 * center_radius * (1 - math.cos(angle))) / math.sin(angle)
    offset_drop = 2 * center_radius * math.sin(angle) + diagonal * math.cos(angle)
    lead_box_width = upper_pitch + wire_max
    body_gap = (upper_pitch - body_max) / 2 - center_radius
    assert body_gap >= 2 * wire_max and center_radius-wire_max/2 >= wire_max-1e-8
    nearest = []
    for f in board.GetFootprints():
        if f.GetReference() == "R616":
            continue
        courtyard = f.GetCourtyard(pcbnew.F_CrtYd)
        box = courtyard.BBox() if courtyard.OutlineCount() else f.GetBoundingBox(False, False)
        dx = max(box.GetLeft()/1e6-x-lead_box_width/2, x-lead_box_width/2-box.GetRight()/1e6, 0)
        dy = max(box.GetTop()/1e6-y-diameter_max/2, y-diameter_max/2-box.GetBottom()/1e6, 0)
        nearest.append((math.hypot(dx,dy),f.GetReference()))
    gap, near_ref = min(nearest)
    assert gap > 1.0 and near_ref == "R607"
    return dict(footprint=fp.GetFPIDAsString(),pad_centers_mm=points,drill_nominal_mm=.9,drill_project_min_mm=.8,
                lead_max_mm=wire_max,minimum_diametral_hole_allowance_mm=.8-wire_max,
                body_max_length_diameter_mm=[body_max,diameter_max],planned_axis_height_mm=axis_height,
                max_height_mm=axis_height+diameter_max/2,min_body_clearance_above_board_mm=axis_height-diameter_max/2,
                upper_bend_centerline_pitch_mm=upper_pitch,foot_centerline_pitch_mm=12.7,
                minimum_body_to_first_bend_mm=body_gap,centerline_radius_mm=center_radius,
                inner_radius_mm=center_radius-wire_max/2,offset_each_leg_mm=jog,
                offset_bend_angle_deg=30,straight_between_offset_arcs_mm=diagonal,
                available_straight_leg_mm_before_board=axis_height-center_radius-offset_drop,
                projected_full_envelope_mm=[lead_box_width,diameter_max],
                nearest_other_footprint=near_ref,nearest_courtyard_gap_mm=gap,
                checked_other_footprints=len(nearest))

def playing(low, high):
    # Use the same passive node equations, sources and parts as CB-332. Add the
    # branch current from OUT_BUF through series R616/C607 to the WET_AC node.
    analysis, nominal = wet.mixer_model()
    freqs = sorted({20.,82.4,1000.,20000.,*np.geomspace(20.,20000.,31).tolist()})
    result = {"cases":0,"highest_resistor_mean_W":0.}
    for f, src, cpar, c607, added, r616 in product(freqs,(1000.,2724.,40000.,200000.),
                                (0,1e-10,5e-10,1e-9),(.9e-6,1.1e-6),(False,True),(low,560.,high)):
        r = dict(nominal,R616=r616)
        if added:
            r["R24"] = 1/(1/r["R24"]+1/100000)
        zd = r616 + 1/(2j*math.pi*f*c607)
        wet_node = analysis.ac(r,f,src,cpar,True,c607)[2]
        dry_node = analysis.ac(r,f,src,cpar,False,c607)[2]
        # Upper bound over the relative phase of 18 V peak wet and 150 V peak dry.
        peak_i = (18*abs(1-wet_node) + 150*abs(dry_node))/abs(zd)
        watts = r616*peak_i**2/2
        if watts > result["highest_resistor_mean_W"]:
            result["highest_resistor_mean_W"] = watts
            result["worst"] = dict(frequency_Hz=f,source_ohm=src,parallel_clamp_F=cpar,C607_F=c607,
                                   extra_100k=added,R616_ohm=r616,peak_current_A=peak_i)
        result["cases"] += 1
    return result

def check():
    cb = json.loads((AMP/"simulation/wet-resistor-part.json").read_text())
    low = 560*.95*(1-100e-6*130)*.98-.05
    high = 560*1.05*(1+100e-6*130)*1.02+.05
    assert cb["resistance_bounds_ohm"][0] < low < high < cb["resistance_bounds_ohm"][1]
    allowed = 2*(155-85)/(155-70)
    heat = []
    for v in (16.,18.,20.):
        watts = (v+.001)**2/low
        heat.append(dict(source_peak_V=v,settled_any_periodic_W=watts,
                         sine_W=(v/math.sqrt(2)+.001)**2/low,margin_W=allowed-watts))
    v = cb["clamp"]["step_bound_V"]
    p = v*v/low
    tau = (high+1)*1.1e-6
    tail = p*math.exp(-2*.001/tau)
    assert p < 16 and tail < allowed and all(r["margin_W"] > 0 for r in heat)
    return dict(working_R_ohm=[low,high],continuous_allowed_W_at_85C=allowed,
                conservative_working_Vrms_at_85C=math.sqrt(low*allowed),
                K3_closed=heat, K3_playing=playing(low, high),
                single_step=dict(step_V=v,peak_A=v/low,peak_W=p,time_constant_upper_s=tau,
                                 W_after_1ms=tail,energy_J=.5*1.1e-6*v*v,
                                 rounded_down_graph_W_at_1ms_period_1s=16),
                geometry=geometry(),
                source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
                    (wet.BOARD,wet.CIRCUIT,AMP/"simulation/wet-resistor-part.json",
                     AMP/"expression-control/results/expression-output-resistor.json",
                     HERE.parent/"evidence/Yageo-FMP.pdf")})

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--print",action="store_true")
    args = parser.parse_args()
    results = check()
    if args.print:
        print(json.dumps(results,indent=2))
    else:
        saved = json.loads((HERE/"r616-mainland.json").read_text())
        assert json.loads(json.dumps(results)) == saved["calculated"]
        print("CB-472 R616 source hashes, board fit, audio and fault calculations agree.")
