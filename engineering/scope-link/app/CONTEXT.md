# Mac window

## Inputs

The session module's LiveFeed, the user's panel actions and GeneratorState.

## Process

Enter each ± limit in the displayed units in Tests. BenchPanel and BenchLevel
show the results calculated by the worksheet. Keep live data separate.
Display the latest verified screen image or selected channel record. TraceDisplay
retains the min and max per plotted column. Display the age of a delayed
frame using a separate clock. ScopePanel routes user actions to LiveFeed.
ScopeMenu places F1–F5 beside the matching image rows in Screen. In Fast it
shows the instrument's menu snapshot next to the active trace. Keep the
snapshot time separate from the waveform time. Confirm Auto and Default.
Present the generator controls beside the scope. Keep output off until Start
Output. Stop when the headphone route disappears or the window closes.
Use the physical ImageGen reference for faceplate styling. Build the display,
waveform keys, rotary controls and editable fields with native views.

Tests uses BenchPanel for navigation, BenchLevel for sequential voltage
readings and OtherBenchChecks for later fixtures. BenchGuide shows the existing
wiring illustration or the live view. BenchNotebook joins the worksheet to
the file dialogs and clipboard. The optional capture button freezes one frame
without issuing a command. Keep the generator off when opening Tests.

InstrumentsPanel refreshes device snapshots after connection. RunSheet passes
a reviewed plan to AutomatedRun. RunGuard turns normal quit into a Stop request
during a test. BenchCommand and RunCommand accept bounded local commands.
A JSON plan alone is a preview. Check the monitor timestamps advance without
clicks. Run a monitor test and verify the window restores connected instruments.

The app menu and Instruments panel both open SweepSheet. SweepModel runs
one to four direct sweeps. It releases the live scope and Rigol sessions before
testing. RunGuard handles Stop and normal quit. SweepChart overlays the selected
reference. Show Test Records opens the local history. Keep the Rigol in local
control after a sweep. Restore the earlier scope view if it was connected.

## Outputs

A desktop window, a copyable USB report, and on request a screen image or
raw CSV on the clipboard or at the user's chosen path.

## Human check

Launch the signed app without a scope. Scan USB and confirm the window
can report a missing instrument with live capture disabled.
With the tested SDS1062CM attached, start Live and compare the update
timestamps with the [measured rates](../setup.html#fast). Confirm a manual
stop leaves the last record paused and the panel disabled. In Fast CH1,
use View menu and check the row alignment. Hide the strip and verify
that the scope still displays the same menu.
