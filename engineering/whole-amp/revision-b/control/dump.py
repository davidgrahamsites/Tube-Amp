"""Screen the two discharge parts against every filtered-pass fault. Preserve the original deck."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from unittest.mock import patch

import logic_rail as r
from logic_sweep import interrupt, describe


def faults(folder):
    source = r.OUTPUT / "damped.json"
    rows = json.loads(source.read_text())["faults"]
    assert len(rows) == 128
    model = r.nd.card(folder)
    generate = r.net
    results = []
    for cap, switch, resistance in product((.9, 1.1), (.03, .15), (2.565, 2.835)):
        def modified(*args, **options):
            deck = generate(*args, **options)
            for old, new in [("Cafter branch 0 1u", f"Cafter branch 0 {cap}u"),
                             ("sh SW(Ron=.1 ", f"sh SW(Ron={switch} ")]:
                assert deck.count(old) == 1
                deck = deck.replace(old, new)
            return deck

        records = []
        with patch.object(r, "net", modified):
            for i, base in enumerate(rows):
                ref = base["uncontrolled"]
                opts = dict(ref["inputs"], case_ohm=resistance)
                assert "command" not in opts
                run = interrupt(model, ref["local_uF"], opts)
                assert run["limited"]["shunt_peak_A"] > 0
                records.append(dict(base=i, **run))
        summary = describe([item["limited"] for item in records])
        results.append(dict(C221_uF=cap, Q201_ohm=switch, R234_ohm=resistance,
                            summary=summary, cases=records))
        print(cap, switch, resistance, summary, flush=True)
    return dict(damped_sha256=sha256(source.read_bytes()).hexdigest(), groups=results)


def dc_stress():
    # Bound a stuck closed breaker and a stuck shunt. Ignore the source limit and other loads.
    rows = []
    for n, resistance in product((2, 1), (2.565, 2.835)):
        feed = n*r.LO/2
        current = 13.2/(feed+resistance)
        power = current**2 * resistance
        rows.append(dict(feed_count=n, feed_total_ohm=feed, R234_ohm=resistance,
                         current_A=current, R234_W=power, each_feed_W=current**2*r.LO/2,
                         case_to_air_if_case_100_ambient_55_K_W=45/power))
    return rows


if __name__ == "__main__":
    data = faults(Path(sys.argv[1]))
    data.update(stuck=dc_stress(), hardware_verified=False, approved_order=0)
    (r.OUTPUT/"dump.json").write_text(json.dumps(data, indent=1, allow_nan=False)+"\n")
