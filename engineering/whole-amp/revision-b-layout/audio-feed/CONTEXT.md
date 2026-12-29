# Local 15 V feed to J1102

The layout owner manages the positive audio supply between U6 and J1102. Keep the series control model in [series-load](../series-load/CONTEXT.md).

## Inputs
Use the [direct Power project](../direct-return/CONTEXT.md), the measured copper model, and the eight shared input cases.

## Process
Widen only the three In2 tracks. Preserve the endpoints and diagonal length. Refill and check all native rules. Rebuild the local electrical and heat paths. Compare the 10 and 50 mΩ joint models at the same output loads.

## Outputs
Use [evidence](evidence/CONTEXT.md) for the board change and measured differences. Leave rejected trials out of the design set.

## Human check
Follow Q201 pin 3, the two closest vias, U6 pin 3 and J1102 pin 1. Inspect the ground layer and the common return separately. The joint calculation assumes full load and adds both output currents at the common pin.
