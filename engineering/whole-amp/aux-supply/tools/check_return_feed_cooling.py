"""Repeat the three limiting U7 heat cases at a 2.90 K/W shared-sink target."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json

from check_return_driver_feed import FEED_LIMITS, RESULTS, evaluate, limiting_corners, rectifier_jobs


def main():
    files = [RESULTS/n for n in ("return-driver-feed.json","dual-cutoff-feed.json","fused-bank-feed.json","repacked-bank-copper.json")]
    previous, base, fused, mesh = [json.loads(p.read_text()) for p in files]
    hot, = [s for s in fused["scenarios"] if s["name"]=="heat at improved sink"]
    low = limiting_corners(base,fused,mesh)[0][2]
    lead = hot["external_ohm_per_branch"]
    wiring = dict(lead=lead,delivery=(lead,)*3,arms=tuple({key:0. for key in group} for group in low["arms"]),
                  common=(0.,0.),winding_C=hot["winding_C"],iq_A=hot["eFuse_iq_A"],
                  series_ohm=hot["assumed_eFuse_on_ohm"],sink_K_W=hot["U4_sink_to_air_K_W"],shared_sink_K_W=2.90)
    jobs = rectifier_jobs()
    repeats = []
    for row in previous["rows"]:
        if row["extra_positive_A"] and any(not f["checks"]["regulator_temperature"] for f in row["feeds"].values()):
            assert row["path"] == "least-loss heating"
            i, = [i for i,b in enumerate(hot["rows"]) if b["deck_sha256"]==row["base_sha256"]]
            repeats.append((row,(row["path"],jobs[i],hot["rows"][i],wiring,row["extra_positive_A"])))
    assert len(repeats)==3
    with ProcessPoolExecutor(max_workers=2) as pool:
        revised=list(pool.map(evaluate,[job for row, job in repeats]))
    for (prior,_),new in zip(repeats,revised,strict=True):
        assert prior["deck_sha256"]==new["deck_sha256"]
        for r,_ in FEED_LIMITS:
            a,b=(row["feeds"][str(r)] for row in (prior,new))
            assert abs(a["U4_min_V"]-b["U4_min_V"])<1e-6
            assert all(b["junction_C"][ref]<=a["junction_C"][ref]+1e-6 for ref in a["junction_C"])
    changed={r["deck_sha256"]:r for r in revised}
    electrical=[changed.get(r["deck_sha256"],r) for r in previous["rows"] if r["extra_positive_A"]]
    summary={str(r):dict(cases=len(electrical),screens_clear=sum(c["feeds"][str(r)]["all_pass"] for c in electrical),
                         upper_bound_C={ref:max(c["feeds"][str(r)]["junction_C"][ref] for c in electrical) for ref in ("U4","U5","U6","U7")})
             for r,_ in FEED_LIMITS}
    result=dict(checkpoint="CB-381",hardware_verified=False,source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in files},
                revised_shared_sink_K_W=2.90,rows=revised,summary=summary,
                scope="Three electrically identical decks re-evaluated at the new shared cooling coefficient. Other temperatures retain their verified upper bounds at 3.10 K/W: decreasing the coefficient lowers the temperature term for nonnegative regulator dissipation. Cross-coupling, mounting interfaces, inlet 70 C, and worst-case electrical drops remain as modeled.")
    (RESULTS/"return-feed-cooling.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
