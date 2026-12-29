# T05 driven pulse trials

The return model reviewer owns this offline test. Keep the analog command, pulse approximation, current measurements and part limits separate. Leave the owner's bench setup unchanged.

## Inputs
Read the 6.5 µH [fitted filter](../choke-fit.html), [paired parts](../match.html), and [idle current model](../return-ripple/index.html). Use the same local model cache as ../return-match.

## Process
Run command.py with the cache root and choke:2 choke:1 cross:4 cross:3. Repeat with --check. Rebuild each deck. Compare its first 18 cycles with the independent 20 kHz level record. Keep the full drive and both output voltages.

## Outputs
Save circuit files and node traces in the driven directory of the local model cache. Keep only checked model results in ../evidence. Keep release and hardware verification false.

## Human check
Compare the same 1,000 pF, 0.7 Ω endpoint before and after changing both LC pairs. Identify each capacitor current by its own leg. Separate the ideal switching assumption from bench results.

## Switching and revised grades

Use aligned.py for the initial symmetric pulse and currents.py for cycles 14 through 18. Run review_pwm.py with the cache root. Repeat with --check. Use fitted.py and fit_review.py for the three-grade trial. Keep the issued carrier and the proposed resistor grades distinct. Run fit_hold.py for the revised 600-step uninterrupted averaged run. Use analog.py to capture the longer analog command. Keep the local models and node traces in the cache.

## Short-run tables

Run readings.py to compare the [two tables](../driven.html) with all 90 individual cycle levels and the current maxima. The 10 ns switching traces cover only 18 cycles. Check the separate startup peaks before estimating steady heat.
