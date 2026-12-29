"""Screen the current and loss indication of a floating READY transmitter."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[1] / "results"
PROP_US = 0.175
RAIL_V = (2.480, 2.520)  # 2.5 V ±19 mV at 100 µA, plus 1 mV load change
AUX_LIMIT_A = 500e-6


def power_corners(peak_v):
    rows = []
    for island, local, error in product((15.75, peak_v), RAIL_V, (-0.01, 0.01)):
        feed = 51_100 * (1 + error)
        monitor = island / (202_500 * .999) + .1e-6 + 2.6e-6
        feed_current = (island - local) / feed
        # The no-load supply-current line excludes the capacitance and DC load of OUTD.
        echo_load = local * 15e-12 * 50_000 + 1e-6
        pullup_max = local / (47_500 * .99)
        regulator_load = 48.3e-6 + echo_load + pullup_max
        rows.append(dict(island_V=island, local_V=local, feed_ohm=feed,
                         monitor_A=monitor, regulated_total_A=monitor + feed_current,
                         empty_cap_total_A=monitor + island / feed,
                         shunt_A=feed_current - regulator_load))
    return rows


def signal_levels():
    rows = []
    for v, up_error, down_error in product(RAIL_V, (-.01, .01), (-.01, .01)):
        up = 47_500 * (1 + up_error)
        down = 330_000 * (1 + down_error)
        parallel = up * down / (up + down)
        high = v * down / (up + down) - 1.3e-6 * parallel
        rows.append(dict(supply_V=v, ready_high_margin_V=high-.7*v,
                         reset_low_margin_V=.3*v-.300,
                         open_trace_low_margin_V=.3*v-1e-6*down))
    return rows


def timing_corners():
    # LTC6900I at 63.2 kΩ, divide by 100. Budget 3% including the 2.5%
    # temperature limit and supply drift at this resistor value. Reserve a
    # separate 1% period allowance for jitter and service drift.
    nominal_hz = 10e6 / 100 * 20_000 / 63_200
    rows = []
    for rclk, oscillator, jitter, rtime, timer in product(
            (.999, 1.001), (.97, 1.03), (.99, 1.01), (.999, 1.001), (.956, 1.044)):
        period = 1e6 / nominal_hz * rclk / oscillator * jitter
        # LTC6993-2, DIVCODE 1, active-high and rising-edge retriggerable.
        pulse = 8 * 324_000 / 50_000 * rtime * timer
        rows.append(dict(period_us=period, timer_us=pulse,
                         healthy_margin_us=pulse-period-2*PROP_US,
                         minimum_high_or_low_us=.49*period-2*PROP_US,
                         mute_request_after_last_inflight_us=pulse+2*PROP_US))
    return rows


def loss_cases(corners):
    # Last legitimate edge may be in flight when the fault starts. A held
    # level or a later fall to the default LOW cannot retrigger this timer.
    # Enumerate periodic edges before loss and the allowed final edge.
    rows = []
    for corner, fraction, terminal, final_edge in product(
            corners, (0., .25, .5, .75, 1.), ("held_low", "held_high_then_default_low"), (False, True)):
        period, width = corner["period_us"], corner["timer_us"]
        fault = (8 + fraction) * period
        rises = [i*period for i in range(10) if i*period <= fault]
        if final_edge:
            rises.append(fault+2*PROP_US)
        expiry = 0.
        for edge in rises:
            if edge and edge > expiry:
                raise ValueError("Watchdog dropped during uninterrupted playback")
            expiry=edge+width
        rows.append(dict(period_us=period, timer_us=width, phase=fraction,
                         terminal=terminal, final_edge=final_edge, mute_after_us=expiry-fault))
    return rows


def main(args):
    threshold = RESULTS / "return-island-threshold.json"
    supply = RESULTS / "return-flyback-rohm.json"
    loss = json.loads(threshold.read_text())
    flyback = json.loads(supply.read_text())
    runs = flyback["rows"] + [r for group in flyback["refinements"] for r in group["rows"]]
    peak = max(row["measurements"]["whole_peak_V"] for row in runs)
    power = power_corners(peak)
    empty_at_20 = max(row["empty_cap_total_A"] for row in power_corners(20.0))
    levels = signal_levels()
    timing = timing_corners()
    faults = loss_cases(timing)
    current = max(r["empty_cap_total_A"] for r in power)
    shunt = min(r["shunt_A"] for r in power)
    fail_time = max(r["mute_after_us"] for r in faults)
    deadline = 1e6 * loss["trial_remaining_to_15p75_s"]
    checks = {
        "floating_current_even_with_empty_bypass": current < AUX_LIMIT_A,
        "shunt_above_80uA_for_regulated_load": shunt > 80e-6,
        "ready_high_low_and_open_trace_dc_levels": all(min(r[k] for k in
            ("ready_high_margin_V","reset_low_margin_V","open_trace_low_margin_V")) > 0 for r in levels),
        "healthy_edges_retrigger_before_expiry": min(r["healthy_margin_us"] for r in timing) > 0,
        "shortest_echo_pulse_exceeds_isolator_250ns": min(r["minimum_high_or_low_us"] for r in timing) > .25,
        "loss_echo_flags_before_100us_command_budget": fail_time < 100.,
        "static_only_defaults_by_15p75V_deadline": 750. <= deadline,
    }
    sources = [Path(__file__), threshold, supply, *args.sheets]
    evidence = dict(checkpoint="CB-428", hardware_verified=False,
        sources=["https://www.ti.com/lit/ds/symlink/iso7041.pdf",
                 "https://www.ti.com/lit/ds/symlink/lm4040.pdf",
                 "https://www.ti.com/lit/ds/symlink/tps3760.pdf",
                 "https://www.analog.com/media/en/technical-documentation/data-sheets/6900fa.pdf",
                 "https://www.analog.com/media/en/technical-documentation/data-sheets/69931234fc.pdf"],
        source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in sources},
        supply_peak_V=peak, total_allowance_A=AUX_LIMIT_A, maximum_aux_A=current,
        empty_cap_total_at_20V_A=empty_at_20,
        maximum_regulated_aux_A=max(r["regulated_total_A"] for r in power),minimum_shunt_A=shunt,
        minimum_shunt_required_A=80e-6, deadline_to_15p75V_us=deadline,
        default_max_us=750., worst_watchdog_request_us=fail_time,
        minimum_healthy_retrigger_margin_us=min(r["healthy_margin_us"] for r in timing),
        dc_corners=power, logic_level_corners=levels, timing_corners=timing, event_cases=len(faults), event_delay_by_state_us={state: [min(r["mute_after_us"] for r in faults if r["terminal"]==state), max(r["mute_after_us"] for r in faults if r["terminal"]==state)] for state in ("held_low","held_high_then_default_low")}, checks=checks,
        scope="One floating transmitter. Existing 2.5 mA gate-drive demand and 33 kΩ preload are separate. "
              "Installed resistors within ±1% except the original CB-413 divider. Use the 3.3 V, "
              "100 kbps, refresh-on maximum of 48.3 µA as a design allowance against the 2.5 V table's "
              "44.5 µA; confirm loaded mixed-supply operation. Both logic rails valid for healthy timing. "
              "Watchdog expiry requests latched mute. Does not include physical supervisor delay, power-down glitches, "
              "stuck-active timer, independent rearm, gate actuation, or common-mode displacement current.")
    (RESULTS/"return-ready-link.json").write_text(json.dumps(evidence,indent=2)+"\n")
    print(checks, current, shunt, fail_time)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sheets", nargs=5, type=Path, metavar="DATASHEET")
    main(parser.parse_args())
