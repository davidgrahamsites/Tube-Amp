# T05 return filter capacitor options

The capacitor reviewer owns the comparison. Keep the return model, its duration checks, the board and purchase records with their own owners.

## Inputs
Read the [two original parts](../../../component-selection/current-build/return-bridge-sample-parts.json), [mainland sourcing rule](../../../../brain/records/DEC-023-china-sourcing.md), [first 54 trials](../evidence/choke-fitted.json), [carrier checks](../return-ripple/evidence/ripple.json) and [paired settings](../carrier-match/evidence/pairing.json). Use [the mainland listings](offers.json) and maker references in the [report](index.html).

## Process
Use the project thermal313 Python interpreter. Run `python3 -B review.py --verify` here to check the receipt offline. Use `--save` only to replace the derived result. Run `python3 -B offers.py --refresh` separately only when the LCSC listings need a new public check. It reads the listed product pages and replaces the offer snapshot. It does not sign in or submit an order. Keep the authored report and the generated evidence separate.

Run `python3 -B test_report.py -v` to compare the report tables, prices, stock and stress values with the local evidence. The tests also check that an inconsistent pack ratio fails and a zero count gives no stock credit.

## Outputs
Read [index.html](index.html), [offers.json](offers.json) and the [electrical screen](screen.json). The cycle 18 estimates are provisional. Preserve the distinction between a nominal candidate, a stock indication and a verified order.

## Human check
Confirm that each leg gets its own capacitor to ground. Compare C1881 body and bias limits with C53133389 pitch and carrier frequency. Read both warehouse counts, the sales increment and the price qualifier. Check the 100 kHz end of the film current chart before relying on its ripple rating.
