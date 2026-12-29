# P1 trial footprints

## Ownership and inputs
The assembly study owns this local KiCad library. Use the selected maker drawings and the pin list in [the panel module](../../panel/CONTEXT.md).

## Process
Regenerate from the panel definition. Keep the trial connector independent from a stock part with all contacts loaded.

## Outputs
Use the potentiometer, selective socket, mating edge and 1.35 mm TO-220 hole pattern. The design remains on hold.

## Human check
Compare RV7 with RV1 from the shaft side. Find the seven absent positions on J901. Reject the stock contact pattern.

The TO-220 pattern derives from KiCad Package_TO_SOT_THT, TO-220-3_Vertical. The local copy changes the name, description and three holes. The KiCad library uses the CC BY-SA 4.0 license with the library exception. Check this pattern with ../PowerControl_P1.kicad_pcb.

J902 derives from the KiCad 10 Connector_JST library, JST_PH_S3B-PH-K_1x03_P2.00mm_Horizontal. The local version changes three pad widths and the white outline. The library uses CC BY-SA 4.0 with the KiCad library exception. See [the KiCad library license](https://www.kicad.org/libraries/license/) and [the local factory](../../panel/j902.py). Keep the local namespace and stock model link.
