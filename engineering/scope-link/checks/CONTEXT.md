# Scope Link session checks

## Inputs

Use the real [session](../session/CONTEXT.md), its Instrument interface and
the [CH1 image](../evidence/2026-12-12-ch1.png). Build with the same Apple
Silicon toolchain and libusb installation as Scope Link.
The offline reference table records the two-channel button and encoder IDs
from EasyDsoLib in [Siglent EasyScope V300R001B03D01P11](https://www.siglenteu.com/wp-content/uploads/2017/12/Siglent-EasyScope_V300R001B03D01P11.zip).
Running the checks requires no download.

## Process

BenchChecks tests overlap, touching limits, both loads, peak conversion,
drift, gain bounds, old drafts and saved reports. Use no physical devices.

SweepChecks also simulates a missed DG1022 OFF command and an output that stays
on. Check the command history for one query after each OFF, a three-attempt
limit and no ON command. This test cannot predict a physical switch failure.

Run `bash engineering/scope-link/checks/check.sh` from the project root.
LiveFeedChecks.swift supplies a test actor in place of the physical scope.
The transport is linked to compile the complete session, but the test
actor handles every call. The script removes its temporary build on exit.
Each panel action has an independent simulated scope. Compare the delivered
ID with the reference, require a single delivery and cancel a second queued
action on Stop. Verify that every action returns a new Fast CH1 trace.
F1–F5 and both Adjust directions must first reveal a menu beside that trace.
Ignore clicks until the menu arrives. The next deliberate click sends one
action only after a new display read confirms the same menu. The feed then
refreshes the menu. On Fast CH2, show and hide the menu strip
without pressing a hardware key. Both channels use synthetic trace samples.

Compare synthetic 60 × 215 RGBA menu strips in memory. Ignore flicker in
the first column and changing values below each label. Detect a changed
pixel in the header or any of the five labels. Reject missing or invalid data.
Exercise blank and disappearing rows. Check the numeric line as well when
comparing an actual Universal value adjustment. A dial sends a single step
even at a limit. An unchanged result never causes another write.

Use the CH1 screenshot and a second page made in memory by changing a
header pixel. Log the number of key writes at each display read. Check
that a changed page or Stop during the second read cancels F1. After an
acknowledged F1, fail one display read or delay the redraw. Allow one
extra read if the page looks unchanged. Warn if the read fails or both
pages remain unchanged. Never repeat F1. Verify the CH1 CSV sample codes
before and after each case.

BenchChecks uses practice numbers and a temporary directory. Exercise the
two end choices, the resistance limits, input order, sine conversion, drift,
draft recovery, exported record and duplicate destination. Compare the
original image and CH1 CSV byte for byte. Reject paused inputs and CH2.
Run the same checks with the production LiveFeed and a simulated instrument.

DeviceChecks verifies identities, status and channel decoding, setpoint guards,
write order, command arguments and bad replies. RunChecks drives the actual
sequence with in-memory ports and a simulated scope. Verify no writes in Monitor,
a two-frequency sweep, cancellation and independent cleanup on both instruments.
Keep the powered hardware check separate from the simulator.

SweepChecks replays the first 93 screens and raw traces. It checks all
31 means, timebases, frequency fields, the CSV shape, and rejection of an
idle signal, a flat trace, a wrong menu, a stale frequency and a partial run.

### Replay the Siglent CH2 screens · FB-371

From the Scope Link folder, compile the saved screen check with
`xcrun swiftc -D DIP_SCREEN_CHECK -swift-version 6 -warnings-as-errors -parse-as-library sweep/ScreenMeter.swift checks/DipScreens.swift -o "$tmp/DipScreens"`
in a temporary folder. Run `"$tmp/DipScreens" evidence/2026-12-25-siglent-ch2`.
It checks the input and scale on the original 23 screens plus the two off
screens for each completed run. It rejects the wrong input, a wrong range
and empty data. Save the result to screens.log in the evidence folder.
This tool has no USB connection.
### Replay the Rigol CH2 to Siglent CH2 test · FB-380

The main check compiles DipRouteChecks.swift separately. Test each channel
pair in read-only and measurement modes. Reject unknown arguments before
opening a USB device. The four paths must match the older names exactly.
For the new measurements, supply the earlier Siglent CH1 screen as the
negative control. Use the same DipScreens build above. Run
`"$tmp/DipScreens" evidence/2026-12-25-ch2-to-ch2 evidence/2026-12-25-siglent-ch2/initial.png`.
Expect 230 measurement screens and 20 entry and shutdown screens.

## Outputs

One PASS line per scenario plus panel counts, or a failure message and nonzero exit status.
The checks do not establish USB performance or instrument behavior.

## Human check

Confirm that the lostReply and swapped cases both pass. A lost reply
must never repeat a key, and a replacement scope must receive no reads.
Check for 43 of 43 panel actions and 7 of 7 actions that need a visible menu.
Confirm that menuCH2 passes with no hardware key delivered.
Check for the PASS line covering menu labels, live values and the flickering edge.
Confirm that changedBeforeWrite, stopBeforeWrite, failedResult, delayedResult
and unchangedResult pass in that order.
