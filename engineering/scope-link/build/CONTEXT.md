# App factory

## Inputs

The native app, session, transport, icon and a local Apple Silicon libusb
installation. Use rsvg-convert at build time to render the existing
[Mable drawing](../../component-selection/current-build/mable-probe/hookup.svg)
directly into the signed bundle. Keep the compiler cache in the staging directory.
The caller supplies an absolute output path.

## Process

Compile in a staging directory. Embed the libusb runtime and its license.
Sign and verify the app before replacing the previous Scope Link at that path.

Version 1.0 includes the local bench command in the same executable. Include
the serial bridge and Swift instrument ports. Compare the signed bundle icon
with assets/ScopeLink.icns and run bench scan from Contents/MacOS/ScopeLink.

Version 1.1 includes the shared sweep module. Only the standalone helper
sets SWEEP_TOOL. The installed app uses its existing entry point and icon.
The app reads user records from Documents. No test data ships in the bundle.

## Outputs

One current app at the supplied path. Temporary build files are removed.

## Human check

Open the app and confirm the Dock icon shows the oscilloscope trace.
