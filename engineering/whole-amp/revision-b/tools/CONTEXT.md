# Revision B integrity checks

Owner: Integration tools. Protect existing project inputs.

## Inputs
Use the inventory from before FB-363 for initial capture and the saved baseline thereafter.

## Process
Run `python3 -B engineering/whole-amp/revision-b/tools/baseline.py`. The optional inventory argument creates the baseline only once.

## Outputs
The [baseline](../evidence/baseline.json) holds native source identities. The report hash identifies the dated review.

## Human check
Check that any additional native files are schematic development work. Any PCB, rule or project difference requires investigation.

Run worksheet.cjs with the local Playwright dependencies and Chrome paths used by the engineering reader. Set RENEGADE_READER_DEPS and RENEGADE_CHROME. The optional argument is a scratch folder for images. Run check_mac.sh on macOS with libusb. The offline worksheet check uses a private temporary draft, a temporary signed build and four practice panels. It leaves no app copy and does not launch the installed app.

Run node tools/check-mute.cjs from the revision B folder. Run tools/mute-reader.cjs with the same two browser settings as worksheet.cjs. Use the [local checker](../mute.html#recording) to review the empty state. Never combine separate trigger captures.

Run `python3 -B engineering/whole-amp/revision-b/tools/board_hold.py` on the archived KiCad and current-path records. It writes [board-hold.json](../evidence/board-hold.json). Check the three board hashes, the 171 open items and the absent Reverb pair. Verify `--require-release` exits with code 2. This tool never authorizes a release.

Run `tools/loose_test.cjs` with the same two browser settings. `loose_reader.js` handles only form inputs and local JSON files. Reopen a practice draft. Confirm all checks clear and a changed unit is rejected. See [the practice receipt](../evidence/loose-reader.json).

Use `trim_bins.js` only for the reader. Test [capacitor selection](../grading.html) with `trim_bins.cjs` and the two reader settings. Duplicate sample IDs must clear the previous result. Reopen the [practice receipt](../evidence/trim-bins.json) after a change.

Use `loose_wave_view.js` to read a local voltage file and draw the first two cycles. It does not fill the [loose winding worksheet](../loose.html#wave). Run `loose_wave_test.cjs --check` with the reader browser settings. Verify [27 synthetic signals and 20 rejected inputs](../evidence/loose-wave.json). Confirm invalid data clears the plot and leaves every manual field unchanged.
