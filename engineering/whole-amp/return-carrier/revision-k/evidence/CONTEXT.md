# T05-K inspection results

The native verifier owns this evidence set.

## Inputs

Read [the board procedure](../CONTEXT.md) and the dated [10 Ω](921420.json) and [267 Ω](921603.json) mainland item records.

## Process

Compare all native files with the limited edits allowed by plan_k.py. Reopen a temporary copy and check all rule severities. Compare the XML netlist and all six copper, mask and paste plots. Retain the original G reference for the historical route list in geometry.json.

## Outputs

Use [delta.json](delta.json) for K against H. Use [seal.json](seal.json) to verify the native project, test results, local scripts and sources. The copper.js file drives the interactive reader.

## Human check

Confirm only R219 and R220 change in the parts list. Check C148 against the solder study before any fabrication decision.
