# EL34 terminal heat and socket currents

One job. Separate the two EL34 screen currents from the protection monitor. Account for plate, grid, cathode and socket loads. The B1 screen reviewer owns this folder. PCB integration owns the shared evidence and release decisions.

## Inputs
Read the [B1 heat contract](../heat/CONTEXT.md), [socket pin map](../../revision-b/socket.html), [screen protection design](../../revision-b/screen.html) and [one-unit unresolved list](../../revision-b/evidence/one-unresolved.csv). Use the warm loss records in [B1 evidence](../evidence/CONTEXT.md), the [current model](../../revision-b/power/pulse_windows.py), the [cathode observer](../../revision-b/power/socket_meter.py) and the separate Revision B fault records. FB-392 covers heat outside the boards. FB-384 allows the output transformer assumption for design only.

## Process
This is a bounded desk review. Use the current Python 3.13 environment with NumPy. The upstream simulation runs separately. Run these commands in this folder. Keep the source deck and large trace in private storage.

### Rebuild the 19 profiles

Read all 19 profiles in [B1 evidence](../evidence/CONTEXT.md). The reader checks the frozen first 15 cases and reuses the verified 220 V trace reduction. The last four additions are the finer 220 V Drive run, 132 V Drive and Half Clean at 132 V and 242 V. Use the block below to refresh the saved comparison. It never starts a simulation.

```sh
cache="$HOME/Library/Caches/RenegadeEngineering/current"
python="$cache/thermal313/bin/python3"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
"$python" -B assess.py &&
"$python" -B profile_rows.py &&
"$python" -B assess.py --verify &&
"$python" -B profile_rows.py --verify &&
"$python" -B cycle_plot.py --verify &&
"$python" -B -m unittest -q test_review test_intervals test_rails &&
"$python" -B ../load-bank/fixture.py --check &&
"$HOME/.nvm/versions/node/v24.15.0/bin/node" check_reader.mjs &&
"$python" -B "$HOME/.codex/skills/icm-check/scripts/icm_check.py" ../../../.. engineering/whole-amp/revision-b-layout/screens
```

Check `pending_runs`, `summary.max_abs`, `rail_checks` and `branch.budget` in [current.json](evidence/current.json). Expect no pending entries, 19 profiles, 38 supply windows and 76 tube windows. Check that the external load reader still matches its five saved windows and 36 comparisons. The original 15-profile comparisons on [the pin 4 page](pin4.html) keep their original scope. The [supply report](rails.html) keeps the 132 V and 242 V Drive cases at 64 steps and 220 V Drive at 128 steps.

Use [input_level.py](input_level.py) to check the parent input, time interval and filter for each run. The [Half Clean table](rails.html#half) compares 64 steps per cycle against 128 steps for full Clean at all three line settings. A separate 220 V comparison uses 64 steps for both. Check the plate load even when the external resistor receives less power.

### Verify the synchronized capture

For a full replay, use the same shell variables. Supply the seven warm basis decks and `drive-terminals-220-128.npz` from [the trace recorder](../heat/drive_terminals.py). Run [verify_inputs.py](verify_inputs.py) as a separate process. It checks all source digests and reconstructs the 19 model inputs in memory with writes and solver launches blocked. The raw replay verifies model identity and file digest before reducing the samples. Verification without `--raw-dir` checks the saved reduction, upstream identities and calculation sources. It cannot re-integrate missing samples.

```sh
"$python" -B verify_inputs.py "$cache/model"
"$python" -B assess.py --verify --raw-dir "$cache/model"
"$python" -B inspect_span.py "$cache/model" V6 screen_W 2.4072 --start-ms 716.53868
"$python" -B inspect_span.py "$cache/model" V6 screen_W 100
```

The first interval example checks a chosen start and returns its mean and integral. The second checks every valid start. Both arguments use milliseconds since the modeled start. Omit the start time to find the highest and lowest mean for any positive duration inside the saved trace. Use `plate_W`, `cathode_A`, `feed_W` or `steering_W` for other paths.

After an intentional change to the trace calculation, rebuild with `"$python" -B assess.py --raw-dir "$cache/model"`. Run `"$python" -B cycle_plot.py` to refresh the chart. Repeat the checks above. The offline reader loads all four reports at 1280 and 390 pixels. Pass a private temporary folder to the reader for screenshots. It uses a fresh headless process.

The public entry point is `assess.py`. The calculation in `moments.py` reads one archived window. The direct check in `terminals.py` reduces a synchronized trace. The independent stress checks in `stress.py` preserve the input and fault assumptions. The shared B1 records remain read-only.

The [Drive report](drive.html) uses `refinement.py` for like-for-like time steps and `steering.py` for the signed monitor current. The timing calculation in `intervals.py` accepts one signal and its sample times. The adapter in `pulse_heat.py` supplies electrode power and current. The independent integration rules live in `quadrature.py`. The chart in `cycle_plot.py` reads 251 display points per curve. It supplies no calculation inputs.

The [power comparison](rails.html) uses [the saved load plan](../../../component-selection/current-build/speaker-load-offer.json). The calculation in `rail_balance.py` separates shared rails from local terminal power. The check in `home_load.py` covers the original 24-resistor bank, the existing 26 W fixture cap and possible overloads. A separate design owner handles any new fixture.

The [pin 4 check](pin4.html) uses [the scheduled contacts](../../revision-b/evidence/wire-check.csv), [restart pickup limits](../../revision-b/restart.html#levels) and [the steering model](../../tools/check_loaded_screen_supply.py). The static comparison in `branch_guard.py` checks a proposed pair of readings. The separate charging calculation in `charge_guard.py` verifies its integrals in voltage and time. Neither part chooses a setting.

## Outputs
Use [the report](index.html) for the decision and [the evidence contract](evidence/CONTEXT.md) for reproducible results. Keep manufacturer limits separate from comparison values and from seller claims. Keep China sourcing open. Do not revise boards or release parts from this review.

## Human check
Trace pin 4 of each proposed tube to its own resistor and steering diode. Check the base diagram, screen rating, cathode pulse limit, plate pulse limit and cooling with the exact part records. Reject a common bias or monitor reading as proof of both contacts. Hold power and fabrication.
