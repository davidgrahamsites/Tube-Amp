"""CB-411. Interrupt the detector regulator locally with its two sources still healthy."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from functools import partial
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from check_return_held_rail import CASES, HeldRail, bounds, trajectory
from held_return_models import MODULE, prepare, measures

PROPOSED = HeldRail(
    upper_ohm=30100.0 + 604.0,
    storage_upper_ohm=143000.0,
    output_F=54.4e-6,
    capacitor_leak_A=0.0003,
    enable_from_input=True,
    dropout_V=0.585,
    ground_A=50e-6,
    reverse_diode=True,
)
FULL_CASES = (*CASES, "pass open")


def compare(job, storage):
    case, load, volts, cap = job
    rail = replace(PROPOSED, output_F=cap)
    runs = [
        trajectory(case, load, volts, step, storage, 39000.0, rail=rail)
        for step in (5e-6, 2.5e-6)
    ]
    a, b = runs
    differences = {}
    limits = {
        "from_fault_to_clear_s": 12e-6,
        "lower_after_mute_V": 0.010,
        "max_run_raw_A": 0.0001,
    }
    for key, limit in limits.items():
        differences[key] = (
            None if a[key] is None or b[key] is None else abs(a[key] - b[key])
        )
    converged = all(
        differences[k] is not None and differences[k] <= v for k, v in limits.items()
    )
    return dict(
        case=case,
        load_A=load,
        regulator_V=volts,
        output_F=cap,
        coarse=a,
        fine=b,
        differences=differences,
        passed=converged and all(x["passed"] for x in runs),
    )


def check_sensor(models, cap):
    # Stiff, still-healthy raw storage and U5. Replay only the local output
    # pin dropping at I/C, including an immediate 12 mA * 0.1 ohm ESR drop.
    step = 0.012 * 0.1
    target = 4.55
    start = 4.925 - step
    end_ms = 35.001 + 1000.0 * (start - target) * cap / 0.012
    deck = f"""Local output falls while both other supervisor inputs remain valid
.lib "{models[0]}"
.lib "{models[1]}"
Vu unheld 0 4.75
Vs store 0 8
Vo held 0 PWL(0 4.925 35m 4.925 35.001m {start} {end_ms:.9f}m {target} 40m {target} 41m 4.925)
Ru unheld us 27.4k
Rul us 0 10k
Rh held hs {PROPOSED.upper_ohm}
Rhl hs 0 10k
Rs store ss {PROPOSED.storage_upper_ohm}
Rsl ss 0 10k
Cs ss 0 100p
Xhead ok held held ss ct TPS3808G01
Xdual us hs ok ok held 0 TPS3780A_TRANS
Rpull held ok 39k
Cwire ok 0 100p
.tran 0 45m 0 5u
"""
    test = {
        "ready": "FIND V(ok) AT=34m",
        "local": "FIND V(held) WHEN V(ok)=1.45 FALL=1 TD=34m",
        "asserted": "FIND V(ok) AT=39m",
        "return_high": "FIND V(ok) AT=44m",
        "trip": "WHEN V(ok)=1.45 FALL=1 TD=34m",
    }
    deck += "".join(f".meas TRAN {k} {v}\n" for k, v in test.items())
    m = measures(deck, test)
    assert (
        m["ready"] > 4.8
        and m["asserted"] < 0.15
        and m["return_high"] > 4.8
        and m["local"] > 4.75
    )
    return dict(
        output_F=cap, measurements=m, deck_sha256=sha256(deck.encode()).hexdigest()
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("level", "storage"):
        cli.add_argument(name, type=Path)
    args = cli.parse_args()
    paths = [args.level, args.storage]
    jobs = list(product(FULL_CASES, (0.007, 0.009), (4.925, 5.075), (54.4e-6, 81.6e-6)))
    trials = {}
    with ProcessPoolExecutor(max_workers=5) as pool:
        for storage in (33e-6, 15e-6):
            rows = []
            for row in pool.map(partial(compare, storage=storage), jobs):
                rows.append(row)
                if len(rows) % 8 == 0:
                    print(
                        f"{storage * 1e6:g} uF: {len(rows)}/40 checked, {sum(x['passed'] for x in rows)} passed",
                        flush=True,
                    )
            trials[storage] = rows
    original = HeldRail()
    interim = replace(original, upper_ohm=30798.0, output_F=33e-6)
    controls = {}
    for key, settings, volts in (
        ("original local loss", original, 4.95),
        ("divider and capacitor only", interim, 4.95),
        ("TPS709 stacked low output", interim, 4.89),
        (
            "original storage supervisor",
            replace(PROPOSED, storage_upper_ohm=158000.0),
            4.925,
        ),
        (
            "150 uF upper charge trial",
            replace(PROPOSED, upper_ohm=30600.0, output_F=180e-6),
            4.925,
        ),
    ):
        controls[key] = trajectory(
            "pass open", 0.009, volts, 2.5e-6, 33e-6, 39000.0, rail=settings
        )
    stress = []
    for volts, store, raw, case in product(
        (4.925, 5.075), (15e-6, 26.4e-6), (16.0, 27.0), ("raw only", "pass open")
    ):
        rail = replace(PROPOSED, output_F=81.6e-6, raw_V=raw)
        stress.append(
            dict(
                raw_V=raw,
                case=case,
                row=trajectory(case, 0.009, volts, 2.5e-6, store, 39000.0, rail=rail),
            )
        )
    with TemporaryDirectory() as folder:
        models = prepare(paths, Path(folder), names=("TPS3780A", "TPS3808G01"))
        fixtures = [check_sensor(models, c) for c in (54.4e-6, 81.6e-6)]
    out = dict(
        checkpoint="CB-411",
        hardware_verified=False,
        proposed=asdict(PROPOSED),
        sources={
            "original_regulator": "https://www.ti.com/lit/ds/symlink/tps709.pdf",
            "regulator": "https://www.ti.com/lit/ds/symlink/tps7b81.pdf",
            "input_capacitor": "https://industrial.panasonic.com/ww/products/pt/aluminum-cap-lead/models/EEUFR1H220",
            "output_capacitor": "https://industrial.panasonic.com/ww/products/pt/os-con/models/10SVPC68M",
            "output_supervisor": "https://www.ti.com/lit/ds/symlink/tps3780.pdf",
            "storage_supervisor": "https://www.ti.com/lit/ds/symlink/tps3808.pdf",
        },
        source_sha256={
            p.name: sha256(p.read_bytes()).hexdigest()
            for p in [
                *paths,
                Path(__file__),
                Path(__file__).with_name("check_return_held_rail.py"),
            ]
        },
        threshold_bounds={
            k: bounds(v, 1.194, 1.188, 0.01, 15e-9)
            for k, v in (
                ("original local", 30600.0),
                ("interim local", 30798.0),
                ("revised local", PROPOSED.upper_ohm),
            )
        },
        storage_bounds=bounds(
            PROPOSED.storage_upper_ohm, 0.405 * 1.03, 0.405, 0.02, 25e-9
        ),
        controls=controls,
        first_storage_trial=trials[33e-6],
        rows=trials[15e-6],
        storage_and_high_line=stress,
        vendor_supervisor_runs=fixtures,
        scope="Source interruption and regulator pass open with a 12 mA total output load while open. Behavioral regulator and latch, 100 us detection and 300 ns mute tail. Device limits and two nominal supervisor SPICE replays. The proposed EN connects to the stored input. The reverse path is an assumed 0.3 V/10 ohm path. No output hard short or physical timing, leakage or installed ESR verification.",
    )
    (MODULE / "results/return-local-loss.json").write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )
    print(
        "secondary cases",
        sum(y["row"]["passed"] for y in stress),
        "/",
        len(stress),
        flush=True,
    )


if __name__ == "__main__":
    main()
