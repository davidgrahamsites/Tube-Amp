# L1 drawing limits

T06 integration owns this secondary startup study. Keep the reference cases in [highline](../CONTEXT.md) unchanged.

## Inputs
Use the [Hammond 193D drawing](https://www.hammfg.com/files/parts/pdf/193D.pdf) for the 8 H and 77.05 Ω tolerances at the stated test points. Compare the [catalog](https://www.hammfg.com/part/193D) at 75 Ω separately. Read the [compact layout](../../../../../../../../../mechanical/compact/CONTEXT.md) before transferring any mechanical assumption.

## Process
Use one independent ngspice process per circuit. Keep the four original line settings, delayed diagnostic, load and numerical limits. Check the circuit text and replay every startup limit. Check the 150 mA DC reference separately. Keep failed attempts visible.

## Outputs
Publish only reduced records, source hashes and the HTML decision. Treat all L1 values as linear sensitivity checks with no saturation model.

## Human check
Compare the circuit text at Lch and Rch. Check the peak, dwell, end current and power. Confirm actual choke saturation, insulation and pulse capability separately. No part selection, fabrication or power approval follows.
