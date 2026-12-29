"""Test the effects-return shunts with imposed differential bridge pulses at zero pedal input."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import numpy as np

from check_1608a_return_drive import SIM, hammond_bridge
from check_return_bridge_waveform import change, sp
from check_return_output_feedback import injected_bridge

START_US = 20.0
STOP_US = 170.0
EDGE_US = 0.1
ON_DELAY_US = 1.369
QUIET_V = 0.700
MODES = ("open", "pre_muted", "on_fault")
NODES = ("v(fx_return)", "v(port)", "v(srcp)", "v(srcn)", "v(ex)", "v(fn)",
         "i(lfilterp)", "i(lfiltern)", "i(vsense)", "v(cmd13)", "v(island13)",
         "v(cmd13B20)", "v(island13B20)")


def fault_deck(healthy, mode, sign, width_us, command_delay_us=ON_DELAY_US):
    net = healthy
    for source, positive in (("Vtestp", True), ("Vtestn", False)):
        node = "srcp" if positive else "srcn"
        initial_ac = "0.5" if positive else "-0.5"
        offset = sign * (7.5 if positive else -7.5)
        points = [(0, 7.5), (START_US, 7.5), (START_US + EDGE_US, 7.5 + offset),
                  (START_US + width_us, 7.5 + offset), (START_US + width_us + EDGE_US, 7.5)]
        waveform = " ".join(f"{time:.9f}u {value:g}" for time, value in points)
        net = change(net, f"{source} {node} 0 DC 0 AC {initial_ac}", f"{source} {node} 0 PWL({waveform})")
    for suffix in ("", "B20"):
        gate = f"Vctl13{suffix} cmd13{suffix} island13{suffix}"
        command = {"open": "-18", "pre_muted": "0", "on_fault":
                   f"PWL(0 -18 {START_US + command_delay_us}u -18 {START_US + command_delay_us + EDGE_US}u 0)"}[mode]
        net = change(net, gate + " -18", gate + " " + command)
    return net


def run(job, *, observe=None, command_delay_us=ON_DELAY_US, newton_iterations=None):
    healthy, mode, sign, width_us, step_ns = job
    deck = fault_deck(healthy, mode, sign, width_us, command_delay_us)
    sp.load(deck)
    if newton_iterations:
        sp.cmd(f"option itl4={newton_iterations}")
    nodes = (*NODES, "v(fp)") if observe else NODES
    sp.cmd("save " + " ".join(nodes).lower())
    sp.cmd(f"tran {step_ns}n {STOP_US}u 0 {step_ns}n")
    t = np.asarray(sp.vector("time"))
    assert len(t) and t[-1] >= STOP_US * 1e-6 - 1e-12, (mode, sign, width_us, sp.logs[-12:])
    data = {node: np.asarray(sp.vector(node.lower())).copy() for node in nodes}
    sp.cmd("destroy all")
    sp.cmd("remcirc")
    assert all(len(v) == len(t) and np.isfinite(v).all() for v in data.values())
    before = (t >= (START_US - 2) * 1e-6) & (t <= (START_US - .1) * 1e-6)
    assert np.any(before)
    after = t >= START_US * 1e-6
    receiver = data["v(fx_return)"]
    idle = float(np.mean(receiver[before]))
    motion = abs(receiver - idle)
    assert np.ptp(receiver[before]) < .001
    drive = data["v(srcp)"] - data["v(srcn)"]
    assert abs(np.max(abs(drive)) - abs(sign) * 15) < 1e-5
    for suffix in ("", "B20"):
        gate = data[f"v(cmd13{suffix})"] - data[f"v(island13{suffix})"]
        assert abs(gate[-1] - (-18 if mode == "open" else 0)) < 1e-5
    peak = float(max(motion[after]))
    crossing = np.flatnonzero(after & (motion > QUIET_V))
    low_emf = data["v(ex)"] - data["v(fn)"]
    flux_change = np.cumsum((low_emf[1:] + low_emf[:-1]) * np.diff(t) / 2)
    print(f"{mode} {sign:+d} {width_us:g} us, {step_ns:g} ns step, JR1 excursion {peak:.6g} V", flush=True)
    diagnostics = observe(t, data, idle) if observe else {}
    return dict(**diagnostics, mode=mode, sign=sign, width_us=width_us, timestep_ns=step_ns,
                deck_sha256=sha256(deck.encode()).hexdigest(), reached_us=float(t[-1]*1e6),
                pre_fault_JR1_V=idle, receiver_peak_motion_V=peak,
                receiver_peak_us=float(1e6 * t[np.argmax(np.where(after, motion, -1))] - START_US),
                first_above_limit_us=float(1e6 * t[crossing[0]] - START_US) if len(crossing) else None,
                quiet=peak <= QUIET_V, receiver_final_motion_V=float(motion[-1]),
                port_peak_V=float(max(abs(data["v(port)"][after]))),
                bridge_leg_peak_A=float(max(max(abs(data[n][after])) for n in ("i(lfilterp)", "i(lfiltern)"))),
                winding_high_peak_A=float(max(abs(data["i(vsense)"][after]))),
                max_abs_excitation_integral_Vs=float(max(abs(flux_change))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sic")
    parser.add_argument("diode")
    args = parser.parse_args()
    reference = SIM / "1608a-return-drive.json"
    rows = json.loads(reference.read_text())["rows"]
    case, = [r for r in rows if (r["state"],r["leakage_low_uH"],r["copper_scale"],r["magnetizing_basis"])
             == ("active",10,1,"from_driven_winding")]
    healthy = injected_bridge(hammond_bridge(args.sic, args.diode, "active", 10e-6, 1, .2104))
    digest = sha256(healthy.encode()).hexdigest()
    assert digest == case["integrated_control"]["deck_sha256"]
    pulses = list(product(MODES, (-1, 1), (2.5, 8.0)))
    controls = [(mode, 0, 2.5) for mode in MODES]
    with ProcessPoolExecutor(max_workers=3) as pool:
        checks = list(pool.map(run, [(healthy, *job, 20) for job in controls + pulses]))
        repeats = list(pool.map(run, [(healthy, *job, 5) for job in pulses]))
    sources = {reference.name:sha256(reference.read_bytes()).hexdigest()}
    for path in (Path(args.sic), Path(args.diode)):
        sources[path.name] = sha256(path.read_bytes()).hexdigest()
    result = dict(checkpoint="CB-390", hardware_verified=False, source_sha256=sources,
                  healthy_control_deck_sha256=digest, quiet_limit_V=QUIET_V,
                  source="https://www.ti.com/lit/ds/symlink/tpa3128d2.pdf",
                  scope="Zero pedal input and nominal driven-winding scenario. Two stiff bridge legs at 7.5 V idle "
                        "impose equal and opposite excursions to 0 and 15 V. The pulse width is between the starts "
                        "of its two 0.1 us edges. Both high-side receiver shunts operate together. Fault command "
                        "delay is imposed. No transistor switching, driver fault detector or magnetic saturation model.",
                  no_pulse_controls=checks[:len(controls)], rows=checks[len(controls):], refined=repeats)
    for standard, refined in zip(result["rows"], repeats):
        assert (standard["mode"], standard["sign"], standard["width_us"]) == (refined["mode"], refined["sign"], refined["width_us"])
        assert standard["quiet"] == refined["quiet"]
        difference = abs(standard["receiver_peak_motion_V"] - refined["receiver_peak_motion_V"])
        assert difference < max(.01, .01 * refined["receiver_peak_motion_V"]), (standard, refined)
    target = SIM / "return-bridge-pulse.json"
    target.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    for row in repeats:
        print(row["mode"], row["sign"], row["width_us"], row["receiver_peak_motion_V"], row["bridge_leg_peak_A"])


if __name__ == "__main__":
    main()
