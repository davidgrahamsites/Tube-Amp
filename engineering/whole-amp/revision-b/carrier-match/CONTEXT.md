# T05 filter pairing

The return carrier reviewer owns this offline comparison. Keep the audio trial, transformer choice, part purchase and layout with their own owners.

## Inputs
Use the [13 pair requests](../return-match/pair_test.py), [eight mean requests](../return-match/mean_test.py), [audio samples](../evidence/pair-ac.json) and [fitted winding settings](../evidence/choke-fitted.json). Reuse the [carrier model](../return-ripple/network.py), [receiver samples](../return-ripple/evidence/load.json), [mainland choke evidence](../return-parts/index.html#china) and [capacitor record](../../../component-selection/current-build/return-bridge-sample-parts.json).

## Process
Use the project thermal313 Python with NumPy. Run `python3 -B compare.py --verify` here for the offline replay. Use `--save` only to replace this module's [receipt](evidence/pairing.json). The [input adapter](records.py) checks existing hashes and controls. The [pair model](pairing.py) applies the same part values to all 18 audio cases and estimates five harmonics at each carrier frequency. The [screen](pair_window.py) checks the proposed match and neighboring values. Use [compare.py](compare.py) to assemble and test the records. Run `python3 -B test_report.py -v` to compare the four authored tables with the receipt. No simulator or bench access is required.

## Outputs
Read the [engineering report](index.html) with the [receipt](evidence/pairing.json). This module owns no gain changes, supply allocation, installed winding, or hardware release.

## Human check
Compare M05 as given and with its capacitors exchanged. Use one set of four parts for both audio limits. Then compare the ±2% crossed pair with its complete leg reversal. Check the carrier polarity and the unchanged RMS voltage. Keep carrier heat separate from the amplifier's idle power.
