"""CB-455. Compare the bridge gain tolerance with the 1 kHz return window and test the R909 adjustment."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import math
from pathlib import Path

from check_return_equalizer_trim import assemble
from check_return_filter_fitted import levels
from check_return_spring_level import run_waveform
from check_return_bridge_waveform import SIM, change
from return_pedal_reference import fixture_hash
from screen_return_filter_parts import apply_parts, model_paths, nominal_parts

TONE = 1000
FULL = 1.35
LOW = .100
FEEDBACK = 38200.0
GROUND = 10000.0
GAIN = 1 + FEEDBACK / GROUND
FIXED = 8060.
POT = 5000.
CAP = [91, 2.2]
NODES = ("tip", "low", "eq2_out", "signal", "fp", "fn", "fx_return")


def set_gain(deck, leg, db):
    for name, sign in (("p", 1), ("n", -1)):
        old = f"Esrc{name} src{name} 0 signal 0 {5*sign}"
        half = sign * 10**(db/20) / 2
        deck = change(deck, old, f"Bsrc{name} src{name} 0 V=7.5+({half:.15g})*v(signal)")
    return change(deck, "RLOW1 invlow 0 10k", f"RLOW1 invlow 0 {leg:.14g}")


def playing(deck, peak):
    source = f"Bpedal pedal 0 V={peak}*min(time*{TONE}/2,1)*sin(2*pi*{TONE}*time)"
    deck = change(deck, "VINPUT pedal 0 DC 0 AC 1", source)
    t, waves, deck, method = run_waveform(deck, TONE, 1/(TONE*800), NODES)
    waves["low_winding"] = waves["fp"] - waves["fn"]
    amplitudes = {n: levels(t, waves[n], TONE) for n in ("tip", "low", "signal", "low_winding", "fx_return")}
    keep = t > 17/TONE
    return {"source_Vpk": peak, "fundamentals_Vpk": {n:r["fundamental_Vpk"] for n,r in amplitudes.items()},
            "JR1_harmonics_percent": amplitudes["fx_return"]["harmonics_2to10_percent"],
            "JR1_last_cycle_change_V": amplitudes["fx_return"]["last_cycle_change_V"],
            "buffer_low_extrema_V": [float(waves["low"][keep].min()), float(waves["low"][keep].max())],
            "filter_output_extrema_V": [float(waves["eq2_out"][keep].min()), float(waves["eq2_out"][keep].max())],
            "deck_sha256": fixture_hash(deck), "solver": method}


def simulate(args):
    files, parts, index, db, state, estimate, target, limits = args
    base = assemble(model_paths(files), 91)
    deck = apply_parts(base, parts or nominal_parts(base,CAP))
    if state == "muted":
        deck = change(deck, "RMUTE wetmute 0 1T", "RMUTE wetmute 0 .05")
        deck = change(deck, "Rfinal WET_AC 0 1T", "Rfinal WET_AC 0 .05")
    # The strong-signal CB-441 filter estimate gives a starting setting.
    # Two new independent time-domain runs check it at both signal levels.
    reference = estimate * 10**((db-20)/20)
    required_gain = GAIN * target / reference
    leg = FEEDBACK / (required_gain-1)
    calibrated = set_gain(deck, leg, db)
    low = playing(calibrated, LOW)
    high = playing(calibrated, FULL)
    measured = high["fundamentals_Vpk"]["fx_return"]
    return {"component_pattern":index,"bridge_db":db,"reverb":state,"ground_leg_ohm":leg, "buffer_gain":required_gain, "nominal_trimmer_setting_ohm":leg-FIXED,
            "original_CB441_scaled_JR1_Vpk":reference,
            "low_level":low,"strong_level":high,
            "low_level_offset_from_target_percent":100*(low["fundamentals_Vpk"]["fx_return"]/(target*LOW/FULL)-1),
            "strong_receipt_window_pass":limits[0]<=measured<=limits[1]}


def run(files):
    archived_path = SIM/"return-filter-parts.json"
    states_path = SIM/"fixed-return-reverb-states.json"
    archived = json.loads(archived_path.read_text())
    states = json.loads(states_path.read_text())
    fitted, = [r for r in archived["rows"] if r["cap_pF"]==CAP and r["grade"]=="measured"]
    i = archived["frequencies_Hz"].index(TONE)
    limits = archived["target_Vpk"][str(TONE)]
    approx = fitted["endpoint_Vpk"][i]
    assert len(states["cases"])==6
    low_db, high_db = 19.,21.
    low_factor, high_factor = (10**((v-20)/20) for v in (low_db,high_db))
    target = math.sqrt(limits[0]*limits[1])
    indices = (fitted["low_indices"][i],fitted["high_indices"][i])
    corners = {r["index"]:r["values"] for r in fitted["corners"]}
    jobs = [(files,corners[idx],idx,db,"active",v,target,limits)
            for idx,v in zip(indices, approx, strict=True) for db in (low_db,high_db)]
    jobs += [(files,None,None,20.,"active",sum(approx)/2,target,limits),
             (files,corners[indices[1]],indices[1],high_db,"muted",approx[1],target,limits)]
    with ProcessPoolExecutor(max_workers=3,max_tasks_per_child=1) as pool:
        runs = list(pool.map(simulate,jobs))
    total_tolerance=.001 + 25e-6*60  # selected fixed resistor screen, ±0.1%, ±25ppm/K, 60 K excursion
    pot_delta=.10 + 100e-6*60
    end_error=POT*(1+pot_delta)*.01
    # Conservatively reserve one rated end resistance and a full contact variation at each end.
    end_reserve = 2*end_error
    guaranteed_leg = [FIXED*(1+total_tolerance)+end_reserve, FIXED*(1-total_tolerance)+POT*(1-pot_delta)-end_reserve]
    required_ideal = [FEEDBACK / (GAIN*target/(approx[0]*low_factor)-1),
                      FEEDBACK / (GAIN*target/(approx[1]*high_factor)-1)]
    tested_settings = [r["ground_leg_ohm"] for r in runs]
    required = [min([required_ideal[0],*tested_settings])*(1-total_tolerance),
                max([required_ideal[1],*tested_settings])*(1+total_tolerance)]
    assert guaranteed_leg[0] < required[0] < required[1] < guaranteed_leg[1]
    files_used = [Path(__file__), archived_path, states_path, SIM/"1608a-return-drive.json",
                  SIM/"return-equalizer-trim.json", SIM/"return-spring-level.json", *map(Path,files),
                  *(Path(__file__).with_name(f) for f in ["screen_return_filter_parts.py","check_return_filter_fitted.py",
                    "check_return_equalizer_trim.py","check_return_equalizer.py","check_return_bridge_waveform.py",
                    "check_return_spring_level.py","return_pedal_reference.py","check_1608a_return_drive.py"])]
    assert len(runs) == 6
    assert all(r["strong_receipt_window_pass"] for r in runs)
    assert max(abs(r["low_level_offset_from_target_percent"]) for r in runs) < 0.1
    record = {"checkpoint":"CB-455","hardware_verified":False,
              "supplier":{"TI":"https://www.ti.com/lit/ds/symlink/tpa3128d2.pdf#page=6",
                          "Bourns":"https://www.bourns.com/docs/product-datasheets/3296.pdf",
                          "bridge_test_conditions":"25 C, AVCC = PVCC 12–24 V, 4 ohm, 400 kHz, low idle-loss mode; project BD-mode gain and temperature behavior require measurement."},
              "source_sha256":{p.name:sha256(p.read_bytes()).hexdigest() for p in files_used},
              "full_JR1_limits_Vpk":limits,"full_JR1_width_dB":20*math.log10(limits[1]/limits[0]),
              "fixed_bridge_gain_dB":[low_db,20,high_db],"CB441_endpoint_estimates_Vpk":approx,
              "untrimmed_scaled_Vpk":[approx[0]*low_factor,approx[1]*high_factor],
              "necessary_nominal_output_for_low_high_gain_endpoints_Vpk":[limits[0]/low_factor,limits[1]/high_factor],
              "geometry":{"R910_plus_R911_ohm":FEEDBACK,"original_R909_ohm":GROUND,
                          "replacement_fixed_ohm":FIXED,"series_trimmer_ohm":POT,
                          "fixed_fraction":total_tolerance,"pot_fraction":pot_delta,"end_reserve_ohm":end_reserve,
                          "guaranteed_reachable_ground_leg_ohm":guaranteed_leg,
                          "required_ground_leg_ohm_including_feedback_tolerance":required,
                          "nominal_buffer_gains_at_usable_travel_limits":[1+FEEDBACK/r for r in guaranteed_leg],
                          "adjustment_headroom_ohm":[required[0]-guaranteed_leg[0],guaranteed_leg[1]-required[1]]},
              "input_coupling":{"ohms":[48000,60000,72000],"capacitance_uF":1.5,"cutoffs_Hz":[1/(2*math.pi*1.5e-6*r) for r in (48000,60000,72000)]},
              "low_level_source_Vpk":LOW,"full_level_source_Vpk":FULL,
              "calibration_target_JR1_Vrms":target*LOW/FULL/math.sqrt(2),"calibration_target_JR1_Vpk":target*LOW/FULL, "strong_midpoint_Vpk":target, "runs":runs,
              "scope":"Native two-EL34 receiver and nominal linear transformer, active and one muted K3 case, 15 V averaged bridge, fixed supplies and 85 C component models. 1 kHz only. Nominal static TI input resistance and coupling network retained. No measured Hammond response, physical device corner, PWM loss or hot-plug transient. A measured reduced-level transfer must be followed by strong-signal tone, clipping, current, heat, mute and winding tests."}
    target_path=SIM/"return-bridge-gain-trim.json"
    pending=target_path.with_suffix(".tmp")
    pending.write_text(json.dumps(record,indent=2,allow_nan=False)+"\n")
    pending.replace(target_path)
    print(len(runs),"calibrations, 12 loaded transients, ground-leg interval",required,"available",guaranteed_leg)


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("models",nargs=3,metavar="MODEL",help="SiC, US1G and TLV9152 model paths")
    run(cli.parse_args().models)
