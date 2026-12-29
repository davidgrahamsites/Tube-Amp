# Scope session

## Inputs

ScopeUSB.h, requested ViewMode, Live state and individual PanelKey actions.

## Process

ScopeSession implements Instrument and serializes USB access. WaveTrace
owns raw samples and status labels. LiveFeed owns one read loop. The minimum
start interval is 65 ms for trace reads and 750 ms for screen reads.
Retry a fully received empty waveform after 90, 180, 340 and 600 ms at
most. Never repeat a panel command because a fresh trace is delayed.
Allow 60 ms after a complete screen. Refresh scales every 750 ms and on
channel or panel changes. Hold keys until a valid frame arrives. Send a
user action at most once and wait for the resulting read before enabling
another. Discard queued keys on interruption. On failure close the session,
wait 0.5 to 8 seconds between attempts and verify identity before resuming.

Keep Fast waveform reads and one-shot menu captures in the same loop.
Only a waveform counts as a new Fast frame. ScopeMenuLayout identifies
the LCD legends. A Fast F key or Universal turn without a menu only requests
a preview. Check the menu before each contextual press. Allow two seconds
for the check and four seconds from click to dispatch. Cancel a mismatched
action. Allow the LCD to redraw after a command. Read the new menu and
resume the selected channel. Recheck unchanged labels once. Never send the
key a second time for a redraw.

Rigol and Instek own the model commands and exact identity checks.
Rigol.off sends OFF, allows the switch to settle, then checks the requested
channel. It makes at most three attempts. The caller records each retry.
Never automatically retry ON.
BenchDevice serializes each live monitor. RunPlan validates all steps.
AutomatedRun holds the requested ports until shutdown. BenchLog writes
timestamped JSON lines, the plan and original CH1 or CH2 codes to a new folder.
Stop an offline run during a powered step and check both OFF requests. A failed
shutdown must name the output that needs inspection.

## Outputs

Connection state, screen or trace, frame count, last receipt time, last
content change, rate and any unconfirmed action. No automatic disk writes.

BenchCapture.take(from:) freezes one fresh Live screen image or running Fast CH1
trace for a bench record. It preserves the USB receipt time and frame number.
It exports the image or raw sample codes. Scale labels do not convert codes to
volts. Check that pausing Live prevents a new attachment.

## Human check

Move the calibration trace with the scope position knob. Confirm the next
image follows the physical display. Run [offline checks](../checks/CONTEXT.md)
to verify recovery from a busy reply, rejection of a different scope and
one-shot delivery of all 43 panel actions with Fast CH1 selected.
