# FB-345 review procedures

Owner is whole-amp integration. Keep source adapters and calculations here. Save current results in [evidence](../evidence/CONTEXT.md). Do not save a native board or change a released model.

## Inputs

Use [the review contract](../CONTEXT.md) and one unchanged project revision. Run from the workspace root. This set used KiCad 10.0.6, the KiCad ngspice library, Python 3.13, NumPy and Beautiful Soup. Use KiCad Python only for the board reader. Use a fresh scratch directory. Leave the original inventories and CAD files in place.

## Process

### Native files and saved results

Set the paths below. The first command in each block that depends on a previous result requires a successful exit. Stop if any assertion fails. KiCad execution success means the reports were written. Read the violations.

```sh
set -e
D=engineering/whole-amp/design-review
R="$D/tools"
T="$(mktemp -d)"
cp brain/catalog/FILES.json "$T/before.json"
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
python3 -B "$R/native_checks.py" "$T/cad" --render
python3 -B "$R/interfaces.py" "$T/cad"
"$KPY" -B "$R/board_reader.py" "$T/geometry.json"
for part in parts loops mechanical overlays
do
    python3 -B "$R/$part.py" "$T/geometry.json"
done
for part in panel mains amplifier supplies_and_spring return_review
do
    python3 -B "$R/$part.py"
done
```

The native auditor reads the current project settings. Inspect each temporary sheet export at normal reading size before approving a drawing. The interface check removes one wire in a temporary copy for a negative control. The graph calculation treats copper as a DC resistance network. The two-dimensional access and placement checks use assumed envelopes. The mains check reruns the selector connectivity logic and checks saved source coverage. The amplifier check recounts the older channel, feedback and rating studies and replays the signal cases in temporary storage.

### New transient and AC runs

Use the exact UJ3N065080K3S text and the TLV9152 model library extracted from TI package SBOMB53. See the [project model sources](../../simulation/solver-sources.html) and [the recorded identities](../evidence/transients.json). The archived [UnitedSiC model](https://web.archive.org/web/20210517014613id_/https://unitedsic.com/spice/UJ3N065080K3S.txt) and [TI library archive](https://www.ti.com/lit/zip/sbomb53) supplied the matching files. Put the two individual model files in scratch as sic and tlv. Keep external library files out of the project. The original diode text was unavailable. The local adapter uses a separate transcription of the [Diodes US1G parameters](https://www.diodes.com/spice/download/722/US1G.spice.txt). It checks the complete nominal CB-495 netlist digest before changing a value. It leaves the original vendor-file checks intact.

```sh
python3 -B "$R/polarity.py" "$T/sic" "$T/tlv"
python3 -B "$R/loading.py" "$T/sic" "$T/tlv"
python3 -B "$R/return_transients.py" "$T/sic" "$T/tlv" "$T/trials"
python3 -B "$R/return_limits.py" "$T/sic" "$T/tlv" "$T/limits"
python3 -B "$R/plot_margin.py"
python3 -B "$R/low_tone.py" "$T/sic" "$T/tlv"
```

Only resume a partial calculation with the same factory and model versions. Use fresh scratch after any input change. The two temporary case directories cache completed points. The high-frequency plot compares eight half-step controls, the two series of 16 and 12 transient runs, and their harmonic checks. The 20 Hz calculation compares two more resolutions. Keep the original spring mixer and average bridge limits with these results.

### Verify the review

Use a copy of the pre-check project catalog as the optional inventory. An inventory with a later date has a different meaning. The current evidence also records the 99 native source files directly. To check existing receipts without external vendor files, run the verifier alone.

```sh
python3 -B "$R/verify_review.py" --inventory "$T/before.json"
```

The verifier compares the report, task and design-area coverage, native files, saved source hashes, model results, course transcripts and local links. It records missing historical audio separately. Use the engineering reader and journal tools for the full offline site. Check the mobile and desktop views with details expanded. Remove only disposable scratch from this run when finished.

## Outputs

The [receipt list](../evidence/CONTEXT.md) maps each check to its result. The report is an authored review. A changed result needs an engineering decision before updating its conclusions.

## Human check

Follow one path from the schematic to the copper and external wiring. Recalculate one large-signal margin and one magnetizing current from the data. Check whether the actual coil, switch, load, instrument or cabinet was included before using the result.
