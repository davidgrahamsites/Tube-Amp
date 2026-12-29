"""Calculate required reverse-winding drive of a Hammond 1608A at the installed receiver."""
import argparse
from hashlib import sha256
import json
from math import sqrt

import numpy as np

from check_return_bridge_waveform import (
    SIM, measure, port_circuit, bridge_circuit, change,
    HIGH_R as BASE_HIGH_R, LOW_R as BASE_LOW_R, RATIO as BASE_RATIO, MAGNETIZING_H,
)
from check_return_ideal_correction import PARTIALS, peak
from check_return_output_feedback import injected_bridge, loaded_winding_drive

RATIO = sqrt(8000/16)
HIGH_R = 182.
LOW_R = .379
# Each value is an extrapolation from a different 1 V, 1 kHz open-circuit test.
MAGNETIZING = {"from_high_winding": 7.5/RATIO**2, "from_driven_winding": .2104}
LISTING = "https://www.hammfg.com/files/parts/pdf/1608A.pdf"


def study(port, tones, waves, copper_scale, leakage, magnetizing, budget, rail):
    def drive(hz, target, inductance=magnetizing):
        transfer, admittance = port[hz]
        return loaded_winding_drive(hz, target, transfer, admittance, RATIO, HIGH_R*copper_scale,
                                    LOW_R*copper_scale, inductance, leakage)
    def fits(voltage, power):
        return bool(voltage <= rail and power <= budget)
    def bass_ok(inductance):
        target = next(t["receiver_Vpk"][1] for t in tones if t["Hz"]==20)
        v, w, _, _ = drive(20, target, inductance)
        return fits(abs(v), w)
    low, high = .001, 1.
    assert not bass_ok(low) and bass_ok(high)
    for _ in range(48):
        mid = (low + high)/2
        if bass_ok(mid):
            high = mid
        else:
            low = mid
    result_tones=[]
    for t in tones:
        hz = t["Hz"]
        v, w, iw, emf = drive(hz, t["receiver_Vpk"][1])
        result_tones.append(dict(Hz=hz, upper_target_Vpk=t["receiver_Vpk"][1],
                                 drive_Vpk=abs(v), modeled_power_W=w, driven_winding_Apk=abs(iw),
                                 core_excitation_Vrms=abs(emf)/sqrt(2), power_margin_W=budget-w,
                                 fits=fits(abs(v), w)))
    clips=[]
    for r in waves:
        wave=np.asarray(r["wave_V"]["fx_return"])
        harmonics=2*np.fft.rfft(wave-wave.mean())[1:PARTIALS+1]/len(wave)
        requirements=[drive(5000*k, v) for k,v in enumerate(harmonics,1)]
        voltage=peak(np.asarray([v for v,*_ in requirements]))
        watts=float(sum(w for _,w,_,_ in requirements))
        clips.append(dict(rail_V=r["rail_V"],corner=r["corner"],required_peak_V=voltage,
                          real_W=watts,fits=fits(voltage,watts)))
    return dict(tones=result_tones,clipped=clips,min_low_magnetizing_H_at_20Hz=high,
                all_drive_checks_fit=all(t["fits"] for t in result_tones+clips))


def hammond_bridge(sic, diode, state, leakage, scale, inductance):
    deck = bridge_circuit(sic, diode, state, leakage)
    substitutions = (
        (f"Rlowcopper fp aftercu {BASE_LOW_R}", f"Rlowcopper fp aftercu {LOW_R*scale}"),
        (f"Lmag ex fn {MAGNETIZING_H/BASE_RATIO**2}", f"Lmag ex fn {inductance}"),
        (f"Eturns induced 0 ex fn {BASE_RATIO}", f"Eturns induced 0 ex fn {RATIO}"),
        (f"Fload ex fn Vsense {BASE_RATIO}", f"Fload ex fn Vsense {RATIO}"),
        (f"Rhighcopper winding port {BASE_HIGH_R}", f"Rhighcopper winding port {HIGH_R*scale}"),
    )
    for old, new in substitutions:
        deck = change(deck, old, new)
    return deck


def verify_integrated(sic, diode, state, leakage, scale, inductance, port):
    deck = injected_bridge(hammond_bridge(sic, diode, state, leakage, scale, inductance))
    data = measure(deck, ["v(fx_return)", "i(vtestp)", "i(vtestn)"])
    voltage_error, power_error = [], []
    for hz in sorted({20, 1000, 20000, *(5000*k for k in range(1, PARTIALS+1))}):
        d = data[hz]
        drive, power, _, _ = loaded_winding_drive(hz, 1., *port[hz], RATIO, HIGH_R*scale,
                                                   LOW_R*scale, inductance, leakage)
        integrated_drive = 1 / d["v(fx_return)"]
        conductance = ((d["i(vtestn)"] - d["i(vtestp)"]) / 2).real
        assert conductance > 0 and power > 0
        voltage_error.append(abs(integrated_drive/drive - 1))
        power_error.append(abs(abs(integrated_drive)**2 * conductance / (2*power) - 1))
    assert max(voltage_error) < .001 and max(power_error) < .001
    return dict(deck_sha256=sha256(deck.encode()).hexdigest(), frequencies=len(voltage_error),
                max_relative_complex_drive_error=max(voltage_error), max_relative_real_power_error=max(power_error))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("sic")
    ap.add_argument("diode")
    args=ap.parse_args()
    paths=[SIM/n for n in ("transformer-return-window.json","return-overload-replay.json",
                           "return-ideal-correction.json","return-output-feedback.json")]
    window,replay,ideal,control=(json.loads(p.read_text()) for p in paths)
    assert window["candidates"][-1]["ratio"] == RATIO
    assert control["AC_budget_W"] == ideal["available_drive_power_W"]
    budget,rail=ideal["available_drive_power_W"],ideal["optimistic_differential_rail_Vpk"]
    rows=[]
    hashes={}
    waves=[r for r in replay["rows"] if r["scale"]==1 and r["steps"]==384]
    assert len(waves)==4
    for state in ("active","muted"):
        deck=port_circuit(args.sic,args.diode,state)
        hashes[state]=sha256(deck.encode()).hexdigest()
        assert hashes[state]==window["probe_deck_sha256"][state][0]
        data=measure(deck,["v(fx_return)","i(vprobe)"])
        port={hz:(d["v(fx_return)"],-d["i(vprobe)"]) for hz,d in data.items()}
        for p in window["loads"]:
            if p["state"]==state:
                np.testing.assert_allclose(port[p["Hz"]], [complex(*p["transfer"]), complex(*p["admittance_S"])],
                                           rtol=1e-7,atol=1e-12)
        tones=[t for t in window["strong_sines"] if t["state"]==state]
        assert {t["Hz"] for t in tones} == {20,1000,20000}
        for leak in (0.,10.,50.):
            for copper_scale in (1.,1.25):
                for assumption,inductance in MAGNETIZING.items():
                    check=study(port,tones,waves,copper_scale,leak/1e6,inductance,budget,rail)
                    verification = verify_integrated(args.sic, args.diode, state, leak/1e6, copper_scale,
                                                     inductance, port)
                    rows.append(dict(integrated_control=verification, state=state, leakage_low_uH=leak,copper_scale=copper_scale,
                                     magnetizing_basis=assumption,assumed_low_magnetizing_H=inductance,**check))
    result=dict(checkpoint="CB-386", hardware_verified=False, manufacturer=LISTING,
                source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in paths}, probe_deck_sha256=hashes,
                turns_ratio=RATIO, high_winding_DCR_ohm=HIGH_R, driven_winding_DCR_ohm=LOW_R,
                specified_OC_H_at_1kHz_1V={"high_winding":7.5,"16_ohm_winding":.2104},
                low_winding_impedance_magnitude_ohm_at_1kHz_1V=642.8,
                drive_AC_budget_W=budget, optimistic_drive_ceiling_Vpk=rail,
                scope="Each sine or clipped harmonic has independently set amplitude and phase. Two magnetizing projections at 20 Hz are scenarios, not measured endpoints or component limits. Winding copper at 1.25 times typical and low-referred leakage are sensitivities. Achievable closed-loop transfer, excitation and losses under drive, iron and switching loss, thermal behavior and distortion require evidence.",
                rows=rows)
    (SIM/"1608a-return-drive.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(sum(r["all_drive_checks_fit"] for r in rows), "of", len(rows), "fit every drive bound")


if __name__ == "__main__":
    main()
