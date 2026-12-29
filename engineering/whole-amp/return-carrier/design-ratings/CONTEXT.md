# T05-K return board ratings

The return circuit owner compares the K board with G. Review the [design decision](index.html) before using these results in T06, T08 or T14.

## Inputs
Use the [K seal](../revision-k/evidence/seal.json), [G seal](../revision-g/evidence/seal.json), [separate K positions](../../revision-b-layout/build-review/evidence/K-only.csv), [B1 feed](../../revision-b-layout/carrier-feed/evidence/active-feed.json), [G source allocation](../revision-g/flow/evidence/sources.json), [G heat](../revision-g/flow/evidence/heat.json), [G starts](../revision-g/transitions/evidence/cold.csv), [G limits](../revision-g/transitions/evidence/summary.json), [K low](../feedback-response/evidence/low.json) and [K high](../feedback-response/evidence/high.json). The parts table identifies the local China catalog files relative to engineering/whole-amp.

## Process
Run `/usr/bin/python3 -B check.py --check` here. The checker calls physical.py for the sealed board identity, catalog.py for the part matches and rating.py for the supply comparison, led_parts.py for the proposed U10 position list and led.py for the fault checks. Keep assertions on. Use `--save` only after reviewing changed inputs and reconciling the HTML figures. No network or instrument access is required.

## Outputs
[Part comparison](evidence/parts.csv) and [results](evidence/summary.json) support the HTML decision. Keep the [U10 changes](evidence/led.json) separate from the sealed K totals. No purchases or board files are changed.

## Human check
Trace K U2 terminals 20 and 24 to the two bootstrap capacitors before accepting the pin interpretation. Compare the startup and stop exceptions with the T06 implementation. Do not grant hardware credit.
