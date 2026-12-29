# Scope Link

## Inputs

FB-268, FB-288–291, FB-293, FB-295, FB-298, FB-301, FB-303, FB-338, FB-339 FB-346–349, FB-351 and FB-352. Use the Siglent SDS1062CM, Rigol DG1022 and GW Instek GPD-3303S with the Apple Silicon Mac.
See [setup and evidence](setup.html) for the exact model's documented connection.

## Process

Build with [build/build.sh](build/build.sh). The [app](app/CONTEXT.md) owns the
window and controls. The [session](session/CONTEXT.md) owns live polling,
recovery, panel actions and reply interpretation. Run the offline
[fault checks](checks/CONTEXT.md) separately from the hardware checks.
The [transport](transport/CONTEXT.md) owns USB discovery and communication.
The [audio generator](audio/CONTEXT.md) supplies test signals through a
detected built-in headphone jack.

The [Tests worksheet](bench/CONTEXT.md) owns the T05 calculations, local draft
and record export. The app presents the [Mable test steps](setup.html#tests).
No test step changes the instrument or generator.

## Instrument control · FB-346–349

Use [Instruments](setup.html#instruments) for automatic monitoring and one test
sequence. The window and the command share RunPlan, AutomatedRun and BenchLog.
Only Drive can start an output. Keep the Mable worksheet separate.
Rebuild with the app factory. Run the offline checks before a hardware test.
Preserve a dated result in evidence. Distinguish USB reads, simulated switching
and powered checks. The requested workflow returns readings to the active chat.

The [direct sweep](sweep/CONTEXT.md) uses the same drivers. It owns the bounded
CH1 audio run, evidence analysis and chart. See the [measured response](setup.html#sweep).

FB-353 through FB-360 cover the [instrument displays](setup.html#screens) and add one to four repeated tests to the Scope Link
menu. Use the [sweep module](sweep/CONTEXT.md) for acquisition and analysis.
Keep the [repeat record](evidence/2026-12-23-repeats/CONTEXT.md) separate
from the original reference and any interrupted attempt.

FB-361 investigates the [100 Hz dip](evidence/2026-12-23-dip/index.html).
The first range test used the same direct CH1 connection throughout.

FB-362 repeats this check five times on [Rigol CH2](evidence/2026-12-25-rigol-ch2/CONTEXT.md).
The Siglent stays on CH1. Keep interrupted records apart from complete sets.

FB-368 checks whether the dip levels off. Use the [CH2 drift check](evidence/2026-12-25-ch2-trend/CONTEXT.md)
for the time comparison across both sets of five.

FB-369 checks the same signal after a longer wait. Compare [all 15 passes](evidence/2026-12-25-ch2-recheck/CONTEXT.md).

FB-370 compares the [return to Rigol CH1](evidence/2026-12-25-ch1-return/index.html)
with CH2 passes 11–15. Keep Siglent CH1 fixed.

FB-371 compares the [two Siglent inputs](evidence/2026-12-25-siglent-ch2/index.html).
Use the [input comparison](sweep/CONTEXT.md) with Rigol CH1 fixed.

FB-380 compares [Rigol CH2 to Siglent CH2](evidence/2026-12-25-ch2-to-ch2/CONTEXT.md)
with the prior two sets on Rigol CH1. Use the [direct BNC procedure](sweep/CONTEXT.md).
Use the [matched transformer sweeps](transformer-sweep/CONTEXT.md) for FB-476. Keep the two-probe voltage difference separate from direct BNC readings.

## Outputs

The build produces one signed Scope Link app at the requested output path.
Test reports belong in the acceptance section of setup.html. Keep the
representative [bench capture](evidence/CONTEXT.md) apart from app resources.

## Human check

Connect the exact unit in Computer mode and use Connect. Confirm the firmware
matches the instrument and Live follows changes to the built-in calibration trace.
Compare Fast CH1 with Screen. Open Measure, check the [five menu rows](setup.html#remote)
beside the fast trace and restore the original menu. Confirm Fast CH1 remains selected.
