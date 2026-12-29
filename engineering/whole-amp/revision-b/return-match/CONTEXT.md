# T05 two-leg tolerance review

The return filter reviewer owns this model. Keep the 6.5 µH timing trials separate from the installed board and the owner’s loose transformer.

## Inputs
Use [the 54 endpoints](../evidence/choke-fitted.json), [the reference leg admittance](../evidence/leg-linear.json), and [the part limits](../choke-fit.html#selection). Use the same local circuit cache as ../signal.

## Process
Run pair_ac.py for independent matched and opposed nodal checks. Run pair_direct.py with the local circuit cache and then repeat with --check. Use spread.py for a linear sensitivity estimate only. Run pair_test.py with the cache and repeat with --check --decks for the separate full-amplitude comparison. Reuse each selected component combination. Keep the trial source settings frozen between calibration and the final tone. Verify all input identities.

## Outputs
Write pair-ac.json and pair-transient.json under ../evidence. Keep direct AC checks, estimates and transient voltages separate. These exercises do not assign a circuit to the owner's winding.

## Human check
Compare the 1,000 pF, 0.7 Ω lower and upper 20 kHz endpoints. Check the inductor and capacitor on each leg separately. Check whether each high winding voltage is inside its limit after calibration. Keep the switching carrier, real parts, physical fit, gain and heating open.

## Match means and check the calculator

Run grid.py and reader_data.py. Repeat with --check. Save reader_data.py --tests to a JSON file in the local cache. Pass that file to node transfer_test.cjs. Run node select_test.cjs with the screenshot cache folder. Compare the aligned example before and after swapping both capacitor positions in [the calculator](../match.html). Confirm that blank or invalid entries clear the results. Keep estimates, circuit runs and meter readings separate.

Use balance.py for the measured pair mean and half difference. Run mean_test.py and cross_test.py with the local circuit cache. Repeat with --check --decks. These use the same state, supply and resistance assumptions as the original trial. Check the four values on each physical set and keep the carrier calculation separate.

## Pair positions and held tones

Run cross_test.py against the local model cache. Verify it with --check --decks. Build pair-full.json with paired_levels.py. Repeat with --check. Confirm the shared mean-08 and spread-10 case appears once in the distinct count. Run tone_hold.py on the recorded cases to compare early and held voltages. Preserve both step sizes. The switching waveform adapter lives in ../driven.
