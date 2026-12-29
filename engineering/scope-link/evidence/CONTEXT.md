# Scope Link bench evidence

## Inputs

Screen frames returned by the physical Siglent over the rear USB Device port.

## Process

Keep a representative frame as a lossless PNG. Record the firmware, display
settings and limits of the observation in [the setup guide](../setup.html#usb-observation).

See [23 December readings](2026-12-23-usb/CONTEXT.md) for the three-device
loop and [the automation check](2026-12-23-monitor/CONTEXT.md) for the startup timeout. The [next monitor run](2026-12-23-recheck/CONTEXT.md) completed. Compare each saved trace length and code range with its log line.
The Instek settings and its measured outputs occupy different fields.

Use the [direct loopback](2026-12-23-loopback/CONTEXT.md) for the first
physical signal check. Compare the on frames with the separate OFF check.

See the [direct sweep](2026-12-23-sweep/CONTEXT.md) for 31 frequencies and the clean display command check.

Use the [repeat check](2026-12-23-repeats/CONTEXT.md) for the four-run
comparison. Preserve incomplete attempts and the original reference separately.

The [100 Hz diagnostic](2026-12-23-dip/CONTEXT.md) compares range and
timebase changes without moving the BNC cable.

Use [Test B](2026-12-25-rigol-ch2/CONTEXT.md) for five repeats on
Rigol CH2. Keep the earlier Rigol CH1 record as a separate reference.

See [the CH2 drift check](2026-12-25-ch2-trend/CONTEXT.md) for the next
five passes and the ten-pass time comparison.

Use the [repeat check after the wait](2026-12-25-ch2-recheck/CONTEXT.md) for the
third group of five passes and the full 15-pass comparison.

Use the [CH1 return comparison](2026-12-25-ch1-return/index.html) for five
CH1 passes and five CH2 passes. Keep both excluded and completed records.

Use the [Siglent input comparison](2026-12-25-siglent-ch2/index.html) for
the last five Siglent CH1 passes and two sets of five on Siglent CH2.
The Rigol source stays on CH1.
## Outputs

[CH1 screen on 12 December 2026](2026-12-12-ch1.png), returned by the USB
session during the three-frame check on firmware 3.01.01.22.

## Human check

Read the CH1 scale, time scale and frequency directly from the image.
Compare the yellow trace with the scope while Live is running.
