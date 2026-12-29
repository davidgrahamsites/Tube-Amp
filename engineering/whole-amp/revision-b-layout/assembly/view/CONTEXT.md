# Inspect the mockups

Integration owns this part of the [assembly review](../CONTEXT.md).

## Inputs
The data in ../evidence, actual KiCad geometry and assembly proposal.

## Process
Draw the source boards and proposed assembly separately. Keep interactions local and offline. Do not infer fit from the camera.

## Outputs
Open index.html on a desktop and select a board or wiring group.

## Human check
Rotate the Power board. Hide components. Find J1102 on the component side and check the warning for the earlier mating system.

## Refresh an existing review
Keep the original STEP files. Use pack.py for an intentional refresh from KiCad. Pass --panel, --power or --reverb followed by an empty temporary folder to update one board. Save the KiCad export there. Keep only the viewer packet and receipt in ../evidence. The viewer reads the fitted power trial, the earlier Main and the separate T05 development study. The earlier Power board is available from the assembly file list.

Use Node with three 0.180.0 and esbuild 0.25.11 on NODE_PATH. Use `node bundle.cjs --save` to rebuild the local runtime files. The scene modules handle the board layers, the pair, the hardware and the removable plugs separately. Check third-party.txt before changing dependencies.

Set PP to a package.json that resolves Playwright. Set CH to headless Chromium. Run capture.cjs and then sheet.cjs for the stills and the four-board gallery. Run hardware-check.cjs and plug-check.cjs for the hardware and mating positions. Run verify.cjs for the engineering pages. Use --save when replacing the intended evidence. Recheck without --save. Test on desktop only. Keep Chrome in the background.
