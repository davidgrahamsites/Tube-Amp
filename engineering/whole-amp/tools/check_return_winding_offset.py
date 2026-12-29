"""CB-467. Check idle winding current and the audio cost of a series blocking capacitor."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import spice_runtime as sp

SIM = Path(__file__).resolve().parents[1] / "simulation"
CAPS_UF = (470, 2200, 4700)
NOTES_HZ = (20.0, 30.87, 41.20, 43.65, 46.25, 61.74, 82.4, 440, 1000, 5000)
CHOKE_R, SWITCH_R = 0.0695, 0.090
CHOKE_H, FILTER_F, LEAK_H = 10e-6, 680e-9, 10e-6


def gain(hz, load_y, mag_h, winding, cap_uF=0, cap_esr=0):
    """Work backwards from one volt across the high-side load."""
    s = 2j * np.pi * hz
    ratio, low_r, high_r = winding
    core_v = (1 + high_r * load_y) / ratio
    current = core_v / (s * mag_h) + ratio * load_y
    series_z = low_r + s * LEAK_H
    if cap_uF:
        series_z += cap_esr + 1 / (s * cap_uF * 1e-6)
    filter_v = core_v + current * series_z
    source_i = current + filter_v * s * FILTER_F / 2
    return 1 / (filter_v + 2 * (CHOKE_R + SWITCH_R + s * CHOKE_H) * source_i)


def simulator_check(load, mag_h, winding, cap_uF):
    ratio, low_r, high_r = winding
    high_r_load, high_c_load = load
    cap = (f"Cblock pa cs {cap_uF}u\nRcap cs winding .10" if cap_uF
           else "Vstraight pa winding 0")
    deck = f"""Two independent output legs and floating winding
Vp sp 0 dc 0 ac .5
Vn sn 0 dc 0 ac .5 180
Rpos sp jp {CHOKE_R + SWITCH_R}
Rneg sn jn {CHOKE_R + SWITCH_R}
Lp jp pa {CHOKE_H}
Ln jn nb {CHOKE_H}
Cp pa 0 {FILTER_F}
Cn nb 0 {FILTER_F}
{cap}
Rcu winding w {low_r}
Lleak w ex {LEAK_H}
Lm ex nb {mag_h}
Eturns src 0 ex nb {ratio}
Vsense src high 0
Fload ex nb Vsense {ratio}
Rhigh high port {high_r}
Rload port 0 {high_r_load}
{f'Cload port 0 {high_c_load}' if high_c_load else '* Resistor load'}
.end"""
    sp.load(deck)
    try:
        sp.cmd("ac dec 40 5 20000")
        hz = np.real(sp.vector("frequency"))
        observed = np.asarray(sp.vector("v(port)"))
        predicted = gain(hz, 1 / high_r_load + 2j*np.pi*hz*high_c_load, mag_h,
                         winding, cap_uF, .10)
        worst = float(np.max(np.abs(observed/predicted - 1)))
        if len(hz) < 140 or worst > 1e-5:
            raise ValueError(f"Independent AC circuit disagrees at {worst:g}")
        return worst, len(hz)
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")


def run():
    inputs = [SIM/"1608a-return-drive.json", SIM/"return-winding-test-loads.json"]
    transformer, load_data = [json.loads(path.read_text()) for path in inputs]
    winding = (transformer["turns_ratio"], transformer["driven_winding_DCR_ohm"],
               transformer["high_winding_DCR_ohm"])
    inductances = sorted({r["assumed_low_magnetizing_H"] for r in transformer["rows"]})
    frequencies = np.unique(np.r_[np.geomspace(3, 20000, 2601), NOTES_HZ])
    guitar = (frequencies >= 43.65) & (frequencies <= 5000)
    note_indices = np.searchsorted(frequencies, NOTES_HZ)
    cases, checks = [], []
    for load_name, load in load_data["load_R_ohm_C_F"].items():
        admittance = 1/load[0] + 2j*np.pi*frequencies*load[1]
        for mag_h in inductances:
            direct = gain(frequencies, admittance, mag_h, winding)
            for nominal in (0, *CAPS_UF):
                error, points = simulator_check(load, mag_h, winding, nominal)
                checks.append({"load": load_name, "magnetizing_H": mag_h, "nominal_uF": nominal,
                               "frequency_points": points, "max_complex_relative_error": error})
                if not nominal:
                    continue
                for factor in (.8, 1., 1.2):
                    for esr in (0., .1, .25):
                        result = gain(frequencies, admittance, mag_h, winding, nominal*factor, esr)
                        db = 20*np.log10(abs(result/direct))
                        peak = int(np.argmax(db))
                        cases.append({"load": load_name, "magnetizing_H": mag_h,
                                      "nominal_uF": nominal, "cap_factor": factor, "series_ESR_ohm": esr,
                                      "max_change_dB_43_65_to_5k": float(max(abs(db[guitar]))),
                                      "peak_change_dB": float(db[peak]), "peak_frequency_Hz": float(frequencies[peak]),
                                      "change_at_notes_dB": dict(zip(map(str, NOTES_HZ), map(float, db[note_indices])))})
    receivers = []
    for r in load_data["rows"]:
        hz = r["Hz"]
        y = complex(*r["port_Y_S"])
        for mag_h in inductances:
            direct = gain(hz, y, mag_h, winding)
            for cap in CAPS_UF:
                ratio = gain(hz, y, mag_h, winding, cap, .1) / direct
                receivers.append({"state": r["state"], "Hz": hz, "magnetizing_H": mag_h,
                                  "cap_uF": cap, "change_dB": float(20*np.log10(abs(ratio)))})
    path_r = 2*(SWITCH_R + CHOKE_R) + winding[1]
    dc = [{"assumed_internal_differential_mV": mv, "steady_mA": mv/path_r,
           "winding_terminal_mV": mv*winding[1]/path_r, "winding_copper_uW": (mv/path_r)**2*winding[1]}
          for mv in (1.5, 5.)]
    return {"checkpoint":"CB-467", "hardware_verified":False,
            "inputs_sha256":{p.name:sha256(p.read_bytes()).hexdigest() for p in inputs},
            "manufacturer_sources":{"driver":"https://www.ti.com/lit/ds/symlink/tpa3128d2.pdf#page=6",
                                    "transformer":"https://www.hammfg.com/files/parts/pdf/1608A.pdf"},
            "model":{"turns_ratio":winding[0],"low_DCR":winding[1],"high_DCR":winding[2],
                     "switch_ohm_per_leg":SWITCH_R,"choke_ohm_per_leg":CHOKE_R,"choke_H_per_leg":CHOKE_H,
                     "filter_F_per_leg":FILTER_F,"leak_H":LEAK_H,"magnetizing_H_cases":inductances,
                     "effective_series_cap_uF":CAPS_UF,"frequency_count":len(frequencies),
                     "scope":"Linear core, two differential filter legs, isolated load. Capacitor values are effective series capacitances. Curves are changes from direct connection at the same frequency/load. The DC source examples are imposed estimates, not BD offset specifications or core-bias limits."},
            "dc_path_ohm":path_r,"dc_examples":dc,"bench_mA_for_5mV_measured_on_winding":5/winding[1],
            "cases":cases,"actual_receiver_nominal_cap_studies":receivers,"independent_spice_checks":checks}


def plot_fixture(result):
    """Show changes from a direct connection at the lightest fixture load."""
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FixedLocator, FormatStrFormatter

    model = result["model"]
    winding = (model["turns_ratio"], model["low_DCR"], model["high_DCR"])
    hz = np.geomspace(3, 300, 650)
    y = 1 / 200_000
    plt.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "renegade-cb467", "font.size": 10})
    fig, axes = plt.subplots(2, 1, figsize=(8, 5.55), sharex=True, sharey=True, layout="constrained")
    for ax, mag_h in zip(axes, model["magnetizing_H_cases"]):
        direct = gain(hz, y, mag_h, winding)
        ax.axhline(0, color="#374151", lw=1)
        for cap, color in zip(CAPS_UF, ("#006e66", "#b15218", "#53479c")):
            ratio = gain(hz, y, mag_h, winding, cap, .10) / direct
            ax.semilogx(hz, 20*np.log10(abs(ratio)), label=f"{cap:,} µF", color=color, lw=2)
        ax.axvline(82.4, color="#627077", ls=":", lw=1)
        ax.text(85.5, -20, "low E", fontsize=9)
        ax.set_title(f"{mag_h*1000:g} mH winding model", loc="left", fontsize=11)
        ax.set_ylabel("Change (dB)")
        ax.set_ylim(-25, 24)
        ax.grid(axis="y", alpha=.22)
        ax.spines[["right", "top"]].set_visible(False)
    axes[0].legend(loc="lower right", ncol=3, fontsize=9)
    axes[-1].xaxis.set_major_locator(FixedLocator([3, 5, 10, 20, 40, 82.4, 150, 300]))
    axes[-1].xaxis.set_major_formatter(FormatStrFormatter("%g"))
    axes[-1].set_xlim(3, 300)
    axes[-1].set_xlabel("Frequency (Hz)")
    fig.suptitle("Effect of adding a capacitor in series with the winding", fontsize=14)
    fig.savefig(SIM / "return-winding-offset.svg", metadata={"Date": None})
    plt.close(fig)


if __name__ == "__main__":
    result = run()
    (SIM/"return-winding-offset.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    plot_fixture(result)
    print(len(result["cases"]), "capacitor cases and", len(result["independent_spice_checks"]), "ngspice checks")
