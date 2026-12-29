# Trial evidence

## Inputs

The [factory contract](../factory/CONTEXT.md) owns the rebuild. The trial draws from the active [Power and Control geometry](../../evidence/power-geometry.json), the [frozen layout](../factory/layout.json), [service dimensions](../factory/dimensions.json) and native project files. The [trial report](../index.html) explains the application limits.

## Process

The connector owner retains the latest records for this single candidate. The integration owner reads these as a separate Power and Control input set. Keep the original B1 records read-only. Read each hash before combining geometry, power and thermal evidence.

## Outputs

- [j1109.patch](j1109.patch) is a three-file change against B1 before zone refill. Apply only inside the disposable project. [checks.json](checks.json) records the input hashes, byte-for-byte replay, refilled identity, ERC, DRC, parity and native audit.
- [sweep.json](sweep.json), [withdrawal.svg](withdrawal.svg), [neighbors.svg](neighbors.svg) and [bend.svg](bend.svg) cover plan geometry and example wire clearances. [copper.json](copper.json) compares two grid sizes and two clipped ground windows. These are model results.
- [routes.svg](routes.svg) and [trace-projections.json](trace-projections.json) locate the two adjacent overlaps. [crossing-stress.json](crossing-stress.json) records separate warm, cold and fault voltages. [alternative.json](alternative.json) describes a separate geometric option outside the patch.
- [thermal-inputs.json](thermal-inputs.json) lists all input identities, changed nets and output hashes. [power-geometry.json](power-geometry.json) holds all 212 positions. [branch-changes.json](branch-changes.json) includes every assigned endpoint on the eight rerouted supply and bias nets. The ground and +5 V maps use separate solves.
- [power-foil.json](power-foil.json) carries the single-path tile lists. Read the full ground tiles from [power-plane.json](power-plane.json). The foil file contains only the ground summary. Use the full plane for transfer.
- [power-ports.json](power-ports.json) and [power-ports.npz](power-ports.npz) supply signed multi-terminal coefficients. [power-enable.json](power-enable.json) and [power-enable.npz](power-enable.npz) preserve the independently verified CTRL_RAW input and shutdown terminals. Use the original [thermal transfer](../../heat/transfer.py) with the isolated trial geometry, hash and power records.

## Human check

Verify the recorded board hash against a fresh replay. Inspect the red winding pair and the two nearby plugs in the complete stack. Check the actual diode lead length, shell offset, cable restraint, connector retention and thermal results before accepting the design. No bench result or fabrication approval is recorded here.

