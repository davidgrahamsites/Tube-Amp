# Improve return margin on the K test circuit

The circuit reviewer owns FB-487. This study compares T05-K with the B1 return circuit under two loads. It uses no instruments.

## Inputs
Use the 1,198 and 780 pF bank totals from [the earlier replay](../recovery/evidence/summary.json), its fitted windings and its accepted level limits. Keep the loose Mable test fixture, field simulations and assembled values separate.

## Process
Scan both capacitor banks. Fit once at 1 kHz before drift. Check the voltage window in the averaged and switched models. Run two carrier endpoints at two step sizes and compare the five final audio cycles. Allow several minutes per transient.

## Outputs
Keep compact evidence records here. The study can update effective tuning targets. Leave C6 and C9 open for final fitting.

## Human check
Compare both ends of the voltage window with the 780 pF control. Verify the installed response and both switching times before accepting the circuit.

## Replay the December 27 comparison

Use /usr/bin/python3 -B on this Mac. Use the parent KiCad ngspice environment. Set OPENBLAS_NUM_THREADS, OMP_NUM_THREADS and VECLIB_MAXIMUM_THREADS to 1. Run each simulation in a fresh process. Checks use assertions. Keep all accepted records in evidence. Use --save only to replace a reviewed result.

1. Run travel.py --check. It reads the Main board, options.csv and the prior cold range. It separates the extra 5% from the lower-ratio sensitivity.
2. Run validate.py tone joint --check and validate.py avg joint --check. Repeat both with pulse. The joint test uses 779.4 pF. The pulse test uses 778.35 pF. The prior total is 780 pF. Keep the first bank at 1,198 pF.
3. Run fit.py joint heavier 10 --check. Repeat at 5 ns and with lighter. For pulse, repeat both loads at 10 ns. The command voltage and the loaded circuit follow the earlier recovery model.
4. Run gain.py limited heavier 10 --check. Repeat at 5 ns and with lighter. Run gain.py limited avg 0 --check and gain.py limited tone 0 --check. Repeat the two 10 ns runs, averaged check and tone check with span. Limited uses 6.19 kΩ. Span uses 6.04 kΩ.
5. Run grade.py avg --check and grade.py switch --check to compare the legacy 25 ppm/°C gain resistors at 5.76 kΩ.
6. Run soak.py prior lighter 300 720 --check. Repeat with joint, limited and moved. Moved is the 6.80 kΩ travel rejection. This is an averaged upper-end check. Allow a long run for each.
7. Run compare_margin.py --check. This rebuilds the fitted signal circuits, checks the control records and reads the stored time results. Run plot_hold.py --check after the comparison. Check the separate [winding branch](winding/CONTEXT.md) for the lower ratio.

## Decision
Read [the comparison](index.html). Use the [model options](options.csv) only after checking the winding, fitted gain range, board lands and part ratings. Keep all order quantities at zero.
