# Repeated winding indications

This folder owns a retrospective comparison for a held block of current indications. The [existing opening latch](../commission/inhibit.py) remains authoritative for a recorded sequence. This check can add a reason to withhold a repeat. It cannot clear a previous block, authorize a start or select an operating interval.

## Inputs

Use all seven opening-room and opening-train pairs and the associated shunt-phase receipts in [evidence](../evidence/CONTEXT.md). Keep the 132 V x86_64 comparison in the model cache separate from the ARM64 study. Read the [original winding rules](../repeat-check.html) and [saved record format](../winding.html). Preserve the forward and inverse current calculations.

## Process

Run these checks from this folder. Use the local project interpreter. Use one math thread.

```sh
C=/Users/appleadmin/Library/Caches/RenegadeEngineering/current
P="$C/thermal313/bin/python3"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
nice -n 18 "$P" -B study.py "$C/model"
nice -n 18 "$P" -B test_guard.py
nice -n 18 "$P" -B test_page.py
```

Add `--traces` to verify the eight waveform digests. Use `study.py "$C/model" --save` only to replace the calculated local evidence after reviewing any source change. No circuit solves or hardware actions belong here.

For a saved file, import `saved` here. Call `saved.review(csv_path, meta_path, markers_path, retained=prior_latch, period_samples=known_interval)` with three Path objects. The last two inputs must be known independently. The interval is a count of 32,000 Hz samples. Missing context retains a hold. Never infer operation from the absence of a new hold.

## Outputs

Read [the report](../repeat-limit.html) and [the results](results.json). [guard.py](guard.py) compares the current state and the carried history. [saved.py](saved.py) checks an offline file against the original latch. [analytic.py](analytic.py) checks the model moments. [study.py](study.py) joins the seven model pairs. [plot.js](plot.js) draws the chosen row from the offline HTML table. [test_guard.py](test_guard.py) challenges the rule without a device. [test_page.py](test_page.py) checks the displayed values and plot data against the results.

## Human check

Inspect the 220 V, 800 ms calibrated example. The first two openings remain below 264 mA. The third exceeds it. Check the signed 220 V archive difference at 4,000 ms before rounding. Keep restart blocked.
