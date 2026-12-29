# Capacitor seal review

## Inputs

Use the [B1 board](../cad/power/PowerControl_B.kicad_pcb), the [Power review](../power-review/power/PowerControl_B.kicad_pcb) and the [capacitor selection](../can-parts/index.html). Keep all three unchanged.

## Process

The Power layout reviewer compares copper and mask openings under the two maximum case circles. Keep the exposed terminals separate from buried supply traces, return foil and other nets. Use the [factory](factory/CONTEXT.md).

## Outputs

Read [the seal report](index.html) and [the evidence map](evidence/CONTEXT.md). This module owns no board, order, thermal solution or release.

## Human check

Match the capacitor orientation, hole spacing, seal, sleeve and slot to an actual part. Check the maker’s position on buried copper. Review vent space and finished insulation separately.
