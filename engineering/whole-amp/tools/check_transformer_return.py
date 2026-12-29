"""Screen three effects-return windings at the installed recovery port."""
import argparse
import hashlib
import json
from math import pi, sqrt
from pathlib import Path

import numpy as np

from check_loaded_return_mix import AMP, change, netlist, sp

SIM = AMP / "simulation"
FREQUENCIES = (20, 82.4, 440, 1000, 5000, 10000, 15000, 20000)
# Use the published EDCOR turns ratios. Approximate the Hammond ratio from Z.
CONFIGS = (("EDCOR XSM 150/10k", 8.2, 10), ("EDCOR XSM 600/50k", 9.1, 10),
           ("Hammond 1608A 16 ohm reverse", sqrt(8000/16), None))


def fixture(sic, diode, state, source):
    text = netlist(sic, diode, 6600, 42.26, 0, 0, state, 1000)
    text = change(text, "VINPUT pedal 0 dc 0 ac 1 SIN(0 0.04226 1000)", "VINPUT pedal 0 DC 0 AC 0")
    # The new winding drives the installed port. Remove the old amplifier's
    # series coupling and feedthrough. Keep the high-side shunt and bleed load.
    text = change(text, "COUT2 cmid port 2.2u", "* Previous output coupling lifted")
    text = change(text, "CSTRAY8 preout FX_RETURN .35p", "* Previous PA feedthrough lifted")
    text = change(text, "RBLEED port 0 1meg", "RBLEED port 0 680k")
    text = change(text, "VMON port driver8 0", "VMON port driver8 0\n" + source)
    return text


def probe(sic, diode, state):
    circuits = ("Vprobe port 0 DC 0 AC 1",
                "Iprobe 0 port DC 0 AC 0.001\nRprobe port 0 1k\nLprobe port 0 1Meg")
    readings = []
    hashes = []
    for source in circuits:
        text = fixture(sic, diode, state, source)
        hashes.append(hashlib.sha256(text.encode()).hexdigest())
        sp.load(text)
        sp.cmd("op")
        rows = {}
        for hz in FREQUENCIES:
            sp.cmd(f"ac lin 1 {hz} {hz}")
            v = complex(sp.vector("v(port)")[-1])
            receiver = complex(sp.vector("v(fx_return)")[-1])
            if source == circuits[0]:
                amps = -complex(sp.vector("i(vprobe)")[-1])
            else:
                amps = .001 - v/1000 - v/(2j*pi*hz*1e6)
            rows[hz] = (receiver/v, amps/v)
        readings.append(rows)
        sp.cmd("destroy all")
        sp.cmd("remcirc")
    result = []
    for hz, (h, y) in readings[0].items():
        h2, y2 = readings[1][hz]
        delta = max(abs(h2/h-1), abs(y2/y-1))
        assert delta < 1e-5 and y.real > 0, (state, hz, delta, y)
        result.append(dict(state=state, Hz=hz, transfer=[h.real, h.imag],
                           admittance_S=[y.real, y.imag], probe_relative_difference=delta))
    return result, hashes


def tone_requirements(loads, reference):
    rows = []
    for load in loads:
        hz = load["Hz"]
        matches = [r for r in reference if r["frequency_Hz"] == hz]
        if not matches:
            continue
        h, y = complex(*load["transfer"]), complex(*load["admittance_S"])
        receiver = [r["receiver"]["fundamental_Vpk"] for r in matches]
        high = max(receiver)/abs(h)
        rows.append(dict(state=load["state"], Hz=hz, receiver_Vpk=[min(receiver), max(receiver)],
                         high_winding_range_Vpk=[min(receiver)/abs(h), high],
                         high_winding_Ipk_A=abs(y)*high, real_W=high**2*y.real/2,
                         reactive_var=-high**2*y.imag/2))
    return rows


def overload_requirements(loads, wave_rows):
    band = {r["Hz"]:r for r in loads if r["state"] == "active"}
    results = []
    for row in wave_rows:
        if row["scale"] != 1:
            continue
        wave = np.asarray(row["wave_V"]["fx_return"])
        spectrum = np.fft.rfft(wave-wave.mean())
        assert len(wave) == 256
        volts = np.zeros_like(spectrum)
        amps = np.zeros_like(spectrum)
        for k in range(1, 5):
            r = band[k*5000]
            volts[k] = spectrum[k]/complex(*r["transfer"])
            amps[k] = volts[k]*complex(*r["admittance_S"])
        omitted = spectrum.copy()
        omitted[:5] = 0
        centered = wave-wave.mean()
        results.append(dict(rail_V=row["rail_V"], corner=row["corner"], steps=row["steps"],
            raw_receiver_range_V=[min(wave),max(wave)], centered_receiver_range_V=[min(centered),max(centered)],
            receiver_mean_V=float(wave.mean()), above_20k_RMS_fraction=float(np.linalg.norm(np.fft.irfft(omitted))/np.linalg.norm(centered)),
            four_harmonic_high_winding_peak_V=float(max(abs(np.fft.irfft(volts)))),
            four_harmonic_high_winding_peak_A=float(max(abs(np.fft.irfft(amps))))))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sic_model")
    parser.add_argument("diode_model")
    args = parser.parse_args()
    inputs = {}
    def receipt(name):
        path = SIM / (name+".json")
        inputs[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        return json.loads(path.read_text())
    loads, decks = [], {}
    for state in ("active", "muted"):
        rows, decks[state] = probe(args.sic_model, args.diode_model, state)
        loads.extend(rows)
    tones = tone_requirements(loads, receipt("pa-port-bleed")["tones"])
    overload = overload_requirements(loads, receipt("return-overload-replay")["rows"])
    rated = []
    midband = next(r for r in loads if r["Hz"] == 1000 and r["state"] == "active")
    for mains in (198, 220):
        curve = receipt(f"hot-output-curve-{mains}")
        row = curve["rows"][0]  # T04 sign-off uses the first rated window.
        assert row["settled"] and row["drive_mVpk"] == curve["anchor"]["input_mVpk"]
        assert abs(row["windows"][-1]["power_W"] - curve["anchor"]["power_W"]) < .025
        ports = row["windows"][-1]["ports_Vpk"]
        rated.append(dict(mains_V=mains, jack_Vpk=ports["jack_tip"], receiver_Vpk=ports["fx_return"],
                          high_winding_Vpk=ports["fx_return"]/abs(complex(*midband["transfer"]))))
    candidates = []
    for name, ratio, limit in CONFIGS:
        winding_v = max(r["high_winding_range_Vpk"][1] for r in tones)
        freq_rows = [dict(Hz=r["Hz"], state=r["state"], low_winding_rms_V=r["high_winding_range_Vpk"][1]/(sqrt(2)*ratio),
                      differential_Vpk=r["high_winding_range_Vpk"][1]/ratio,
                      load_only_leg_Apk=ratio*r["high_winding_Ipk_A"]) for r in tones]
        candidates.append(dict(configuration=name, ratio=ratio, rated_input_rms_V=limit,
             ideal_high_ceiling_Vpk=limit*sqrt(2)*ratio if limit else None, sine_rows=freq_rows,
             worst_clean_leg_Vpk=max(r["high_winding_Vpk"] for r in rated)/(2*ratio),
             worst_strong_leg_Vpk=winding_v/(2*ratio),
             clipped_four_harmonic_leg_Vpk=max(r["four_harmonic_high_winding_peak_V"] for r in overload)/(2*ratio),
             clipped_four_harmonic_load_only_leg_Apk=ratio*max(r["four_harmonic_high_winding_peak_A"] for r in overload)))
    out = dict(checkpoint="CB-378", hardware_verified=False, source_sha256=inputs, probe_deck_sha256=decks,
               scope="Hot installed return load, two independent AC probes. Ideal winding ratios exclude core, copper and leakage. Clipped projection uses four harmonics.",
               manufacturers={"EDCOR":"https://edcorusa.com/products/xsm-series-2-1-2w-balanced-or-unbalanced-line-matching-transformers",
                              "Hammond":"https://www.hammfg.com/files/parts/pdf/1608A.pdf"},
               loads=loads, rated_clean=rated, strong_sines=tones, clipped=overload, candidates=candidates)
    (SIM/"transformer-return-window.json").write_text(json.dumps(out, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
