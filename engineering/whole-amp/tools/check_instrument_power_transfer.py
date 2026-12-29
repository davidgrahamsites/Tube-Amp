#!/usr/bin/env python3
"""Measure clean-channel power transfer to three matched resistors at the CB-368 nominal hot idle point.

Usage: python3 check_instrument_power_transfer.py SIC_MODEL US1G_MODEL BAV199_MODEL US1M_MODEL
Rebuild with the project's KiCad shared-library adapter. Read saved results using standard Python:
python3 check_instrument_power_transfer.py --calculate 8 15000 0.1
The calculator accepts tap in ohms, frequency in Hz and measured J1 voltage in mV RMS.
"""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

SIM = Path(__file__).resolve().parents[1] / "simulation"
FREQUENCIES = (20.60, 27.50, 30.87, 36.71, 41.20, 43.65, 46.25, 61.74, 73.42, 82.41, 98.,
               110., 130.81, 164.81, 329.63, 392., 523.25, 659.26, 1000., 1174.66, 1318.51,
               2000., 3200., 4000., 5000., 7000., 8000., 10000., 16000., 20000.)
INPUT_VPK = .001
RAILS = ("b_main", "b_pre", "screen_limited", "bias_grid")
TAP_CAP_PF = {4: 125, 8: 75, 16: 75}
SOURCES = ("preamp-winding-restart.json", "hot-bias-idle.json", "candidate-feedback.json",
           "powered-output-selector.json", "hot-rated-protection-nominal-high.json", "hot-feedback-envelope.json", "hot-output-curve-220.json")


def digest(data):
    return sha256(data).hexdigest()


def full_audio_deck(base, rails):
    from check_loaded_return_mix import change

    # Keep every audio component through the original linear dry-return model.
    # Replace the time-varying mains network by the four powered idle voltages.
    before_supply, start_of_supply, _ = base.partition("\nVline line 0 ")
    assert start_of_supply and "Epa pa_lin 0 low 0 20.7597173" in before_supply
    for line in ("R17 b_pre b_early 10k", "C12 b_early 0 50u"):
        assert base.splitlines().count(line) == 1
        before_supply += "\n" + line
    old, = [line for line in before_supply.splitlines() if line.startswith("Bsource PICKUP ")]
    deck = change(before_supply+"\n", old, f"Vpickup PICKUP 0 DC 0 AC {INPUT_VPK}")
    rail_lines = [f"Vheld_{key} {key} 0 {rails[key]:.12g}" for key in RAILS]
    assert len([line for line in deck.splitlines() if line.startswith("XV")]) == 10
    return deck + "\n".join(rail_lines) + "\n.end\n"


def vector(name):
    import spice_runtime as SP

    return complex(SP.vector(name)[-1])


def solve_fixture(deck, tap, primary_half_ohm, full):
    import spice_runtime as SP
    from check_loaded_return_mix import change

    measured_deck = change(deck, f"RLOAD SPEAKER 0 {tap}",
                           f"Vjack SPEAKER jack_resistor 0\nRLOAD jack_resistor 0 {tap}")
    assert measured_deck.splitlines().count("R31 OT_4 NFB_NODE 100000.0") == 1
    SP.load(measured_deck)
    try:
        SP.cmd("op")
        plate = [(vector(f"v(p{s}_w)")-vector(f"v(ot_p{s})")).real / primary_half_ohm for s in "ab"]
        rows = []
        for hz in FREQUENCIES:
            SP.cmd(f"ac lin 1 {hz} {hz}")
            assert abs(vector("frequency").real-hz) < 1e-6
            voltage = vector("v(speaker)")
            current = vector("i(vjack)")
            real_power = .5*(voltage*current.conjugate()).real
            assert abs(voltage/current-tap) < 1e-6 and real_power > 0
            assert math.isclose(real_power, abs(voltage)**2/(2*tap), rel_tol=1e-8)
            drive = vector("v(pa_lin)" if full else "v(test_in)")
            recovery = real_power/(.5*abs(drive)**2)
            point = {"hz": hz, "recovery_to_jack_W_per_Vrms_squared": recovery}
            if full:
                pickup, jack_in = vector("v(pickup)"), vector("v(input)")
                assert abs(pickup-INPUT_VPK) < 1e-12
                point.update(source_Vpk=abs(pickup), instrument_jack_Vpk=abs(jack_in),
                             recovery_pre_coupling_Vpk=abs(drive), speaker_Vpk=abs(voltage),
                             speaker_Apk=abs(current), speaker_W_at_1mVpk_source=real_power,
                             fixed_tap4_Vpk=abs(vector("v(ot_4)")), speaker_phase_deg=math.degrees(math.atan2(voltage.imag,voltage.real)),
                             source_to_jack_W_per_Vrms_squared=real_power/(.5*abs(pickup)**2),
                             instrument_jack_to_speaker_W_per_Vrms_squared=real_power/(.5*abs(jack_in)**2))
            rows.append(point)
    finally:
        SP.cmd("destroy all")
        SP.cmd("remcirc")
    return digest(measured_deck.encode()), plate, rows


def logarithmic_trace(deck, tap, direct=False):
    """Solve the full audio circuit at 200 samples per decade; add exact 1 kHz, 15 kHz and end points."""
    import spice_runtime as SP
    from check_loaded_return_mix import change

    trial = change(deck, f"RLOAD SPEAKER 0 {tap}",
                   f"Vjack SPEAKER jack_resistor 0\nRLOAD jack_resistor 0 {tap}")
    if direct:
        # Hold the actual input jack at 0.1 mV RMS at every frequency.
        trial = change(trial, f"Vpickup PICKUP 0 DC 0 AC {INPUT_VPK}",
                       f"Vpickup PICKUP 0 DC 0 AC {math.sqrt(2)*1e-4:.16g}")
        trial = change(trial, "RSOURCE PICKUP INPUT 20k", "Vinput_probe PICKUP INPUT 0")
        trial = change(trial, "CCABLE INPUT 0 470p", "* J1 is driven directly for the constant-voltage test.")
    SP.load(trial)
    results = {}
    try:
        SP.cmd("op")
        for command in ("ac dec 200 27.5 20000","ac lin 1 1000 1000","ac lin 1 15000 15000","ac lin 1 20000 20000"):
            SP.cmd(command)
            values = [SP.vector(n) for n in ("frequency","v(input)","v(pickup)","v(pa_lin)","v(speaker)","i(vjack)")]
            for f,j1,source,recovery,speaker,current in zip(*values):
                real_w = 0.5*(speaker*current.conjugate()).real
                assert real_w>0 and math.isclose(real_w,abs(speaker)**2/(2*tap),rel_tol=1e-8)
                if direct:
                    assert math.isclose(abs(j1)/math.sqrt(2),1e-4,rel_tol=1e-10)
                frequency = round(float(complex(f).real), 8)
                results[frequency] = (real_w/(0.5*abs(j1)**2), real_w/(0.5*abs(source)**2),
                                      real_w/(0.5*abs(recovery)**2), real_w)
    finally:
        SP.cmd("destroy all")
        SP.cmd("remcirc")
    assert min(results)==27.5 and max(results)==20000
    return results


def power_trace(deck, tap, labeled):
    generic = logarithmic_trace(deck, tap)
    direct = logarithmic_trace(deck, tap, direct=True)
    frequencies = sorted(generic)
    assert frequencies == sorted(direct)
    max_error = max(abs(generic[f][0]/direct[f][0]-1) for f in frequencies)
    assert max_error < 2e-6, (tap,max_error)
    reference = generic[1000.]
    assert math.isclose(reference[0],labeled["instrument_jack_to_speaker_W_per_Vrms_squared"],rel_tol=1e-7)
    points = []
    for f in frequencies:
        j1,source,recovery,_ = generic[f]
        points.append([f, j1, 10*math.log10(j1/reference[0]), direct[f][3],
                       source, 10*math.log10(source/reference[1]), 10*math.log10(recovery/reference[2])])
    fields = ["hz", "constant_J1_W_per_Vrms_squared", "constant_J1_relative_1k_dB",
              "watts_at_constant_J1_0p1mVrms", "constant_source_W_per_Vrms_squared",
              "constant_source_relative_1k_dB", "constant_recovery_relative_1k_dB"]
    flat = lambda row: dict(zip(fields,row))
    extrema = []
    for left, middle, right in zip(points, points[1:], points[2:]):
        if left[1] < middle[1] > right[1]:
            extrema.append({"kind":"local maximum",**flat(middle)})
        elif left[1] > middle[1] < right[1]:
            extrema.append({"kind":"local minimum",**flat(middle)})
    return dict(tap_ohm=tap, point_count=len(points), columns=fields, points=points,
                exact_15k=flat(next(row for row in points if row[0]==15000)),
                minimum=flat(min(points,key=lambda row:row[1])), maximum=flat(max(points,key=lambda row:row[1])),
                interior_extrema=extrema, max_relative_error_direct_J1_vs_normalized=max_error)


def calculate_from_receipt(path, inputs):
    """Read a stored curve without loading a schematic or needing vendor model files."""
    tap, hz, millivolts = (float(value) for value in inputs)
    if tap not in (4,8,16) or not 27.5 <= hz <= 20000 or not math.isfinite(millivolts) or millivolts < 0:
        raise SystemExit("Enter 4, 8 or 16 Ω, 27.5–20,000 Hz and a non-negative J1 voltage in mV RMS.")
    receipt = json.loads(path.read_text())
    item, = [s for s in receipt["dense_power_transfer"]["taps"] if s["tap_ohm"]==tap]
    rows = item["points"]
    gain = next((r[1] for r in rows if r[0]==hz),None)
    if gain is None:
        above = next(i for i,row in enumerate(rows) if row[0]>hz)
        lo, hi = rows[above-1], rows[above]
        alpha = math.log(hz/lo[0])/math.log(hi[0]/lo[0])
        gain = lo[1]*(hi[1]/lo[1])**alpha
    power = gain*(millivolts/1000.)**2
    print(f"{hz:g} Hz at {millivolts:g} mV RMS measured at J1, {tap:g} Ω matched load. "
          f"Small-signal coefficient {gain:.8g} W/Vrms². Linear estimate {power:.8g} W.")


def run(base, _end, copper, rp, _r4, _r8, *, refs, powered, idle, rails, fits):
    from check_candidate_feedback import receiver_fixture
    from check_hammond_feedback_windings import verify_terminals, with_winding
    from check_hot_rated_protection import candidate, driven_deck
    from check_instrument_source_loading import measure as measure_source_loading

    anchor, = [r for r in refs["hot-rated-protection-nominal-high.json"]["rows"] if r["mains_V"] == 220]
    exact = driven_deck(candidate(base, refs["hot-rated-protection-nominal-high.json"]["winding"]), anchor["attempts"][-1]["input_mVpk"])
    assert digest(exact.encode()) == anchor["attempts"][-1]["deck_sha256"]
    full = full_audio_deck(base, rails)
    downstream = receiver_fixture(base, rails, 47, 0)
    # The shared solver retains options after loading a valve deck. Calibrate every passive
    # winding before the first nonlinear circuit, matching the existing CB-365 procedure.
    calibration = {w["tap"]: verify_terminals(with_winding(downstream, w, copper), w, copper) for w in fits}
    rows = []
    source_loading = None
    dense_taps = []
    for fit in fits:
        tap = fit["tap"]
        part = with_winding(downstream, fit, copper)
        winding_check = calibration[tap]
        check_hash, _, reference = solve_fixture(part, tap, rp, False)
        deck_hash, plate, samples = solve_fixture(with_winding(full, fit, copper), tap, rp, True)
        plate_delta = max(abs(a-v["plate_A"]) for a,v in zip(plate, idle["windows"][-1]["valves"]))
        assert plate_delta < .00025
        err = max(abs(a["recovery_to_jack_W_per_Vrms_squared"]/b["recovery_to_jack_W_per_Vrms_squared"]-1)
                  for a,b in zip(samples, reference))
        assert err < 1e-6, (tap, err)
        reference_1k, = [p for p in samples if p["hz"] == 1000]
        for point in samples:
            for path in ("source_to_jack", "instrument_jack_to_speaker", "recovery_to_jack"):
                ratio = point[path+"_W_per_Vrms_squared"] / reference_1k[path+"_W_per_Vrms_squared"]
                point[path+"_relative_1k_dB"] = 10*math.log10(ratio)
        dense_taps.append(power_trace(with_winding(full, fit, copper), tap, reference_1k))
        if tap == 8:
            source_loading = measure_source_loading(with_winding(full, fit, copper), samples)
        rows.append(dict(tap_ohm=tap, load_ohm=tap, winding_eff_primary_H=fit["lm_H"], winding_leak_H=fit["leak_H"],
                         winding_cap_pF=fit["cap_pF"], hot_winding_R_primary_per_half_ohm=rp,
                         hot_secondary_total_ohm=copper*{4:.225,8:.259,16:.319}[tap],
                         full_audio_deck_sha256=deck_hash, downstream_control_deck_sha256=check_hash,
                         terminal_test_max_relative_error=winding_check,
                         independent_recovery_power_max_relative_error=err,
                         output_plate_idle_A=plate, plate_current_max_error_from_powered_idle_A=plate_delta,
                         points=samples))
    return dict(source_CB354_deck_sha256=powered["deck_sha256"], rebuilt_CB368_rated_deck_sha256=digest(exact.encode()),
                copper_multiplier=copper, taps=rows, source_loading=source_loading,
                dense_power_transfer=dict(lower_Hz=27.5,upper_Hz=20000,points_per_decade=200,
                    point_count=sum(r["point_count"] for r in dense_taps), taps=dense_taps,
                    method="Full six-tube AC sweep. Each J1 gain is Pload divided by the measured J1 RMS voltage squared, referenced to the same tap at exactly 1 kHz. Independently drive J1 directly at 0.1 mV RMS throughout the band. Also preserve the original 20 kΩ source / 470 pF cable sweep. Add exact 1, 15 and 20 kHz solutions to the log grid. Listed extrema are sampled points.",
                    use="Read the W/Vrms² coefficient at the frequency of interest. Multiply by squared J1 voltage in V RMS. At arbitrary frequencies the calculator interpolates log gain against log frequency between adjacent samples. Result is a small-signal estimate into the matched resistor; use finite-drive measurements for clipping and rated power.",
                    calculator="python3 engineering/whole-amp/tools/check_instrument_power_transfer.py --calculate TAP_OHM FREQUENCY_HZ J1_MV_RMS"))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs="*", type=Path, metavar="MODEL")
    parser.add_argument("--output", type=Path, default=SIM/"instrument-power-transfer.json")
    parser.add_argument("--calculate", nargs=3, metavar=("TAP_OHM","FREQUENCY_HZ","J1_MV_RMS"),
                        help="Read the saved curve and estimate small-signal watts from measured input voltage.")
    args=parser.parse_args()
    if args.calculate:
        if args.models:
            parser.error("The saved-curve calculator takes only --calculate and an optional --output receipt path.")
        calculate_from_receipt(args.output, args.calculate)
        return
    if len(args.models) != 4:
        parser.error("Pass the four vendor models to rebuild, or use --calculate.")
    from check_hot_rated_protection import baseline, replay_winding

    refs={name:json.loads((SIM/name).read_text()) for name in SOURCES}
    assert refs["hot-bias-idle.json"]["complete"] and refs["hot-bias-idle.json"]["trim_ohm"] == 21000
    powered, = [r for r in refs["preamp-winding-restart.json"]["rows"] if r["mains_V"]==220 and r["params"]["preload_ohm"]==96900]
    idle, = [r for r in refs["hot-bias-idle.json"]["rows"] if r["mains_V"]==220]
    rails = {n:idle["windows"][-1]["mean_V"][n] for n in RAILS}
    hot, = [r for r in refs["hot-feedback-envelope.json"]["rows"] if r["mains_V"]==220]
    assert rails == hot["held_rails_V"]
    fits = [w for w in refs["candidate-feedback.json"]["families"] if w["accepted"] and
            round(w["cap_pF"])==TAP_CAP_PF[w["tap"]]]
    assert [w["tap"] for w in fits] == [4,8,16]
    for w, old in zip(fits, sorted(refs["powered-output-selector.json"]["rows"], key=lambda r:r["tap_ohm"])):
        assert w["tap"]==old["tap_ohm"] and w["leak_H"]==old["winding_leakage_H"]
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/"main.xml")
        subprocess.run([baseline.amp.loop.CLI,"sch","export","netlist","--format","kicadxml","-o",xml,str(baseline.amp.BOARD)],check=True)
        def capture(*args):
            return run(*args, refs=refs, powered=powered, idle=idle, rails=rails, fits=fits)
        state = replay_winding(powered,"hot_copper",tuple(str(p) for p in args.models),xml,capture)["trace"]
    two_mV, = [row for row in refs["hot-output-curve-220.json"]["rows"] if row["drive_mVpk"] == 2]
    eight_ohm, = [tap for tap in state["taps"] if tap["tap_ohm"] == 8]
    one_kHz, = [point for point in eight_ohm["points"] if point["hz"] == 1000]
    assert two_mV["settled"]
    finite = two_mV["windows"][-1]["power_W"]
    linear = 4 * one_kHz["speaker_W_at_1mVpk_source"]
    record = dict(hardware_verified=False, analysis="ngspice small-signal AC at nominal 220 V / 50 Hz powered hot idle",
                  controls="Clean selected, volume full. Treble, bass and Presence at electrical midpoint. Wet output held at zero. Normalled effects send/return. Native C22 47 pF, R31 100 kΩ to fixed 4 Ω tap, no added feedback capacitor.",
                  circuit="Four 12AX7 bottles (eight modeled triodes) and two EL34s (guarded Duncan 6CA7 model). Retains native clean/dirty nets, normalled loop, dry/wet resistive mixer, V4, V5/V6. Warm idle rails are held fixed, including bias from 21 kΩ trim. One nominal tube model per type, no matched-tube measurement.",
                  drive="1 mV peak at the ideal pickup source, 20 kΩ series resistance, 470 pF cable to ground. J1 is the node after the source impedance. Raw watts apply to this incremental stimulus. No modeled pickup resonance. The dry recovery uses a linear 20.7597173 V/V gain fixture feeding 1.1 µF and 2724 Ω. The upstream buffers are idealized. The recovery column references the internal source before its coupling capacitor.",
                  transformer="Hammond 1650HA candidate. Linear core, 6.6 kΩ plate-to-plate reflected primary. Drawn copper resistance times 1.2358 for an assumed 60 °C winding rise. Effective leakage and capacitance are fitted per tap to the manufacturer curve. One matched resistive load per position. Speaker and cabinet are outside this model.",
                  transformer_source="https://www.hammfg.com/files/parts/pdf/1650HA.pdf",
                  formula="P=0.5 Re(Vpeak × conjugate(Ipeak)). Gp=P/(Vreference,rms²), in W/Vrms². Relative dB=10 log10(Gp(f)/Gp(1000 Hz)) using the same tap, source reference and controls.",
                  limitation="AC is a derivative at idle. Output limits, distortion, transformer saturation, excursion, cabinet SPL, thermal ratings and any real pickup power spectrum require separate evidence.",
                  nonlinear_comparison_1k_8ohm=dict(source_mVpk=2, linear_idle_prediction_W=linear,
                        settled_powered_transient_W=finite, powered_minus_linear_dB=10*math.log10(finite/linear),
                        source="CB-369 hot-output-curve-220.json; same nominal supply, finite drive, settling and supply movement included"),
                  frequency_count=len(FREQUENCIES), point_count=3*len(FREQUENCIES), held_idle_rails_V=rails,
                  source_sha256={p:digest((SIM/p).read_bytes()) for p in SOURCES},
                  device_file_sha256={k:digest(p.read_bytes()) for k,p in zip(("sic","us1g","bav199","us1m"),args.models)},
                  triode_file_sha256=digest((SIM/"models/dm12ax7s.inc").read_bytes()),
                  native_main_schematic_sha256=digest(baseline.amp.BOARD.read_bytes()), **state)
    args.output.write_text(json.dumps(record,indent=2,allow_nan=False)+"\n")
    for tap in state["taps"]:
        anchor, = [p for p in tap["points"] if p["hz"]==1000]
        print(tap["tap_ohm"],len(tap["points"]),anchor["speaker_W_at_1mVpk_source"],tap["independent_recovery_power_max_relative_error"])


if __name__ == "__main__":
    main()
