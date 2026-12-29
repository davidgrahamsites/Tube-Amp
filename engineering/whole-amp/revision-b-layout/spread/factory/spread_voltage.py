"""Estimate the B_RECT to ground RMS interval from the two matched voltage moments."""
import argparse
from math import hypot, sqrt
from spread_plan import E, LAYOUT, OUT as PARENT, RESULT, read, sha
from spread_build import save


def ac(card):
    assert card["rms_V"]>=abs(card["mean_V"])
    return sqrt(card["rms_V"]**2-card["mean_V"]**2)


def sample():
    terminal = read(PARENT/"crossing-stress.json")
    thickness = read(PARENT/"trace-projections.json")["through_dielectric_mm"]
    separation = thickness[5]
    assert separation==.20 and sum(thickness[3:5])==.43
    drawing = read(RESULT/"spacing.json")
    areas = [f["area_mm2"] for f in drawing["adjacent_fills"]["B_RECT/In5.Cu"] if f["net"]=="GND"]
    assert areas==[20.239956]
    windows = []
    for r in terminal["warm_windows"]:
        name = r["file"]
        path = E/name
        assert sha(path)==terminal["sources"][str(path.relative_to(LAYOUT.parent))]
        record = read(path)
        w = next(k for k in record["windows"] if k["end_s"]==r["end_s"])
        c = w["cards"]["C29"]
        d = w["cards"]["Rstart"]
        assert c["nodes"]==["b_main","0"] and d["nodes"]==["charge","b_main"]
        assert d["rms_V"]==r["rect_minus_raw_rms_V"]
        mean = c["mean_V"]+d["mean_V"]
        a,b = ac(c),ac(d)
        lower,upper = hypot(mean,a-b),hypot(mean,a+b)
        windows.append(dict(file=name,end_s=w["end_s"],raw_mean_V=c["mean_V"],
                            rect_minus_raw_mean_V=d["mean_V"],raw_ac_V=a,rect_minus_raw_ac_V=b,
                            rect_mean_V=mean,rect_RMS_lower_V=lower,rect_RMS_upper_V=upper,
                            gradient_RMS_upper_V_per_mm=upper/separation))
    assert len(windows)==30
    largest = max(windows,key=lambda r:r["rect_RMS_upper_V"])
    assert largest["rect_RMS_lower_V"]==max(r["rect_RMS_lower_V"] for r in windows)
    return dict(pcb_hash=drawing["pcb_hash"], sources={p.name:sha(p) for p in
        [PARENT/"crossing-stress.json",PARENT/"trace-projections.json",RESULT/"spacing.json"]},
        overlap_mm2=areas[0],nominal_thickness_mm=separation,largest_warm_RMS=largest,
        windows=windows,limits="Circuit terminals. No track drops, transient peaks, faults or laminate assessment.",
        hardware_verified=False, release=False)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--record",action="store_true")
    args = cli.parse_args()
    data = sample()
    path = RESULT/"voltage.json"
    if args.record:
        save(path,data)
    assert read(path)==data
    print(data["largest_warm_RMS"])

