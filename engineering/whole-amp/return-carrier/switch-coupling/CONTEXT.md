# U2 switching coupling on T05-K

The return board reviewer owns this bounded, local radio-frequency study for FB-480.
Budget one Mac solver job at a time. Stop each case at its pass limit or a solver failure.

## Inputs
Use the [T05-K copper](../revision-k/board/T05_Return.kicad_pcb), [switching model](../playing-level/switching.py),
[Hertzon intake](../../../../brain/records/VAL-091-hertzon-import.md) and the installed Hertzon 0.4.28.
Keep B1 Power and Control separate. Its four repaired boundaries and two T05-K boundaries need checks before a solve.

## Process
Check the six boundary repairs against the source. Use model.py to build an independent Hertzon project in scratch space.
Drive one port at a time. Combine the complex response for outputs switching together and in opposition.
Check pass sensitivity, port order, reciprocity and source identity before interpreting coupling.

## Outputs
Use [the review](index.html) and [simulation evidence](evidence/CONTEXT.md). Keep KiCad unchanged.
Use the study to decide whether a layout comparison is warranted. Only hardware can establish audible interference.

## Human check
Trace U2 pins 23 and 21 to L1 and L2 and pins 10 and 11 through the input vias. Compare the four port labels
with the response file. Confirm which copper and circuit parts the model omits.

## Local replay
Start at the project root in a new shell. Use an empty scratch folder. Keep each run in that folder.
Check the output of each step before starting the next step.

```sh
W="$PWD"
M="$W/engineering/whole-amp/return-carrier/switch-coupling"
P="$HOME/Library/Application Support/Hertzon/.venv/bin/python"
D="$(mktemp -d)"
"$P" -B "$M/copper/replay.py" "$W" "$D/redo"
"$P" -B "$M/model.py" "$D/primary.hzn"
"$P" -B "$M/vias.py" "$D/primary.hzn"
"$P" -B "$M/model.py" "$D/refined.hzn" --local-mesh
cd "$D"
"$P" -m hertzon.cli solve primary.hzn --setup U2 --sweep EdgeBand --cores 3 --json -o primary.s4p > primary.json
RESULTS="$("$P" -c 'import json,sys; print(json.load(sys.stdin)["results"])' < primary.json)"
"$P" -B "$M/coupling.py" primary.s4p "$RESULTS/convergence.json"
"$P" -m hertzon.cli solve refined.hzn --setup U2 --sweep EdgeBand --cores 3 --json -o refined.s4p > refined.json
RESULTS="$("$P" -c 'import json,sys; print(json.load(sys.stdin)["results"])' < refined.json)"
"$P" -B "$M/coupling.py" refined.s4p "$RESULTS/convergence.json"
```

The CLI stores each solution under its own run ID. Take the results folder from the CLI response.
The reader uses the first run in the native T05-K.hznresults/T05_K_U2/U2 folder.
Keep the .hzn file next to its results folder. Check the model and setup keys before loading saved plots.
The second argument to vias.py is optional.
Supply the raw JSON result from MCP validate to compare warning labels as well as the solid volumes.
Run `"$P" -B "$M/check.py"` to verify the saved evidence without solving. Do not overwrite the accepted cases during replay.

## FB-483 and FB-489
Use [the 20 kHz study](sections/CONTEXT.md) for the current audio comparison. The earlier six-frequency study covers switching edges only.
