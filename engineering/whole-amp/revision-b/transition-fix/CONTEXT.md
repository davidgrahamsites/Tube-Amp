# T05-E input transition study

This module owns one offline investigation of supply transitions and wire fit. The carrier designer owns native drawings, release, parts selection and test decisions.

## Inputs
Read the [issued E intent](../../return-carrier/revision-e/evidence/intent.json), [source-loss result](../control-rail/index.html), [bench controls](../control-margin/index.html), [manufacturer limits](../bridge-support/index.html) and existing signal records. Preserve [mainland sourcing](../../../../brain/records/DEC-023-china-sourcing.md).

## Process
Use [inputs.py](inputs.py) to verify the E seal, pin assignment and supply terminals. [front.py](front.py) adapts the two archived T05-E input circuits for DC, small-signal and short sine runs. [small_check.py](small_check.py) and [seed_front.py](seed_front.py) preserve the separate D-to-E DC witness. [passive.py](passive.py) checks the R1 contact and two 499 Ω additions. [tune.py](tune.py) checks the separate optical alternative. [edge.py](edge.py) handles the contact, charge and power. [park.py](park.py) handles bias, lead fit and the optical sensitivity. [market.py](market.py) and [maker.py](maker.py) read public catalog data only when explicitly invoked with `--sample`.

From this directory, set `P="$HOME/Library/Caches/RenegadeEngineering/current/thermal313/bin/python3"`. Keep OMP_NUM_THREADS, OPENBLAS_NUM_THREADS, MKL_NUM_THREADS, VECLIB_MAXIMUM_THREADS and NUMEXPR_NUM_THREADS at 1. Check the receipts with `nice -n 15 "$P" -B check.py` and `nice -n 15 "$P" -B test_fix.py`. Neither runs a circuit simulation. From the project root run `"$P" -B "$HOME/.codex/skills/icm-check/scripts/icm_check.py" . engineering/whole-amp/revision-b/transition-fix`.

Only for an intentional electrical replay, preserve the source cache and call `front.py --solve`, `tune.py --solve` and `passive.py --solve` in that order with the same interpreter. Review changes before `check.py --save`. The model cache must contain the E and D half-all decks and TI macro models. The calculation code has no hardware interface.

## Outputs
Use [index.html](index.html) as the editable reading copy. [evidence.json](evidence.json) records the checks and proposed node names. [front.json](front.json), [trim.json](trim.json) and [passive.json](passive.json) preserve separate circuit results. [offers.json](offers.json) and [ti.json](ti.json) preserve dated market and TI index checks. Send the passive option to the carrier owner for review only. No native file, shared index, instrument, quote or release changes.

## Human check
Trace stored charge to U1 and the left pair at U2. Verify the supply return stays intact. Check wire and land dimensions against the actual termination. Keep every unresolved condition on hold.

## Separate F return study
Use [bleed.html](bleed.html) for the follow-up on the [F pin map](../../return-carrier/revision-f/evidence/intent.json). [bleed.py](bleed.py) owns the network and charge calculation. [bleed_record.py](bleed_record.py) checks the F receipt, dated China source readings and [bleed.json](bleed.json). The optional public diode reading has its own [receipt](bleed-offer.json). Keep the original E calculations and records unchanged. Run `nice -n 15 "$P" -B bleed_record.py` and `nice -n 15 "$P" -B test_bleed.py` offline. Review the differential DC effect, the open-input 50 µs failure and the unpowered current path through the proposed diode before changing any decision. These alternatives remain outside F.
