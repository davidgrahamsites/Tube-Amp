# T06 residual fault

## Inputs

Use the [original transfer](../run_range.py), [full feed checks](../testfeed.py) and [loaded circuit](../../../../../program/CONTEXT.md). The T06 integration owner keeps all earlier tests intact.

## Process

Run an independent current-only trial in ngspice. Check the current signal during a known change of series resistance. Verify both the 300 V fault and healthy operation. Include the earlier faults and separate loss of the added path. Allow several minutes for the automated runs.

## Outputs

Use the engineering report and compact run evidence. Keep the supply design on hold until installation and measured operation are verified.

## Human check

Check the pre-fault current, input response, actual noise floor, interruption timing and device limits. Confirm that the added path never depends on a hidden simulator-only fault signal.

## Reproduce the study

Use Python 3.13, NumPy 2 and the parent ngspice library. Run the commands in this folder. Keep assertions enabled.

- Run python3 -B verify.py to rebuild the short-run inputs, compare the saved inputs and figures, check operating limits and verify source and evidence hashes. Read the [report](index.html) and [results](evidence/summary.json).
- Run python3 -B proportional.py main 0 4 for the first lane of the final regression. Repeat for lanes 1 through 3. Use four lanes for main, resist and range. Use one lane for edges, stress, jammed and timers. Run python3 -B enable.py for existing bypass failures. These runs compare against the stored simulations by default.
- Use pilot.py and cohort.py for the original pulse comparison. Use watch.py for the two-state check, timeout.py for missing transitions and extend.py for the second fixed threshold. Keep case numbers and adverse controls. The rs override sets the test network. Do not reuse it for a physical sink resistor.
- Use loaded.py for the initial load model and settled.py for starting conditions. Use linear.py and solve_dc.py for the conducting regulator branch, exact.py and mirror.py for equivalent floating ports. Use uniform.py for the final three lanes. The numerical search records unsuccessful attempts. Its timeouts depend on computer load. Run loadcheck.py to verify the retained inputs and checks independently of those timeouts.
- Run boot.py with the line voltage, choke resistance, method number and switch mode in each cold record. For example, use python3 -B boot.py 198 75 11 fine. Use the full 14 s interval. A 160 µs final burst only checks that short interval.
- Use balance_ceiling.py to repeat the ten steady high-line checks. Use burst_check.py with the trial, line voltage and mode from evidence/sensitivity.json. For example, run python3 -B burst_check.py cond 132 smooth. The negative controls can exit with a solver stop or invalid time axis. Preserve both the fault and final times. Do not treat an exception as a pass.
- Use proof.py and allowance.py for the continuity, timing, power and harmonic calculations. The supply team owns the [AC study](../../../../supervisor/duplex/ride/surge/index.html). The enclosure team owns [fit](../../../../supervisor/duplex/guard/fit/placement/index.html).

Use --save only for an intentional replacement. Recheck the prior comparison and signed task count. No hardware authority follows from a passing calculation.

## High-line follow-up
Use [the high-line module](highline/CONTEXT.md) for the corrected simulation and [the new results](highline/index.html) for the four delayed-pulse starts. Keep the prior records unchanged.
