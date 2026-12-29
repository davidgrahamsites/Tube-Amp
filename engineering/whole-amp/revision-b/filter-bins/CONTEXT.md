# Fixed 10 µH return filter

Owner: T05 signal review. This module reports existing solved cases. The signal owner maintains the circuit and waveform adapters. The PCB owner controls R909 and RV901 on the board.

## Inputs
Use [bin_snapshot.py](../signal/bin_snapshot.py), [the nine timing choices](../signal/winding_bins.py), [the saved voltage limits](../../simulation/return-filter-parts.json), [the four choke comparisons](../evidence/choke-check.json) and [the loss report](../filter-loss.html). The private model directory must already contain t05-temp and t05-bridge. Missing records stop the check.

## Process
From the project root run the following commands. Use the same Python environment as the solved cases.

```sh
C=/Users/appleadmin/Library/Caches/RenegadeEngineering/current
R=engineering/whole-amp/revision-b
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
"$C/thermal313/bin/python3" -B "$R/signal/bin_snapshot.py" "$C/model" screen fine audio
"$C/thermal313/bin/python3" -B "$R/filter-bins/replay.py" "$C/model" --check
```

Use [replay.py](replay.py) without --check to replace only the three derived records in this folder. It reads the saved records and rebuilds circuit text in memory. It cannot run missing cases. [metrics.py](metrics.py) checks trim, margins, heat and overlap. Keep changed choke resistance separate from the original 72 results.

## Outputs
Read the [review](index.html). Trace each [fixed case](cases.csv), [20 kHz resistance check](chokes.csv) and [summary with input hashes](evidence.json). Update the authored report after a reviewed input change. This module changes no design or purchase.

## Human check
Compare both 1,000 pF and 0.7 Ω reference rows against the four entries in the earlier loss report. Check the 0 pF and 0.6 Ω minimum across the three choke assumptions. Distinguish an individual endpoint from a winding choice. Keep the 6.5 µH trial, switching analysis and owner's loose transformer separate.

## Separate 6.5 µH review
Use [the 20 kHz comparison](../choke-fit.html) for the alternate choke. The [summary factory](fine.py) reads the two rejected pilot endpoints, the [18 first cases](../evidence/choke-screen.json) and the corresponding 18 fine cases from the original t05-leg directory. Missing files stop the check. It reads no lower-frequency cases or device connections.

Use the environment above. Run `"$C/thermal313/bin/python3" -B "$R/filter-bins/fine.py" "$C/model" --check` from the project root. Omit --check only to refresh [fine.json](fine.json). Review the HTML after a source change. Keep the [10 µH voltage result](index.html) separate because the original trim and resistance assumptions differ.

Check the 1,000 pF and 0.7 Ω pair by hand. The lower endpoint sets the largest 15 V demand. The upper endpoint sets the smallest voltage margin. Compare both with the rejected 1,196 pF and 781 pF pilot. No part is assigned to the physical transformer.

## Select the audio cases

Run audio.py with --check. Match the [54 selections](../choke-fit.html#audio) to their source file. Count 12 related current comparisons per selection. Keep the supply voltage used for the current calculation separate from the fixed bridge waveform.
