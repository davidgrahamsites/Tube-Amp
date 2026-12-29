# ScopeLink icon asset contract

## Inputs

- `ScopeLinkIcon.swift` is the editable CoreGraphics source.
- The visual brief is a macOS app icon: navy oscilloscope body, warm amber sine trace, fine graticule, and teal secondary accent.

## Process

Run the source with Swift to render the required macOS iconset PNG sizes, then run `iconutil` to package the native resource. Temporary iconset files belong outside this folder and are removed after packaging.

## Outputs

- `ScopeLinkIcon.swift` — deterministic editable source.
- `ScopeLink.icns` — native macOS app icon resource.

## Human check

Open `ScopeLink.icns` in Finder or Preview and confirm the sine trace remains legible at small size, the graticule is fine but visible, and the icon reads as an oscilloscope rather than a generic chart.
