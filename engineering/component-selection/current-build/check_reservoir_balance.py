"""CB-478. Check section voltages in the two-capacitor plate bank."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SIM = ROOT / "engineering/whole-amp/simulation"
HISTORY = HERE / "r220k-evidence.json"
START = SIM / "early-rail-start.json"
DECAY = SIM / "residual-monitor-decay.json"
RESISTOR = 220_000
REF = 1.65
SENSE = 1 / ((12e6 + 20e3) * (1 - 0.002875))
# The CB-440 slow discharge combines the B_MAIN and raw B_SCREEN nodes.
SCREEN_BLEED = 1 / (246e3 * 1.05) + 1 / (330e3 * 1.05)
ENDS = (0.95, 1.05)


def steady(bank, upper_r, lower_r, delta, sense):
    """delta = lower minus upper leakage, in A. Each leakage flows from the marked positive terminal to the negative terminal."""
    midpoint_g = 2 * sense
    lower = (bank / upper_r - delta + midpoint_g * REF) / (1 / upper_r + 1 / lower_r + midpoint_g)
    return bank - lower, lower


def maximum_pair(bank, mismatch, sense, nominal=RESISTOR):
    cases = []
    for a, b, sign in product(ENDS, ENDS, (-1, 1)):
        resistors = (nominal * a, nominal * b)
        upper, lower = steady(bank, *resistors, sign * mismatch, sense)
        # Each branch must carry the same current once the midpoint pickup is included.
        assert abs(upper / resistors[0] - lower / resistors[1] -
                   sign * mismatch - 2 * sense * (lower - REF)) < 1e-12
        cases.append((max(upper, lower), max(upper**2 / resistors[0], lower**2 / resistors[1])))
    return dict(max_cap_V=max(x[0] for x in cases), max_resistor_W=max(x[1] for x in cases))


def leakage_limit(bank, nominal=RESISTOR):
    # The voltage solution is affine in each leakage direction. Find the first
    # magnitude for which either endpoint reaches the 400 V printed rating.
    limits = []
    for a, b, sense, sign in product(ENDS, ENDS, (0, SENSE), (-1, 1)):
        baseline = np.array(steady(bank, a * nominal, b * nominal, 0, sense))
        change = np.array(steady(bank, a * nominal, b * nominal, sign * .001, sense)) - baseline
        limits.extend((400 - baseline[change > 0]) * .001 / change[change > 0])
    return float(min(limits))


def passive(cap_factors, initial, bleeders, sense, leakage_g=(0, 0), screen_bleed=SCREEN_BLEED):
    """Solve the two passive section voltages from the moment power is removed."""
    upper_c, lower_c, screen_c = np.array([220, 220, 50]) * 1e-6 * cap_factors
    c = np.diag([upper_c, lower_c]) + screen_c * np.ones((2, 2))
    g = (screen_bleed + 4 * sense) * np.ones((2, 2))
    g += np.diag([bleeders[0] + leakage_g[0], bleeders[1] + leakage_g[1] + 2 * sense])
    feed = np.array([4 * sense, 6 * sense]) * REF
    final = np.linalg.solve(g, feed)
    poles, vectors = np.linalg.eig(-np.linalg.solve(c, g))
    assert np.isreal(poles).all() and np.max(poles) < 0
    # Separate real modes allow us to locate each voltage minimum exactly.
    amplitudes = vectors * np.linalg.solve(vectors, np.array(initial) - final)
    def voltage(t):
        return final[:, None] + amplitudes @ np.exp(poles[:, None] * np.atleast_1d(t))
    minima = []
    for i in range(2):
        weights = amplitudes[i] * poles
        times = [0., 1200.]
        if weights[0] * weights[1] < 0:
            extreme = np.log(-weights[1] / weights[0]) / (poles[0] - poles[1])
            if 0 < extreme < 1200:
                times.append(float(extreme))
        volts = voltage(times)[i]
        idx = int(np.argmin(volts))
        minimum = float(volts[idx])
        time = times[idx]
        first_zero = None
        if minimum < -1e-8 and time > 0:
            lo, hi = 0., time
            for _ in range(44):
                mid = (lo + hi) / 2
                if voltage(mid)[i, 0] > 0:
                    lo = mid
                else:
                    hi = mid
            first_zero = hi
        minima.append(dict(min_V=minimum, min_at_s=time, first_zero_s=first_zero))
    return minima, voltage


def low_voltage_replica():
    """Use both grounded probes from initial charge onward, including their capacitance."""
    bank_v, ref_v = 10., .0323333
    probe_r, probe_c = 10e6, 12e-12
    upper_g = 1/1.848e6
    lower_g = 1/2.00768e6 + 1/3.63650e6 + 1/probe_r
    bank_g = 1/1.342850e6 + 1/probe_r
    bank_pickup, mid_pickup = 1/23.970e6, 1/47.940e6
    # Use bank and midpoint relative to ground. CH1 and CH2 each see one probe.
    cu, cl, cs = 33e-6, 22e-6, 5e-6
    cap = np.array([[cu+cs+probe_c,-cu],[-cu,cu+cl+probe_c]])
    cond = np.array([[upper_g+bank_g+bank_pickup,-upper_g],
                     [-upper_g,upper_g+lower_g+mid_pickup]])
    feed = ref_v * np.array([bank_pickup,mid_pickup])
    start_mid = (upper_g*bank_v+mid_pickup*ref_v)/(upper_g+lower_g+mid_pickup)
    final = np.linalg.solve(cond,feed)
    poles, basis = np.linalg.eig(-np.linalg.solve(cap,cond))
    weights = basis*np.linalg.solve(basis,np.array([bank_v,start_mid])-final)
    def at(time):
        return final + weights @ np.exp(poles*time)
    lo, hi = 0., 35.
    assert at(lo)[1] > 0 > at(hi)[1]
    for _ in range(48):
        mid = (lo+hi)/2
        if at(mid)[1] > 0:
            lo = mid
        else:
            hi = mid
    w = weights[1]*poles
    t_min = np.log(-w[1]/w[0])/(poles[0]-poles[1])
    return dict(bank_initial_V=bank_v, midpoint_initial_V=start_mid, pickup_reference_V=ref_v,
                capacitances_uF=dict(upper=33,lower=22,screen=5),
                resistors_Mohm=dict(upper=1.848,lower=2.00768,lower_leak=3.63650,
                    bank=1.342850,bank_to_reference=23.970,mid_to_reference=47.940),
                probes_per_node=dict(resistance_ohm=probe_r, capacitance_F=probe_c),
                first_lower_zero_s=hi, bank_at_first_lower_zero_V=float(at(hi)[0]),
                lower_min_time_s=float(t_min), lower_min_V=float(at(t_min)[1]),
                time_constants_s=sorted((-1/poles).tolist()))


def main():
    plt.rcParams["svg.hashsalt"] = "renegade-plate-bank"
    saved = json.loads(HISTORY.read_bytes())
    baseline = saved["reservoir"]["conditional_LGL_20C_5min"]
    bank = baseline["rail_V"]
    datasheet_bound = baseline["max_leakage_per_cap_A"]
    reference = maximum_pair(bank, datasheet_bound, 0)
    assert abs(reference["max_cap_V"] - baseline["max_individual_V"]) < 1e-8
    assert abs(reference["max_resistor_W"] - baseline["max_bleeder_W"]) < 1e-8
    start_rows = json.loads(START.read_bytes())["rows"]
    peak_start = max(start_rows, key=lambda row: row["peak_main_V"])
    guide_base = .3 * np.sqrt(220 * 400) * 1.4e-6
    powered = []
    for total in (peak_start["peak_main_V"], bank):
        for name, diff in (("20 C guide", guide_base), ("60 C guide", 2*guide_base),
                           ("65 C guide high", 3*guide_base), ("85 C guide high", 5*guide_base),
                           ("20 C product limit", datasheet_bound)):
            powered.append(dict(total_V=total, case=name, assumed_mismatch_uA=diff*1e6,
                                **maximum_pair(total, diff, SENSE)))
    old = json.loads(DECAY.read_bytes())
    # Match every point of the retained CB-440 three-voltage trace.
    control = next(x for x in old["rows"] if "trace" in x)
    trace = control["trace"]
    g = 1 / (RESISTOR * 1.05)
    _, volts = passive((1.2,)*3, (240, 240), (0, g), SENSE)
    upper, lower = volts(trace["time_s"])
    error = float(np.max(np.abs(np.array([upper, lower, upper+lower]) -
                               np.array([trace["upper_V"], trace["mid_V"], trace["bank_V"]]))))
    assert error < 1e-8
    # In the new cases each capacitor takes its own tolerance. At turn-off use
    # either the fast equal-charge split or the steady split of the SAME network.
    # Leakage after shutdown is passive. Linear leakage at rated voltage is a sensitivity only.
    faults = {"both intact": (True,True), "upper open": (False,True), "lower open": (True,False)}
    summary = {name: dict(cases=0, upper_below_minus_1V=0, lower_below_minus_1V=0)
               for name in faults}
    traces = {}
    intact_without_leakage = dict(cases=0, below_minus_1V=0, lowest_section_V=0.)
    for caps, resist, leak in product(product((.8,1.2),repeat=3), product(ENDS,repeat=2),
                                      product((0,datasheet_bound/400),repeat=2)):
        ru, rl = [RESISTOR * a for a in resist]
        # Steady start has two intact bleeders. In the fault cases one opens at turn-off.
        mid = (bank*(1/ru+leak[0])+2*SENSE*REF) / (1/ru+1/rl+sum(leak)+2*SENSE)
        starts = {"settled":(bank-mid,mid),
                  "fast equal charge":(bank*caps[1]/sum(caps[:2]),bank*caps[0]/sum(caps[:2]))}
        for name, initial in starts.items():
            for fault, enabled in faults.items():
                result, volts = passive(caps, initial, (enabled[0]/ru,enabled[1]/rl), SENSE, leak)
                if fault == "both intact" and not any(leak):
                    lower_min = min(x["min_V"] for x in result)
                    intact_without_leakage["cases"] += 1
                    intact_without_leakage["below_minus_1V"] += int(lower_min < -1)
                    intact_without_leakage["lowest_section_V"] = min(intact_without_leakage["lowest_section_V"],lower_min)
                row = summary[fault]
                row["cases"] += 1
                for i, section in enumerate(("upper","lower")):
                    outcome = result[i]
                    row[section+"_below_minus_1V"] += int(outcome["min_V"] < -1)
                    if section not in row or outcome["min_V"] < row[section]["min_V"]:
                        row[section] = dict(**outcome, initial_V=list(initial), start=name,
                            capacitance_factors=list(caps), resistance_factors=list(resist),
                            leakage_at_400V_uA=[a*400e6 for a in leak])
                        traces[fault,section] = volts
    # A possible change is to switch a discharge resistor across EACH section only
    # after supply isolation. The inequality tests every positive section voltage,
    # including the case when either original 220 kΩ bleeder is already open.
    fastest_screen = 1/(246e3*.95) + 1/(330e3*.95)
    shared_g = fastest_screen + 4*SENSE
    largest_c_ratio = 264/40
    max_effective_r = 1/(shared_g*largest_c_ratio)
    trial_r = 18e3
    assert trial_r*1.05 < max_effective_r
    stress_time = np.linspace(0,1200,12001)
    checks = {}
    for mask, title in (((True,True),"both close"), ((True,False),"upper closes alone"),
                        ((False,True),"lower closes alone")):
        screen = {"case_count":0, "below_minus_1V":0, "minimum_section_V":1e3,
                  "max_pulse_W":0., "max_integrated_J":0.}
        for caps in product((.8,1.2),repeat=3):
            for original in ((g,g),(0,g),(g,0)):
                for factor in product(ENDS,repeat=2):
                    shunt = [enabled/(trial_r*f) for enabled,f in zip(mask,factor,strict=True)]
                    for initial in ((367.1,bank-367.1),(bank-367.1,367.1)):
                        outcome, volts = passive(caps,initial,np.add(original,shunt),SENSE,
                                                 screen_bleed=fastest_screen)
                        vmin = min(x["min_V"] for x in outcome)
                        screen["case_count"] += 1
                        screen["below_minus_1V"] += int(vmin < -1)
                        if vmin < screen["minimum_section_V"]:
                            screen["minimum_section_V"] = vmin
                        power = np.array(shunt)[:,None]*volts(stress_time)**2
                        screen["max_pulse_W"] = max(screen["max_pulse_W"],float(np.max(power)))
                        screen["max_integrated_J"] = max(screen["max_integrated_J"],
                                                         float(max(np.trapezoid(power,stress_time,axis=1))))
        checks[title] = screen
        if title == "both close":
            assert screen["minimum_section_V"] >= -1e-8
        else:
            assert screen["below_minus_1V"] > 0

    # Cross-check the worst lower voltage with an independent integration in bank
    # and midpoint coordinates. No eigensolver is used for the reference trace.
    worst = summary["both intact"]["lower"]
    cu,cl,cs = np.array([220,220,50])*np.array(worst["capacitance_factors"])*1e-6
    gu,gl = (1/(RESISTOR*np.array(worst["resistance_factors"]))+
             np.array(worst["leakage_at_400V_uA"])*1e-6/400)
    cap = np.array([[cu+cs,-cu],[-cu,cu+cl]])
    cond = np.array([[gu+SCREEN_BLEED+4*SENSE,-gu],[-gu,gu+gl+2*SENSE]])
    forcing = REF*np.array([4*SENSE,2*SENSE])
    step = .02
    update = np.linalg.inv(cap+step*cond/2)
    transfer = update @ (cap-step*cond/2)
    constant = update @ (step*forcing)
    state = np.array([bank,worst["initial_V"][1]])
    ts = np.arange(0,180.001,step)
    reference_trace = np.empty((2,len(ts)))
    for k in range(len(ts)):
        reference_trace[:,k] = [state[0]-state[1],state[1]]
        state = transfer @ state + constant
    numerical_error = float(np.max(np.abs(reference_trace-traces["both intact","lower"](ts))))
    assert numerical_error < .001
    cases = sum(r["cases"] for r in summary.values())
    t = np.linspace(0,420,841)
    digest = lambda path: sha256(path.read_bytes()).hexdigest()
    out = dict(checkpoint="CB-478", hardware_verified=False, scope="Two-capacitor plate bank only.",
               source_sha256={str(p.relative_to(ROOT)):digest(p) for p in (Path(__file__),HISTORY,START,DECAY,
                   ROOT/"engineering/whole-amp/evidence/nichicon-lgl.pdf",
                   ROOT/"engineering/whole-amp/reverb-600/cad/05_supplies.kicad_sch",
                   ROOT/"engineering/whole-amp/three-board-layout/power-sheets/ht_rectifier_filters.kicad_sch")},
               guide="https://www.nichicon.co.jp/english/products/pdf/aluminum.pdf#page=17",
               product="https://www.nichicon.co.jp/english/series_items/catalog_pdf/e-lgl.pdf",
               conditional_steady_rows=powered, mismatch_limit_uA_at_510V=1e6*leakage_limit(bank),
               maximum_fast_equal_charge_V=.6*bank, original_static_control=reference,
               modeled_start_V=peak_start["peak_main_V"], modeled_starts_inspected=len(start_rows),
               cb440_trace_samples=len(trace["time_s"]), cb440_max_trace_error_V=error,
               diagnostic_threshold_V=-1, duration_s=1200, distinct_cases=cases, shutdown_summary=summary,
               intact_no_leakage_control=intact_without_leakage, low_voltage_replica=low_voltage_replica(),
               independent_integration_max_error_V=numerical_error,
               switched_discharge_trial=dict(ohms_per_section=trial_r,tolerance=0.05,
                   highest_screen_conductance_S=shared_g,largest_capacitance_ratio=largest_c_ratio,
                   most_ohms_allowed_if_original_bleeder_is_open=max_effective_r, results=checks))
    fig, axs = plt.subplots(1,2,figsize=(10,4),layout="constrained")
    for section, label in (("upper","C29 upper"),("lower","C30 lower")):
        # Both curves must describe the same parts and initial condition.
        i = int(section == "lower")
        axs[0].plot(t,traces["both intact","upper"](t)[i],label=label)
    axs[0].set(title="Both resistors present",xlabel="Seconds after power is removed",ylabel="Terminal voltage (V)")
    axs[0].axhline(0,color="black",lw=.7)
    axs[0].legend()
    for fault in faults:
        idx = int(summary[fault]["lower"]["min_V"] < summary[fault]["upper"]["min_V"])
        label = ("upper","lower")[idx]
        axs[1].plot(t,traces[fault,label](t)[idx],label=fault)
    axs[1].set(title="Section that goes furthest below zero",xlabel="Seconds after power is removed",ylabel="Calculated section voltage (V)",ylim=(-95,30))
    axs[1].axhline(0,color="black",lw=.7)
    axs[1].legend()
    # A second drawing compares electrical behavior with the trial shunts fitted.
    fig2, ax = plt.subplots(figsize=(7.2,3.8),layout="constrained")
    for mask,label in (((0,0),"Original pair only"),((1,1),"Both 18 kΩ paths close"),
                       ((1,0),"Only upper 18 kΩ path closes"),((0,1),"Only lower 18 kΩ path closes")):
        _, waveform = passive((1.2,.8,.8),(367.1,bank-367.1),
                              np.add([g,g],np.array(mask)/trial_r),SENSE,screen_bleed=fastest_screen)
        times = np.linspace(0,100,1001)
        ax.plot(times,np.min(waveform(times),axis=0),label=label)
    ax.set(xlabel="Seconds after supply isolation",ylabel="Lower of the two section voltages (V)")
    ax.axhline(0,color="black",lw=.7)
    ax.grid(alpha=.22)
    ax.legend()
    fig2.savefig(HERE/"reservoir-discharge-trial.svg",metadata={"Date":None})
    for ax in axs:
        ax.grid(alpha=.22)
    fig.savefig(HERE/"reservoir-balance-hot.svg",metadata={"Date":None})
    (HERE/"reservoir-balance-hot.json").write_text(json.dumps(out, indent=2,allow_nan=False)+"\n")
    print(json.dumps({"existing_cases":cases,"trial":checks,"trace_error_V":numerical_error}, indent=2))

if __name__ == "__main__":
    main()
