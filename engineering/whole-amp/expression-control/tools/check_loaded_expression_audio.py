"""Connect the wet-level cell to the loaded amplifier using its small-signal port equations."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import bias_screen as bias

AMP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(AMP / "tools"))
from check_loaded_return_mix import change, netlist
import spice_runtime as sp

RESULTS = AMP / "expression-control/results"
FREQ = np.array([20, 80, 440, 1000, 5000, 10000, 20000])
NODES = ("fx_return", "recout", "wetbuf", "wet_ac", "mix_out", "speaker")
STOCK = ["C606 recout wettop 1u", "RWT wettop wetw 1", "RWB wetw 0 100000",
         "R609 wetw 0 1meg", "X11b wetw wetbuf pos15 neg15 wetbuf OPAx134"]
DUMMY_OHM = 110000.
CONTROLS = ("pedal", "tank")


def ac(deck, outputs, bias_nodes=()):
    sp.load(deck)
    try:
        if bias_nodes:
            sp.cmd("optran 0 0 0 1u 2m 0")
        sp.cmd("op")
        dc = {n:float(sp.vector(f"v({n})")[-1]) for n in bias_nodes}
        sp.cmd("ac lin 1000 20 20000")
        axis = np.asarray(sp.vector("frequency")).real
        np.testing.assert_allclose(axis, np.arange(20, 20020, 20), rtol=0, atol=1e-7)
        values = np.column_stack([np.asarray(sp.vector(n))[FREQ//20-1] for n in outputs])
        if not np.isfinite(values).all():
            raise ValueError("Nonfinite AC response")
        return values, dc
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")


def host(args):
    sic, diode, state = args
    original = netlist(sic, diode, 6600, 42.26, 0, 0, state, 1000)
    original = change(original, "RBLEED port 0 1meg", "RBLEED port 0 680k")
    baseline = json.loads((AMP/"simulation/return-fixed-equalizer.json").read_text())
    assert sha256(original.encode()).hexdigest() == baseline["native_deck_sha256"][state]
    original = change(original, ".temp 85", ".temp 27")
    source_lines = ("VINPUT pedal 0 dc 0 ac 1 SIN(0 0.04226 1000)",
                    "VTANK tanksrc 0 DC 0 SIN(0 0.0 1000 0 0 0)")
    results = {}
    for mode in ("stock", "cut"):
        for stimulus in (CONTROLS if mode == "stock" else (*CONTROLS, "injection", "output_voltage")):
            deck = change(original, source_lines[0], f"VINPUT pedal 0 DC 0 AC {int(stimulus=='pedal')}")
            deck = change(deck, source_lines[1], f"VTANK tanksrc 0 DC 0 AC {int(stimulus=='tank')}")
            names = [f"v({n})" for n in NODES]
            if mode == "cut":
                for line in STOCK:
                    deck = change(deck, line, "* separated level control")
                fixture = (f"Iexpr 0 recout DC 0 AC {int(stimulus=='injection')}\n"
                           f"Vexpr wetbuf 0 DC 0 AC {int(stimulus=='output_voltage')}")
                deck = change(deck+'\n', ".end", fixture+"\n.end")
                names += ["vexpr#branch"]
            matrix, _ = ac(deck, names)
            results[mode, stimulus] = matrix
    return state, results


def cell(job):
    target, input_dc = job
    trim = json.loads((RESULTS/"trim-screen.json").read_text())["calibrated_fractions"]["150000"]
    if target is None:
        # Independent stock cell. The standalone output resistor is de-embedded below.
        lines = [f'.include "{bias.ota.OP}"', "VP pos15 0 15", "VN neg15 0 -15", *STOCK,
                 f"Rload wetbuf 0 {DUMMY_OHM}", ".temp 27", ".end"]
        original = "Stock panel level at maximum\n"+"\n".join(lines)+"\n"
        vin, vout = "recout", "wetbuf"
    else:
        original = bias.deck(dict(target=target, trim_fraction=trim, trim_resistance=150000))
        original = change(original, "VIN in 0 DC 0 AC 1 SIN(0 1 1000)", "* external port excitation")
        vin, vout = "in", "out"
    # A DC offset ahead of CIN leaves its AC transfer unchanged. Use the
    # settled far-plate bias to avoid artificially charging CIN during startup.
    columns = []
    for excite_voltage in (True, False):
        fixture = (f"Vport {vin} 0 DC {input_dc:.15g} AC {int(excite_voltage)}\n"
                   f"Itest 0 {vout} DC 0 AC {int(not excite_voltage)}")
        deck = change(original+'\n', ".end", fixture+"\n.end")
        outputs, dc = ac(deck, ("vport#branch", f"v({vout})"), ("out","be","bo","abc") if target is not None else ())
        columns.append(outputs)
    return target, (np.stack(columns, axis=-1), dc)


def connect(host_data, cell_matrix, source):
    # y = [I supplied to recout by the cell, V delivered by the cell at wetbuf].
    # Host x = [Vrecout, current delivered to the cell output]. Vexpr#branch is
    # negative when the host draws current. Restore the cell fixture's dummy load.
    open_resp = host_data["cut", source]
    host_map = np.stack([host_data["cut","injection"], host_data["cut","output_voltage"]], axis=-1)
    h = host_map[:, [NODES.index("recout"), len(NODES)], :].copy()
    h[:,1,1] += 1 / DUMMY_OHM
    x_free = open_resp[:, [NODES.index("recout"), len(NODES)]]
    x = np.linalg.solve(np.eye(2) - h @ cell_matrix, x_free[...,None])
    y = cell_matrix @ x
    nodes = open_resp[:, :len(NODES)] + (host_map[:, :len(NODES), :] @ y)[...,0]
    return nodes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sic", type=Path)
    parser.add_argument("diode", type=Path)
    args = parser.parse_args()
    targets = [None, 0, 2.5, 4.9, 5]
    previous = json.loads((RESULTS/"settled-bias.json").read_text())["cases"]
    references = {r["case"]["target"]:r["final"] for r in previous if r["name"] in ("15-0","15-2.5","15-4.9","15-5")}
    analog = json.loads((RESULTS/"analog-pedal-command.json").read_text())
    analog_cases = {}
    known = sorted(references)
    seeds = {None:0., **{t:r["acin"] for t,r in references.items()}}
    for row in analog["cases"]:
        if row["kind"] != "pedal" or row["corner"] != "nominal":
            continue
        if row["state"] != "healthy" and (row["position"] != .5 or row["pot_ohm"] != 10000):
            continue
        volts = row["values"]
        target = volts["v(target)"]
        analog_cases[target] = {key:row[key] for key in ("pot_ohm","position","state","step_s") if key in row}
        references[target] = {n:volts[f"v({n})"] for n in ("out","be","bo")}
        seeds[target] = np.interp(target, known, [references[t]["acin"] for t in known])
        targets.append(target)
    with ProcessPoolExecutor(max_workers=3, max_tasks_per_child=1) as pool:
        hosts = dict(pool.map(host, [(args.sic,args.diode,s) for s in ("active","muted")]))
        cells = dict(pool.map(cell, [(t,seeds[t]) for t in dict.fromkeys(targets)]))
    runs = []
    control_errors = []
    for state, h in hosts.items():
        for source in CONTROLS:
            for target in targets:
                matrix, dc = cells[target]
                values = connect(h, matrix, source)
                if target is None:
                    expected = h["stock",source]
                    error = np.max(abs(values-expected), axis=0)
                    control_errors.append(dict(state=state, source=source,
                        max_absolute_difference_V_per_V=dict(zip(NODES, error.tolist()))))
                    np.testing.assert_allclose(values, expected, rtol=3e-5, atol=2e-7)
                rows = [{n:[v.real,v.imag] for n,v in zip(NODES,line)} for line in values]
                runs.append(dict(state=state, source=source, cell_target_V=target, analog_pedal=analog_cases.get(target), transfer_V_per_V=rows))
    dc_errors = {str(t):{n:dc[n]-references[t][n] for n in dc if n in references[t]}
                 for t,(_,dc) in cells.items() if t is not None}
    worst = max(abs(v) for r in dc_errors.values() for v in r.values())
    # Compare the practical converter to its own independently run controller
    # circuit. Its recorded last-ms drift and component tolerances are in that receipt.
    assert worst < .001, dc_errors
    inputs=[args.sic,args.diode,Path(__file__),Path(bias.__file__),Path(bias.ota.__file__),bias.ota.OTA,
            bias.ota.OP,bias.BJT,RESULTS/"analog-pedal-command.json",RESULTS/"trim-screen.json",RESULTS/"settled-bias.json",AMP/"simulation/return-fixed-equalizer.json"]
    record=dict(checkpoint="CB-450",hardware_verified=False,native_adopted=False,temperature_C=27,load_ohm=8,
        scope="Small-signal electrical transfer with fixed ideal supply rails. The amplifier and the level cell are joined at recout and wetbuf using both port currents and voltages. Each half retains its loaded local feedback. Four full stock amplifier solves check the reconnection. The 1 uF input coupler isolates DC. The host assumes 0 V DC at wetbuf, whose settled offsets are recorded. This check excludes control motion, audible clicks, full-level clipping, tank mechanics, tolerances and unpowered faults.",
        frequencies_Hz=FREQ.tolist(),complex_format="[real, imaginary]",stock_control_errors=control_errors,
        stationary_reference_errors_V=dc_errors,cell_operating_points_V={str(t):dc for t,(_,dc) in cells.items() if dc},
        inputs_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in inputs},runs=runs)
    path=RESULTS/"loaded-expression-audio.json";tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record,indent=2,allow_nan=False)+"\n");tmp.replace(path)
    print(f"{len(runs)} cases at {len(FREQ)} frequencies, {len(control_errors)} coupled stock controls, largest stationary bias error {worst:.6g} V.")


if __name__ == "__main__":
    main()
