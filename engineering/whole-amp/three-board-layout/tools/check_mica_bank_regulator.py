"""Run the LT1763 full and depleted survivor with the two return capacitors."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from unittest.mock import patch

from check_mixer_capacitors import endpoint, pa
import four_resistor_receiver as four
from centered_gain import PAIR, PARTS
from integrated_charger import LIB_SHA
from qualified_damping import solve
from winding_centering import original, receiver, specification


def circuits(sic, diode, grade):
    windings = specification(PAIR)
    inductances = tuple(x["L"] for x in windings["coils"])
    with patch.object(original, "SPEC", windings), patch.object(receiver, "COILS", inductances):
        for temp, polarity, phase, sign in product((-25, 85), (-1, 1), (90, 270), (-1, 1)):
            local = endpoint(120, grade, sign, temp)
            terminal = endpoint(680, 0.01, sign, temp)
            baseline = four.signal(sic, diode, temp, terminal, polarity, phase, charger_pf=(20, 20))
            with patch.object(receiver, "CAPS", (*PARTS[:3], 680)):
                base = receiver.configure(baseline, (-1, -1), (sign,) * 4)
            base = receiver.component(base, "CLOCAL8", f"{local}p")
            base = receiver.component(base, "Cterminal18", f"{terminal}p")
            for riso, bulk, ceramic in product(four.LIMITS, (0.18, 0.22), (0.18, 0.22)):
                deck = receiver.component(base, "RISO", riso)
                deck = receiver.component(deck, "Rbulk19", 0.018 + bulk)
                deck = receiver.component(deck, "Rlocal19", 0.00375 + ceramic)
                for mode in ("full", "depleted"):
                    yield (
                        (mode, temp, terminal, polarity, phase, deck),
                        dict(
                            grade=grade,
                            local_pF=local,
                            added_bulk_ohm=bulk,
                            added_ceramic_ohm=ceramic,
                            riso_ohm=riso,
                            cap_sign=sign,
                        ),
                    )


def simulate(job):
    case, fields, model = job
    return dict(solve(case, model), **fields)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("sic", type=Path)
    p.add_argument("us1g", type=Path)
    p.add_argument("regulator", type=Path)
    p.add_argument("--grade", type=float, choices=(0.01, 0.05), required=True)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    for path, digest in (
        (args.sic, pa.pedal.MODEL_SHA),
        (args.us1g, pa.pedal.DIODE_SHA),
        (args.regulator, LIB_SHA),
    ):
        assert sha256(path.read_bytes()).hexdigest() == digest
    jobs = [
        (case, fields, str(args.regulator))
        for case, fields in circuits(str(args.sic), str(args.us1g), args.grade)
    ]
    assert len(jobs) == 256
    with ThreadPoolExecutor(max_workers=args.workers) as pool, args.output.open("w", buffering=1) as f:
        for row in pool.map(simulate, jobs):
            f.write(json.dumps(row) + "\n")
