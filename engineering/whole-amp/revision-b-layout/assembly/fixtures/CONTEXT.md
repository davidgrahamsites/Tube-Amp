# Key witness blocks

T09 integration owns the trial fixture geometry.

## Inputs
Read the [key trial](../evidence/keying.json) and [placement trial](../evidence/fixture.json). Check the R220 thickness against the [drawing register](../drawings/receipts.json).

## Process
Build the socket and removable block as two different solids. Pass the pin pattern through the hole pattern. Probe a partial insertion, then reopen the complete CAD study. Keep a working gap between the shoulders. Use the same local frame on all nine drawings.

## Outputs
Keep one current STEP pair per station. See the [contact report](../evidence/witness.json). These are fixture samples only. A sample contains no plug, contact, strain relief or support.

## Human check
Compare J1008 with J1107. Cross the two patterns in the viewer. Check that at least two posts hit the opposing face. Verify actual key engagement ahead of any pin contact with unpowered sample hardware. Check the gap over R220 separately. Never modify a connector from these studies.
