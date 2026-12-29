# T05-C filter capacitance

The return design owner maintains this separate electrical study. Keep every native board and the owner's effects loop tests unchanged.

## Inputs
Read [the sealed board](../revision-c/board/T05_Return.kicad_pcb), its [proof](../revision-c/evidence/CONTEXT.md), [the revised filter](../../revision-b/fit-set/CONTEXT.md) and [the carrier overview](../CONTEXT.md). Use the established LoopViz geometry reader, single-thread numerical environment and the external model cache. Start the field and circuit processes separately. Their older adapters use different modules named signals.

## Process
Use millimeters, picofarads and volts peak. Keep the carrier at the existing electrical test port.

1. Run test_charge.py. Use copper.py only for geometry. Use charge.py for dielectric charge. Run matrix.py CACHE and stress.py CACHE. Repeat stress.py with --check. Rebuild all 19 ordinary and six combined conditions after changing the field solver.
2. Run field_report.py CACHE. Use field_source.py for the small board and node interface. Use adjust.py for pair capacitance and the ideal follower equations. Run center.py CACHE for the fixed assembly screen. Repeat both reports with --check.
3. Use board_spice.py CACHE with the RAW and LOCAL cases in trials.py. Run common.py CACHE for FIXED and LONG. Repeat each group with --check. Use trials.py CACHE initial for the two unadjusted failures and both short fixed cases. Use pilot and held only after the matching runs finish. Repeat each issued result with --check.
4. Use capacitors.py CACHE --check to verify the saved China listings offline. Keep the seller identity, part code and package together. Do not treat a stock reading as a quote.
5. Run viewer.py and viewer.py --check. Use timing.js and timing.css for the calculator. Run node timing_test.cjs with the external screenshot directory and the normal headless reader environment. Keep the geometry, numerical circuit, data storage and user controls separate.

## Outputs
Read [the filter and calculator](../timing.html). Keep the field records, fit estimates, supplier evidence and verified runs in [evidence](evidence/CONTEXT.md). Store individual large waveforms outside the project.

## Human check
Follow U1 pin 3 to C9. Compare its ground and EQMID paths. Restore the 1,000 pF and 0.7 Ω setting. Confirm C7 + C8 need about 734.281 pF for a measured 47 pF C9. Compare the short and long limits separately. A calculated capacitor sum cannot verify hardware.

## Switching checks

Use offset.py, choices.py and resistor_screen.py for the separate estimates. Replay each named group in pulse_report.py through switched.py CACHE with the matching scenario keys. Run pulse_report.py CACHE fixed. Use drawn or separate only when every member is complete. Repeat each check with --check. Compare all five final cycles against the same circuit under an averaged command. Reject the fixed pair if any cycle falls below the 20 kHz limit.
