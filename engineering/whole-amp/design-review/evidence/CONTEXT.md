# FB-345 review evidence

Owner is whole-amp integration. This folder holds one set of review results. The [review](../index.html) presents the findings.

## Inputs

Use the [procedure and source list](../tools/CONTEXT.md). Keep original test records in their owning modules.

## Process

Match each circuit revision, operating state, tolerance and signal reference before combining results. Regenerate a receipt with its own factory. Keep mounting dimensions, supplier statements, simulations and physical results distinct.

## Outputs

| Evidence | Scope |
|---|---|
| [Native files](native.json) and [interfaces](interfaces.json) | KiCad reports, sheet counts, connector conflicts and temporary earth-bond test |
| [Copper](loops.json) | Real draft routes and assumed DC transfer resistance. See [Main](main.svg), [supply](supply.svg), [pickup](pickup.svg) and [relay](relay.svg). |
| [Parts](parts.json), [panel](panel.json), [fit](fit.json) and [access](access.svg) | Current site counts, control schedule, transformer projections and tool clearance |
| [Mains](mains.json) and [systems](systems.json) | Selector faults, line coverage, older supply, spring and control checks |
| [Amplifier](amplifier.json) | Channel, output and feedback records. Signal tests and replay results. |
| [Return](return.json) | R909 calibration and filter endpoint calculation |
| [Polarity](polarity.json) and [loading](loading.json) | Six reversal comparisons and ten load sweeps |
| [Transient controls](transients.json), [combined limits](limits.json) and [margin](margin.json) | 28 new runs including step refinements. See the [stress chart](margin.svg). |
| [20 Hz](low-tone.json) | Two new runs at different maximum time steps |
| [Verification](verified.json) | Report, links, input hashes and scope of checks |

## Human check

Compare the graph with the correct row and voltage reference. Inspect every open connection. Check whether the physical evidence exists before accepting an installed result. None of these review receipts is a powered bench record.
