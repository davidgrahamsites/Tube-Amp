"""Compare front-row floor positions for the loose-winding return candidate."""
from hashlib import sha256
import json
from math import hypot, sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
REVIEW = HERE / "review"
INCH = 25.4


def fit_interval(wall, sign, center_x, delta_z, radius, width):
    """Measure away from the neighboring box towards the speaker axis."""
    edge = sqrt(radius**2 - delta_z**2)
    runway = sign * (center_x - wall) - edge
    travel = runway - width
    result = {"free_width_mm": runway, "width_left_mm": travel, "body_clears": travel > 0}
    if travel > 0:
        # Moving away from the box increases one gap and decreases the other.
        lo, hi = 0.0, travel
        for _ in range(55):
            distance = (lo + hi) / 2
            x_near_speaker = wall + sign * (distance + width)
            basket_gap = hypot(center_x - x_near_speaker, delta_z) - radius
            if basket_gap > distance:
                lo = distance
            else:
                hi = distance
        x0 = wall + lo if sign == 1 else wall - lo - width
        result.update(left_edge_mm=x0, best_equal_gap_mm=lo)
    return result


def study():
    register = HERE / "fit-register.json"
    projection = REVIEW / "floor-transformer.json"
    data = json.loads(register.read_text())
    floor = json.loads(projection.read_text())
    mounting = data["floor_transformer_trial"]
    candidate = data["effects_transformer_floor_trial"]
    floor_row = next(r for r in floor["rows"] if r["transformer"]["side"] == "left"
                     and r["across"] == candidate["trial_mains_orientation"])
    mains = floor_row["transformer"]
    mains_right = mains["left_mm"] + mains["width_mm"]
    strip_width = mounting["depth_trial"]["trial_plug_and_bend_strip_mm"]
    pan_width = data["tank_received"]["mechanical_measurements"]["T2_max_width_mm"]
    pan_right = data["baffle"]["width_mm"] - mounting["offset_from_side_mm"]
    strip_left = pan_right - pan_width - strip_width
    x, z, reference_radius = floor["speaker_circle_x_z_radius_mm"]
    speaker = data["speaker_adapter_option"]
    dims = candidate["drawing_body_in"]
    width, depth = INCH * dims["width"], INCH * max(dims["depth"], candidate["series_depth_in"])
    height = INCH * dims["height"]
    y0 = candidate["trial_front_offset_mm"]
    z0 = mains["base_mm"]
    delta_z = z - (z0 + height)
    speaker_depth = speaker["adapter_thickness_mm"] + max(speaker["depth_current_mm"], speaker["depth_earlier_mm"])
    row_end = y0 + max(width, depth)
    old_depth = mounting["depth_trial"]
    pan_height = data["tank_received"]["mechanical_measurements"]["T3_max_height_mm"]
    tank_base = mounting["tank_base_above_drawing_bottom_mm"]
    tank_length = data["tank_received"]["mechanical_measurements"]["T1_max_length_mm"]
    if not (speaker["adapter_thickness_mm"] < y0 < row_end
            < min(old_depth["reference_basket_depth_including_gasket_mm"], speaker_depth)
            and z0 < tank_base + pan_height
            and y0 < old_depth["front_offset_mm"] + min(floor_row["transformer_depth_mm"], tank_length)
            and 0 < delta_z < min(reference_radius, speaker["frame_diameter_mm"] / 2)):
        raise ValueError("Recheck the trial depth and height before using the projected sections.")
    rows = []
    for driver, r in ((speaker["driver"], speaker["frame_diameter_mm"] / 2),
                      (data["speaker_reference"]["mpn"], reference_radius)):
        for side, border, sign in (("mains", mains_right, 1), ("tank_cable_strip", strip_left, -1)):
            for across, along in ((width, depth), (depth, width)):
                result = fit_interval(border,sign,x,delta_z,r,across)
                rows.append({"speaker":driver,"neighbor":side,"width_mm":across,"depth_mm":along,**result})
    clear_depth = data["cabinet"]["user_measurements"]["B_rear_edge_depth_mm"]
    rear = clear_depth - speaker_depth - old_depth["rear_reserve_mm"]
    return {"checkpoint":"CB-460","hardware_verified":False,"physical_position_selected":False,
            "inputs_sha256":{p.name:sha256(p.read_bytes()).hexdigest() for p in (register,projection)},
            "body_mm":[width,depth,height],"mains_right_x_mm":mains_right,"cable_strip_left_x_mm":strip_left,
            "speaker_axis_xz_mm":[x,z],"mains_box_xzwh_mm":[mains["left_mm"],z0,mains["width_mm"],mains["height_mm"]],
            "tank_box_xzwh_mm":[pan_right-pan_width, tank_base, pan_width, pan_height],
            "trial_yz_mm":[y0,z0],"speakers_radius_mm":[speaker["frame_diameter_mm"]/2,reference_radius],
            "check_entire_body_behind_speaker":{"reported_baffle_to_rear_edge_mm":clear_depth,"larger_speaker_projection_mm":speaker_depth,
              "rear_reserve_mm":old_depth["rear_reserve_mm"],"available_mm":rear,"narrowest_body_dimension_in_floor_plane_mm":min(width,depth)},
            "scope":"Rectangular component envelopes, conservative speaker cylinders and the existing drawing datums. Front-row horizontal travel at contact and actual shortest equal gaps are different quantities.", "cases":rows}


if __name__ == "__main__":
    report = study()
    (REVIEW / "effects-transformer-floor.json").write_text(json.dumps(report, indent=2) + "\n")
    print(sum(row["body_clears"] for row in report["cases"]), "of", len(report["cases"]), "floor cases clear")
