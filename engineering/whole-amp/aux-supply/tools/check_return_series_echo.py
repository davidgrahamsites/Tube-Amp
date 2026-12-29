"""CB-477. Compare pulse permission after a timer setting resistor opens."""

from hashlib import sha256
from itertools import product
import json
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1]
RESULTS = MODULE / "results"
SOURCE = {
    "timer": "https://www.analog.com/media/en/technical-documentation/data-sheets/ltc6993-6993-1-6993-2-6993-3-6993-4.pdf",
    "isolator": "https://www.ti.com/lit/ds/symlink/iso7041.pdf",
    "clock": "https://www.analog.com/media/en/technical-documentation/data-sheets/6900fa.pdf",
}
DEADLINE_US = 100.
HOP_US = .175
HORIZON_US = 170.


def load(name):
    return json.loads((RESULTS / ("return-" + name + ".json")).read_text())


def signal_edges(series, loss, stuck_level, period, phase):
    """Play a square wave, then hold one link high or low at the fault time.

    Times here are at the logic nodes without propagation. Four-hop propagation
    and late spurious edges have their own separate worst-case calculation.
    """
    clock = { (tick / 2 - phase) * period: tick % 2 == 0 for tick in range(-8, 27) }
    # Also insert the exact interruption instant between scheduled clock edges.
    clock.setdefault(0., clock[max(t for t in clock if t < 0)])
    levels = []
    for t, master in sorted(clock.items()):
        def transfer(source, part):
            return stuck_level if t >= 0 and loss == part else source
        master = transfer(master, "master")
        a = transfer(master, "A")
        b = transfer(a if series else master, "B")
        levels.append((t, b if series else a, b))
    return [[row[0] for prev, row in zip(levels, levels[1:])
             if row[pin] and not prev[pin]] for pin in (1, 2)]


def expiry(edges, width, state):
    """Return the first falling edge at/after the fault. Permission latches off."""
    if state == "stuck high":
        return None
    if state == "stuck low":
        return 0.
    for last, following in zip(edges, [*edges[1:], float("inf")]):
        drop = last + width
        if drop >= 0 and following > drop and drop <= HORIZON_US:
            return drop
    return None


def permission(edges, widths, states):
    drops = [expiry(e, w, s) for e, w, s in zip(edges, widths, states, strict=True)]
    return min((d for d in drops if d is not None), default=None)


def waveform_cases(periods, widths):
    rows = []
    states = ("working", "stuck high", "stuck low")
    for series, loss, pair in product((False, True), ("healthy", "A", "B", "master"),
                                      product(states, repeat=2)):
        trips, no_trip = [], 0
        for period, width_a, width_b, phase, level in product(
                periods, widths, widths, (0., .25, .5, .75), (False, True)):
            edges = signal_edges(series, loss, level, period, phase)
            drop = permission(edges, (width_a, width_b), pair)
            if drop is None:
                no_trip += 1
            else:
                trips.append(drop)
        rows.append(dict(wiring="series" if series else "parallel", interruption=loss,
                         timers=list(pair), total=no_trip+len(trips), no_timer_veto_by_170us=no_trip,
                         latest_timer_veto_us=max(trips, default=None)))
    return rows


def late_edges(widths):
    rows = []
    for count in range(4):
        bound = 4 * HOP_US + (count + 1) * max(widths)
        observed = []
        for a, b, fault, remaining_ns in product(widths, widths, (0, 1), (1., 100.)):
            # One accepted in-flight edge followed by N edges arbitrarily near expiry.
            width = (a,b)[1-fault]
            edges = [4*HOP_US+i*(width-remaining_ns*.001) for i in range(1+count)]
            state = ["working", "working"]
            state[fault] = "stuck high"
            time = permission([edges,edges], (a,b), state)
            assert time is not None and time <= bound+1e-10
            observed.append(time)
        assert abs(bound-max(observed)-count*.001) < 1e-9
        rows.append(dict(extra_rising_edges=count, series_expiry_upper_us=bound,
                         latest_1ns_spacing_us=max(observed), independent_replays=len(observed),
                         time_left_to_command_us=DEADLINE_US-bound))
    return rows


def main():
    source_names = ("retimed-echo", "wire-response", "wire-feed", "ready-link", "false-echo")
    old = load("retimed-echo")["trial"]
    wire = load("wire-response")
    static = load("ready-link")["default_max_us"]
    feed = load("wire-feed")
    periods = sorted({r["period_us"] for r in old["rows"]})
    widths = sorted({r["width_us"] for r in old["rows"]})
    assert len(periods)==8 and len(widths)==4 and old["clock_R_kohm"]==43.2 and old["timer_R_kohm"]==165
    rows = waveform_cases(periods, widths)
    for r in rows:
        a, b = r["timers"]
        trip = ("stuck low" in (a,b) or (
            (r["interruption"] in ("A","master") or (r["wiring"]=="series" and r["interruption"]=="B"))
            and a=="working") or (
            (r["interruption"] in ("B","master") or (r["wiring"]=="series" and r["interruption"]=="A"))
            and b=="working"))
        assert r["no_timer_veto_by_170us"] == (0 if trip else r["total"]), r
    phase = late_edges(widths)
    original = old["maximum_request_us"]
    assert all(abs(x["series_expiry_upper_us"] - y - 2*HOP_US)<1e-9 for x,y in zip(phase, original, strict=True))
    shortest_half = .49*min(periods)-4*HOP_US
    healthy_slack = min(widths)-max(periods)-4*HOP_US
    assert shortest_half>.25 and healthy_slack>0
    # Four new pin pulls, leakage and an additional 15 pF charged per clock.
    # Original four 30 pF switched-load allocations remain charged in full.
    voltage = 3.3*1.015
    low = 3.3*.985
    pull = 750e3
    leak = 1e-6
    budget = wire["dc"]["both"]
    added = {"pin_pulls_A":4*voltage/(.99*pull),"pin_leakage_allowance_A":4*leak,
             "extra_15pF_charge_A":15e-12*voltage*1e6/min(periods)}
    total = budget["total_branch_A"]+sum(added.values())
    assert total < feed["run_A"] == budget["allocated_A"]
    # Both final TRIGs use the same central rail. Also allow receiver maximum
    # rail and driver minimum rail simultaneously for the high-level check.
    levels = dict(worst_open_settled_V=leak*pull*1.01,lowest_low_limit_V=.3*low,
                  loaded_output_high_min_V=low-.3,high_input_required_V=.7*voltage,
                  max_loaded_output_low_V=.3, largest_loaded_output_current_A=2*(voltage/(.99*pull)+leak))
    assert levels["worst_open_settled_V"]<levels["lowest_low_limit_V"]
    assert levels["loaded_output_high_min_V"]>levels["high_input_required_V"]
    assert levels["largest_loaded_output_current_A"]<.002
    slowest_driven = max(row["detector_sim_us"] for row in wire["paths"]["both"] if row["break_at"]=="one AND input")
    driven_path = slowest_driven + wire["gate_delay_assumption_us"]
    break_path = max(row["total_estimated_us"] for row in wire["paths"]["both"])
    receipt = dict(checkpoint="CB-477", hardware_verified=False, evidence="digital event replay plus timing and load arithmetic",
        source_sha256={**{n:sha256((RESULTS/f"return-{n}.json").read_bytes()).hexdigest() for n in source_names},
                       Path(__file__).name:sha256(Path(__file__).read_bytes()).hexdigest()}, sources=SOURCE,
        conditions=dict(command_deadline_us=DEADLINE_US,previous_rail_window_us=load("false-echo")["lower_rail_window_us"],
                        static_ready_default_max_us=static, hold_static_ready_high_for_event_test=True,
                        logic_supply_V=[low,voltage],clock_period_us=[min(periods),max(periods)],
                        independent_timer_width_us=[min(widths),max(widths)],healthy_margin_us=healthy_slack,
                        shortest_high_or_low_us=shortest_half,hop_allocation_us=HOP_US,
                        healthy_capacitance_each_iso_output_pF=15,
                        allocation_per_extra_central_receiver_terminal_leakage_A=leak),
        faults=rows,waveform_count=sum(r["total"] for r in rows),
        additional_edge_bounds=phase,parallel_bounds_us=original,
        two_edge_driven_permission_us=phase[2]["series_expiry_upper_us"]+driven_path,
        two_edge_followed_by_50pF_broken_input_permission_us=phase[2]["series_expiry_upper_us"]+break_path,
        dc_voltage=levels,normal_timing_branch=dict(previous_A=budget["total_branch_A"],**added,
                          total_A=total,cap_A=feed["run_A"],remaining_A=feed["run_A"]-total,
                          previous_covered_supply_cases=feed["supply"]["passed"]),
        scope="One channel open SET with powered timer is modeled as high or low. Interrupt a link or master with both READY outputs held high to isolate the clock. Electrical ghost edges counted at the final accepted rising-edge input. Propagation through four powered isolation channels is bounded only at their stated test conditions. Undervoltage with both echo loops still running uses independent READY. On the bench measure accepted edges, actual timer width, pin capacitances, leakage, load, detector delays and both gate closures. An original-clock-to-final-return bridge can bypass both islands. A common ground, shared timer failure or multiple simultaneous rail faults are outside this claim.")
    out = RESULTS / "return-series-echo.json"
    out.write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:receipt[k] for k in ("waveform_count","conditions","additional_edge_bounds","two_edge_driven_permission_us","two_edge_followed_by_50pF_broken_input_permission_us","normal_timing_branch")}, indent=1))


if __name__ == "__main__":
    main()
