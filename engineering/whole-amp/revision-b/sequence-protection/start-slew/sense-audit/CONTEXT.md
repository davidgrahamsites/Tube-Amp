# Cross-check the preamp voltage detector

The circuit reviewer owns the arithmetic. The adjacent [shutdown model](../independent/CONTEXT.md) owns transient response.

## Inputs
Read the CB-338 preamp voltage budget and its CB-337 local cutoff assumptions. Apply the original 285.424 V healthy limit, 297.4 V timing boundary and 300 V ceiling.

## Process
Run `python3 -B divider_bounds.py --check` here. Use `--save` only to replace reviewed results. Recompute 256 divider and reference cases at both static and full overdrive levels. Check intact and damaged paths separately. Apply the maximum feed and trapped charge.

## Outputs
Use [the review](index.html) and [calculation record](evidence/bounds.json). Keep the board, the original model and the test data unchanged.

## Human check
Follow the current through all four high resistors. Check the polarity of the 100 nA leakage. Open one high resistor. Verify that the report rejects the single pickup. Trace the post-trip drain separately from the switch channel.

## Paired pickup extension
Use Python 3.13 with the same ngspice library and NumPy as the adjacent transient study. Run python3 -B check.py to check all 21 records and netlists. Use python3 -B pair.py --check for a full numerical replay. The model enables the current trip in the healthy start. It disables that trip to isolate voltage detection in the charged tests. Read [the paired cases](evidence/pair.json).
