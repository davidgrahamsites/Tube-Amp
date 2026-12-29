# T05-G supply transitions

## Inputs
The return study owns this first-order desk calculation. Read [the board intent](../intent_g.py), [the two-timer circuit](../../../revision-b/return-control/pin-table.html), [the supply comparison](../../../revision-b-layout/carrier-feed/evidence/active-feed.json) and [the earlier hold cases](../../../revision-b-layout/carrier-feed/evidence/reserve.json). Keep the original one-capacitor slew network and its stopped budget as the reference. Do not modify the board, earlier studies, inventory or catalog.

## Process
inputs.py reads the archived records. check_intent.py checks the present part and pad choices independently so a board edit cannot rewrite the reference. supply.py solves first-order positive rail starts. limits.py checks divider thresholds, current budgets and shutdown control. hold.py owns outage and recharge comparisons. led_cases.py checks the resistor options independently. alternatives.py checks VA resistor heat and E96 limits. mainland.py reads the six saved option listings. It contacts the public catalog only in explicit sample mode for a missing record. study.py writes and compares the local receipts. Use seconds, farads, amperes, volts and ohms internally except where names show a scaled unit.

## Outputs
Read [the comparison](index.html) and [the receipts](evidence/CONTEXT.md). Run python3 -B study.py --check and python3 -B -m unittest -v test_transitions. Run python3 -B check_intent.py separately to compare the live input and LED selections. Use python3 -B study.py --write only to refresh this module's calculated evidence. No operation, hardware release or supplier action follows from these results.

## Human check
Compare the largest dual-capacitor input current with the 100 µs sensitivity. Trace C30 directly to J2. Trace C33 and C34 through R35 to U5.7. Confirm the selected LED option in the actual schematic before applying the corresponding load. Keep the logic supply below 2 V, reverse recovery, hot leakage and repeated interruptions open for physical validation.
