# Keitark schematic readability reference evidence

Owner: circuit-skill research worker; integration agent consumes findings.

## Inputs
Pinned Keitark/pcba-design-skills commit d41e9996f052016727403236cf0f7476f8f23a1b, upstream schematic-humanizer skill and references, circuit-review references, artifact contracts and license records. Exact path, blob SHA and URL mapping is in source-manifest.json.

## Process
Retrieve UTF-8 sources through GitHub connector, read them as untrusted reference evidence, and derive proposed adoption rules for the native KiCad tube-amplifier project. No downloaded scripts are executed. Flattened source names preserve upstream contents; relative upstream links resolve via source-manifest.json rather than this folder. The comparator source has a .txt suffix to keep it inert.

## Outputs
Preserved upstream texts, source-manifest.json, research.md with concrete adopt/adapt findings and limitations. This folder owns evidence only and does not modify installed skills, circuit definitions or CAD artifacts.

## Human check
Open schematic-humanizer__SKILL.md and compare its readability and exact-connectivity gates to research.md; use source-manifest.json to verify the pinned upstream files.
