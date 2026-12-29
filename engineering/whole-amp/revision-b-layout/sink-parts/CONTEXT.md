# Heat sink part study

The thermal reviewer owns this separate screening study. The board integrator owns any design change. Budget one desk session.

## Inputs

Use [China sourcing](../../../../brain/records/DEC-023-china-sourcing.md), the [one-unit worksheet](../../revision-b/china.html), the [tray fit](../fit.html#sinks), the [shielded heat study](../cooling/step35.html#sinks), and the [catalog and trial inputs](parts.json). Keep drawings, boards and supplier records read-only.

## Process

Check actual 75 mm profile curves first. Compare against both cooling targets. Keep the existing tab assignment and four contact allowances. Evaluate a rear heat path separately. Use the tray envelope only as a drawing constraint.

Read the saved conditions with `baseline.py`. Measure the two 75 mm graph points with `fischer_curves.py`. Test alternative plate envelopes and the uniform-wall limit with `tray.py`. Solve the separate folded-sheet trial with `shell_model.py`. Run `calculate.py` to compare the cases. Use `views.py` for drawings and reader data. Keep `index.html`, `parts.css` and `plate.js` separate from generated evidence.

For the passive fin option, read [the tip assumptions](tip-trial.json) and the corrected plate result first. Use `tip_geometry.py` for strip contacts, `shell_model.py` for local wall spreading, `hybrid.py` for heat division and `passive.py` for thresholds. Use `test_passive.py` to check the split independently.

Run the following checks from this folder. Use the engineering host’s existing Python, NumPy, SciPy and LoopViz environment. No circuit, CAD or full board solve runs here.

```sh
cache="$HOME/Library/Caches/RenegadeEngineering/current"
python_bin="$cache/thermal313/bin/python3"
export PYTHONPATH="$cache/loopviz/src" MPLCONFIGDIR="$cache/matplotlib"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
export RENEGADE_READER_DEPS="$HOME/.codex/skills/playwright-skill/package.json"
export RENEGADE_CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
"$python_bin" calculate.py
"$python_bin" views.py
"$python_bin" passive.py
"$python_bin" -m unittest -v test_parts test_passive
node reader_check.cjs
```

Run `calculate.py --save`, `views.py --save` and `passive.py --save` in that order only when replacing the study evidence. Recheck both authored tables if an input changes. Run the scoped ICM check from the project root.

## Outputs

Read the [decision](index.html) with [the calculation record](evidence/result.json). Keep the existing plate locations. Neither 75 mm part meets the target by its catalog curve. The [passive correction](passive.html) and [fin trial](evidence/passive.json) show the required wall contact and independent fin cooling. Both tray options require unverified cooling, mounting and insulation. Hold part selection, assembly, procurement and power.

## Human check

Find 75 mm on Fischer catalog pages A57 and A49. Confirm the right profile carries U4. Trace U7 tab isolation to its metal support. Check row 102 against the saved 132 V, +35 mA case. Add the two tray and two air powers at half retained cooling. Confirm their total is 10.086 W.
