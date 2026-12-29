# T05-G native KiCad project

The return board designer owns the G development drawing.

## Inputs
Use the [checked placement and routing plan](../evidence/fine.json). See [the design contract](../CONTEXT.md).

## Process
Keep the local symbol and footprint libraries with all 20 sheets. Review both faces of the 108 mm × 64 mm board. Preserve the [study seal](../evidence/seal.json). Use a temporary folder for plot checks.

## Outputs
Open [T05_Return](T05_Return.kicad_pro) in KiCad 10. The saved copper is a held design. No purchase, fabrication or connection is authorized.

## Human check
Follow the two J3 tracks back through L1 and L2. Neither J3 pin is ground. Verify the underside parts and the U5 corner lands in the assembly drawing before relying on fit.
