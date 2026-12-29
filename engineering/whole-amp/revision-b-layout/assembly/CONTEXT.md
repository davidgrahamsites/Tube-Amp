# Repeatable electric amplifier assembly

Ownership. Integration owns T09 cabinet interfaces and the trial. Luna owns the design journal. Use FB-544 through FB-554 in the [handoff](../../../../Renegade_Codex_Handoff.md). Keep the old wiring rejected. Preserve B1-T and the separate T05-K development carrier.

## Inputs
Use the [three electric boards](../teardrop-review/CONTEXT.md), [carrier](../../return-carrier/revision-k/board/CONTEXT.md), [contact schedule](../build-review/evidence/contacts.csv), [mechanical study](../../mechanical/compact/CONTEXT.md) and [rejected routing](../../mechanical/compact/loom/CONTEXT.md). Use the active Chinese sourcing decision. No change to the earth or isolation contract.

## Process
This is a multi-step design review. [Interfaces](interfaces/CONTEXT.md) maps each old cable once. [Panel](panel/CONTEXT.md) tests replacing separate control leads. [Geometry](geometry/CONTEXT.md) reads the native positions and builds missing bodies. [Drawings](drawings/CONTEXT.md) records component evidence. [Hardware](hardware/CONTEXT.md) creates the chassis and plug studies. [View](view/CONTEXT.md) presents the 3D mockups. [Production](production/CONTEXT.md) compares temporary exports. [Reader](reader/CONTEXT.md) builds the reports. Separate the signed reference, board artwork, mechanical proposals and new electrical allocations. Preserve the original failure cases and hardware holds.

## Outputs
Read the [review](index.html), [3D mockups](view/index.html), [evidence](evidence/CONTEXT.md) and [package models](packages/CONTEXT.md). Use the [four-board gallery](view/gallery.html), [harness](harness.html), [part lookup](packages.html), [fit review](fit.html), [part reconciliation](coverage.html) and [artwork checks](print.html). Treat earlier Main and Power layouts as alternatives. T05 development hardware stays separate. Electrical sign-off, tooling dimensions, sourcing, full routing and prototype measurements are separate stages.

## Human check
Select RV7. Follow the grounded wiper and its clockwise terminal. Find J1101 and J1102 on Power. Confirm that a misconnection is blocked before accepting any new harness. Check the lead drawing and body for each exact component. Never cut, fabricate or energize a design from this study.

## Validation order
Refresh the selected geometry and viewer export first. Use geometry/validate.py with Python 3 and KiCad CLI 10.0.6. Reconcile the parts and rerun the interface checks. Check the production receipts. Rebuild the offline reader. Check the browser receipts and then reader/links.py. Use --save when an intended change requires a new receipt. Review T09 against the full assembly before signing off.
