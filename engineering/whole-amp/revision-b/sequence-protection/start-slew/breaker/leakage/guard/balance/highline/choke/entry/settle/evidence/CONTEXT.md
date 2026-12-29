# Delayed charge evidence

## Inputs
Use the [delayed initial charge study](../CONTEXT.md).

## Process
Save one summary per case. Store its circuit digest. Retain failed controls as distinct tests.

## Outputs
Use loss for off times, front for independent tolerances and faults, start for passive loads, contacts for the full sequence of three closures and full for the 14 s model.

## Human check
Confirm that an early rejection cannot be undone by later simulated contacts. Check the hottest fault separately from the successful startup reports.
