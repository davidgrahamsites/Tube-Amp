# GerberFiles channel review

Source intake owns the public listings and caption checks for FB-553. PCB integration owns the [assembly checks](../../engineering/whole-amp/revision-b-layout/assembly/production/CONTEXT.md).

## Inputs
Use the [channel](https://www.youtube.com/@GerberFiles), its Videos and Shorts tabs, the 39 watch pages, their English caption text and the [manifest](manifest.json). Match the channel ID before accepting a record.

## Process
Compare the uploads by ID. Keep the channel and watch titles separately when they differ. Use the watch duration. Check the first and last cue and the time order. Hash the exact displayed caption lines with whole-second bracketed times, UTF-8 text and one line feed per line. Read the caption text, including any overlapping automatic captions. Verify process limits against the fabricator or manufacturer before applying them.

## Outputs
Keep the numbered listing, caption receipts, time marks and engineering decisions. Do not store captions or videos here. Rebuild the [HTML review](index.html) from the manifest and decisions after the PCB checks. The transfer to this design remains a separate engineering judgment.

## Human check
Open the [parts and placement passage](https://www.youtube.com/watch?v=apNdKk_f7eY&t=359s). Check the Reverb placement export. Confirm that the two R605 connections remain and no resistor is placed on that footprint. Use one external resistor.

## Rebuild
Use applications.tsv to map each video ID to the engineering action and time links. Run `python3 -B review.py --save` after an intended change. Run `python3 -B review.py` to compare the published page. The adapter checks all 39 IDs, cue ranges and duration totals. Keep the current manifest independent of the assembly test results. See [VAL-103](../../brain/records/VAL-103-gerberfiles.md).
