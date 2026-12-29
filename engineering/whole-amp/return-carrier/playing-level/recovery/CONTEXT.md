# T05 switching recovery

The return circuit reviewer owns the common-flux model, the four recovered pulse cases and the full-circuit cross-checks.

## Inputs
Use [the frozen pulse attempts](../evidence/CONTEXT.md), [their generator](../switching.py), K board binding, B1 feedback values, the prior PA340 limits and the local model folder from [bench.py](../bench.py). Keep the original cases and both K and B1 boards intact.

## Process
Use the system Python with KiCad's ngspice 45.2 runtime. Run from this folder with assertions on. Keep OPENBLAS_NUM_THREADS, OMP_NUM_THREADS and VECLIB_MAXIMUM_THREADS at 1 per job.

- Run `/usr/bin/python3 -B check.py --check` to check the saved results and rejection tests. Use --rebind to rebuild the six command and receiving circuit identities.
- Run `/usr/bin/python3 -B diagnose.py --check` to replay the stopped input and the two diagnostic controls.
- Run `/usr/bin/python3 -B compare_ac.py --check` to compare both secondary references to the original four-winding circuit under load.
- Run `/usr/bin/python3 -B solve_k.py 783 10 --check 2` to repeat a full transient. Substitute the label, maximum step in ns and reference number in [the evidence list](evidence/CONTEXT.md). Each replay starts from the archived pulse generator, runs to 900 µs and may take several minutes. Use --save only when regenerating a reviewed record. Reject any early stop.
- Keep the original solver and its failed traces separate. Do not use a diagnostic circuit with a part omitted to select values.

## Outputs
Read [the switching comparison](index.html). The [evidence folder](evidence/CONTEXT.md) holds compact per-run records. fixture_k.py verifies the original inputs. transformer.py changes only the perfectly coupled windings. solve_k.py applies that model and extracts the final five cycles. compare_ac.py owns the loaded port comparisons. diagnose.py reproduces the historical problem. check.py owns acceptance.

## Human check
Compare the direction of the current sources against the dot convention. Follow the 376 kHz case from its actual pulse record to its minimum margin. Verify that C150 is present and the two protection devices remain in cutoff. Check the loaded winding, mute switches, installed capacitance and recovery before any release.
