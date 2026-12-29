"""Source-loading section of check_instrument_power_transfer.py. Run that public entry point."""
import math

from check_candidate_feedback import SP
from check_loaded_return_mix import change


def db_voltage(value):
    return 20*math.log10(abs(value))


def phasor(name):
    return complex(SP.vector(name)[-1])


def sweep_source(deck, frequencies):
    SP.load(deck)
    try:
        SP.cmd("op")
        points = []
        for hz in frequencies:
            SP.cmd(f"ac lin 1 {hz} {hz}")
            assert abs(phasor("frequency")-hz) < 1e-6
            points.append((phasor("v(pickup)"), phasor("v(input)"), phasor("i(vinput_sense)"), phasor("v(speaker)")))
    finally:
        SP.cmd("destroy all")
        SP.cmd("remcirc")
    return points


def measure(deck, base_points):
    """Use the matched 8-ohm circuit. Vinput_sense points into R1 and excludes external shunts."""
    freqs = [x["hz"] for x in base_points]
    observed = change(deck, "R1 INPUT INPUT_STOP 68000.0",
                      "Vinput_sense INPUT jack_inside 0\nR1 jack_inside INPUT_STOP 68000.0")
    generic = sweep_source(observed, freqs)
    z_jack = [v/i for _src,v,i,_out in generic]
    # Independent probe. Drive the jack directly without cable. Measure source current into the amp.
    direct = change(deck, "RSOURCE PICKUP INPUT 20k", "Vinput_sense PICKUP INPUT 0")
    direct = change(direct, "CCABLE INPUT 0 470p", "* No cable in jack-admittance test")
    direct_rows = sweep_source(direct, freqs)
    direct_err = max(abs(z/(v/i)-1) for z, (_source,v,i,_spkr) in zip(z_jack,direct_rows))
    assert direct_err < 2e-4, direct_err
    for z,(src,v,i,out),base in zip(z_jack, generic, base_points):
        assert z.real > 0 and i != 0 and abs(abs(out)/base["speaker_Vpk"]-1) < 3e-5
    # Effective output impedances of active sources are modeled as resistances here.
    models = [
        ("Fender Pure Vintage '65 Strat", 5900., 2.6, 250000.),
        ("Fishman Fluence Single Width SSA/SSP", 2000., 0., None),
        ("EMG 81-TW", 10000., 0., None),
        ("Fishman Powerjack upper-resistance comparison", 5000., 0., None),
    ]
    jack_rows = []
    for f,z,base in zip(freqs,z_jack,base_points):
        jack_rows.append(dict(hz=f, resistance_ohm=z.real, reactance_ohm=z.imag, magnitude_ohm=abs(z),
                              phase_deg=math.degrees(math.atan2(z.imag,z.real)),
                              clean_jack_to_speaker_W_per_Vrms_squared=base["instrument_jack_to_speaker_W_per_Vrms_squared"]))
    result = []
    for name,resistance,inductance,pot in models:
        for cable_pf in (330,1000):
            replacement = f"RSOURCE PICKUP INPUT {resistance:g}"
            if inductance:
                replacement = f"RSOURCE PICKUP coil_end {resistance:g}\nLpickup coil_end INPUT {inductance:g}"
            if pot:
                replacement += f"\nRvolume_full INPUT 0 {pot:g}"
            trial = change(observed,"RSOURCE PICKUP INPUT 20k",replacement)
            trial = change(trial,"CCABLE INPUT 0 470p",f"CCABLE INPUT 0 {cable_pf}p")
            real = sweep_source(trial,freqs)
            cases = []
            gain_err = 0.
            power_err = 0.
            for base,z,(src,vin,current,spkr) in zip(base_points,z_jack,real):
                jw = 2j*math.pi*base["hz"]
                admittance = 1/z + jw*cable_pf*1e-12 + (1/pot if pot else 0.)
                fraction = 1/(1+(resistance+jw*inductance)*admittance)
                measured = vin/src
                gain_err = max(gain_err, abs(measured/fraction-1))
                rated = base["instrument_jack_to_speaker_W_per_Vrms_squared"]*abs(fraction)**2
                measured_power_gain = abs(spkr/src)**2/8
                power_err = max(power_err, abs(measured_power_gain/rated-1))
                cases.append(dict(hz=base["hz"], source_to_jack_voltage_ratio=abs(measured),
                                  source_to_jack_dB=db_voltage(measured),
                                  speaker_W_at_1mVpk_open_source=abs(spkr)**2/16,
                                  source_to_speaker_W_per_Vrms_squared=measured_power_gain,
                                  dB_vs_common_20k_source_at_same_frequency=10*math.log10(measured_power_gain/base["source_to_jack_W_per_Vrms_squared"])))
            assert gain_err < 3e-4 and power_err < 5e-4, (name, cable_pf, gain_err, power_err)
            one_k, = [c for c in cases if c["hz"] == 1000]
            for c in cases:
                c["source_to_speaker_dB_vs_own_1k"] = 10*math.log10(c["source_to_speaker_W_per_Vrms_squared"]/one_k["source_to_speaker_W_per_Vrms_squared"])
            result.append(dict(source=name, cable_pF=cable_pf, source_R_ohm=resistance, source_L_H=inductance,
                               guitar_volume_full_shunt_ohm=pot, analytic_vs_SPICE_max_relative_complex_gain_error=gain_err,
                               predicted_vs_SPICE_max_relative_power_error=power_err, points=cases))
    reference, = [p for p in base_points if p["hz"] == 1000]
    jack_100mW = math.sqrt(.1/reference["instrument_jack_to_speaker_W_per_Vrms_squared"])
    return dict(tap_ohm=8, frequency_count=len(freqs), scenario_count=len(result), test_points=len(freqs)*len(result),
                sources={
                    "Fender pickup resistance and inductance": "https://www.fender.com/products/pure-vintage-65-strat-pickups?variant=45940702904542",
                    "Fender volume pot": "https://ie.fender.com/products/pre-wired-strat-pickguard-pure-vintage-65-w-rwrp-middle?variant=49502331339039",
                    "Fishman Fluence 2 kΩ": "https://fishman.com/wp-content/uploads/2025/08/514-300-158_r1-SSA-SSP-Install-Guide-Fluence.pdf#page=5",
                    "EMG 81-TW 10 kΩ": "https://www.emgpickups.com/pub/media/Mageants/8/1/81tw_0230-0118re.pdf#page=1",
                    "Fishman Powerjack output <5 kΩ; input 10 MΩ": "https://www.fishman.com/wp-content/uploads/2025/07/Powerjack-Install-Guide.pdf#page=2",
                    "Fishman AG-125/AG-094 1 MΩ usable; 10 MΩ preferred": "https://www.fishman.com/wp-content/uploads/2025/06/m_100_mandolin_pickup_installation_guide.pdf#page=2",
                    "Fishman AG family": "https://fishman.com/dp/ag-series-undersaddle-pickups/"},
                method="J1 impedance from complex voltage divided by signed current into the amp at the jack. The generic test keeps the original 470 pF ahead of that sensor. A separate source drives J1 directly with the cable removed. Each alternative replaces the original 470 pF capacitor. The phasor divider is compared with a fresh full six-tube ngspice solve for every source and frequency.",
                jack_two_probe_max_complex_relative_difference=direct_err,
                formula="Vjack/E = 1 / [1 + (Rsource + jωLsource)(1/Zjack + jωCcable + 1/Rpot)]. W/Vsource,rms² = |Vjack/E|² × clean jack-to-speaker gain. 1/Rpot=0 when no external pot is included.",
                scope="Instrument intrinsic sound, excitation by each string, active voicing, source headroom and knob settings differ among actual guitars. Compare only the effect of electrical loading on the same open-circuit source voltage. Fender model uses one coil, 250 kΩ volume at maximum, tone branch disconnected. Coil self-capacitance, frequency-dependent losses and tone wiring are unknown/omitted. The passive peak is an illustrative model result. Active cases use named output resistance directly, external controls omitted. Powerjack uses 5 kΩ as the published upper-bound comparison. Cable capacitance values are assumed for sensitivity.",
                passive_piezo="Fishman names 1 MΩ as usable and 10 MΩ as preferable for AG-125/AG-094. Compare low-frequency jack impedance with this nominal input-resistance guidance. Pickup capacitance and guitar wiring are unreported. No unbuffered AG cutoff or source-output watt curve calculated.",
                jack_sensitivity=dict(hz=1000, model_incremental_speaker_W=0.1, J1_Vrms=jack_100mW,
                                      J1_Vpk=math.sqrt(2)*jack_100mW,
                                      definition="Equivalent 1 kHz small-signal clean J1 voltage for 100 mW into 8 Ω at the recorded controls. Rated drive and clipping threshold require the nonlinear checks."),
                jack_impedance=jack_rows, cases=result)
