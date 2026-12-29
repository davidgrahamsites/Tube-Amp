# Signal checks for the electric Renegade

Owner: whole-amp simulation. Apply FB-344 lessons 4–6 to saved traces, small-signal models and bench records. Use the [HTML guide](index.html) for the builder. Keep this run outside the S01–S06 release evidence.

## Inputs
Use [SRC-015](../../../../sources/scher-six/manifest.json), the [simulation contract](../../../../simulation/requirements.md), CB-511 mable-1khz.wav, the four historical SPEAKER traces and netlists listed in transient-results.json and the saved CB-496 one-stage-filter-bench.json. These files live one level up. The loose transformer has its own [reading sheet](../../../component-selection/current-build/1608a-bench-parts.html#mable-readings).

## Process
Run from the project root with Python 3.11 or later and NumPy. The saved record gives the tested versions.

```sh
python3 -B engineering/whole-amp/simulation/signal-checks/tools/test_signals.py
python3 -B engineering/whole-amp/simulation/signal-checks/tools/run_checks.py
```

Use the [tool contract](tools/CONTEXT.md) for calibrated CSV input. Keep native time for energy and event timing. Use only uniform, coherent samples for the rectangular spectrum. Test limits below apply to software consistency, never to a physical device.

- Rebuild every 16-bit source sample. Allow less than one digital count in the 1 kHz fundamental RMS check.
- Reproduce each saved power within 1 nW on the original interval. Check a separate 30–40 ms window. Require less than 0.05% power error against the original time integration. On doubling the analysis rate, require less than 0.01% change in fundamental and 0.002 percentage points in H2–H10.
- Resolve the two synthetic tones at each rate. After prefiltering, require a 3 kHz spur below −80 dBc and carrier peak error under 0.0001. Keep the unfiltered and Nyquist counterexamples.
- At the finest grid, require the hold-corrected ideal follower to agree with its direct transfer within 0.001 dB and 0.01°. Check the last grid change against 0.002 dB and 0.01°. Allow 0.05 dB and 0.25° against the saved nonideal TI model at the three named tones. Keep coarser errors. Check the pulse replay within 10⁻¹¹ V and its final 10 ms below 10⁻⁸ V.
- Require signed synthetic echo agreement within 10⁻¹² in test units. Confirm the deliberately clipped example leaves more than 0.01 RMS error.

## Outputs
[Current run](results/CONTEXT.md) owns the raw arrays, hashes, graph and numerical results. The planner uses record-math.js for arithmetic and planner.js for the local form. It has no device or file access. Keep physical records outside the generated results.

## Human check
Open [the planner](index.html#plan) offline. Select 15 kHz at 48k. Confirm that H3 appears at 3 kHz. Select 96k. Confirm that H3 appears at 45 kHz. Compare the Mable test conditions with the one-probe guide before using any reading. For an updated circuit, recheck the component values and model boundary first.
