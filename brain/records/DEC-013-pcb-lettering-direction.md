---
id: DEC-013
type: decision
domain: pcb
status: documented
updated: 2026-11-22
---
# Connected angular GoodGaryAmps lettering

User direction: retain the bold slanted character of the supplied alphabet, join letters in a cursive manner, and make the result more square than the first rounded preview. Use 45-degree turns resembling PCB traces. Intended application is etched PCB lettering; ground-plane placement is tentative (user: “i guess in the ground plane”).

## Task card and scope
Owner: active lettering agent. Inputs: supplied alphabet and first generated connected preview. Output: revised visual concept only. Process: image-generation preview; keep engineering geometry separate. Done: display a legible connected angular specimen. Effort: one concept iteration. Human check: user judges lettering shape before vector preparation.

## Engineering handoff
No PCB was modified. Final dimensions, stroke widths, layer, positive copper versus clearance lettering, placement and manufacturer limits remain undecided. Before integration, prepare editable outlined vectors and review actual board clearances and return paths. A generated picture is not fabrication artwork or a ground-plane design approval.

Source: current conversation, 2026-11-22.

## Exact lettering correction

User correction, 2026-11-22: “But I want it to say "GoodGaryAmps"”. Exact text is GoodGaryAmps, preserving capital G, G and A with no spaces. This supersedes the assistant-selected Renegade sample text; retain the square connected style and 45-degree corners. Revised preview is a concept, not fabrication geometry.

## Approval and build-chat handoff

User, 2026-11-22: “ok, send this to the "build original tube amp" chat to be placed in the ground plane, it's ok if it's placed there in Negative”. The GoodGaryAmps concept is approved for ground-plane integration; negative lettering (letter-shaped copper clearance) is acceptable. This supersedes the earlier tentative placement status. Exact placement and fabrication geometry remain the build owner's implementation work.

[Approved reference](../../sources/pcb-lettering/GoodGaryAmps-approved-concept.png). Destination: Build original tube amp with reverb, chat 01a1caa2-c292-7533-beb0-19e3a8d928b7.
