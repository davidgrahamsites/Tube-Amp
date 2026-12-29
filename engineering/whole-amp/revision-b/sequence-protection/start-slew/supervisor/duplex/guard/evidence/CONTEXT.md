# FB-509 and FB-511 interlock receipt

## Inputs

Use the ten original inputs, fourteen stages, sequence and independent guard checks one level up.

## Process

Rebuild guard.json with ../review.py. Preserve comparator and wire bounds, phase counts, negative controls, input-current assumptions and source hashes. Hash paths start at duplex/.

## Outputs

logic.prior_failures lists the original 50 shared overrides. logic.required holds the complete expected sequence after settling. watch gives maximum delays from stopping pulses, in microseconds. pickups contains input and timing assumptions. analog_check holds the two numerical checks. Read upgrade for the revised command and power estimates. The 45 mA allowance replaces the earlier 35 mA guard estimate. The model does not record bench data.

## Human check

Inspect the continued and frozen link rows. Null means no detected loss. Check the reference drift counterexample. Confirm the receipt reports exactly 140 shared overrides and 280 single overrides before quoting a coverage count.
