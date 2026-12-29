"""Check C9 and C15 on the frozen board. Run with KiCad's bundled Python. Prints JSON only."""
from hashlib import sha256
import json
from math import cos, hypot, radians, sin
from pathlib import Path

import pcbnew as k


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LAYOUT = ROOT / "engineering/whole-amp/three-board-layout"
BOARD = LAYOUT / "boards/Renegade_Main.kicad_pcb"


def xy(point):
    return [point.x / 1e6, point.y / 1e6]


def rect(box):
    return [*xy(box.GetOrigin()), *xy(box.GetEnd())]


def gap(a, b):
    return hypot(max(a[0]-b[2], b[0]-a[2], 0), max(a[1]-b[3], b[1]-a[3], 0))


def draw_bounds(footprint, layer):
    shapes = [item.GetBoundingBox() for item in footprint.GraphicalItems()
              if item.GetLayer() == layer and item.GetClass() == "PCB_SHAPE"]
    if not shapes:
        return None
    union = shapes[0]
    for other in shapes[1:]:
        union.Merge(other)
    return rect(union)


def compare_body(board, ref, body_size, plug_approach):
    target = board.FindFootprintByReference(ref)
    a,b = list(target.Pads())
    p,q = map(xy,(a.GetPosition(),b.GetPosition()))
    assert abs(hypot(p[0]-q[0],p[1]-q[1])-10) < 1e-8
    assert all(xy(pad.GetDrillSize()) == [1.,1.] for pad in (a,b))
    cx,cy = [(u+v)/2 for u,v in zip(p,q)]
    width,depth = body_size if abs(p[0]-q[0])>1 else body_size[::-1]
    body = [cx-width/2,cy-depth/2,cx+width/2,cy+depth/2]
    clear = {}
    for group, layer in (("front_fab",k.F_Fab),("front_courtyard",k.F_CrtYd),("front_pad_boxes",None)):
        distances = []
        for part in board.GetFootprints():
            if part.GetReference() == ref:
                continue
            if layer is None:
                for pad in part.Pads():
                    if pad.IsOnLayer(k.F_Cu):
                        distances.append((gap(body,rect(pad.GetBoundingBox())),part.GetReference()+"."+pad.GetNumber()))
            elif part.GetLayerName()=="F.Cu":
                box = draw_bounds(part,layer)
                if box:
                    distances.append((gap(body,box),part.GetReference()))
        clear[group] = [{"reference":name,"gap_mm":round(d,4)} for d,name in sorted(distances)[:2]]
    # Plan view only. Reverb's approach boxes extend from the left wall to the socket mouth.
    x,y = json.loads((LAYOUT/"chassis.json").read_bytes())["horizontal_board_origins"]["Main"]
    tray_body = [body[0]+x,body[1]+y,body[2]+x,body[3]+y]
    for refname,port in plug_approach["headers"].items():
        low,high = port["approach_yz_mm"][0]
        envelope = [0,low,plug_approach["plug_exterior_x_limit_at_socket_mouth_mm"],high]
        clear[refname+"_approach_xy_mm"] = round(gap(tray_body,envelope),4)
    return dict(pad_centres_mm=[p,q], body_xy_bounds_mm=body, clearance=clear)


def form(output_pitch, factory_pitch):
    # Two opposite 60 degree bends return each pin to vertical. All lengths follow the wire centre.
    shift = (output_pitch-factory_pitch)/2
    angle = radians(60)
    radius = 1.5  # 1.2 mm inside radius plus half of the maximum 0.60 mm wire diameter
    diagonal = (shift-2*radius*(1-cos(angle)))/sin(angle)
    root = 2.5  # unreformed free lead below the lowest seal/coating
    arc_height = 2*radius*sin(angle)
    formed_height = root+arc_height+diagonal*cos(angle)
    seat = 7.
    straight_above_board = seat-formed_height
    assert diagonal >= 0 and straight_above_board >= .5
    wire = root+2*radius*angle+diagonal+straight_above_board+1.76+1.5
    assert wire < 17
    return dict(factory_pitch_mm=factory_pitch,formed_pitch_mm=output_pitch,each_lead_offset_mm=shift,
                diagonal_mm=diagonal,straight_above_board_mm=straight_above_board,
                minimum_seat_for_0p5_straight_mm=formed_height+.5,
                wire_required_with_thick_board_and_tail_mm=wire,minimum_wire_spare_mm=17-wire)


def main():
    source = json.loads((HERE/"sourcing.json").read_bytes())
    assert sha256(BOARD.read_bytes()).hexdigest() == source["native_sources_sha256"][str(BOARD.relative_to(ROOT))]
    board = k.LoadBoard(str(BOARD))
    tray = json.loads((LAYOUT/"review/tray-checks.json").read_bytes())["GMSTB_approach"]
    cases = [form(output,factory) for output in (9.90,10.10) for factory in (4.08,6.08)]
    # Independent arc-length check: replace each arc by 100 chords and verify the endpoint.
    r=1.5
    da=radians(60)/100
    dx=sum(r*(cos(i*da)-cos((i+1)*da)) for i in range(100))
    dy=sum(r*(sin((i+1)*da)-sin(i*da)) for i in range(100))
    for case in cases:
        s=case["diagonal_mm"]
        assert abs(2*dx+s*sin(radians(60))-case["each_lead_offset_mm"])<1e-12
        assert abs(2.5+2*dy+s*cos(radians(60))+case["straight_above_board_mm"]-7)<1e-12
    low_pitch,high_pitch=9.85,hypot(10.15,.15)
    hole_min=1-.08
    body_data={name:{ref:compare_body(board,ref,size,tray) for ref in ["C9","C15"]}
               for name,size in (("Dersonic",[7.,4.]),("KEMET",[13.2,4.2]))}
    return dict(checkpoint="CB-466",hardware_verified=False,
        decision="First mainland trial: gauge and inspect one locally stocked Dersonic capacitor per position. Hold approved purchases. KEMET is the sample alternative for factory-spaced pins. No current approval covers installed field-formed leads.",
        board_sha256=sha256(BOARD.read_bytes()).hexdigest(),
        application={"C9":"Dirty channel gain control, treble bypass","C15":"Dirty channel cathode follower to treble control","requirement":"470 pF film, >=630 V DC"},
        dersonic=dict(part="CFA2J471JC1H06091HH0",code="C19712439",film="polyester",rated_V_DC=630,tolerance_pct=5,
            rated_temperature_C=85,derating_pct_per_C_above_85=1.25,body_max_mm=[7,4,10],additional_coated_base_projection_max_mm=1.5,
            exposed_wire_range_mm=[17,27],pitch_mm=[4.08,6.08],wire_diameter_mm=[.4,.6],minimum_straight_body_to_bend_mm=2.5,
            minimum_inside_radius_mm=1.2,design_seat_below_lowest_coating_mm=7,maximum_tip_height_above_board_mm=18.5,
            straight_above_pcb_minimum_allocation_mm=.5,design_tail_below_pcb_mm=1.5,forms=cases,
            greatest_wire_required_mm=max(c["wire_required_with_thick_board_and_tail_mm"] for c in cases),
            least_remaining_wire_mm=min(c["minimum_wire_spare_mm"] for c in cases),
            minimum_unformed_pitch_shortfall_even_at_largest_holes_mm=low_pitch-6.08-(1.13-.4),
            terminal_test="Dersonic lists a 5 N bend test and 10 N tensile test at this lead diameter. Its 6±1 mm body-to-mount spacing refers to the impact test. It does not specify or qualify our production lead radius, seal clamp, lifetime or forming process.",
            local_offer="15,700 pcs Guangdong in saved CB-463 listing; retail increments of 20. No purchase."),
        kemet=dict(part="R76QF0470DQ00J",code="C3785680",film="double-metallized polypropylene",rated_V_DC=1000,
            rated_temperature_C=85,tolerance_pct=5,body_max_mm=[13.2,4.2,9.1],pitch_mm=[9.6,10.4],wire_diameter_mm=[.55,.65],
            tape_H0_mm=18.5,notes="H0 is the distance to the tape reference, not installed height. DigiKey listed 1,987 (US storefront, cut tape in ones, $0.94 each). The mainland LCSC listing showed zero. No domestic stock or delivery promise inferred."),
        hole_check=dict(nominal_mm=1.0,nominal_pad_mm=2.,finished_hole_range_mm=[.92,1.13],per_hole_position_tolerance_mm=.075,
            worst_pitch_mm=[low_pitch,high_pitch],assumption="Conservative independent X/Y hole-position errors. Let the part translate and rotate so two straight leads align with the two holes. Check transverse bow, plating, burrs and solderability on the real article.",
            dersonic_worst_pitch_difference_mm=max(10.10-low_pitch,high_pitch-9.90),dersonic_available_diametral_mm=hole_min-.6,
            kemet_worst_pitch_difference_mm=max(10.40-low_pitch,high_pitch-9.60),kemet_available_diametral_mm=hole_min-.65),
        board_body=body_data,vertical=dict(tray_internal_mm=81,local_main_mounting_plane_measured=False,pcb_thick_max_mm=1.76,
            maximum_underboard_gap_if_body_just_touches_flat_lid_mm={"Dersonic":81-1.76-18.5,"KEMET":81-1.76-9.1},
            limit="Subtract bottom clearance, PCB thickness, installed part height, local lid features and service allowance from the 81 mm inner height. Main stand-off, lid hardware, nearby fitted board parts and wires need physical confirmation."),
        sources=dict(dersonic_approval=source["mainland_observations"][0]["pdf_url"],dersonic_sha256=source["mainland_observations"][0]["pdf_sha256"],
            dersonic_offer=source["mainland_observations"][0]["url"],kemet_drawing="https://search.kemet.com/component-documentation/download/specsheet/R76QF0470DQ00J",
            kemet_global="https://www.digikey.com/en/products/detail/kemet/R76QF0470DQ00J/13176583",kemet_mainland="https://item.szlcsc.com/4353347.html",
            exact_630V_7p5mm_alternative="https://www.vishay.com/doc?28183",forming_reference="https://nepp.nasa.gov/docuploads/06AA01BA-FC7E-4094-AE829CE371A7B05D/NASA-STD-8739.3.pdf#page=40",
            shop_tolerance="https://jlcpcb.com/capabilities/pcb-capabilities",chassis="engineering/whole-amp/three-board-layout/chassis.json",
            socket_approach="engineering/whole-amp/three-board-layout/review/tray-checks.json",
            vertical_limits="engineering/whole-amp/three-board-layout/review/pa-bank-stack.json"))


if __name__ == "__main__":
    print(json.dumps(main(),indent=2,ensure_ascii=False,allow_nan=False))
