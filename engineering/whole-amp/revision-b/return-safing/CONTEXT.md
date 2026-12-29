# T05-F power loss and stored charge

The return protection reviewer owns this separate circuit study. The carrier owner controls drawings and release decisions.

## Inputs
Read the [F pin map](../../return-carrier/revision-f/evidence/intent.json), [board check](../../return-carrier/contact.html), [installed gain](../../return-carrier/installed.html), [first loss study](../transition-fix/index.html), [passive check](../transition-fix/bleed.html) and [China sourcing decision](../../../../brain/records/DEC-023-china-sourcing.md).

## Process
Keep the sealed board and all prior records unchanged. Use low-load calculations on the saved inputs. Check time, charge and voltage separately. Test the normal linear transfer with the U2 input limits. Keep every conditional assumption explicit.

## Outputs
Read [the study](index.html) and [the evidence contract](evidence/CONTEXT.md). No change to drawings, hardware, instrument settings, sourcing status or release authority follows from this work.

## Human check
Trace each open switch and its remaining charge path. Force both manual arms closed during loss. Compare the last U1 supply interval with the time needed to discharge C2. Check both U2 pins against both limits.

## Ownership and entry points
The project coordinator owns the handoff, engineering reader index, journal and catalogs. This folder owns the comparison only.

- [index.html](index.html) explains automatic cutoff and the remaining startup and electrical risks.
- [fit.html](fit.html) compares differential transfer, package and board effects, and two trim methods.
- [parts.html](parts.html) gives the current budget, maker limits and China sourcing holds.
- [records.py](records.py) checks the F board seal, net identities and reference files. [offers.py](offers.py) reads named public item pages only when explicitly called with `--sample`. It skips every saved model. Leave the archived supplier records unchanged during replay.
- [bias.py](bias.py), [charge.py](charge.py) and [cutoff.py](cutoff.py) own the follower bias, charge and power bounds.
- [loading.py](loading.py) models the two U2 inputs. [fitted.py](fitted.py) solves the carrier. [variation.py](variation.py) checks fixed adjustments. [calibration.py](calibration.py) solves the frequency ratio. [population.py](population.py) applies drift. [resistor_fit.py](resistor_fit.py) selects the R6 network.
- [trial.py](trial.py) coordinates the trim comparisons. [assess.py](assess.py) checks inputs and writes or verifies the single numeric record. [test_safing.py](test_safing.py) and [check_reader.mjs](check_reader.mjs) independently check the saved endpoints and pages.

## Local replay

Run in this folder. Use the existing Python environment with NumPy and existing Node Playwright installation. Do not launch a simulator. The page check uses a headless offline browser.

~~~sh
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
py="$HOME/Library/Caches/RenegadeEngineering/current/thermal313/bin/python3"
nice -n 15 "$py" -B assess.py --check
nice -n 15 "$py" -B -m unittest -v test_safing.py
nice -n 15 "$HOME/.nvm/versions/node/v24.15.0/bin/node" check_reader.mjs
"$py" -B "$HOME/.codex/skills/icm-check/scripts/icm_check.py" ../../../.. engineering/whole-amp/revision-b/return-safing
~~~

Use `assess.py --save` only after reviewing a deliberate change in this module or its reference sources. Replay `--check` after saving. A changed external receipt requires review before adopting a new basis. Inspect both the numerical decisions and the human report. Keep the active circuit untouched.

## Low-line and current follow-up
The [digital input check](logic.html) and [regulated feed comparison](feed.html) form a second study. The first study still describes two separate LED strings. The follow-up compares a single current-regulated LED string and two independent audio bypass gates. Read both fault lists.

- [logic.py](logic.py) owns the static control levels, passive command release and diode current estimates. [loss_logic.py](loss_logic.py) checks loss timing independently of MUTE. [logic_power.py](logic_power.py) checks control losses and removes the original U1 and command current once.
- [feed.py](feed.py) owns the whole-board current adapter. Its inputs include the F load rows, the prior U6 allowance, two matched supply steps and the published BD idle-current interpolation. It does no rectifier or thermal solve. [series.py](series.py) evaluates the lower-current LED option.
- [logic_offers.py](logic_offers.py) and [led_offers.py](led_offers.py) collected the separate public Chinese readings. Each refuses to overwrite its evidence. Keep new sensing parts, contacts and purchase decisions on hold.
- [logic_study.py](logic_study.py) owns the second offline receipt and both CSV tables. [test_logic.py](test_logic.py) checks current and heat independently, including all row keys and the failed controls.

Run the two added checks with the same local Python as above.

~~~sh
nice -n 15 "$py" -B logic_study.py --check
nice -n 15 "$py" -B -W error -m unittest -v test_logic
~~~

Use the `--save` option only after reviewing a deliberate basis change. The reader check now covers all five HTML reports. The first and second receipts have separate source lists.

## Handoff
Keep all baseline boards and supply allocations. Compare the reference series case at the carrier owner’s exact J2 voltage and disabled right channel. Do not grant startup permission. The detector can trip before a high MUTE level is guaranteed. Verify the separate Q1 and Q2 paths with the arm requests held on. Check the minimum LED current and actual logic-pin leakage. Send any matched power or cooling work to the board owner.
