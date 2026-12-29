# AC surge evidence

## Inputs and process
The [factory trace adapter](../trace.py) records only measured column positions. The [checker](../check.py) uses those coordinates and upstream project records. Follow the [parent replay](../CONTEXT.md).

## Outputs
[trace.json](trace.json) holds the source digest, instrument scaling and trace edges. [result.json](result.json) stores calculated bounds and controls. The documents are separate from the programs.

## Human check
Compare the 62.2 A reported peak to the digitized peak. Confirm that the 220 V T1 trial uses its own 3.15 A fuse only in the split case. Verify that two no-cooling returns exceed the T1 comparison.
