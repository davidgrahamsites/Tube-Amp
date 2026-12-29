# T05-B electrical and layout integration

The carrier designer owns the T05-B development candidate. Keep the issued T05-A reference and the three amplifier boards unchanged.

## Inputs
Read the [reference pin map](../evidence/pin-map.json), [fitted filter](../../revision-b/return-duration/index.html#final), [control review](../../revision-b/control-loss/index.html) and [placement study](../placement-b/CONTEXT.md).

## Process
Use population.py to record the electrical change first. Use draw_b.py to draw it in an empty staging directory. Run KiCad ERC and the independent pin audit before placement. Apply the two-part placement overlay. Refill the zones and check parity. Keep the issued reference files protected. Verify the new drawings and separate control limitations.

## Outputs
Keep source in this folder. Save the verified native candidate and its checks separately. Do not order, fabricate, connect or power either design.

## Human check
Find R15 at U2 pin 12 and R16 at pin 1. Trace both to ground. Verify the 100 kΩ series resistors remain. Read the installed capacitance targets and check the two output contacts against the reference.
