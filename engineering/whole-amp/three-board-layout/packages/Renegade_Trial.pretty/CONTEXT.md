# TDK four-lead footprint

Owner: Renegade prototype integration.

Inputs: TDK B3277*M data sheet pages 3 and 12.

Process: Edit the native package in KiCad. Use its repeated pad numbers to join the two leads on each terminal.

Outputs: TDK_B32776M4476J000.kicad_mod.

Human check: Check 37.5 by 10.2 mm lead spacing, 1.2 mm wire and manufacturer hole tolerances before fabrication.

CB-144. ST_STPST10H100SB_DPAK.kicad_mod follows ST DS14177 Figure 10. Pins 1 and 3 are external anodes. The dedicated board routes join them.

CB-153. The two B3267 variants serve C920/C921 and C924/C925. B32774D4226K000 reserves the trial C923 body. Compare the printed lead span, finished drills and capacitor height to the eventual parts during prototype assembly.

CB-154. The Phoenix 1714971 uses the larger 12.5 mm drawing depth at JM904. Verify the 1.30 mm finished drill and the actual pin corners during prototype assembly.
