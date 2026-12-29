"""Trace the passive differential detector, timer and RUN latch to both mute island commands."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from check_return_choke_timing import SIM, replay_choke_faults

# Two mirrored TLV3202 comparators. Each plus and minus input has the same
# three resistor positions: bridge leg, reference (0 V on plus, +5 V on minus), and ground.
RESISTORS = np.array([68100., 45300., 15000.])
RAIL = 15.
OVERDRIVE = .020
TRIP_ERROR = .010
# Maximum data-sheet test delays in ns. Output loading and rail conditions matter.
DELAYS = dict(comparator=55., input_OR=4.5, trip_NOR=4.5, RUN_clear_to_Q=6.1,
              UCC5350SB=100., IXDI609SI=75.)


def corner_matrices(step_ns):
    # Capacitance values are scenarios, including stray capacitance; units pF.
    corners = list(product((-.01,.01), repeat=6))
    r = (1 + np.array(corners).reshape(-1,2,3)) * RESISTORS
    g = 1 / r
    pairs = list(product(range(len(r)), (2.,10.), (2.,10.), (4.,6.)))
    indices = [p[0] for p in pairs]
    caps = np.array([[[cp+cd,-cd],[-cd,cn+cd]] for _,cp,cn,cd in pairs])
    branches = g[indices]
    totals = branches.sum(axis=2)
    A = -np.linalg.solve(caps, np.eye(2)[None,:,:] * totals[:,:,None]) * 1e3  # ns inverse
    eye = np.eye(2)
    values, vectors = np.linalg.eig(A)
    assert np.all(values < 0) and np.isrealobj(values)
    E = (vectors * np.exp(values*step_ns)[:,None,:]) @ np.linalg.inv(vectors)
    K = np.linalg.solve(A,E-eye)/step_ns
    gain = branches[:,:,0] / totals
    bias = branches[:,1,1] / totals[:,1]
    return E,(K-E)*gain[:,None,:],(eye-K)*gain[:,None,:],gain,bias


def response(matrices, leg_p, leg_n):
    E, old, new, gain, bias = matrices
    legs = np.column_stack((leg_p,leg_n))
    x = gain * legs[0]
    earliest, latest = [], []
    for i, u in enumerate(legs):
        if i:
            x = ((E*x[:,None,:]).sum(axis=2) + old@legs[i-1] + new@u)
        diff = x[:,0]-x[:,1]
        # Supply endpoints are included analytically; only the minus node has the DC bias.
        earliest.append(np.max(diff-4.75*bias))
        latest.append(np.min(diff-5.25*bias))
    return np.array(earliest), np.array(latest)


def runs(mask, step):
    edges = np.flatnonzero(np.diff(np.r_[False,mask,False].astype(int)))
    return (edges[1::2]-edges[::2])*step


def healthy_trials(qualifier):
    rows = []
    step = 4.
    matrices = corner_matrices(step)
    maximum = qualifier["healthy_modulation_fraction"]
    for khz, fraction, rise in product((376,400,424),(0.,.5*maximum,maximum),(4.,100.)):
        period = 1e6/khz
        t = np.arange(0,4*period,step)
        distance = abs((t % period) - period/2)
        def leg(duty):
            return RAIL*np.clip((duty*period/2-distance)/rise+.5,0,1)
        p, n = leg((1+fraction)/2), leg((1-fraction)/2)
        forward, _ = response(matrices,p,n)
        reverse, _ = response(matrices,n,p)
        possible = np.maximum(forward,reverse) >= -(TRIP_ERROR+OVERDRIVE)
        # Only complete cycles. Bracket each threshold to a sample on both sides.
        active = possible[(t>=period) & (t<3*period)]
        high = runs(active,step)
        # Ignore the leading/trailing pieces of neutral time at the observation ends.
        idx = np.flatnonzero(active)
        gaps = runs(~active[idx[0]:idx[-1]+1],step) if len(idx) else []
        stretch = 2*step + DELAYS["comparator"] + DELAYS["input_OR"]
        rows.append(dict(kHz=khz, modulation=fraction, rise_ns=rise,
                         max_possible_timer_high_ns=float(max(high)+stretch) if len(high) else 0.,
                         min_certain_timer_low_ns=float(min(gaps)-stretch) if len(gaps) else None))
    return rows


def fault_front():
    times = {}
    for step in (2.,1.):
        matrices = corner_matrices(step)
        t = np.arange(0.,651.,step)
        ramp = np.clip(t/100,0,1)
        p, n = 7.5*(1+ramp), 7.5*(1-ramp)
        _, later = response(matrices,p,n)
        crossing = np.flatnonzero(later >= TRIP_ERROR + OVERDRIVE)
        assert len(crossing) and np.all(later[crossing[0]:] >= TRIP_ERROR+OVERDRIVE)
        times[str(step)] = float(t[crossing[0]])
    assert abs(times["1.0"]-times["2.0"])<=2
    return times


def main(sic,diode):
    files = [SIM / n for n in ("return-pulse-qualifier.json","return-choke-timing.json","return-mode-current.json")]
    timer = json.loads(files[0].read_text())
    healthy = healthy_trials(timer)
    front = fault_front()
    recognition = max(front.values()) + DELAYS["comparator"] + DELAYS["input_OR"]
    comparisons = {}
    for setting in (100.,90.9):
        shortest = setting/50*1000*.99*.938
        longest = setting/50*1000*1.01*1.062
        command = max(front.values()) + longest + sum(DELAYS.values())
        comparisons[str(setting)] = dict(earliest_timer_ns=shortest,latest_timer_ns=longest,
                    latest_command_ns=command, margin_to_2500_ns=2500-command,
                    min_short_fault_output_high_ns=2500-recognition-longest,
                    longest_healthy_timer_high_ns=max(r["max_possible_timer_high_ns"] for r in healthy),
                    shortest_healthy_reset_gap_ns=min(r["min_certain_timer_low_ns"] for r in healthy if r["min_certain_timer_low_ns"] is not None))
    selected = comparisons["90.9"]
    assert selected["earliest_timer_ns"] > selected["longest_healthy_timer_high_ns"]
    assert selected["min_short_fault_output_high_ns"] > DELAYS["trip_NOR"]+2.
    assert selected["shortest_healthy_reset_gap_ns"] > 5.
    print("front",front,"timer comparison",comparisons,flush=True)
    rows, difference = replay_choke_faults(sic,diode,selected["latest_command_ns"]/1000, refine_incomplete=True)
    prior=json.loads(files[1].read_text())
    assert {(r["positive_choke_uH"],r["negative_choke_uH"],r["sign"],r["width_us"],r["requested_step_ns"]) for r in rows} == {
        (r["positive_choke_uH"],r["negative_choke_uH"],r["sign"],r["width_us"],r["timestep_ns"]) for r in prior["rows"]}
    out = dict(checkpoint="CB-397", hardware_verified=False, resistors_ohm=RESISTORS.tolist(), timing_terms_ns=DELAYS,
               detector_error_V=TRIP_ERROR, overdrive_V=OVERDRIVE, nominal_bridge_V=RAIL, resistor_tolerance=.01,
               supply_trial_V=[4.75,5.25], node_ground_trial_pF=[2,10], inter_input_trial_pF=[4,6],
               passive_corners_per_comparator=512, fault_front_ns=front, timer_candidates=comparisons, healthy=healthy,
               rows=rows, max_step_difference_V=difference,source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in files},
               scope="Two mirrored comparator polarities. First-order resistor-capacitor network by exact linear interpolation per sample. Data-sheet propagation allocations with stated test loads, assumed edge and error allowances. Powered, quiet faults only. Gated manual rearm and actual island voltage, charge, CMTI, board pickup, current and brownout behavior require verification.")
    (SIM/"return-bridge-detector.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main(*(Path(s) for s in sys.argv[1:]))
