# Check the B1 effects return gain resistors

The T05 reviewer owns this parts check. It changes no board, order or fitted value.

## Inputs
Use [the parts register](candidates.csv), the [earlier alternatives](../reserve/options.csv), the [fixed tolerance](../../../revision-b/evidence/wiper-range.json) and the linked [manufacturer and China catalog data](index.html#parts). Read Main_B.kicad_pcb in each main folder under [B1](../../../revision-b-layout/cad/main/), [fitted B1](../../../revision-b-layout/mated-review/main/) and [B1-T](../../../revision-b-layout/teardrop-review/main/).

## Process
Run `/usr/bin/python3 -B check.py --check` here. The board reader checks the recorded B1 pads and nets. The power calculation checks endpoint resistance tolerances, resistor shorts, imposed voltage bounds and centered package dimensions. The checker compares the result with the saved receipt. Use `--save` only after reviewing a changed input. Update the HTML table and review each part link at the same time.

## Outputs
Read [the component decision](index.html) and [the calculated limits](evidence/results.json). Use candidates.csv as the input for the next parts review. Keep the older comparison intact.

## Human check
Compare C2083469 and its actual package with the Main R909 pads. Confirm mounting, installed temperature, stock and a Shanghai quote before ordering. Reject substitution of a 25 ppm/°C resistor.
