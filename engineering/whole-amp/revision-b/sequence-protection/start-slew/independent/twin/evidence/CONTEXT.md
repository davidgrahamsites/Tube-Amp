# Twin-shunt transient receipts

## Inputs

Read the case dictionaries in each JSON file with ../twin.py, ../seven.py and ../release.py.

## Process

Keep only scalar results and each netlist digest. Recreate the netlists with ../verify.py. Keep the lane index for the six-bleeder records. Use array positions starting at zero for the other files.

## Outputs

lane-0.json and lane-1.json hold 30 six-bleeder runs. seven.json holds 17 seven-bleeder runs. release.json extends the weakest start for each count. summary.json contains checksums, charge residuals, budgets and the decision inputs. Timing is in microseconds. Branch currents are absolute peaks. pulse_J is energy deposited in each 90.93 Ω resistor over the run. An open branch has no physical resistor dissipation. Ignore the tiny numerical residue.

## Human check

Check seven.json rows 4 and 14 at 2.4 µs phase. Confirm the late single-open faults at lane indices 6 and 7 and the continuing current at seven.json rows 15 and 16. Use the release.json gate voltages for the 4 ms check.
