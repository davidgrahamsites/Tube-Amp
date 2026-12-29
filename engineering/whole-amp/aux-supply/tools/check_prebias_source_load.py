"""CB-439. Compare two feeds for the isolated 24 V pre-bias converter."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json

import reservoir_delivery
import screen_envelope
from check_return_driver_feed import FEED_LIMITS, describe_feed, simulate_supply
from check_return_mode_feed import trial_manifest
from check_return_protection_margin import U4_SINK_K_W, U5_FEED_OHM
from check_return_wire_feed import RESULTS

CONVERTER_A = .050
READOUT_A = .010
RETURN_A = .001
CONTROL = RESULTS.parents[1] / "simulation/control-supply-total.json"
PARENT = RESULTS / "return-wire-feed.json"


def run(job):
    index, route, method, case, parent = job
    (name, original, baseline, wire, _), _ = case
    reservoir, selector, profile, curve, *rest = original
    # The +15 V audio load from CB-434 is retained. Incrementing both audio
    # regulator loads and subtracting the extra 1 mA from U6 leaves only U7
    # with the output-return allowance, including its regulator dissipation.
    audio = parent["audio_A"] - RETURN_A
    profile = dict(profile, audio_each_rail_A=profile["audio_each_rail_A"] + RETURN_A,
                   logic_5V_A=profile["logic_5V_A"] + parent["held_A"])
    extra = READOUT_A + (CONVERTER_A if route == "auxiliary raw" else 0.)
    watts = parent["gate_input_W_each"]
    reservoir = dict(reservoir,
                     charger_input_A_each=reservoir["charger_input_A_each"] + watts/16 + parent["new_raw_control_A"] + extra,
                     negative_charger_A=reservoir["negative_charger_A"] + watts/17.5)
    wire = dict(wire, sink_K_W=U4_SINK_K_W)
    source_deck = screen_envelope.deck
    source_load = screen_envelope.spice.load
    source_compare = reservoir_delivery.compare

    def configured(contract, scenario, step):
        text = source_deck(contract, scenario, step/2 if method == "trap_half" else step)
        assert text.count("method=trap") == 1
        return text.replace("method=trap", "method=gear trtol=7" if method == "gear" else "method=trap trtol=7")

    def with_feed(*args, **kwargs):
        return source_compare(*args, **kwargs, u5_feed_ohm=U5_FEED_OHM)

    for tol in ("reltol=1e-7 abstol=1e-11 vntol=1e-8", "reltol=1e-8 abstol=1e-12 vntol=1e-9",
                "reltol=1e-9 abstol=1e-13 vntol=1e-10"):
        def load(text):
            return source_load(text.replace("reltol=1e-9 abstol=1e-13 vntol=1e-10",tol))
        try:
            with patch.object(screen_envelope,"deck",configured), patch.object(screen_envelope.spice,"load",load), patch.object(reservoir_delivery,"compare",with_feed):
                result=simulate_supply((reservoir, selector, profile, curve, *rest),wire,"positive_regulated",audio,FEED_LIMITS)
            break
        except AssertionError as e:
            if "Timestep too small" not in str(e) or tol.startswith("reltol=1e-9"):
                raise
    assert result["kcl_error_A"] < 1e-5
    for key,delta in (("IP",extra),("IN",RETURN_A)):
        assert abs(result["load_A"][key] - parent["load_A"][key] - delta) < 1e-6
    described=describe_feed(name,baseline,wire,audio,result)
    feed=described["feeds"]["7.2"]
    checks=dict(feed["checks"],U5_headroom=result["U5_input_min_V"]>=8)
    return dict(index=index,route=route,mains_V=result["mains_V"],
                path=name,load=result["load"],method=method,positive_V=described["positive_range_V"],
                negative_V=described["negative_magnitude_range_V"],U4_min_V=feed["U4_min_V"],
                U5_min_V=result["U5_input_min_V"],winding_A=result["winding_rms_A"],
                junction_C=feed["junction_C"],checks=checks,passed=all(checks.values()),
                load_A=result["load_A"],deck_sha256=result["deck_sha256"])


def main():
    parents=json.loads(PARENT.read_bytes())["rows"]
    cases=trial_manifest()[3]["mode_load"]
    jobs=[(i,route,"gear",case,parents[i]) for route in ("auxiliary raw","control 24 V") for i,case in enumerate(cases)]
    with ProcessPoolExecutor(max_workers=5) as pool:
        rows=[]
        for f in as_completed([pool.submit(run,job) for job in jobs]):
            rows.append(f.result())
            if len(rows)%24==0:print(len(rows),"/",len(jobs),flush=True)
        rows.sort(key=lambda r:(r["route"],r["index"]))
        ref=[]
        for route in ("auxiliary raw","control 24 V"):
            group=[r for r in rows if r["route"]==route]
            chosen={min(group,key=lambda r:r["positive_V"][0])["index"],
                    max(group,key=lambda r:max(r["junction_C"].values()))["index"]}
            for i in sorted(chosen):
                r=pool.submit(run,(i,route,"trap_half",cases[i],parents[i])).result()
                assert r["checks"]==group[i]["checks"] and abs(r["U4_min_V"]-group[i]["U4_min_V"])<.005
                ref.append(r)
    controls=json.loads(CONTROL.read_bytes())
    budget=next(r for r in controls["budgets"] if r["part"]=="LRS-50-24" and r["thermal_fraction"]==.5)
    margins=[dict(rail_V=r["rail_V"],contactors=r["energized_contactors"],
                  power_margin_W=budget["budget_W"]-r["total_W"]-r["rail_V"]*CONVERTER_A,
                  current_margin_A=budget["budget_A"]-r["total_A"]-CONVERTER_A) for r in controls["rows"]]
    deps=[PARENT,CONTROL,Path(__file__),*trial_manifest()[0]]
    record=dict(checkpoint="CB-439",hardware_verified=False,allocations_A=dict(converter_input=CONVERTER_A,
                local_readout=READOUT_A,U7_return=RETURN_A),control_rows=margins,rows=rows,refinements=ref,
                source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in deps},
                scope="Settled endpoint simulation with simultaneous CB-434 loads. New input and output currents are budgets, not measured maxima. Startup, short circuits, regulator cross-domain leakage and converter EMC require separate evidence.")
    (RESULTS/"prebias-source-load.json").write_text(json.dumps(record,indent=1,allow_nan=False)+"\n")
    for route in ("auxiliary raw","control 24 V"):
        g=[r for r in rows if r["route"]==route]
        print(route,sum(r["passed"] for r in g),min(r["positive_V"][0] for r in g),max(max(r["junction_C"].values()) for r in g))


if __name__=="__main__":
    main()
