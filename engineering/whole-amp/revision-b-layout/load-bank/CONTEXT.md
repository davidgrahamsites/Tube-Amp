# Speaker load for Drive

The load reviewer owns the off-board comparison. Keep the current 26 W Clean fixtures and the loose Mable test separate.

## Inputs
Read the [speaker waveform windows](../screens/evidence/current.json), [home fixture](../../../component-selection/current-build/speaker-load-offer.json) and [maker conditions](../load-bank.html#sourceparts). Treat 60 W as an evaluation point. Use 12 Ω ±5% resistors and a separate 3.5% drift sensitivity.

## Process
Run fixture.py with the thermal Python environment. Add --check for a read-only comparison. Run test_network.py for an independent endpoint and mixed-value check. Run expose.py and repeat with --check. Run node test_reader.cjs with the local screenshot cache as its only argument and the same Chromium variables as the board readers. Keep the circuit equations in network.py and the offline controls in inspect.js.

## Outputs
Read the [comparison](../load-bank.html), [36 limits](../evidence/load-bank.json) and [local viewer data](../evidence/load-bank.js). No hardware rating or order changes follow from the comparison.

## Human check
Select 54 parts, one short, drift and 60 W. Find the bypass in the first string. Check that the dot moves to its neighbor. Read 2.008 W at held total power. Read 1.924 W at held voltage. Reject that load. Confirm the existing sample stays limited to 26 W.
