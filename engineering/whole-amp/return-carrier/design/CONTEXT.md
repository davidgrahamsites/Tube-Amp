# Carrier design source

The T05 designer owns the electrical contract, component drawings, functional sheets and placement intent.

## Inputs
Use [the carrier scope](../CONTEXT.md) and the current KiCad 10 libraries. Use the TI DAP drawing for the custom footprint. Use the manufacturer drawings to check actual parts before any hardware decision.

## Process
Define physical pins once in parts.py. Keep symbol graphics, sheet coordinates, package definition, copper placement and native output separate. Use the established Renegade drawing helper. Keep the membership check independent of sheet geometry. Stop if a saved native edit differs from the last recorded revision.

## Outputs
Write candidate files to a separate staging folder. Check them before updating [the current native files](../board/CONTEXT.md).

## Human check
Read the two op amp units and their power pins. Trace the local bypass path and both bootstraps before the chokes. Check the two grounded filter capacitors. Keep the floating load clear of the ground nets.
