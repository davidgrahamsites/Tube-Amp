"""Screen the common clean tone-feed capacitor during two separate single faults."""
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

MODULE = Path(__file__).resolve().parents[1]
WHOLE = MODULE.parent
ROOT = WHOLE.parents[1]
sys.path.insert(0, str(WHOLE / "tools"))
import spice_runtime as sp

RESULT = MODULE / "results" / "clean-tone-block-fault.json"
TUBE = WHOLE / "simulation/models/dm12ax7s.inc"
CAP_FAULT_TIME = .001
PANEL = ("top", "bt", "bb")
SOURCE = {
    "rail_guard": WHOLE / "simulation/preamp-cut-driver.json",
    "startup": WHOLE / "simulation/preamp-start-pass.json",
    "main": WHOLE / "effects-loop/results/guard-heavy-clean-320-5000.cir",
    "pins": WHOLE / "mechanical/review/panel-pot-interface.csv",
    "fault_basis": ROOT / "engineering/component-selection/current-build/clean-volume-fault-screen.json",
    "rail_parts": ROOT / "engineering/component-selection/current-build/power-rail-filter-parts.json",
    "tube": TUBE,
}


@dataclass(frozen=True)
class Parts:
    R17: float = 10000
    C12: float = 50e-6
    R4: float = 100000
    R5: float = 100000
    RV1: float = 250000
    RV2: float = 1000000
    RV3: float = 1000000
    R6: float = 15000
    Cblock: float = 680e-9
    Rbleed: float = 10e6


def original_stack(p):
    # At full treble and volume the treble top, both wipers and volume top coincide.
    return f"""R5 feed tone {p.R5}
C3 tone bt 100n
C4 tone bb 47n
Rtreble top bt {p.RV1}
Rbass bt bb {p.RV2}
Rfoot bb 0 {p.R6}
Rvolume top 0 {p.RV3}"""


def cold_deck(p, source, protected):
    link = (f"Cblock plate feed {p.Cblock}\nRbleed feed 0 {p.Rbleed}" if protected
            else "Voriginal plate feed 0")
    return f"""Cold C2 already shorted; all capacitors discharged
Vpre pre 0 {source}
R17 pre early {p.R17}
C12 early 0 {p.C12}
R4 early plate {p.R4}
{link}
VC2short feed top 0
{original_stack(p)}
.options reltol=1e-6 abstol=1e-12 vntol=1u
.end"""


def solve(circuit, nodes, step, stop, *, cold=False):
    sp.load(circuit)
    try:
        sp.cmd("save " + " ".join(f"v({n})" for n in nodes))
        sp.cmd("op")
        dc = {n: float(sp.vector(f"v({n})")[0]) for n in nodes}
        duration = f"tran {step} {stop} 0 {step}" + (" uic" if cold else "")
        sp.cmd(duration)
        t = np.asarray(sp.vector("time"))
        if abs(t[-1]-stop) > 1e-10:
            raise RuntimeError(f"Incomplete {duration}: stopped at {t[-1]}")
        v = {n: np.asarray(sp.vector(f"v({n})")) for n in nodes}
        return dc, t, v
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")


def peak(t, v, origin=0):
    i = int(np.argmax(v))
    return {"V": float(v[i]), "s_from_event": float(t[i]-origin)}


def cold_case(p, source, protected):
    deck = cold_deck(p, source, protected)
    nodes = (*PANEL, "plate", "feed", "early")
    dc, t, v = solve(deck, nodes, .00025, 12., cold=True)
    _, coarse_t, coarse_v = solve(deck, nodes, .0005, 12., cold=True)
    # Independent DC calculation with C2 short and all other capacitors open.
    ground_load = 1 / (1/p.RV3 + 1/(p.RV1+p.RV2+p.R6))
    static = 0. if protected else source * ground_load/(ground_load+p.R4+p.R17)
    assert abs(static-dc["top"]) < 1e-7
    delta = {n: abs(float(v[n].max()-coarse_v[n].max())) for n in PANEL}
    assert max(delta.values()) < .005
    return {
        "common_block_fitted": protected, "parts_ohm_F": asdict(p), "steady_V": dc,
        "panel_max_in_12s": {n: peak(t, v[n]) for n in PANEL},
        "steady_independent_volume_top_V": static,
        "peak_block_voltage_V": float(np.max(v["plate"]-v["feed"])),
        "top_at_time_V": {str(s): float(np.interp(s, t, v["top"])) for s in (.1,.25,.5,1,2,5,12)},
        "step_check": {"max_step_s": [.0005,.00025], "max_panel_peak_change_V": max(delta.values())},
        "peak_interpretation": "Finite startup pulse." if protected else "Monotonic approach to steady DC; reported 12 s maximum is the observation endpoint.",
    }


def loose_cold_replica():
    p = Parts()
    source = 3.000
    probe_ohm = 10e6
    cases = {}
    for label, protected in (("original_wire", False), ("common_cap_and_bleed", True)):
        deck = cold_deck(p, source, protected).replace(
            ".options", "Rscope top 0 10meg\nCscope top 0 12p\n.options", 1)
        dc, t, trace = solve(deck, ("top",), .00025, 12., cold=True)
        top = trace["top"]
        load = 1 / (1/p.RV3 + 1/(p.RV1+p.RV2+p.R6) + 1/probe_ohm)
        settled = 0. if protected else source * load / (p.R17+p.R4+load)
        assert abs(dc["top"] - settled) < 1e-8
        maximum = peak(t, top)
        if protected:
            i = int(np.argmax(top))
            time_1pct = np.interp(.01*maximum["V"], top[i:][::-1], t[i:][::-1])
        else:
            time_1pct = np.interp(.99*settled, top, t)
        cases[label] = {
            "peak_V": maximum["V"] if protected else settled,
            "time_of_peak_s": maximum["s_from_event"] if protected else None,
            "peak_shape": "Pulse, decaying to ground." if protected else "Monotonic rise to the DC plateau; no isolated peak.",
            "settled_V": settled, "time_to_within_1pct_of_full_excursion_s": float(time_1pct),
            "at_0p5_1_2_5_12s_V": [float(np.interp(mark,t,top)) for mark in (.5,1.,2.,5.,12.)],
        }
    return {"scope": "One nominal simulation of a separate passive low-voltage replica. All three pots at full electrical setting. Connect a wire in place of C2. No valves or amplifier connections.",
            "source": "Apply a single 0 to 3.000 V DC step to the input of R17 (10 kΩ) with C12 (50 µF) initially at zero. Hold the source high through the acquisition. Discharge the separate replica before comparing the two connections.",
            "connections": "Observe the RV3 top to common return using a DC-coupled 10 MΩ probe with 12 pF tip capacitance. At full volume RV3 wiper equals its top. First short the proposed blocking-cap position and omit its 10 MΩ bleed. For the second run fit 680 nF at that position and 10 MΩ from its tone-feed side to common return.",
            "probe_ohm": probe_ohm, "probe_F": 12e-12, "input_step_V": source, "window_s": 12,
            "note": "The probe resistance is part of this replica load. The predictions use nominal components and an ideal step. Record actual component values, probe impedance and measured source amplitude if bench readings differ.",
            "cases": cases}


def warm_deck(rail, permanently_shorted=False):
    p = Parts()
    # Endpoints are the same as the cold test. Restore C2 and both real triode models.
    fault = ("Rfault plate feed 10" if permanently_shorted else
             "Vcontrol ctrl 0 PWL(0 0 1m 0 1.001m 1)\n"
             "Bfault plate feed I=V(plate,feed)*(1e-14+0.1*V(ctrl))")
    return f"""Warm common capacitor fails; original tone caps intact
Vearly early 0 {rail}
R4 early plate {p.R4}
XV1A plate 0 k1 12AX7A
R3 k1 0 1.5k
C1 k1 0 25u
R7 early p2 100k
XV1B p2 top k2 12AX7A
R8 k2 0 1.5k
C5 k2 0 25u
C6 p2 out 47n
R43 out 0 10meg
Rdivider out 0 10.0105meg
Cblock plate feed {p.Cblock}
Rbleed feed 0 {p.Rbleed}
{fault}
C2 feed top 250p
{original_stack(p)}
.include "{TUBE}"
.options reltol=1e-6 abstol=1e-12 vntol=1u
.end"""


def warm_case(rail):
    deck = warm_deck(rail)
    nodes = (*PANEL, "plate", "feed", "k2")
    initial, t, v = solve(deck,nodes,1.25e-7,.025)
    _, coarse_t, coarse = solve(deck,nodes,2.5e-7,.025)
    _, tail_t, tail = solve(deck,nodes,2e-5,2.)
    static = warm_deck(rail, permanently_shorted=True)
    sp.load(static)
    try:
        sp.cmd("op")
        final = {n:float(sp.vector(f"v({n})")[0]) for n in nodes}
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")
    vgk = v["top"]-v["k2"]
    current = 5e-6*np.maximum(vgk+.2,0)**1.5  # Bgg in dm12ax7s.inc
    changes = {n: abs(float(v[n].max()-coarse[n].max())) for n in PANEL}
    assert max(changes.values()) < .02
    peak_s = {n:peak(t,v[n],CAP_FAULT_TIME) for n in PANEL}
    for n in PANEL:
        assert np.max(tail[n][tail_t>.025]) < peak_s[n]["V"]
        assert abs(tail[n][-1]-final[n]) < .01
    return {"B_EARLY_held_V":rail,"event":"Quiet warm operating point. A parallel fault conductance rises linearly from 1e-14 S to 0.1 S in 1 µs, then remains on (10 Ω). C2, C3 and C4 remain intact. This is one finite illustrative failure; a real film puncture can develop differently.",
            "before_failure_DC_V":initial,"after_failure_DC_V":final,
            "initial_block_voltage_V":initial["plate"]-initial["feed"],
            "initial_block_energy_mJ":500*Parts().Cblock*(initial["plate"]-initial["feed"])**2,
            "panel_peak":peak_s,"peak_V1B_grid_to_cathode":peak(t,vgk,CAP_FAULT_TIME),
            "peak_V1B_model_grid_conduction_mA":float(max(current)*1000),
            "top_and_bass_top_after_event_V":{str(delay):[float(np.interp(CAP_FAULT_TIME+delay,tail_t,tail[n])) for n in ("top","bt")] for delay in (.05,.1,.5,1.)},
            "step_check":{"peak_window_after_event_s":.024,"max_step_s":[2.5e-7,1.25e-7],"max_panel_peak_change_V":max(changes.values()),"tail_stop_s":2.,"tail_max_step_s":2e-5},
            "limits":"Both warm generic valves include interelectrode capacitances and grid current. The V1B grid-current law at large positive drive is an extrapolation. The source rail is held fixed. Assume no guitar signal, wiring capacitance or fault arc model. These peaks do not bound all physical failures or pot positions."}


def main():
    nominal = Parts()
    voltage_corner = Parts(R17=9900,C12=45e-6,R4=96800,RV1=325000,RV2=1.3e6,RV3=1.3e6,R6=15480,Cblock=714e-9)
    guard = json.loads(SOURCE["rail_guard"].read_text())["bounded_pre_peak_V"]
    runs = json.loads(SOURCE["startup"].read_text())["runs"]
    early = max(r["pass"]["end_early_V"] for r in runs if "to regulation" in r["name"])
    result = {"scope":"Two separate single-fault simulations at full treble, bass and volume, clean channel active. The trial connects CL_P1 through 680 nF to both C2.1 and R5.1. The new common feed has a 10 MΩ DC return. The native drawing is the comparison circuit.",
              "hardware_verified":False,"proposed_film_nominal_VDC":630,
              "probe_map":{"top":"RV1.1 and RV1.2; RV3.1 and RV3.2 (V1B grid) at the selected endpoints.","bt":"RV1.3; RV2.1/.2.","bb":"RV2.3; R6 to ground.","plate":"CL_P1 upstream of new film.","feed":"Common tone feed downstream of new film, or CL_P1 in the original circuit.","RV3.3":"Ground."},
              "cold_source":{"B_PRE_step_V":guard,"conditions":"Ideal held step from zero. All capacitors start discharged. R17 charges C12 and the selected tone stack. Both cold tubes and other supply loads draw zero current. This is a deliberately fast source under the CB-338 guard assumption. It is not a measured start, an all-fault bound, or a warm grid-current model.",
                             "C12_basis":"Main supply factory uses 50 µF C12. The CB-482 to-regulation deck inherited the −1 paired corner, 50 µF × 0.9 = 45 µF and R17 = 9.9 kΩ. The 47 µF found on the upstream reference-network draft is not this C12.",
                             "sensitivity":"One illustrative higher-voltage combination. Pot tracks +30%, R4 −3.2%, R6 +3.2%, Cblock +5%, C12 −10%, R17 −1%. Other values nominal; not a full tolerance maximum. The proposed capacitor tolerance is assumed."},
              "cold_C2_already_shorted":{name:[cold_case(parts,guard,protected) for protected in (False,True)] for name,parts in (("nominal",nominal),("selected_voltage_sensitivity",voltage_corner))},
              "loose_3V_replica":loose_cold_replica(),
              "warm_common_block_short":warm_case(early),"sources_sha256":{str(s.relative_to(ROOT)):sha256(s.read_bytes()).hexdigest() for s in SOURCE.values()},
              "decision":"The added capacitor removes the sustained plate DC from the panel after a pre-existing C2 short. It still passes a substantial startup pulse. If the common capacitor itself shorts while warm, the healthy tone capacitors pass a separate transient, and V1B can conduct grid current. Pot track, contact, insulation and transient limits require separate qualification."}
    RESULT.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
    for label, pair in result["cold_C2_already_shorted"].items():
        print(label,pair[0]["steady_V"]["top"],pair[1]["panel_max_in_12s"]["top"])
    print("Warm",result["warm_common_block_short"]["panel_peak"])


if __name__=="__main__":
    main()
