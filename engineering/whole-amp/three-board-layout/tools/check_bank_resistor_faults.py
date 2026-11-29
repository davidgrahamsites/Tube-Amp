"""Measure the bulk resistor and eight discrete ceramic resistors during three bank shorts."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from check_mixer_capacitors import MODULE
from regulator_bank import EXE


def build(location, corner, duration_us, step_ns, charger_A, upper_ceramic_uF):
    # Bulk and seven arms oppose arm 1 to challenge equal current sharing.
    bulk_uF, bulk_r, bulk_esr, bulk_nH = (
        (3960, 0.18, 0.00001, 10.5) if corner == 1 else (2640, 0.22, 0.018, 15)
    )
    net = [
        "Reserve-bank discrete resistors and capacitor terminal faults",
        f"Cb cb 0 {bulk_uF}u ic=2.16",
        f"Reb cb eb {bulk_esr}",
        f"Lb eb db {bulk_nH}n",
        f"Rdb db bus {bulk_r}",
    ]
    resistors = [("bulk", "db", "bus", bulk_r)]
    ceramic_uF = 0
    for i in range(1, 9):
        strong = (i == 1) == (corner == 1)
        capacitance, resistance = (upper_ceramic_uF, 1.44) if strong else (1, 1.76)
        ceramic_uF += capacitance
        net += [
            f"C{i} c{i} 0 {capacitance}u ic=2.16",
            f"Resr{i} c{i} e{i} .03",
            f"L{i} e{i} d{i} 2n",
            f"Rd{i} d{i} bus {resistance}",
        ]
        resistors.append((f"arm{i}", f"d{i}", "bus", resistance))
    terminal = {"bank": "bus", "bulk_cap": "db", "ceramic_cap_1": "d1"}[location]
    # At a capacitor short the intrinsic capacitor ESR and ESL remain in its own discharge path.
    # Both ends of its external damping resistor stay on their physical nodes.
    net += [
        f"Lfault {terminal} fault 4n",
        "Rfault fault sw .05",
        "Sfault sw 0 enable 0 fault_switch",
        ".model fault_switch SW(Ron=.00001 Roff=1e12 Vt=.5 Vh=0)",
        "Ven enable 0 PWL(0 0 .1u 0 .11u 1)",
        f"Icharge 0 bus PWL(0 0 .1u 0 .15u {charger_A})",
        ".options plotwinsize=0",
        f".tran 0 {duration_us}u 0 {step_ns}n uic",
    ]
    for label, a, b, r in resistors:
        power = f"(V({a},{b})*V({a},{b})/{r})"
        net += [
            f".meas tran {label}peak MAX {power}",
            f".meas tran {label}energy INTEG {power}",
            f".meas tran {label}final FIND {power} AT={duration_us}u",
        ]
    net += [
        f".meas tran v_end FIND V(bus) AT={duration_us}u",
        ".meas tran ifault MAX abs(I(Lfault))",
        ".meas tran efault INTEG (I(Lfault)*I(Lfault)*.05)",
        ".meas tran esource INTEG (V(bus)*I(Icharge))",
        ".save I(Lfault) I(Icharge)",
        ".save V(bus) V(db) " + " ".join(f"V(d{i})" for i in range(1, 9)),
        ".end",
    ]
    return "\n".join(net) + "\n", 0.5 * (bulk_uF + ceramic_uF) * 1e-6 * 2.16**2


def measure(args):
    location, corner, duration, step, charger_A, upper_ceramic_uF = args
    deck, energy = build(*args)
    with TemporaryDirectory(prefix="renegade-bank-fault-") as directory:
        path = Path(directory) / "bank.cir"
        path.write_text(deck)
        proc = subprocess.run([EXE, "-b", str(path)], capture_output=True, timeout=180)
        log = path.with_suffix(".log").read_bytes().decode("utf-16le")
        assert proc.returncode == 0 and not re.search(
            "fatal error|timestep too small|simulation failed", log, re.I
        )

        def value(name):
            line = next(s for s in log.splitlines() if s.startswith(name + ":"))
            return float(re.search(r"=\s*([-+.\deE]+)", line)[1])

        parts = {
            name: {
                unit: value(name + metric)
                for metric, unit in (("peak", "peak_W"), ("energy", "integral_J"), ("final", "final_W"))
            }
            for name in ["bulk"] + [f"arm{i}" for i in range(1, 9)]
        }
        return dict(
            fault=location,
            corner=corner,
            duration_us=duration,
            charger_limit_A=charger_A,
            upper_ceramic_uF=upper_ceramic_uF,
            max_step_ns=step,
            initial_capacitor_energy_J=energy,
            final_bus_V=value("v_end"),
            fault_current_peak_A=value("ifault"),
            fault_path_energy_J=value("efault"),
            charger_delivered_J=value("esource"),
            parts=parts,
            deck_sha256=sha256(deck.encode()).hexdigest(),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, default=MODULE / "review/bank-resistor-faults.json")
    args = p.parse_args()
    jobs = [
        (kind, corner, time, step, current, capacitance)
        for kind, corner, (time, step), (current, capacitance) in product(
            ("bank", "bulk_cap", "ceramic_cap_1"),
            (-1, 1),
            ((20, 1), (12000, 100), (50000, 500)),
            ((0.195, 2.64), (0.256, 2.64), (0.256, 3.00)),
        )
    ]
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(measure, jobs))
    for row in rows:
        dissipated = (
            sum(part["integral_J"] for part in row["parts"].values()) + row["fault_path_energy_J"]
        )
        available = row["initial_capacitor_energy_J"] + row["charger_delivered_J"]
        # ESR, the switch and remaining storage account for the unobserved energy.
        assert 0 <= dissipated <= available * 1.002, row
        if row["duration_us"] == 50000:
            strong = row["corner"] == 1
            bulk_r = 0.18 if strong else 0.22
            first_arm_r = 1.44 if strong else 1.76
            short_series = {"bank": 0, "bulk_cap": bulk_r, "ceramic_cap_1": first_arm_r}
            dc_bus = row["charger_limit_A"] * (0.05001 + short_series[row["fault"]])
            # Slowest discharge envelope through a failed ceramic at full bank capacitance.
            tau_upper = (0.22 + 0.018 + 1.76 + 0.05001) * (3960 + 8 * row["upper_ceramic_uF"]) * 1e-6
            residual = 2.16 * math.exp(-0.05 / tau_upper)
            assert abs(row["final_bus_V"] - dc_bus) <= residual + 0.0001, (row, dc_bus, residual)
    args.output.write_text(json.dumps(dict(rows=rows), indent=1) + "\n")
