# Hans Rosenberg video sources

Source intake owns the 20 video identities and caption receipts for FB-455 through FB-459.

## Inputs
Use the seven public YouTube links in [the manifest](manifest.json). Add the [Mixers Inside interview and SW Audio playlist](audio-sources.json). Use the English automatic captions from GetTheText and YouTubeForge. The owner supplied the interview and playlist after the [channel review](../../brain/sources.md).

## Process
Match each page title to the publisher and video ID. Check cue order, count, first time, final time and page duration. Read each full track. Hash the UTF-8 lines with time rounded down to whole seconds, with one line feed after each timestamp, then one after each cue text. Preserve the language label even if it differs from the text. Use the displayed minute and second stamp for GetTheText. Use two-digit hours, minutes and seconds for YouTubeForge. Join wrapped subtitle lines with a space. Keep the original page title in the manifest. Compare any part value against its manufacturer data.

## Outputs
Keep only source locations, metadata, caption hashes and time marks here. The [application review](../../engineering/circuit-workflow/rosenberg.html) owns the interpretation. Automatic captions can omit a unit, change a decimal point or miss what a diagram shows.

## Human check
Open the [decoupling example at 9 min 16 s](https://www.youtube.com/watch?v=TpXvac1Y3h0&t=556s). Distinguish the ringing simulation from the earlier measured frequency response.
