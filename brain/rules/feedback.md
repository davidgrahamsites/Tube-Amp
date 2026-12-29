---
id: RULE-MEM
type: rule-set
domain: cross-domain
status: documented
updated: 2026-11-20
---
# Continuous feedback and decision capture

User instruction: backfill the entire project, including materials and decisions, into ICM and keep collecting feedback and logging decisions as they occur. Owner: every active Renegade agent; the integration agent owns shared registers.

## At task startup
Read root CONTEXT.md, PROJECT_STATUS.md, brain/catalog/WORKSPACE.md and the task module's contract. Read recent events in brain/feedback/events.json and the relevant decision records. Current explicit user corrections override older proposals. Do not read unrelated projects.

## During work
1. Append each material requirement, correction, approval, cancellation or unresolved question to brain/feedback/events.json when it arrives, before dependent work. Use a stable FB identifier and the template. Preserve the user's wording in a short quote. Routine acknowledgements need no separate event unless they change authority or scope.
2. Record the source: conversation quote/locator or exact file. Unknown original dates stay null; recorded_on is the actual capture date. Backfilled summaries are not a complete verbatim chat archive.
3. Identify authority: user, supplier-as-relayed-by-user, engineer or measured evidence. Distinguish an accepted user choice, an implemented engineering change, a proposal and a test result. Do not convert one into another.
4. Resolve into the canonical home: product requirements -> Renegade_Codex_Handoff.md; dimensions -> engineering/whole-amp/mechanical/fit-register.json; component choice -> engineering/component-selection/coverage.json plus evidence; decision/evidence -> brain/records; native revision -> its engineering module. Link from the feedback event instead of maintaining a second set of requirements.
5. If a choice changes, append a superseding event and link it to the old one. Retain previous decisions and dated supplier observations. A closed feedback event means the record is incorporated, not that the amplifier is built or tested.
6. Separate a new clarification from permission. Work within existing authorization; no repeat confirmation for ordinary reversible record or design work. Mail still requires the user's chirp-and-immediate-confirmation procedure. No order or fabrication upload is implied.

## At meaningful checkpoints and turn end
Update the relevant decision/evidence record, material route and PROJECT_STATUS.md if state changed. Rebuild both catalogs; validate feedback IDs, source paths, selected revision and duplicate reference coverage. After code, UI, moves or architecture edits, run the scoped ICM check and relevant project checks. Save outstanding items and the next concrete action before compaction/handoff.

## Scope and limits
This is a persistent workflow for future active project sessions. It does not claim background monitoring of Mail, WeChat or other chats. Capture externally supplied feedback when the user supplies it or an authorized task retrieves it. Measurements are evidence only when actually reported; instructions to measure are not measurements.

## Progress reports

FB-221. During active amplifier work, report each change in measured progress in the chat. Show signed-off prototype tasks out of the 18-task queue and the percentage, followed by finished cases out of the current bounded check and its percentage. State passes and failures separately. Where a task has no defined case count, report its last completed deliverable. Milestones differ in effort. Approval, fabrication and physical commissioning count when their own evidence is recorded.

FB-222. Give each percentage a signed change in percentage points from the last chat report for that measure. Calculate the change from the underlying fractions before rounding. Show +0.0 when the count is unchanged. At the first report for a new check, identify its baseline. If the scope changes, state both denominators. Save the last reported counts in PROJECT_STATUS.md so a resumed chat uses the same comparison.

FB-223. Use a four-column table in every interim and final progress report. Use Progress measure, Complete, Change and Verified count as the headings, in that order. List the overall build plan first and name the current check on the second row. Use one decimal place for percentages and signed changes in points. Put completed counts and pass results in the final column. Use the latest verified values.

FB-449. The owner repeated the request for percent complete during the board and heat review. Continue the FB-221 through FB-223 table with each progress update. Save each measure separately when bench work and design checks run in parallel.
FB-461. The owner asked for percent complete on the long-running work as a group. Keep the four switching calculations together in the current check. Report their summed cycles separately from acceptance results and from board heat case counts.

FB-468. Show how close the whole amplifier is to a working prototype. Tie the current check to the numbered task, the work left before board release and the next physical step. Keep the full-plan count first. Show the stage counts when available. Label any new baseline. Never convert case counts or task counts to elapsed time.

FB-250. When drafting a supplier message in Chinese, put a matching English translation above it so the owner can review the message before sending.

FB-262. Once a supplier acknowledges a request and assigns follow-up, wait. Avoid repeated requests and routine acknowledgement drafts. If the owner asks for a reply, address material new information or questions.

FB-367. Use American English in new and revised work. Use month, day and year in human-readable dates. Preserve original source text and machine date formats.

## Human check
The user can edit any ledger entry or linked decision. Surface a conflict only when it materially affects the next action; otherwise preserve uncertainty and continue independent work.

## Generated-copy retention — user decision, 2026-11-22
Keep at most one manual before/previous copy per app, build, export or site; replace it and remove the older copy in the same operation. A factory that creates a full copy on each run must prune to its newest three copies. After a release is installed, retain receipts, logs and screenshots in evidence rather than the installed app/site build. These rules do not authorize deleting project sources, recordings or other user data. Apply to future generated snapshots; distinguish editable engineering project revisions from disposable generated exports before any cleanup.

## Background previews

FB-451. December 26, 2026. Run automated browser checks headlessly. Never open Google Chrome in the foreground or bring it to the front unless the user explicitly asks. Keep previews in the background. Leave the owner’s active windows and tabs alone. Apply this to all delegated work.

## Amplifier engineering scope

FB-452. Skip phone and mobile viewport tests for the amplifier. Focus on the circuits, layout, current, heat and physical fit. Use the desktop reader headlessly for report checks. Report engineering case counts separately from physical signoff.

FB-453. Explain what ends each simulation. Give a fixed case count or circuit stop time. Connect each result to a board change or a bench check. Do not count extra runs as build progress.
