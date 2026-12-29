# T06 leakage evidence

The T06 supply reviewer owns these computed records.

## Inputs

Use the [parent circuit and fixtures](../CONTEXT.md). Run commands in the parent folder. Use Python 3.13 and the local ngspice shared library.

## Process

Run `python3 -B check501.py` for the routine check. Run `python3 -B replay_checked.py final 0` and repeat for lane 1 to repeat the final cases. Use `replay` in place of `final` for the earlier comparison. Run [verify_start.py](../verify_start.py) to repeat all cases that needed a solver retry. Check the gate drive and all three high-voltage nodes before the fault. Rebuild a changed group with --save only after reviewing the affected inputs. A single full set takes several minutes. Use low priority. Each command overwrites its named results.

## Outputs

Read [summary.json](summary.json) for calculated limits and the source hashes. The pilot, matrix, slow and low files are controls. The replay and final file pairs each store alternate rows in their original order. The start files name the mains voltage, winding resistance and comparison set. Set 1 uses the earlier gate drive. Set 2 uses the revised drive.

## Human check

For archived case 1 in the first row of final-1, check the applied fault against the archived index before comparing the sign and magnitude of current. Check the rejected common failures and failed leakage tests. These are simulated waveforms. Do not use them as test certificates.
