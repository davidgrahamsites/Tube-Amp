# One electric prototype on the fitted B1 review boards

Integration owns the cross-board checks for FB-469. Keep the wider supply feed, alternative reservoir layouts and the T05-K development board separate. Effort is a multi-board desk review.

## Inputs
Read the [current task queue](../../../../plans/renegade-working-prototype/tasks.md), [fitted projects](../mated-review/CONTEXT.md), [assembly receipt](../installed-heat/evidence/revised.json), B1 parts lists, harness ledger and tray studies. The signed drawing set fixes the three inputs.

## Process
Use disposable KiCad copies. Compare electrical checks, connection identity and drill coordinates. Reconcile the selected parts and connector ends. Check tool and panel access in the local tray frame. Use the existing power-off inspection and commissioning checks on their original configuration. Keep their missing physical results blank.

## Outputs
Save per-board results, a contact and sourcing comparison and a [review](index.html) for the prototype team. Keep source drawings intact. Do not create supplier packages.

## Human check
Find one mounting hole and one connector on each saved board. Compare the installed tool path, body and wire space with the trial. Check all unverified dimensions, fine metalwork, actual parts and costs before any release.

## Repeat the checks

Run from this directory. Use Python 3.13.2 and NumPy 2.4.4 for the commissioning fixtures. Their raw synthetic sample files depend on the numerical environment. Use the existing thermal interpreter and LoopViz modules for profiles and access. Set KPY to the KiCad bundled Python executable. Set TPY to the thermal Python executable. Use KiCad 10.0.6.

1. Run `python3 -B review.py --check` to check the 109 input files, mounting sheets and blank records.
2. Run `python3 -B review.py --replay` for the scratch KiCad, geometry, electrical, inventory, access, rejection and offline record checks. The temporary projects and drill files are removed at exit. Keep the signed controls intact.
3. Run check_reader.cjs with RENEGADE_READER_DEPS and RENEGADE_CHROME set for the offline headless desktop check.
4. Keep the saved public observations with this run. china.py reads only the catalog addresses in the working list when explicitly refreshed. inventory.py counts earlier pack estimates only when the part, price and pack count still match. Use a separate copy of the blank inspection sheet for physical records. Keep all actual readings separate.

Use profiles.py for the coordinate register and templates.py for the native PowerPoint pages. The two tiles use the same board origin, a 100 mm overlap and two common crosses. The pages omit internal cutouts. Use the board data for those shapes.

## Evidence boundaries

Use separate.py to match K against its seal and keep it outside the B1 receipt. Use reader_data.py for the local HTML view. The seven negative controls in test_review.py must reject a changed voltage pin, an old resistor value, duplicate spring load, wrong plating, rotated slot, narrow trace and missing series connection.

For a cost update, check all stock and pack observations together. Keep the original public response summaries. Distinguish a historical quantity-matched estimate, the subset with enough recorded stock, and a delivered quote. Do not assume displayed prices apply at the needed volume.
