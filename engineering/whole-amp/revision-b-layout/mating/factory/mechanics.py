"""Independent top-view sweep, lead form and handoff limits. All dimensions in mm."""
from math import hypot, pi, sqrt, sin, cos, radians
import argparse
import json
from work import B1, E, HERE, OUT, PLAN, SOURCE, read, sha
from bend import section, turn


def edges(area, body):
    a,b,c,d = area
    u,v,w,x = body
    return (u-c, a-w, v-d, b-x)


def distance(area, body):
    right, left, below, above = edges(area, body)
    return hypot(max(right, left, 0), max(below, above, 0))


def sweep(parts, depth, toward, dims):
    x0,y0,x1,y1 = parts["J1109"]["box"]
    x,y = (x0+x1)/2,(y0+y1)/2
    face = x + toward * dims["header_length"] / 2
    h = dims["plug_width"]/2
    lo,hi = sorted([face, face + toward*depth])
    area = (lo,y-h,hi,y+h)
    gaps = []
    limits = [[],[],[],[]]
    for name, part in parts.items():
        if name == "J1109": continue
        body = part["box"]
        if name.startswith("H"):
            i,j,_ = part["origin"]
            body = [i-4.25,j-4.25,i+4.25,j+4.25]
        gap = distance(area, body)
        gaps.append((round(gap,5),name))
        for k, value in enumerate(edges(area,body)):
            if value < 0: continue
            if max(edges(area, body)[2:] if k<2 else edges(area, body)[:2]) <= 0:
                limits[k].append((round(value,5), name))
    return dict(projection_mm=depth, direction=toward,
                box=[round(z,5) for z in area], nearest=sorted(gaps)[:8],
                nearest_by_side={k:min(v, default=None) for k,v in zip(("right","left","below","above"), limits)},
                overlaps=sorted(r for g,r in gaps if not g))


def screen(parts, dims):
    full = dims["plug_length"]
    minimum = round(full-dims["header_length"], 4)
    return {face+"_"+test:sweep(parts,span,toward,dims)
            for face,toward in (("left",-1),("right",1))
            for test,span in (("minimum", minimum),("full", full))}


def formed(dims):
    p = read(PLAN)["diode_pitch_mm"]
    d = dims["diode"]
    run = (p-d["length"])/2
    def free(h, radius):
        return round(run+h+(pi/2-2)*radius,4)
    low, mid, high = d["axis"]
    rmin, r, rmax = d["radius"]
    return dict(pitch=p, run=round(run,4), straight_min=round(run-rmax,4),
                lead_nominal=free(mid,r), lead_low=free(low,rmax), lead_high=free(high,rmin),
                body_min=round(low-d["diameter"]/2,4), body_max=round(high+d["diameter"]/2,4),
                min_diametral_slack=round(d["hole"]-d["hole_tolerance"]-d["tail"],4),
                min_annulus=round((d["land"]-d["hole"]-d["hole_tolerance"])/2,4))



def g_series(parts, names, dims):
    """Use every named vertical mating plug in the changed area."""
    bodies = {}
    for ref, index in names.items():
        item = parts[ref]
        a,b,c,d = item["box"]
        x,y = (a+c)/2,(b+d)/2
        width = dims["G_width"][str(index)]
        span = dims["G_thickness"]
        if item["origin"][2] % 180:
            width,span = span,width
        bodies[ref] = [round(q,5) for q in (x-width/2,y-span/2,x+width/2,y+span/2)]
    return bodies


def neighbors(parts, bodies):
    """Compare each vertical plug with its neighbors, including other plugs."""
    envelope = {name:p["box"] for name,p in parts.items()}
    result = {}
    for n, area in bodies.items():
        checks = [(round(distance(area,b),5),r,"courtyard") for r,b in envelope.items() if n != r]
        checks.extend((round(distance(area,b),5),r,"plug") for r,b in bodies.items() if n != r)
        result[n] = dict(box=area, close=sorted(checks)[:5],
                         conflicts=sorted(r for gap,r,_ in checks if gap == 0))
    return result


def resistance_to_motion(lead_in, dims, extra, limit):
    """Geometric example only. Wire exits horizontally and turns up about the Y axis."""
    wire = dims["wire_example"]
    pitch = wire["radius"]
    outer = wire["od"]/2
    span = lead_in + pitch + outer
    height = wire["exit"] + pitch + outer
    return dict(span=span, height=height, at_full_withdrawal=round(extra-span,5),
                overlap_required=round(max(span-extra,0),5), elevation_margin=round(limit-height,5))


def mechanical(parts, dims):
    screen_result = screen(parts, dims)
    bodies = g_series(parts, dims["G_poles"], dims)
    limits = screen_result["left_full"]
    body_gaps = sorted([round(distance(limits["box"], a),5), n] for n,a in bodies.items())
    f = read(B1 / "fit/trial.json")
    z = f["main"][2]-f["power"][2]-f["thickness"]-f["tail_below_board"]
    limit = z-f["required_vertical_trial"]
    add = min(body_gaps[0][0],limits["nearest_by_side"]["left"][0])
    gx,gy,hx,hy = parts["J1109"]["box"]
    body = [(gx+hx-dims["header_length"])/2, (gy+hy-dims["header_width"])/2,
            (gx+hx+dims["header_length"])/2, (gy+hy+dims["header_width"])/2]
    gaps = sorted((round(distance(body,v["box"]),5), n)
                  for n,v in parts.items() if n!="J1109")
    screen_result["housing"] = dict(box=body, nearest=gaps[:5])
    angle = radians(1)
    growth = dims["plug_length"]*sin(angle) + dims["plug_width"]*(cos(angle)-1)/2
    screen_result["drift_at_one_degree"] = round(growth,5)
    screen_result["G"] = neighbors(parts, bodies)
    screen_result["sweep_to_G"] = body_gaps
    screen_result["wire_example"] = resistance_to_motion(dims["wire_example"]["straight"],dims,add,limit)
    screen_result["two_bends"] = turn(dims["wire_example"], dims["plug_height"], limit, add)
    screen_result["z"] = dict(free=round(z,4), limit=round(limit,4),
                              max_plug_lift=round(limit-dims["plug_height"],4))
    return screen_result


def go():
    base = read(E / "power-geometry.json")
    check = read(OUT / "checks.json")
    assert sha(SOURCE) == base["pcb_hash"] == check["inputs"][SOURCE.name]
    assert sha(PLAN) == check["inputs"][PLAN.name]
    assert base["parts"]["J1109"] == check["audit"]["header"]
    old = base["parts"]
    new = {**old, **check["audit"]["changed"]}
    dims = read(HERE / "dimensions.json")
    before,after = mechanical(old,dims), mechanical(new,dims)
    assert before["left_minimum"]["overlaps"] and before["right_minimum"]["overlaps"]
    assert after["right_minimum"]["overlaps"] and not after["left_full"]["overlaps"]
    result = dict(B1=before, trial=after, input_sha=sha(HERE / "dimensions.json"),
                  verified_board=check["audit"]["board_hash"], release=False,
                  hardware_verified=False, formed=formed(dims))
    import distances
    result["clearances"] = distances.check(new)
    assert all(not after["G"][k]["conflicts"] for k in ("J1106", "J1107"))
    assert after["sweep_to_G"][0][0] > 0
    # Earlier trial projected two opposed vertical headers on this same centered model.
    first = [159.5,13.285,174.5,49.385]
    test = [170.4,15.325,185.4,28.565]
    assert not distance(first,test)
    result["rejected"] = dict(early_shift_mm=-.50, clock_gap_mm=5.1353, reset_gap_mm=5.2700,
                               minimum_mm=5.5, vertical_plug_boxes=[first,test],
                               vertical_overlap=round(first[2]-test[0],4),
                               bank_shift=8.5, bank_lower_center=108.5, contour_y=108)
    p = new["J1109"]["pads"]
    rows = [r for r in p if r[0]]
    first, second = [r for r in rows if r[0]=="1"], [r for r in rows if r[0]=="2"]
    assert len(first)==len(second)==4
    assert all(r[1]=="HV_A" for r in first) and all(r[1]=="HV_B" for r in second)
    w = dims["header_pin_square"]
    result["J1109"] = dict(pad_gap_mm=round(second[0][3]-first[0][3]-first[0][5],5),
                            nominal_hole_slack=round(first[0][7]-w*sqrt(2),5),
                            square_pad=next(r for r in first if not r[6]))
    return result,old,new


if __name__ == "__main__":
    from drawing import svg, neighboring
    cli = argparse.ArgumentParser()
    cli.add_argument("--record", action="store_true")
    output = cli.parse_args().record
    result,old,new = go()
    for name, text in (("sweep.json",json.dumps(result, indent=2)+"\n"),
                       ("withdrawal.svg",svg(old,new,result)),
                       ("neighbors.svg",neighboring(new,result)),
                       ("bend.svg",section(read(HERE / "dimensions.json"),result))):
        if output:
            (OUT/name).write_text(text)
        else:
            assert (OUT/name).read_text() == text, name
    print(result["trial"]["left_full"], result["trial"]["wire_example"])

