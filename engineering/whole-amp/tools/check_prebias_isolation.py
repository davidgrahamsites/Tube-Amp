"""Apply an isolation-junction short after the startup source has handed off."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import argparse
import json
from pathlib import Path
from itertools import product
from tempfile import TemporaryDirectory
from unittest.mock import patch
import subprocess

import numpy as np
import spice_runtime as sp
import check_prebias_transfer as transfer
from check_prebias_transfer import END, RATE, SIM, dwell, fixture

FAULT = 12.
CIRCUITS = {
    "one junction": "Dpre grid pre DI_BAV199",
    "two junctions": "Dfirst grid middle DI_BAV199\nDsecond middle pre DI_BAV199",
}


def trial(job):
    base, mains, topology, short = job
    branch = CIRCUITS[topology]
    nodes = {"entire path": "grid pre", "grid end": "grid middle", "source end": "middle pre"}
    if short:
        branch += f"\nVdamage bad 0 PWL(0 0 {FAULT} 0 {FAULT+.00001} 1)\nSbad {nodes[short]} bad 0 damaged\n.model damaged SW(Ron=.1 Roff=1e12 Vt=.5 Vh=.01)"
    deck = fixture(base, mains, 10, -1, "healthy", 10)
    assert deck.count(CIRCUITS["one junction"]) == 1
    deck = deck.replace(CIRCUITS["one junction"], branch)
    sp.cmd("destroy all")
    sp.load(deck)
    sp.cmd("run")
    ts = sp.vector("time")
    assert ts[-1] >= END-1e-7, sp.logs[-6:]
    t = np.arange(END*RATE+1)/RATE
    main, pre, grid, reserve = [-np.interp(t,ts,sp.vector(f"v({n})")) for n in ("bias_out","pre","grid","cap")]
    valid = (pre <= 29.95) & (grid-pre >= 5.10)
    for magnitude in (main, grid, reserve):
        valid &= (magnitude >= 35.05) & (magnitude <= 47.95)
    first = dwell(t,valid,11.)
    assert first is not None and first < FAULT
    failed = np.flatnonzero((t >= first) & ~valid)
    return dict(mains_V=mains,topology=topology,short=short or "none",first_release_s=first,
                first_invalid_after_short_ms=float(1000*(t[failed[0]]-FAULT)) if len(failed) else None,
                final_grid_V=float(-grid[-1]),minimum_grid_magnitude_after_short_V=float(grid[t>=FAULT].min()),
                final_reverse_V=float(grid[-1]-pre[-1]),deck_sha256=sha256(deck.encode()).hexdigest())


def pair_fixture(*args):
    deck = fixture(*args)
    assert deck.count(CIRCUITS["one junction"]) == 1
    return deck.replace(CIRCUITS["one junction"], CIRCUITS["two junctions"])


def transfer_pair(job):
    # Each process owns its simulator and restores the factory after one trial.
    with patch.object(transfer, "fixture", pair_fixture):
        row = transfer.run(job)
    row.pop("trace", None)
    return row


def main(models):
    receipt = SIM / "independent-bias-transfer.json"
    hashes = json.loads(receipt.read_bytes())["native_quiet_base_hashes"]
    with TemporaryDirectory() as temp:
        xml = str(Path(temp) / "audio.xml")
        subprocess.run([transfer.baseline.amp.loop.CLI,"sch","export","netlist","--format","kicadxml",
                        "-o",xml,str(transfer.baseline.amp.BOARD)],check=True)
        bases = transfer.build_bases(models,xml)
    assert {str(v): sha256(deck.encode()).hexdigest() for v,deck in bases.items()} == hashes
    jobs = []
    for voltage in (198,242):
        for topology in CIRCUITS:
            shorts = ("","entire path") if topology == "one junction" else ("","grid end","source end","entire path")
            jobs.extend((bases[voltage],voltage,topology,short) for short in shorts)
    cases = [(bases[v],v,c,sg,"healthy",out) for v,c,sg,out in product(bases,(9,10,11),(-1,1),(.5,10))]
    faults = ("one output missing","converter absent","open reserve","shorted reserve","main bias missing","converter remains on")
    cases += [(bases[198],198,10,-1,f,10) for f in faults]
    with ProcessPoolExecutor(max_workers=5) as pool:
        rows = list(pool.map(trial,jobs))
        paired = list(pool.map(transfer_pair,cases))
    record = dict(checkpoint="CB-439",hardware_verified=False,source_sha256={
        p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),Path(__file__).with_name("check_prebias_transfer.py"),receipt)},
        base_sha256=hashes,rows=rows,paired_transfer=paired,
        scope="The paired startup simulations use the same 72 healthy corners and six component faults as the one-diode source. The separate post-handoff short comparison covers two mains conditions at the low startup-output endpoint, 10 µF output and reserve. A short occurs at 12 s after handoff. Decode the same continuous voltage bands on a 0.25 ms sampling grid. This is a post-handoff isolation comparison, with no sampler, actuator, thermal damage or protection latency model.")
    (SIM/"independent-bias-isolation.json").write_text(json.dumps(record,indent=1,allow_nan=False)+"\n")
    print("Pair transfer",sum(r["play_allowed"] for r in paired[:72]),"/72. Fault requests admitted:",sum(r["play_allowed"] for r in paired[72:]))
    for row in rows:
        print(row["mains_V"],row["topology"],row["short"],row["first_invalid_after_short_ms"],row["final_grid_V"])


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("models",nargs=4,help="Same four local device models and order as the CB-439 transfer factory.")
    main(p.parse_args().models)
