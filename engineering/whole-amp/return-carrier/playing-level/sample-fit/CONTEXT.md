# Mable sample fit for the effects return

## Task and ownership
FB-522. The T05 circuit reviewer owns this desk check against B1 and T05-K. Estimate one engineering session. Keep the frozen control and measured records unchanged. Luna owns the separate narrative.

## Inputs
Read the [K circuit contract](../CONTEXT.md), [loose winding model](../reserve/winding/loose.py), [temporary load sweep](../../../../scope-link/evidence/2026-12-27-mable/input-sweep/index.html) and [level series](../../../../scope-link/evidence/2026-12-27-mable/matched-input/index.html). Use only offline records. Require the established system Python with NumPy and KiCad libngspice plus the unchanged local reference decks.

## Process
Test the transformer assumptions against both voltages. Refit RV901 once per load and hold its setting through drift. Keep the gain-setting resistors and all 16 modeled board shunts. Compare against the direct PA340 control. Preserve adverse results.

## Outputs
Use local scripts for fitting and validation. Keep numerical run records under [evidence](evidence/CONTEXT.md). Publish the design choice, units and limitations in index.html.

## Human check
Compare the independent high frequency observation and simulated frequency response. Inspect the physical trim range and installed gain. Confirm both physical mute closure times and recovery separately. No changes to the boards, power, cart or instruments are in scope.

## Reproduction
Run here with assertions enabled. Keep the original source cache read-only. The quick check verifies saved data and matching deck hashes. Expect 21 fit rows and 12 comparison rows. Require 24 travel cases, 168 AC sweeps, 22 initial and sensitivity overload cases, six 744 pF levels and both switched endpoints. Misses on unsuitable settings are part of the record.

~~~sh
set -e
/usr/bin/python3 -B correlate.py --check
/usr/bin/python3 -B verify.py --check
/usr/bin/python3 -B report.py --check
~~~

Use the next commands for a complete simulation replay. Each simulation writes its own receipt. The pulse solver can take several minutes. The earlier 743 pF light-load numerical failure is kept as a separate diagnostic.

~~~sh
set -e
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
run_mable() { nice -n 5 /usr/bin/python3 -B "$@"; }
run_mable correlate.py --save
run_mable travel.py
run_mable audio.py refit meter alternate start
run_mable at_level.py refit meter alternate start
run_mable edge.py center lower upper
run_mable playing.py
run_mable pulse.py refit heavier 10 2
run_mable pulse.py center heavier 10 2
run_mable pulse.py center lighter 10 2
run_mable verify.py --save
run_mable report.py --save
~~~

## Ownership
- observations.py reads the scope tables and fits winding coefficients. correlate.py checks the independent voltage calculation and level series.
- circuit.py adapts the loaded circuit. recipes.py fixes the trial inputs. travel.py owns the cold wiper tests. audio.py owns the PA340 comparison.
- at_level.py owns the first four strong-signal cases. edge.py checks three bank adjustments. playing.py records both windings and JR1. pulse.py reuses the recovery solver.
- verify.py binds the saved cases to the current circuit and checks numerical identities. report.py renders index.html from page.html.in and the checked records.
- Keep physical timing and release with the prototype plan. A successful numerical run changes no hardware status.
