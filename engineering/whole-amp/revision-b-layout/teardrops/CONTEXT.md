# B1-T selective teardrops

PCB integration owns FB-517 through FB-519. Keep this change separate from the effects return carrier and the cabinet trials.

## Inputs
Use [the three B1 fitted boards](../mated-review/CONTEXT.md), [their hashes](../installed-heat/evidence/revised.json), the [five reference sheets](../return-screen/CONTEXT.md) and [the Short](../../../../sources/clabs/CONTEXT.md).

## Process
Keep the original B1 drawings intact. The one-time factory create.py uses native.py in KiCad 10.0.6 on a new sibling set. It refuses to replace existing projects. Use it only in a clean development copy without B1-T. Keep the 0.30 and 0.35 mm trace classes. Require the trace width to be at most half the smaller land dimension. KiCad stores a ratio. The 0.38 mm filter separates the two thin classes from wider entries on shared holes. Prefer existing pours and stay on the first segment.

Run these read-only checks from this directory. Use the installed KiCad command line and the pinned [thermal environment](../crossings/CONTEXT.md). Use --save on a check only to replace its receipt after reviewing a deliberate revision. Compare generated shapes with the saved drawings. Skip the factory when checking the current boards.

```sh
cache="$HOME/Library/Caches/RenegadeEngineering/current"
export PYTHONPATH="$cache/loopviz/src" MPLCONFIGDIR="$cache/matplotlib"
python3 -B fabrication.py
"$cache/thermal313/bin/python3" -B copper.py
"$cache/thermal313/bin/python3" -B returns.py
"$cache/thermal313/bin/python3" -B illustrate.py
```

## Outputs
Read [the comparison](index.html). Open [the B1-T projects](../teardrop-review/CONTEXT.md). Use [the receipts](evidence/CONTEXT.md) to check actual fills, drill data, rule results and the ground comparison. Scratch exports expire with the check.

## Human check
Open the Power and Control via on DB_CH at X 292.875, Y 22.000 mm. Compare its front copper to the original. Verify drill position tolerance with the supplier. Keep fabrication and power on hold.
