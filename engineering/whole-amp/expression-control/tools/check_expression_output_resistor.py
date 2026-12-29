"""CB-471. Change only the wet output resistor in the saved CB-450 amplifier."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np

import check_loaded_expression_audio as base

OLD = "R616 OUT_BUF OUT_AC 100.0"
NEW = "R616 OUT_BUF OUT_AC 560.0"
BASE = base.RESULTS / "loaded-expression-audio.json"
OUT = base.RESULTS / "expression-output-resistor.json"


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def checked_host(job):
    sic, diode, state, resistance = job
    ac = base.ac
    solves = []

    def change_output(deck, outputs):
        assert deck.splitlines().count(OLD) == 1
        revised = base.change(deck, OLD, NEW) if resistance == 560 else deck
        diff = [(a, b) for a, b in zip(deck.splitlines(), revised.splitlines()) if a != b]
        assert diff == ([(OLD, NEW)] if resistance == 560 else [])
        assert len(deck.splitlines()) == len(revised.splitlines())
        solves.append(dict(original=sha256(deck.encode()).hexdigest(), tested=sha256(revised.encode()).hexdigest()))
        return ac(revised, outputs)

    # CB-450 checks its assembled complete deck against the independently saved
    # SHA-256 before applying sources or cuts. Intercept only the final solver input.
    with patch.object(base, "ac", change_output):
        _, response = base.host((sic, diode, state))
    assert len(solves) == 6
    return (state, resistance), (response, solves)


def pair(c):
    return [float(c.real), float(c.imag)]


def main(sic, diode):
    original = json.loads(BASE.read_bytes())
    for f in (sic, diode, Path(base.__file__), Path(base.bias.__file__), Path(base.bias.ota.__file__),
              base.bias.ota.OTA, base.bias.ota.OP, base.bias.BJT,
              base.AMP/"simulation/return-fixed-equalizer.json",
              *(base.RESULTS/n for n in ("analog-pedal-command.json", "trim-screen.json", "settled-bias.json"))):
        assert file_hash(f) == original["inputs_sha256"][f.name], f
    seeds = {r["case"]["target"]:r["final"]["acin"] for r in json.loads((base.RESULTS/"settled-bias.json").read_bytes())["cases"]
             if r["name"] in ("15-0", "15-2.5", "15-4.9", "15-5")}
    known = sorted(seeds)
    targets = list(dict.fromkeys(r["cell_target_V"] for r in original["runs"]))
    jobs = [(t, 0. if t is None else float(np.interp(t, known, [seeds[x] for x in known]))) for t in targets]
    with ProcessPoolExecutor(max_workers=3, max_tasks_per_child=1) as pool:
        hosts = dict(pool.map(checked_host, [(sic, diode, s, ohm) for s in ("active", "muted") for ohm in (100, 560)]))
        cells = dict(pool.map(base.cell, jobs))

    rows, controls = [], []
    nodes = base.NODES
    for r in original["runs"]:
        state, source, target = r["state"], r["source"], r["cell_target_V"]
        expected = np.array([[complex(*f[n]) for n in nodes] for f in r["transfer_V_per_V"]])
        values = {}
        for resistance in (100, 560):
            host, _ = hosts[state, resistance]
            values[resistance] = base.connect(host, cells[target][0], source)
            if target is None:
                full = host["stock", source]
                residual = np.abs(values[resistance] - full)
                np.testing.assert_allclose(values[resistance], full, rtol=3e-5, atol=2e-7)
                controls.append(dict(state=state, source=source, ohm=resistance, max_abs_V_per_V=float(np.max(residual))))
        difference = float(np.max(np.abs(values[100] - expected)))
        np.testing.assert_allclose(values[100], expected, rtol=2e-7, atol=2e-10)
        rows.append(dict(state=state, source=source, target_V=target, analog_pedal=r["analog_pedal"], baseline_max_abs_V_per_V=difference,
                         transfer_560_V_per_V=[{n:pair(c) for n,c in zip(nodes,f)} for f in values[560]]))
    assert len(rows) == 92 and len(controls) == 8 and len(base.FREQ) == 7
    receipt = dict(checkpoint="CB-471", hardware_verified=False, native_adopted=False, temperature_C=27, load_ohm=8,
                   changed_line=[OLD,NEW], source_sha256=file_hash(BASE),
                   coupled_base_sha256=json.loads((base.AMP/"simulation/return-fixed-equalizer.json").read_bytes())["native_deck_sha256"],
                   deck_checks={f"{s}_{ohm}ohm":v[1] for (s,ohm),v in hosts.items()}, controls=controls,
                   frequencies_Hz=base.FREQ.tolist(), node_order=list(nodes), complex_format="[real, imaginary]",
                   baseline_max_abs_V_per_V=max(r["baseline_max_abs_V_per_V"] for r in rows), rows=rows,
                   scope="Electrical small-signal response with fixed supply rails, forced tank signal and 8 ohm load. Source names match CB450. Pedal means the dry effects-return audio source. Tank means its electrical pickup source. No bench or native signoff.")
    OUT.write_text(json.dumps(receipt, indent=2, allow_nan=False)+"\n")
    print(f"{len(rows)} paired cases, {len(controls)} coupled controls, max baseline replay residual {receipt['baseline_max_abs_V_per_V']:.7g} V/V", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sic", type=Path)
    parser.add_argument("diode", type=Path)
    args = parser.parse_args()
    main(args.sic, args.diode)
