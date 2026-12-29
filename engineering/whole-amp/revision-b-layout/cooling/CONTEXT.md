# Installed cooling requirement

The B1 supply reviewer owns this design comparison. Find a pair of heat sink limits that keeps U4 through U7 below 97 °C in the shielded heat model. Keep the nominal mounting paths. Test additional mounting loss as a separate allowance. The B1 integrator owns layout and release.

## Inputs

Read [the heat model](../heat/CONTEXT.md), [the U6 study](../u6/index.html), [the tray trial](../fit/CONTEXT.md), [the one-unit sourcing record](../../revision-b/china.html) and [DEC-023](../../../../brain/records/DEC-023-china-sourcing.md). Use [the trial conditions](conditions.json) for the selected comparisons. Keep the U6 records read-only.

## Process

Allow a few seconds. Use the existing thermal Python environment with NumPy and the local LoopViz source on PYTHONPATH. The upstream heat module imports its standard dependencies. The local arithmetic uses saved thermal responses. No new circuit or board solves run here. Start in this folder.

~~~sh
CURRENT="$HOME/Library/Caches/RenegadeEngineering/current"
export PYTHONPATH="$CURRENT/loopviz/src"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
"$CURRENT/thermal313/bin/python3" -B qualify.py --verify
"$CURRENT/thermal313/bin/python3" -B full.py --verify
"$CURRENT/thermal313/bin/python3" -B delta.py --verify
"$CURRENT/thermal313/bin/python3" -B -m unittest -v test_qualify test_full test_delta
~~~

[archive.py](archive.py) matches source identities and extracts the six input temperatures. [network.py](network.py) checks the saved port adapter against an independent six-branch equation. [margins.py](margins.py) checks mounting combinations and the first temperature crossings. [qualify.py](qualify.py) collects the results. Run it without the verification option only to replace this study’s evidence. Check the authored report again after changes. Run the scoped ICM check from the project root.

[full_input.py](full_input.py) matches the [464 supplied cases](../evidence/carrier-full.json) against the U6 projections and the direct pilot. [full_heat.py](full_heat.py) compares the two heat paths and the cooling limits. [full_parts.py](full_parts.py) checks C201 and C208. It also bounds forward heat at the diode tabs. [full.py](full.py) writes the current comparison when run without the verification option. The diode response holds other heat fixed. Keep leakage and startup checks separate.

[delta_sources.py](delta_sources.py) matches all [464 +35 mA conditions](../evidence/carrier-35.json) to the full +30 mA set and the same eight pilot rows. [delta_budget.py](delta_budget.py) keeps the [pilot](../../revision-b/evidence/carrier-load.json), the [10 µH groups](../../revision-b/evidence/carrier-audio.json) and the [first 54 newer 6.5 µH cases](../../revision-b/evidence/choke-fitted.json) separate. [delta_thermal.py](delta_thermal.py) compares the same regulator powers with and without the board heat path. Use [delta.py](delta.py) with `--pilot` to read eight cases without writing. Use `--save` to replace only the two step35 evidence files. Keep the current B1 budget and full +30 mA files unchanged.

## Outputs

Use the [full +35 mA comparison](step35.html), the [full +30 mA comparison](full.html), the [earlier cooling report](index.html) and the [evidence contract](evidence/CONTEXT.md). Require agreement with the existing sink calculation at the original loads. Keep thermal projections separate from actual temperatures and from the tray fit.

## Human check

Check row 102 at 132 V and row 443 at 242 V for both full comparisons. At +35 mA use 2.632948 W for U6 on row 102. Explain the 101.68794 °C all-tab result and the 100.24468 °C board result before using either. Confirm C201 at row 453 and C208 at row 99. Verify the U4 mounting position and the three shared tab positions. Check the four contacts together and verify the actual sink response in the installed enclosure before accepting any cooling arrangement. Hold fabrication and power.
