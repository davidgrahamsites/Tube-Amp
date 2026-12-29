"""Recheck the FB-512 split without changing any upstream result."""
import argparse
from hashlib import sha256
from pathlib import Path
from math import sqrt
import json
import guard

HERE=Path(__file__).resolve().parent
BASE=HERE.parent/"evidence/result.json"
OUTPUT=HERE/"evidence/limits.json"


def running(row):
    # After the initial 100 ms grant, start a fresh sliding 100 ms RUN guard.
    # Leave the 250 ms ceiling enabled across this transition.
    run_limit=2.
    true_max=run_limit/(1-guard.ERR)+guard.LIMIT_A**2*guard.OPEN_US*1e-6
    active=row["working_aux_A" if row["path"] else "working_main_A"]
    assert active**2*.1023*(1+guard.ERR)<run_limit
    first=row["event"]+active**2*.15
    scenarios=[]
    # 100 ms envelopes. A 1% fast clock still integrates at least 100 ms if
    # configured for 101.1 ms. Overlap uses the longer rolling ceiling.
    for gap in (0,.0001,.001,.005,.015,.025,.040,.100,.140,.200,.350,1,5,9.9):
        pair=row["two_unprotected"]
        if gap<=.04:
            bound=min(pair,row["latest_true"])
        else:
            # At >40 ms the whole second 100 ms packet falls within RUN.
            # Include healthy load just before the packet in the auxiliary comparison.
            bound=first+true_max
        assert bound<row["budget"]
        scenarios.append(bound)
    assert 0.1011/1.01>.1 and .2+.04<.25/1.01
    # The first event need not consume its entire allowed interval.
    # A RUN packet under the trip point can recur without this event timer seeing it.
    weak=.95*run_limit
    return dict(cases=len(scenarios),run_ceiling=true_max,largest_pair=max(scenarios),
                late_pair=first+true_max,working_observed=active**2*.1023*(1+guard.ERR),
                adverse_weak_A2s=weak,undetected_weak_count=int((row["budget"]-first)/weak)+1)


def release():
    # Use the faster 1% clock. After any trip remove every fresh-start grant.
    # No new AUX grant with a held request, missing permit or CPU power failure.
    checks=0
    accepted=0
    for supply in (0,1):
        for match in (0,1):
            for request_released in (0,1):
                for latch in (0,1):
                    for age in (0,1000,10000,10199,10200):
                        grant=supply and match and request_released and not latch and age>=10200
                        checks+=1
                        if grant:
                            assert (age-1)/1010>10
                            accepted+=1
    assert accepted==1
    return dict(cases=checks,granted=accepted,inhibited=checks-accepted)


def pressure(record):
    # Resistance target includes four hot FETs in a single live branch.
    main=record["working_main_A"]
    aux=record["working_aux_A"]
    watts=.08*(main**2+aux**2)
    peak=record["selector"]*1.1*sqrt(2)
    clamp=500
    v=peak+clamp+100
    assert v<.8*1200
    # A pure inductance is an adverse example, not a measured transformer.
    return dict(switch_steady_loss_W=watts,drop_main_V=.08*main,drop_aux_V=.08*aux,
                diode_or_clamp_V=clamp,device_stress_V=v,headroom_to_80pct_V=960-v,
                each_FET_pulse_J=.020*max(record["branches_A2s"]),
                magnet_examples=[dict(mH=L,J=.5*L*.001*80**2,decay_ms=L*80/clamp)
                                 for L in (1,10,100)])


def run():
    base=json.loads(BASE.read_text())["split"]
    routes=[]
    for x in base:
        for b in (0,1):
            y=guard.route(x["selector"],b,x)
            y["path"]=b
            y["pulses"]=guard.pulses(y)
            y["running"]=running(dict(x,**y))
            routes.append(y)
    return dict(source=sha256(BASE.read_bytes()).hexdigest(),hardware_verified=False,
                blind=guard.blind(),ratings=routes,failures=guard.failures(routes),
                reset=release(),path_costs=[pressure(r) for r in base])


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--save",action="store_true")
    a=run()
    data=json.dumps(a,allow_nan=False,indent=1,default=float)+"\n"
    if cli.parse_args().save:
        OUTPUT.write_text(data)
    if OUTPUT.read_text()!=data:
        raise SystemExit("Results differ. Check the input digest and guard limits.")
    print(a["blind"]["cases"],a["failures"],a["reset"])
    print([r["running"] for r in a["ratings"]],a["path_costs"])

