# T05-K local memory study

The return board reviewer owns FB-483 and FB-489. Use 20 kHz as the upper audio frequency. Check whether the effects return can be solved on this Mac.

## Inputs
Use the [four-port model](../evidence/T05-K.hzn), its [copper checks](../index.html#copper) and the same installed solver.
Compare the 20 kHz cases with the loaded [return fixture](../../playing-level/CONTEXT.md). Keep all edits in separate cases.

## Process
Rebuild each case in scratch space with the local Hertzon Python. Check the materials and the location of all four ports.
Solve one case at a time. Keep the memory guard active. Compare complex pickup on successive meshes independently of
the solver's full matrix test. Keep cut traces open. Never add the responses of overlapping sections.

## Outputs
Read the [results and limits](index.html) beside the [saved runs](evidence/CONTEXT.md).
Keep simulation inputs, reductions and case checks here. Leave KiCad files unchanged.

## Human check
Inspect each cut against U2, the thermal pads, the input vias and the planes. Identify where the traces end.
Compare the last two mesh changes for each drive pattern before using a case for a design decision.

## Local replay
Use the current Hertzon 0.4.28 environment. Run from the project root. Use a new scratch folder.

```sh
S="$PWD/engineering/whole-amp/return-carrier/switch-coupling/sections"
P="$HOME/Library/Application Support/Hertzon/.venv/bin/python"
D="$(mktemp -d)"
export QT_QPA_PLATFORM=offscreen
"$P" -B "$S/check.py"
cd "$D"
tag=audio
"$P" -B "$S/cases.py" "$tag" "$tag.hzn"
"$P" -m hertzon.cli solve "$tag.hzn" --setup U2 --sweep LastAdaptive --cores 3 --json -o "$tag.s4p" > "$tag.summary"
"$P" -B "$S/record.py" "$D" "$D/replay" "$tag"
```

Use audio and audio_rows as the two tags. Both require 20 kHz, 50 Ω and two successive changes at or below 0.002.
Use the actual results path from the CLI summary. Keep the convergence history with the saved 50 Ω data.
After running both cases, build a reader project and check the plots.

```sh
"$P" -B "$S/native.py" "$D" "$D/reader" audio audio_rows
```

Keep the earlier whole, center, extended, wider, low, band and pads cases as diagnostic history only.
The pads run was interrupted after pass 20. Its unfinalized receipt records the last adaptive checkpoint.
The original center run continued from pass 10 in extended. Only geometry is rebuilt during file validation.

## Audio comparison
Use /usr/bin/python3 with one CPU lane for the ngspice replay. Follow the loaded return contract.
Run compare.py --check and adjust.py --check in playing-level. Keep the 90 checks separate from the two field results.
Run audio_band.py to compare exact endpoints with original.json and each circuit's own 1 kHz level.
