# T05 carrier ripple

The return ripple reviewer owns this electrical estimate. Keep it separate from the signal owner's audio solution and the board owner's layout.

## Inputs
Read the [18 selected 20 kHz cases and rejected first pair](../evidence/choke-screen.json), [leg fit](../signal/leg_fit.py), [trial](../signal/leg_trial.py), [historical carrier comparison](../../simulation/return-common-carrier.json) and [parts study](../return-parts/index.html). Use the recorded [small-signal receiver samples](evidence/load.json). Keep the transformer and capacitor limits explicit.

## Process
Run `python3 -B review.py --check` here to check the saved calculation offline. Run `python3 -B review.py` to replace only the result. The [port adapter](sample.py) needs the verified local model directory only when new receiver samples are required. Run `python3 -B sample.py /path/to/model` for that separate AC check. The [network](network.py) solves each harmonic. The [independent check](exact.py) solves the matched periodic circuit.

## Outputs
Read [the report](index.html) and [numeric evidence](evidence/ripple.json). These records describe a fixed-duty return carrier. They supply no new signal calibration, supply allocation, hardware approval or speaker drive.

## Human check
Compare the 10 µH reference and 6.5 µH trial at 400 kHz. Confirm the matched pair cancels at the winding. Check one mismatched pair against the direct AC samples. Account for idle losses only once.
