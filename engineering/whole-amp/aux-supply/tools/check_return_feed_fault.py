"""Audit the short-circuit consequence of each CB-381 U4 feed option."""
from hashlib import sha256
import json

from dual_cutoff_startup import RESULTS, fault_envelope


def main():
    source=RESULTS/"dual-cutoff-startup.json"
    control=json.loads(source.read_text())
    rows=[]
    for pair in ((3.9,3.9),(3.6,3.9),(3.6,3.6)):
        limits=fault_envelope(pair)
        if pair == (3.9,3.9):
            assert limits == control["downstream_hard_short"]
        rows.append(dict(pair_ohm=pair, limits=limits))
    result=dict(checkpoint="CB-381",hardware_verified=False,
                source_sha256={source.name:sha256(source.read_bytes()).hexdigest()},
                scope="Original downstream hard short with either electronic switch failed short, both input voltages, current-limit and resistor-tolerance endpoints and resistor faults. Direct carrier-node short remains the CB-148 reference. No pulse-energy or SOA rating is inferred.",
                direct_node_short=control["direct_node_short"], rows=rows)
    (RESULTS/"return-feed-fault.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
