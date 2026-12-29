# Power insulation trial

## Inputs

Start from [the checked diode spread](../spread/index.html) and [its thermal map](../spread/evidence/thermal-inputs.json). Preserve the [J1109 placement](../mating/index.html) and the active B1 project. This trial owns only Power and Control.

## Process

The layout owner checks all adjacent copper on the eight-layer Power board. Three trace groups change. Two exclusions affect only the In6.Cu ground fill. Keep all component positions, plated holes, clearances, face spreads and service space from the spread trial.

The [factory](factory/CONTEXT.md) reconstructs an isolated project. It uses KiCad to refill and check it. It calculates selected branch losses and one full ground return. The thermal owner uses the separate geometry and loss maps. Keep this layout isolated until that comparison and the physical checks are complete.

## Outputs

Read [the comparison](index.html). Inspect [the evidence map](evidence/CONTEXT.md) for the incremental patch, native checks, ground study and thermal inputs. Keep board copies in disposable build contexts only.

## Human check

Compare both In6.Cu windows against the actual In5.Cu conductors and C29.2. Review the remaining crossings outside the windows. Check the manufacturer’s finished dielectric layers and the mated assembly before accepting a layout. The active board remains unchanged.

