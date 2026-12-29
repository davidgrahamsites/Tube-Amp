"""Screen two common receiver-feedback laws and isolate the winding power limit."""
import argparse
from hashlib import sha256
import json

import numpy as np

from check_return_bridge_waveform import (
    FILTER_C, FILTER_L, HIGH_R, LEG_R, LOW_R, MAGNETIZING_H, RATIO,
    SIM, bridge_circuit, change, sp,
)

DELAYS_US = (0., 1.25, 2.5)
TONE_HZ = 20000
TONE_GAIN = 8.96
# Voltage sense at JR1. Both controllers drive the averaged differential source.
# (name, DC gain, lead zero Hz, lead pole Hz, high-frequency pole Hz).
LAWS = (("weak", .005, None, None, 100000.), ("lead", .15, 6800., 68000., 100000.))


def transfer(frequency, law):
    _, gain, zero, pole, cutoff = law
    jf = 1j * frequency
    lead = 1. if zero is None else (1 + jf / zero) / (1 + jf / pole)
    return gain * lead / (1 + jf / cutoff)


def injected_bridge(deck):
    # Excite only the differential bridge. Silence the independent pedal source.
    deck = change(deck, "VINPUT pedal 0 DC 0 AC 1", "VINPUT pedal 0 DC 0 AC 0")
    deck = change(deck, "Esrcp srcp 0 signal 0 5", "Vtestp srcp 0 DC 0 AC 0.5")
    return change(deck, "Esrcn srcn 0 signal 0 -5", "Vtestn srcn 0 DC 0 AC -0.5")


def sweep(deck, density):
    sp.load(deck)
    sp.cmd("op")
    sp.cmd(f"ac dec {density} 0.05 20Meg")
    f = np.real(sp.vector("frequency"))
    drive = np.asarray(sp.vector("v(srcp)")) - sp.vector("v(srcn)")
    h = np.asarray(sp.vector("v(fx_return)")) / drive
    sp.cmd("destroy all")
    sp.cmd("remcirc")
    assert np.isfinite(h).all() and len(h) == len(f)
    return f, h


def contour(f, h, law, delay_us):
    loop = transfer(f, law) * h * np.exp(-2j * np.pi * f * delay_us * 1e-6)
    # Traverse the imaginary axis from negative to positive frequency. Mirror the
    # positive branch, bridge the tiny DC gap, then close through L=0 at infinity.
    path = np.r_[1., 1 + loop[::-1].conj(), 1 + loop, 1.]
    steps = np.angle(path[1:] / path[:-1])
    turns = int(round(steps.sum() / (2 * np.pi)))
    assert abs(loop[-1]) < 1e-3 and (1 + loop[0]).real > 0
    assert abs(steps.sum() - turns * 2 * np.pi) < 1e-8
    crossings = np.flatnonzero((loop[1:].imag * loop[:-1].imag < 0))
    cross = []
    for i in crossings:
        a, b = loop[i:i + 2]
        frac = -a.imag / (b.imag - a.imag)
        real = (a + frac * (b - a)).real
        if real < -1:
            cross.append(dict(Hz=float(f[i] * (f[i+1] / f[i])**frac), real=float(real)))
    # Crossing the negative real axis upwards contributes a clockwise winding.
    by_crossings = sum(-2 if loop[i+1].imag > 0 else 2 for i in crossings
                       if (loop[i] - loop[i].imag * (loop[i+1] - loop[i]) /
                           (loop[i+1].imag - loop[i].imag)).real < -1)
    assert by_crossings == turns
    return dict(winding=turns, min_distance=float(min(abs(1 + loop))),
                endpoint_gain=float(abs(loop[-1])), largest_step_deg=float(np.degrees(max(abs(steps)))),
                real_crossings_left_of_minus_one=cross)


def loaded_winding_drive(hz, target, receiver_per_port, port_admittance, ratio,
                         high_r, low_r, low_magnetizing_h, leakage_h):
    """Solve from the JR1 target back to the differential bridge, with peak phasors."""
    vp = target / receiver_per_port
    jw = 2j * np.pi * hz
    ih = port_admittance * vp
    low_emf = (vp + high_r * ih) / ratio
    iw = ratio * ih + low_emf / (jw * low_magnetizing_h)
    vf = low_emf + (low_r + jw * leakage_h) * iw
    ib = iw + jw * FILTER_C / 2 * vf
    drive = vf + 2 * (LEG_R + jw * FILTER_L) * ib
    watts = (drive * ib.conjugate()).real / 2
    dissipated = (abs(vp)**2 * port_admittance.real + high_r * abs(ih)**2 +
                  low_r * abs(iw)**2 + 2 * LEG_R * abs(ib)**2) / 2
    np.testing.assert_allclose(watts, dissipated, rtol=1e-9, atol=1e-12)
    return drive, watts, iw, low_emf


def winding_limit(port, target, leakage, budget, original_power):
    h, y = complex(*port["transfer"]), complex(*port["admittance_S"])
    def power(r):
        return loaded_winding_drive(TONE_HZ, target, h, y, RATIO, HIGH_R, r,
                                    MAGNETIZING_H / RATIO**2, leakage)[1]
    error = abs(power(LOW_R) - original_power)
    assert error < 1e-4 and power(0) < budget < power(LOW_R)
    low, high = 0., LOW_R
    for _ in range(52):
        mid = (low + high)/2
        if power(mid) <= budget:
            low = mid
        else:
            high = mid
    assert abs(power(low) - budget) < 1e-12
    return dict(max_low_copper_ohm=low, catalog_low_copper_W=power(LOW_R),
                zero_low_copper_W=power(0), control_power_difference_W=error)


def run_case(args, case, ideal, port, budget):
    state, leakage = case["state"], case["leakage_low_uH"] / 1e6
    deck = bridge_circuit(args.sic, args.diode, state, leakage)
    assert sha256(deck.encode()).hexdigest() == case["deck_sha256"]
    r = next(x for x in case["response"] if x["Hz"] == TONE_HZ)
    h, y, tip = (complex(*r[key]) for key in ("receiver_per_drive", "drive_admittance_S", "receiver_per_tip"))
    target = next(t for t in ideal["tones"] if t["Hz"] == TONE_HZ)
    low, high = target["target_Vpk"]
    ceiling = min(high, float(abs(h)*min(15., np.sqrt(2*budget/y.real))))
    injection = injected_bridge(deck)
    coarse, fine = (sweep(injection, density) for density in (96,384))
    at_tone = np.interp(np.log(TONE_HZ), np.log(fine[0]), fine[1])
    assert abs(at_tone/h - 1) < .001
    results = []
    for law in LAWS:
        for delay in DELAYS_US:
            check = contour(*fine, law, delay)
            coarse_check = contour(*coarse, law, delay)
            assert coarse_check["winding"] == check["winding"] and check["largest_step_deg"] < 45
            fb = transfer(TONE_HZ,law) * h * np.exp(-2j*np.pi*TONE_HZ*delay*1e-6)
            v = 1.35 * abs(tip / (1 + fb))
            volts = TONE_GAIN * v
            watts = (volts/abs(h))**2*y.real/2
            results.append(dict(law=law[0], delay_us=delay, Nyquist=check,
                                coarse_winding=coarse_check["winding"], ref_gain_window=[low/v,ceiling/v],
                                trial_JR1_Vpk=volts, trial_drive_W=watts,
                                trial_drive_Vpk=volts/abs(h), tone_and_budget_fit=bool(low <= volts <= ceiling)))
    return dict(state=state, leakage_low_uH=case["leakage_low_uH"], deck_sha256=case["deck_sha256"],
                injection_sha256=sha256(injection.encode()).hexdigest(), sweep_points=[len(coarse[0]),len(fine[0])], tone_control_relative_error=float(abs(at_tone/h-1)),
                comparisons=results, copper=winding_limit(port, high, leakage, budget, target["required_W"][1]))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("sic")
    ap.add_argument("diode")
    args = ap.parse_args()
    files = [SIM/name for name in ("return-bridge-waveform.json","return-ideal-correction.json","transformer-return-window.json")]
    bridge, ideal, window = (json.loads(p.read_text()) for p in files)
    budget = ideal["available_drive_power_W"]
    rows = []
    for case, bounds in zip(bridge["rows"], ideal["rows"], strict=True):
        assert (case["state"],case["leakage_low_uH"]) == (bounds["state"],bounds["leakage_low_uH"])
        port = next(p for p in window["loads"] if p["state"] == case["state"] and p["Hz"] == TONE_HZ)
        rows.append(run_case(args,case,bounds,port,budget))
    summary = {}
    for name, *_ in LAWS:
        checks = [c for r in rows for c in r["comparisons"] if c["law"] == name]
        summary[name] = dict(common_gain_lower=max(c["ref_gain_window"][0] for c in checks),
                             common_gain_upper=min(c["ref_gain_window"][1] for c in checks),
                             zero_winding_trials=sum(c["Nyquist"]["winding"]==0 for c in checks),
                             tone_and_budget_at_trial_gain=sum(c["tone_and_budget_fit"] for c in checks))
    result = dict(checkpoint="CB-385", hardware_verified=False,
                  scope="Averaged differential source and unchanged loaded circuits. External delay sensitivities. Algebraic sine amplitudes of an unstable loop are not achievable steady-state predictions. Winding loss limit holds the other model parameters fixed.",
                  source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in files},
                  control_laws=LAWS, external_delays_us=DELAYS_US, sweep_Hz=[.05,20e6],
                  trial_20k_reference_gain=TONE_GAIN, AC_budget_W=budget, rows=rows, summary=summary)
    (SIM/"return-output-feedback.json").write_text(json.dumps(result, indent=2,allow_nan=False)+"\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
