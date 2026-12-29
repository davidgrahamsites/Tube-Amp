# Terminal currents on the fitted boards

The circuit analysis owner resolves current sharing at component pins. The installed heat solver owns the baseline. Keep this comparison separate.

## Inputs
Use the [warm circuit profiles](../heat/profiles.py), the signed host circuits and [board selection](../installed-view/display_set.py). Keep electrical loading, physical placement and the local copper model distinct.

## Process
Preserve current signs and the time stamps on each saved window. Match the root mean square current to the original load record. Report only pin groups with a supported circuit mapping. Use the LoopViz multiport solution at 80 °C to keep cross terms between branches.

## Outputs
Store reproducible receipts in [evidence](evidence/CONTEXT.md). Keep voltage and current arrays and working files outside the project. Exclude vendor models from exports.

## Human check
Check the direction of each pin on the Clean and Drive schematics. Follow the split between R21 and R146. Verify the sum at the jack. Inspect the residual before accepting any contact with an inferred current.

## Reproduce the arithmetic
Run `signed_paths.py MODEL waves-220-128 --check` with the project solver environment. Use `drive-132-64` for the 132 V Drive result. Add `--arm64` to the Clean command for the rejected comparison. Run `current_bounds.py MODEL --check` for the 24 previously saved load assignments. MODEL is the private model folder. These commands read existing data. Do not use moments.py to start a new replay for these checks.

## Decision
Read [Main board terminal currents](index.html). Use [the physical contact table](v3_contacts.py) for nominal sharing. Keep the J1003.4 result marked as inferred. Keep the residual at DR_HALF visible. Do not add the reported copper power to the installed heat map.
