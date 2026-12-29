# Power insulation evidence

## Inputs

Use the [clearance factory](../factory/CONTEXT.md) with the [checked spread geometry](../../spread/evidence/checks.json). No full project copy belongs here.

## Process

Reconstruct the source and trial in private contexts. Match native hashes first. Keep the geometry comparison, current solutions and thermal transfer tied to those same two hashes.

## Outputs

| Record | Check |
|---|---|
| [Inventory](inventory.json) and [other routes](alternatives.json) | All prior adjacent projections and local B_RECT alternatives |
| [Incremental patch](clearance.patch), [native checks](checks.json), [geometry](power-geometry.json) | Changes after the spread patch and before refill. Preserve all parts and the outline. |
| [Inspection](inspection.json) and [diagram](windows.svg) | Post-refill gaps, all adjacent pairs, two exclusions, lost ground area and pad neighborhoods |
| [Coupling](coupling.json) | Both projection directions. Read the nominal face gaps and the dielectric-only sensitivity separately. |
| [Branch checks](local-losses.json) and [local bases](local-ports.npz) | Three supply nets and the two regenerated signed maps |
| [Ground run](ground-run.json), [full ground map](power-plane.json), [return comparison](return.json) | Resource use, convergence, branch polarity and local ground losses |
| [Ground neck](ground-neck.json) and [loss map](ground-loss.svg) | The return strip and the 2 mm bin with the largest added foil loss |
| [Transfer manifest](thermal-inputs.json), [thermal paths](power-foil.json), [branch changes](branch-changes.json) | Source and trial identities, 119 paths and nine changed branch groups |
| [Ports](power-ports.json) and [coefficients](power-ports.npz) | 18 signed port sets in the original terminal order |
| [Control](power-enable.json) and [control coefficients](power-enable.npz) | Unchanged CTRL_RAW map with the checked board identity |

## Human check

Open the [reader](../index.html). Compare the D4.1 and D6.1 branch widths with the ground cut in the diagram. Check the capacitors, J1107.1 and the remaining thin dielectric crossings against the original layers. Confirm every transferred hash before interpreting heat maps.

