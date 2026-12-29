# Course index link check

Owner: Source intake. Maintain the course index only.

## Inputs
Read the source manifest, transcript hashes, current index and the local recording paths in the manifest.

## Process
Run refresh_links.py with Python 3. Use --write to update the index after a local recording changes. Check the hash before enabling a link. Leave original lessons, files and online cues untouched.

## Outputs
Report the verified files. Make each absent or changed recording an inactive time cue. The original path stays in the manifest.

## Human check
Open topic 58. Check the transcript and the 11:15 video cue. Check the local link only if the original recording passed verification.
