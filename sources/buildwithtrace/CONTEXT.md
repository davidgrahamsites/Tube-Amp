# BuildWithTrace Shorts · SRC-025

Source intake owns the three links in FB-505. The circuit workflow owns the [Renegade review](../../engineering/circuit-workflow/buildwithtrace.html).

## Inputs
Use the three YouTube Shorts in [manifest.json](manifest.json). Use the GetTheText and YouTubeForge links in each entry for the English automatic captions. Use the YouTube Shorts page for the description, channel, release date, duration and storyboard.

## Process
Match the ID, title and publisher. Check the start time in milliseconds and the text of each caption in order. Read each caption. Inspect every preview sheet in order. Match each diagram with its caption. Keep the YouTube duration in whole seconds. Caption pages can report a shorter duration. Preview cells can include the end slate or a repeated frame.

Compute SHA-256 for each of these inputs.

- Encode the decoded YouTube shortDescription as UTF-8 with no added line break.
- Encode each start time in decimal milliseconds, a line feed, the decoded caption and a line feed. Join the entries in order and use UTF-8.
- Join the original JPEG bytes of the 101 × 180 pixel preview cells' sheets in increasing sheet order. Use the one-second track with three columns and three rows per full sheet.

## Outputs
Keep the manifest, timestamps and hashes. The two caption sites carried the same automatic track. A match checks the copy. It cannot verify speech. The public player previews supplied the visuals. Direct playback and audio were unavailable. Keep media and caption text outside the project.

## Human check
Open the [capacitor example at 0:26](https://www.youtube.com/watch?v=v7Njt0X0zlQ&t=26s). Compare the suggested parallel group with the value at 5 V in the graph. Check the arithmetic in the [review](../../engineering/circuit-workflow/buildwithtrace.html#bias).
