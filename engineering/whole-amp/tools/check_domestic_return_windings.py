"""Compare the domestic Mable effects-return windings at the installed load."""
from hashlib import sha256
import json
from math import pi, sqrt
from pathlib import Path

SIM = Path(__file__).resolve().parents[1]/"simulation"


def working_point(load, tone, ratio, high_resistance, high_inductance):
    v = tone["high_winding_range_Vpk"][1]
    high_i = v * complex(*load["admittance_S"])
    induced = v + high_i*high_resistance
    magnetizing = induced/(2j*pi*load["Hz"]*high_inductance)
    low_i = ratio*(high_i+magnetizing)
    return induced/ratio, high_i, low_i


def main():
    port = SIM/"transformer-return-window.json"
    supply = SIM.parent/"aux-supply/results/return-switching-budget.json"
    window, switching = [json.loads(p.read_text()) for p in (port,supply)]
    # Preserve the full CB-381 additional 0.20 W trial as a comparison level.
    available = switching["load_plus_losses_W"]+.20
    candidates = [
        dict(item="MATR0058 S-1002",impedance=3500,high_R=215,low_R=1.05,L_H=28,
             inductance_condition="40 Hz, 5 Vrms",rated_W=10,rated_Hz=20,price="USD 106 per pair",
             listing="https://www.mableaudio.com/en/productview.asp?sid=2572"),
        dict(item="MATR0186 3.5k option",impedance=3500,high_R=400,low_R=None,L_H=38,
             inductance_condition="1 kHz, signal level and tested variant unspecified",rated_W=8,rated_Hz=30,
             price="USD 25 displayed per unit, exact variant and quantity-one terms open",
             listing="https://www.mableaudio.com/en/productview.asp?sid=6405"),
        dict(item="MATR0186 5k option",impedance=5000,high_R=400,low_R=None,L_H=38,
             inductance_condition="1 kHz, signal level and tested variant unspecified",rated_W=8,rated_Hz=30,
             price="USD 25 displayed per unit, exact variant and quantity-one terms open",
             listing="https://www.mableaudio.com/en/productview.asp?sid=6405")]
    loads={(r["state"],r["Hz"]):r for r in window["loads"]}
    for c in candidates:
        ratio = sqrt(c["impedance"]/8)
        rows = []
        for t in window["strong_sines"]:
            for factor in (.5,1.,2.):
                induced, high_i, low_i = working_point(loads[t["state"],t["Hz"]],t,ratio,c["high_R"],c["L_H"]*factor)
                low_rms2 = abs(low_i)**2/2
                without_low_copper = t["real_W"]+abs(high_i)**2*c["high_R"]/2+low_rms2*.18
                maximum_low_R = (available-without_low_copper)/low_rms2
                measured = c["low_R"]
                power = None if measured is None else without_low_copper+measured*low_rms2
                rows.append(dict(Hz=t["Hz"],state=t["state"],inductance_factor=factor,low_winding_Ipk_A=abs(low_i),
                                 low_induced_Vpk=abs(induced),low_terminal_Vpk=None if measured is None else abs(induced+low_i*measured),
                                 loaded_audio_W=power,low_winding_R_ceiling_ohm=maximum_low_R,
                                 loss_allowance_W=None if power is None else available-power))
        c.update(ratio=ratio,forward_reference_rms_V_per_Hz=sqrt(c["impedance"]*c["rated_W"])/c["rated_Hz"],
                 reflected_load_and_excitations=rows)
    out=dict(checkpoint="CB-382",hardware_verified=False,source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (port,supply)},
             comparison_load_power_W=available,candidates=candidates,
             scope="Reverse 8 ohm drive of the additional effects transformer. Refer the open-circuit magnetizing inductance to the high winding, include each copper loss on its own conductor and a typical room-temperature bridge conduction allowance. Half and double inductance are sensitivities, not characterized limits. Unknown low winding resistance is reported as the remaining allowable value before filter, switching and iron losses. No saturation, leakage or THD proof.")
    (SIM/"domestic-return-windings.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
