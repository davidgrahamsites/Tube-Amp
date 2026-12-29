"""CB-434. Compare a broken status wire with a broken READY or timer input."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
from unittest.mock import patch

import check_return_timing_veto as veto

RESULTS = veto.RESULTS
STATUS_LOWER = 330_000.
INPUT_PULL = 47_500.
GATE_US = .031


def static_screen(bottom, bottom_tol, pull, allocation, earlier):
    lo, hi = veto.RAIL
    corners = []
    for rt, rb, pin, threshold in product((.999,1.001),(1-bottom_tol,1+bottom_tol),
                                           (-veto.SENSE_A,veto.SENSE_A),(.99,1.01)):
        top, lower = veto.TOP*rt, bottom*rb
        ratio = lower/(top+lower)
        rth = top*ratio
        falling = 1.188*threshold
        rising = 1.194*threshold
        # Positive bias in these expressions supplies current to SENSE.
        start = hi*ratio+pin*rth
        # When the upper wire opens, only the bottom resistor can remove charge.
        end_open = pin*lower
        end_low = .10*ratio+pin*rth
        corners.append(dict(rise_source_V=(rising-pin*rth)/ratio,
                            fall_source_V=(falling-pin*rth)/ratio,
                            open_50pF_us=lower*50e-6*math.log((start-end_open)/(falling-end_open)),
                            driven_50pF_us=rth*50e-6*math.log((start-end_low)/(falling-end_low))))
    total_static = (4*hi/(pull*.99) + 4e-6 + 2e-6 +
                    earlier["dc"]["loads"]["rail_divider_A"] +
                    hi/(veto.TOP*.999+bottom*(1-bottom_tol))+veto.SENSE_A)
    clock = json.loads((RESULTS/"return-clock-power.json").read_text())["budget"]
    input_A = clock["calculated_sum_A"]-clock["allocations"]["other_static_load_A"]+total_static
    remaining = allocation-input_A
    max_rise = max(c["rise_source_V"] for c in corners)
    return dict(bottom_ohm=bottom, bottom_tolerance=bottom_tol, input_pull_ohm=pull,
                max_rise_V=max_rise, min_fall_V=min(c["fall_source_V"] for c in corners),
                healthy_margin_V=lo-.1-max_rise, static_A=total_static,
                single_input_high_load_A=hi/(pull*.99)+1e-6,
                aggregate_high_load_A=hi/(veto.TOP*.999+bottom*(1-bottom_tol))+veto.SENSE_A,
                total_branch_A=input_A, allocated_A=allocation, remaining_A=remaining,
                input_open_final_V=pull*1.01*1e-6, corners=corners,
                passes_dc_and_current=(lo-.1>max_rise and pull*1.01*1e-6<.2*lo and remaining>0))


def pad_open_us(r, cap_pf):
    high = max(veto.RAIL)
    trip = .2 * min(veto.RAIL)
    resistance = r * 1.01
    offset = resistance * 1e-6
    assert offset < trip
    return resistance*cap_pf*1e-6*math.log((high-offset)/(trip-offset))


def path_delays(rows, pull, remaining):
    final = [r for r in rows if r["complete"] and r["max_step_us"]==.1 and
             r["fault"] in ("status_open","status")]
    assert len(final)==6
    comparisons = []
    for r in final:
        status_open = r["fault"]=="status_open"
        detector = r["delay_from_source_us"] if status_open else r["delay_from_flag_edge_us"]
        for pad in ([None] if status_open else [5,15,50]):
            pad_delay = 0 if status_open else pad_open_us(pull, pad)
            total = detector if status_open else detector+pad_delay+GATE_US
            comparisons.append(dict(break_at="status output" if status_open else "one AND input",
                                    pad_pF=pad, sense_pF=r["sense_pF"], pad_decay_us=pad_delay,
                                    detector_sim_us=detector, total_estimated_us=total,
                                    headroom_after_two_edges_us=remaining-total))
    return comparisons


def main(model):
    prior_path=RESULTS/"return-timing-veto.json"
    prior=json.loads(prior_path.read_text())
    assert sha256(model.read_bytes()).hexdigest()==veto.LIBRARIES["TPS3780A"][0]
    setups = [("original",750e3,.001,330e3,.002), ("status only",STATUS_LOWER,.01,330e3,.002),
              ("both",STATUS_LOWER,.01,INPUT_PULL,.00220), ("reuse 301k control",301e3,.001,INPUT_PULL,.00220)]
    dc={k:static_screen(b,t,r,a,prior) for k,b,t,r,a in setups}
    assert all(dc[k]["passes_dc_and_current"] for k in ("original","status only","both"))
    assert dc["reuse 301k control"]["healthy_margin_V"] < 0
    assert dc["both"]["aggregate_high_load_A"]<=20e-6 and dc["both"]["single_input_high_load_A"] < .001
    # The direct-rail divider, shared bus, held bypass and independent latch are the
    # same circuit as CB-433. Replay the two changed SENSE2 fault trajectories.
    jobs=list(product(("status","status_open"),(5,15,50),(.2,.1)))
    with patch.dict(veto.BOTTOM, flags=STATUS_LOWER):
        with ThreadPoolExecutor(max_workers=4) as pool:
            rows=list(pool.map(lambda j:veto.replay(j,model),jobs))
    assert all(r["complete"] for r in rows)
    pairs=[]
    for f,c in product(("status","status_open"),(5,15,50)):
        coarse,fine=[r for r in rows if r["fault"]==f and r["sense_pF"]==c]
        difference=abs(coarse["delay_from_source_us"]-fine["delay_from_source_us"])
        assert difference < .25
        pairs.append(dict(fault=f,sense_pF=c,step_spread_us=difference,latch=veto.latch_trace(fine)))
    remaining=prior["two_extra_edges_remaining_us"]
    paths={k:path_delays(prior["replays"] if k=="original" else rows, r, remaining)
           for k,_,_,r,_ in setups[:3]}
    source_files=(Path(__file__),Path(veto.__file__),Path(veto.__file__).with_name("replay_return_timing_veto.py"),
                  model,prior_path,RESULTS/"return-clock-power.json")
    out=dict(checkpoint="CB-434", hardware_verified=False, remaining_two_edge_us=remaining,
             gate_delay_assumption_us=GATE_US, dc=dc, replays=rows, pairs=pairs,paths=paths,
             reverse_current=prior["dc"]["reverse"],
             sources_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in source_files},
             sources=prior["sources"], scope="Input opens use a 1% pulldown and 1 µA leakage, conservative Schmitt threshold and 31 ns gate allocation. Status loss uses the original TI detector model with the actual new nominal divider. Passive corners include resistor tolerances, independent threshold and bias current. The input decay plus modeled status response is a conditional timing estimate. Actual capacitance, slow input gate propagation, fault edges, detector delay and gate closure remain open.")
    (RESULTS/"return-wire-response.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
    for k, cases in paths.items():
        print(k, dc[k]["total_branch_A"],[(r["break_at"],r["total_estimated_us"]) for r in cases
              if r["sense_pF"]==50 and r["pad_pF"] in (50,None)], flush=True)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("model",type=Path)
    main(cli.parse_args().model)
