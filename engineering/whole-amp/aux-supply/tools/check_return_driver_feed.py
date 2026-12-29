"""Compare U4 feed resistance under the switching-driver load and cooling limits."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json

from check_return_transformer_load import RESULTS, limiting_corners, rectifier_jobs, simulate_supply

RESISTANCES = (7.2, 7.5, 7.8)
FEED_LIMITS = [(r,1.01*1.006*(1.005+.10/r)-1) for r in RESISTANCES]


def evaluate(args):
    kind, job, baseline, wiring, amps = args
    row = simulate_supply(job,wiring,"positive_regulated",amps,FEED_LIMITS)
    for side, delta in (("IP",amps),("IN",0.)):
        assert abs(row["load_A"][side]-baseline["load_A"][side]-delta) < 1e-6
    if amps == 0:
        assert row["deck_sha256"] == baseline["deck_sha256"]
        assert abs(row["feed_trials"]["7.8"]["U4_min_V"]-baseline["feed_trials"]["7.8"]["U4_min_V"]) < 1e-6
    return describe_feed(kind, baseline, wiring, amps, row)


def describe_feed(kind, baseline, wiring, amps, row):
    feeds = {}
    for r in RESISTANCES:
        f = row["feed_trials"][str(r)]
        u4 = f["U4_min_V"]-wiring.get("iq_A",.0034)*wiring.get("series_ohm",.24)
        checks = dict(control_headroom=u4>=13, regulator_temperature=max(f["junction_C"].values())<=97)
        # Lossy paths bound minima; the least-loss path bounds heat and maxima.
        checks.update(positive_voltage=(row["board_positive_min_V"]>=16 and row["board_positive_max_V"]<=27),
                      negative_voltage=(row["board_negative_min_V"]>=17.5 and row["board_negative_max_V"]<=30),
                      winding_current=row["winding_rms_A"]<=3.33)
        feeds[str(r)] = dict(U4_min_V=u4, junction_C=f["junction_C"], checks=checks, all_pass=all(checks.values()))
    return dict(path=kind,load_profile=row["load"],mains_V=row["mains_V"],curve=row["curve"],
                extra_positive_A=amps,deck_sha256=row["deck_sha256"],base_sha256=baseline["deck_sha256"],
                winding_rms_A=row["winding_rms_A"],positive_range_V=[row["board_positive_min_V"],row["board_positive_max_V"]],
                negative_magnitude_range_V=[row["board_negative_min_V"],row["board_negative_max_V"]],
                KCL_residual_A=row["kcl_error_A"],feeds=feeds)


def main():
    sources=[RESULTS/n for n in ("return-switching-budget.json","dual-cutoff-feed.json","fused-bank-feed.json","repacked-bank-copper.json")]
    load, base, fused, mesh = [json.loads(p.read_text()) for p in sources]
    added=load["full_tone_15V_A"]+.20/15
    lossy=limiting_corners(base,fused,mesh)[0][2]
    hot, = [s for s in fused["scenarios"] if s["name"]=="heat at improved sink"]
    lead=hot["external_ohm_per_branch"]
    heat=dict(lead=lead,delivery=(lead,)*3,arms=tuple({key:0. for key in group} for group in lossy["arms"]),
              common=(0.,0.),winding_C=hot["winding_C"],iq_A=hot["eFuse_iq_A"],series_ohm=hot["assumed_eFuse_on_ohm"],
              sink_K_W=hot["U4_sink_to_air_K_W"])
    trials=[]
    jobs=rectifier_jobs()
    for name, previous, wiring in [("loaded wiring",base["rows"],lossy),("least-loss heating",hot["rows"],heat)]:
        assert len(jobs)==len(previous)==36
        trials.append((name,jobs[0],previous[0],wiring,0.))
        trials.extend((name,j,r,wiring,added) for j,r in zip(jobs,previous,strict=True))
    with ProcessPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(evaluate,trials))
    tests=[r for r in results if r["extra_positive_A"]]
    summary={}
    for resistance in RESISTANCES:
        k=str(resistance)
        cases=[r["feeds"][k] for r in tests]
        summary[k]=dict(passed=sum(c["all_pass"] for c in cases),cases=len(cases),
                        U4_min_V=min(c["U4_min_V"] for c in cases),
                        hottest_C={ref:max(c["junction_C"][ref] for c in cases) for ref in cases[0]["junction_C"]},
                        failures={s:sum(not c["checks"][s] for c in cases) for s in cases[0]["checks"]})
    out=dict(checkpoint="CB-381",hardware_verified=False,source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in sources},
             scope="36 historical load/line/diode combinations at each of two wiring and thermal limits, plus two exact controls. 0.20 W loss sensitivity on top of the estimated 20 kHz bridge load. Feed and source supply screens only. The alternate feed still requires electronic-fuse fault and pulse qualification.",
             added_15V_A=added,feed_summary=summary,rows=results)
    (RESULTS/"return-driver-feed.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
