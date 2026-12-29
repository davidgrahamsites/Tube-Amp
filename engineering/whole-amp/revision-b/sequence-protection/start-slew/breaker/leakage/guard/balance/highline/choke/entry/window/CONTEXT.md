# Charge timing selection

The startup designer compares two physical schedules with a fixed-time alternative. Keep the [800 ms control](../settle/CONTEXT.md) and earlier faults visible.

## Inputs
Use the B1 parallel bank, the 193D drawing values, both nominal line settings, the independent voltage detector and the CB-321 shunt limits. Keep the passive restart loads separate from the 14 s transistor model.

## Process
Run timing.py for the passive corner trials. Move the first command to 1.10 s. Retain the 6 ms travel allowance. Repeat the first two original contact tests at the proposed times. Compare actual voltages and currents with the original decisions. Do not treat the extra time as permission to exceed any threshold. Use one isolated ngspice process per solve.

## Outputs
Keep reduced results, hashes and counterexamples in evidence. Link the decision and checks to the [L1 review](../../index.html).

## Human check
Review a low-line cold start, a warm load with discharged capacitors, and a failed mute. Follow the decision order. A single earlier fault must keep all later switches open. Confirm physical implementation, fault behavior, heating and layout separately.
