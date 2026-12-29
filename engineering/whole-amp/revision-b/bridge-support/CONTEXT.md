# T05 bench bridge support

The component reviewer owns this reference. Keep the separate carrier, receiver controls, simulations, catalogs and purchases with their owners.

## Inputs
Read the [bridge sample](../../../component-selection/current-build/return-bridge-sample-parts.json), [earlier filter](../../../component-selection/current-build/return-filter-fixture-parts.json), [one-stage parts](../../../component-selection/current-build/passive-return-trial-parts.json), [shutdown](../jack-power.html#stop), [settling](../settling.html#pin) and [mainland sourcing rule](../../../../brain/records/DEC-023-china-sourcing.md). Use TI SLOS941C and SLOU457 for the control pins, package drawing and bootstrap destinations.

## Process
Compare each printed pin name with both drawings. Separate the bench controls from the receiver mute. Read only exact public mainland listings. Keep unloaded control assumptions, limits, loose stock and quantity breaks distinct.

Run `python3 -B review.py --verify` and `python3 -B test_report.py -v` here with the project thermal313 interpreter. Both checks work offline. [bounds.py](bounds.py) owns the pin, package and component arithmetic. [review.py](review.py) binds the source files and compares the old allocation with this trial.

Run `python3 -B offers.py --refresh` only for a new public mainland product-page snapshot. This replaces [offers.json](offers.json) in place. It does not refresh the older bridge quantity-price tiers. Reconcile the catalog dates, stock and exact product codes before using `python3 -B review.py --save` to replace [screen.json](screen.json). Review the authored tables separately.

## Outputs
Read [index.html](index.html) for the decisions and limitations. Use the local receipts to trace the pricing and control checks. Do not infer a board release or an order.

Retain the 100 kΩ SD_CMD bleed and the separate 33 kΩ SDZ shunt. Count six 100 kΩ control resistors. Keep ACIN on the original 43.2 kΩ and 5.11 kΩ path. Check the Jimson or TDK input pair with the 8.2 × 7.0 mm maximum body allowance. Keep the separate receiver interlocks and the sudden power-loss check open.

## Human check
Trace BSPL and BSNL through the capacitors on both drawings. Unplug both control contacts in the circuit on paper. Check both steady inputs, the lost-rail case and the limits on automatic recovery.
