# Carrier acceptance tools

The carrier reviewer owns the checks. Do not change electrical intent inside the review.

## Inputs
Use [the physical pin list](../design/parts.py), the local libraries, KiCad CLI and the native candidate.

## Process
Export the resolved XML and compare component identities, labels and physical net membership. Include the open sync pin and repeated exposed pad. Inspect native ERC, DRC and the rendered pages. Record the project hashes and open risks separately.

## Outputs
Save signed input identities, geometry and findings in [the evidence folder](../evidence/CONTEXT.md). Use a private cache for transient exports. Keep fabrication and hardware flags false.

## Human check
Read the actual unconnected pins and rule findings. Trace each terminal independently. Compare every claimed package with its orderable drawing.
