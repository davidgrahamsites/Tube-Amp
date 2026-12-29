# T05-F input transfer study

The return designer owns this separate KiCad project. Preserve the owner's hardware and the T05-E study.

## Inputs
Read [the E circuit](../revision-e/evidence/intent.json), [the transition study](../../revision-b/transition-fix/index.html) and [the Panasonic land guidance](https://industrial.panasonic.com/cdbs/www-data/pdf/RDM0000/DMM0000COL17.pdf#page=1).

## Process
Retain R17. Insert a separate normally open contact at the top of R1. Put 499 Ω in series with each left bridge input. Verify the entire netlist, contact orientation, copper, mask and paste. Keep sudden loss and muted input bias open.

## Outputs
Separate [the native project](board/CONTEXT.md) from [its checks](evidence/CONTEXT.md). Keep trial output in carrier-f outside this project until all layout and drawing checks pass.

## Human check
Trace J7 from the supply to R1. Confirm that R2 still discharges C2 with J7 open. Follow C10 and C11 through R18 and R19 to U2 pins 10 and 11. Keep all three contacts external. Withhold order, fabrication, connection and power.
