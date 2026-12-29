# Circuit limits before board work

Owner: Circuit review

## Inputs
Use the three released-for-study pin maps, the old rule floors, and electrical results in ../evidence/.

## Process
Map each pin, pair and return to its insulation and load screen. Check component data only. Leave board work on hold.

## Outputs
Publish the design screens under ../evidence/. Keep the report in ../rules.html.

## Human check
Identify one branch, its actual return, and the lowest rated connection. Compare the installed insulation and heat with the actual job specification.

## Rebuild the review

Run the following from this folder. Use Python 3 with sexpdata and access to the same KiCad 10 component libraries. The adapters read component files and earlier rule text. Do not export, change or inspect placement in a PCB.

1. Run `python3 -B audit.py`. Verify the hierarchy and package hashes. Stop for a net without a duty, changed dimensions or an unmatched open pin. Save the assumptions in `../evidence/insulation.json` and in-part gaps in `../evidence/package-gaps.csv`.
2. Run `python3 -B conductor.py`. Read the five stated preliminary playing runs and supply screens. Rebuild `../evidence/conductor.json` and `../evidence/conductor-ledger.csv`.
3. Run `python3 -B check.py`. Repeat the counts, limits, arithmetic and negative controls. Read [insulation](../rules.html) and [current](../copper.html). Confirm source revisions before changing a trial selection.

Use paths.py and spacing.py for node and pair decisions. Use geometry.py for library input. Use loading.py for numerical input and duty.py for branch allowances. Use metal.py for the resistive model and tap.py for the separate external damping load. Keep the 20 µm plating minimum open until the process is confirmed. Keep C151 with R151 on a separate support. Do not import either part into a board automatically.

Review six separate `BLEED_` nets. Confirm both ends of each string. Check all eight failed-body gaps separately from the ten package pairs over the voltage table. Use [the limits](../bleed.html#limits).
