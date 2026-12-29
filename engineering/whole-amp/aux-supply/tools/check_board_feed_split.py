"""Compare the frozen and later U4 feed in the same downstream short circuit."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from protected_input_short import BANK_V, LIMIT_A, fault
from dual_cutoff_startup import fault_envelope

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent / "results"


def fault_cases(pair):
    cases = []
    for cap, voltage, current, state, signs in product(
        (1e-6, 2e-6), BANK_V, LIMIT_A, ("intact", "R801_short", "R802_short"),
        product((-1, 1), repeat=2),
    ):
        row = fault(voltage, current, state, signs, pair=pair, local_cap_F=cap)
        row.update(local_cap_F=cap, tolerance_signs=signs)
        cases.append(row)
    return cases


def summarize(rows):
    return dict(
        cases=len(rows),
        peak_before_limit_A=max(r["initial_feed_A"] for r in rows),
        max_limited_resistor_W=max(max(r["resistor_limited_W"]) for r in rows),
        max_resistor_J=max(max(r["resistor_energy_J"]) for r in rows),
        max_surviving_switch_W=max(r["maximum_eFuse_W"] for r in rows),
        max_surviving_switch_J=max(r["eFuse_limit_J"] for r in rows),
    )


def main():
    source = RESULTS / "return-feed-fault.json"
    control = json.loads(source.read_text())
    for row in control["rows"]:
        assert fault_envelope(tuple(row["pair_ohm"])) == row["limits"]
    groups = []
    for pair in ((5.6, 1.6), (3.6, 3.6)):
        rows = fault_cases(pair)
        states = {state: summarize([r for r in rows if r["state"] == state])
                  for state in ("intact", "R801_short", "R802_short")}
        groups.append(dict(pair_ohm=pair, by_state=states, summary=summarize(rows), rows=rows))
    assert len(groups[0]["rows"]) == len(groups[1]["rows"]) == 96
    assert abs(groups[0]["by_state"]["intact"]["peak_before_limit_A"] -
               groups[1]["by_state"]["intact"]["peak_before_limit_A"]) < 1e-12
    inputs = [Path(__file__), HERE/"protected_input_short.py", HERE/"dual_cutoff_startup.py", source]
    result = dict(checkpoint="CB-483", hardware_verified=False,
                  scope="Compare resistance allocation only. Both pairs use CB-381's installed resistance allowance for its 1 percent resistor family. The frozen AC05 is 5 percent. This comparison does not model its full tolerance, pulse rating, lead fit or thermal behavior. The eFuse is an idealized model. Initial current assumes a stiff supply for 4.5 microseconds.",
                  matched_prior_cases=3*96,
                  input_sha256={p.name: sha256(p.read_bytes()).hexdigest() for p in inputs},
                  groups=groups)
    (RESULTS/"board-feed-split.json").write_text(json.dumps(result, indent=1, allow_nan=False)+"\n")
    for group in groups:
        print(group["pair_ohm"], group["summary"], group["by_state"])


if __name__ == "__main__":
    main()
