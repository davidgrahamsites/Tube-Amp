# Unplaced component patterns

Owner: Component engineering. Keep package studies separate from all layouts.

## Inputs
Read the [Molex header drawing](https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/salesdrawingpdf/637/6373/022232051_sd.pdf) and [reverb supply record](../../../../../component-selection/current-build/reverb-supply-header-parts.json).

## Process
Use component-side views. Compare the contact span, individual pitch, finished holes, body and latch. Verify the header side against the physical plug before release. Do not use a generic strip or 6410 pattern.

## Outputs
Keep the unplaced 6373 package trial. The courtyard is a provisional part envelope. It excludes the harness and service path.

## Human check
Check 1.02 mm holes and a 10.16 mm span. Follow the ramp and prove every wire to a known pin. Compare the actual lock and mating direction with the drawing.

## Main B body and wire checks
Read [the dimensions and sources](../../../main.html#bodies). Use [body_trials.py](../../../drawings/body_trials.py) for maximum body envelopes and nominal trial holes. Keep these files separate from any board. Use [the pin check](../../../drawings/main_check.py) after the electrical export. Confirm each wire size and pitch with the actual part. Check the minimum finished hole and solder fill.
