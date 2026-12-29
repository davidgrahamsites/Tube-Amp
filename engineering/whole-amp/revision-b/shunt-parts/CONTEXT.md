# B1 winding shunt comparison

Owner. Revision B electrical review, T06. Compare one 100 mΩ current shunt with the existing candidates. Keep the detector, board files, calibration, parts list, and owner tests unchanged.

## Inputs
Read [the China rule](../../../../brain/records/DEC-023-china-sourcing.md) and the [revision contract](../CONTEXT.md). Use the [error model](../power/shunt_limits.py), [history calculation](../power/shunt_choice.py), [seed uncertainty](../power/winding_budget.py), [220 V result](../evidence/shunt-margin-220-512.json), and [242 V result](../evidence/shunt-margin-242-128.json). Use the [opening comparison](../evidence/shunt-window.json) for timing and the [previous sensor input](../../simulation/winding-sensor-margin.json) for the open-rectifier case. Use [maker values](ratings.json) for ratings. Use [mainland retail data](evidence/mainland.json) for supply only.

## Process
Compare limits for temperature, life, calibration, and current stress. Preserve the positive and negative endpoints. Test the arithmetic offline. Keep dated [evidence](evidence/CONTEXT.md) separate from calculations. The estimate covers one desk review. No procurement, layout work, or bench operation.

Run these offline checks in this folder.

1. Run `python3 -B review.py --check` to compare the [calculator](drift.py) with the [stored results](evidence/limits.json) and the upstream winding records.
2. Run `python3 -B test_review.py` to check signed factors, rejected cases, power limits, energy sums, and displayed values.
3. After an input changes, review the source first. Run `python3 -B review.py` to replace the calculation record. Update [the reader](index.html) and run both checks again.

Use [supplier.py](supplier.py) only to refresh the three public item pages. It makes no cart or checkout requests. Keep user measurements outside this module.

## Outputs
Read the [comparison](index.html). Use this module as a candidate screen only. The winding review owns the opening limit and shutdown evaluation.

## Human check
Compare the exact suffix on the part record with the maker's drawing. Confirm the two current pads and two separate sense pads. Check the actual payment and shipping terms before purchase.
