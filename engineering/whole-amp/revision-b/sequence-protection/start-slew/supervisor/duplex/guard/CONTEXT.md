# Reserve permission guard • FB-509 and FB-511

The T06 control reviewer owns this additional interlock model. Keep both previous control banks. Stop at the independent reserve switch input. A qualifying maintained loss must assert that input within 20 µs. Retain a 60 µs stress trial at the reserve switch. Actual current, ride-through and the board belong to other modules.

## Inputs

Use the 14-step sequence and counts in ../evidence/reset.json, stages in ../dual.py and comparison in ../reset_check.py. Use the original electrical limits in ../index.html and ../../index.html. Keep the original 4.75 V start limit and four-second qualification. The additional source limits and hardware references are in index.html. No product or supplier is selected.

## Process

front_end.py owns divider limits and analytical timing. pole_check.py uses the project ngspice adapter to cross-check the two poles and open lead. watchdog.py replays the saved logic, samples the link and injects adverse controls. witness.py compares the private midpoint against the additional 2.5 V reference. challenge.py checks the receiver-driven test pattern and independently clocked edge monitor. review.py checks and records both the original and revised results.

Run `python3 -B review.py` here using the project ngspice runtime. Review each changed result before replacing the single receipt with `python3 -B review.py --record`.

## Outputs

Read index.html and evidence/guard.json. A separate source for the local watches and held receiver is required by this model. The supply estimate provides no independent-power approval.

## Human check

Trace control/clear and mid_high/link in the failed controls. Verify the independent pickup before accepting any time credit. Check the extra 3 µs open-wire allowance and both clock failures. Check the common reference drift, dual clock loss and aligned reply controls. Confirm that a hidden original alarm receives no recovery credit.
