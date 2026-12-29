"""Read matched terminal differences. Keep warm, cold and fault cases distinct."""
import argparse
import json
from math import isclose
from work import B1, E, OUT, read, sha


def warm(path, row, thickness):
    assert row["reader_hash"] == sha(B1 / "heat/waveforms.py")
    assert not row["hardware_verified"] and not row["release"]
    assert len(row["windows"]) == 2
    for w in row["windows"]:
        assert isclose(w["span_s"], .100)
        c = w["cards"]
        assert c["D4"]["nodes"][1] == c["D6"]["nodes"][1] == "cb506_rect_out"
        assert c["C29"]["nodes"] == ["b_main","0"] and c["C26"]["nodes"] == ["b_screen","0"]
        start = c["Rstart"]
        close = c["Rclose2"]
        catch = c["Dcatch"]
        spare = c["Dspare"]
        assert start["nodes"] == close["nodes"] == ["charge","b_main"]
        assert catch["nodes"] == spare["nodes"] == ["guard","b_main"]
        assert float(start["value"]) == 680 and float(close["value"]) == .5
        for key in ("rms_V","mean_V"):
            assert isclose(start[key],close[key]) and isclose(catch[key],spare[key])
        peak = 680 * start["peak_A"]
        assert isclose(peak, .5 * close["peak_A"])
        assert isclose(catch["mean_V"], w["nodes"]["b_screen"]["mean"]-w["nodes"]["b_main"]["mean"], abs_tol=1.e-7)
        yield dict(file=path.name, end_s=w["end_s"], line_V=row["line_V"], samples=w["samples"],
                   rect_minus_raw_mean_V=start["mean_V"], rect_minus_raw_rms_V=start["rms_V"],
                   rect_minus_raw_abs_peak_V=peak, rect_peak_V_per_mm=peak/thickness,
                   screen_minus_raw_mean_V=catch["mean_V"], screen_minus_raw_rms_V=catch["rms_V"],
                   screen_rms_V_per_mm=catch["rms_V"]/thickness, screen_minus_raw_abs_peak_V=None)


def review():
    root = B1.parent
    tools = root / "tools"
    deck = tools / "check_mable_parallel_rating.py"
    reader = B1 / "heat/waveforms.py"
    pulse = tools / "check_ht_precharge.py"
    start = root / "simulation/parallel-reservoir-start.json"
    legacy = root / "simulation/ht-voltage-permit.json"
    weld = root / "revision-b/evidence/weld.json"
    cross = OUT / "trace-projections.json"
    template = deck.read_text()
    for line in ("Vcharge cb506_rect_out charge 0","Vcatch b_screen guard 0"):
        assert line in template
    assert "contact=read('v(charge)')[start:]-rail" in pulse.read_text()
    assert "diff=read('v(screen)')[start:]-rail" in pulse.read_text()
    assert "guard_peak_reverse_V=float(max(-diff))" in pulse.read_text()
    report = read(cross)
    other = [x for x in report["projections"] if x["adjacent_insulator_mm"]]
    assert len(other)==2 and {r["adjacent_insulator_mm"] for r in other}=={.18}
    t = other[0]["adjacent_insulator_mm"]
    files = [cross, reader, deck, pulse, start, legacy, weld, root/"revision-b/power/weld.py",
             tools/"check_charge_agreement.py", tools/"check_parallel_reservoir_start.py"]
    windows = []
    for group in ("waves","clean","half","drive","quiet"):
        for path in sorted(E.glob(f"loss-{group}-*.json")):
            row = read(path)
            assert sha(root / "revision-b/evidence" / row["reference"]) == row["reference_hash"]
            windows.extend(warm(path,row,t))
            files.append(path)
    assert len(windows)==30
    largest = {}
    for k in ("rect_minus_raw_rms_V","rect_minus_raw_abs_peak_V","screen_minus_raw_rms_V"):
        w = max(windows,key=lambda x:x[k])
        largest[k] = dict(file=w["file"], end_s=w["end_s"], value=w[k], V_per_mm=w[k]/t)
    # CB-481 retains only the last line cycle before each command.
    job = read(start)
    assert job["checkpoint"]=="CB-481" and job["nominal_parallel_uF"]==112
    stages = job["rows"]+[r["result"] for r in job["refined"]]
    assert len(stages)==66 and all(not r["series_control"] for r in stages)
    cold = []
    for i in (0,1):
        j = max(range(len(stages)),key=lambda x:stages[x]["stages"][i]["peak_V"])
        v = stages[j]["stages"][i]["peak_V"]
        cold.append(dict(stage=i+1, row_index=j, mains_V=stages[j]["mains_V"], abs_peak_V=v, V_per_mm=v/t))
    # This earlier series-bank control has a complete precharge peak. It does not qualify B1.
    old = read(legacy)
    assert old["checkpoint"]=="CB-270"
    ref = max(old["results"],key=lambda x:x["unrestricted"]["contact_abs_peak_V"])
    record = ref["unrestricted"]
    v = record["contact_abs_peak_V"]
    before = dict(profile=ref["profile"], selector_V=record["nominal_V"], line_scale=ref["line_scale"],
                  phase_deg=record["phase_deg"], R_ohm=record["resistor_ohm"], abs_peak_V=v, V_per_mm=v/t)
    rows = read(weld)["rows"]
    assert len(rows)==36
    faults = []
    for n in (0,1,2):
        ix = max((i for i,x in enumerate(rows) if x["case"]["paths"]==n),
                 key=lambda i:rows[i]["guard_peak_reverse_V"])
        row = rows[ix]
        v = row["guard_peak_reverse_V"]
        faults.append(dict(index=ix, case=row["case"], raw_minus_screen_peak_V=v, V_per_mm=v/t))
    return dict(pcb_sha256=report["pcb_sha256"], sources={str(p.relative_to(root)):sha(p) for p in files},
                nominal_layer_mm=t, warm_maximum=largest, warm_windows=windows, CB481_one_cycle=cold,
                CB270_legacy_control=before, revision_B_weld=faults,
                limits=["Circuit terminal values exclude track voltage drops.",
                        "Warm screen peak and complete B1 cold precharge peak are unavailable.",
                        "Average voltage gradient only. No dielectric or transient qualification."],
                hardware_verified=False, release=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--record",action="store_true")
    args = cli.parse_args()
    data = review()
    path = OUT / "crossing-stress.json"
    if args.record:
        path.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")
    assert read(path)==data
    print(data["warm_maximum"], data["CB481_one_cycle"], data["revision_B_weld"][-1])

