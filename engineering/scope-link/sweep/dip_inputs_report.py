"""FB-371. Publish a checked input comparison from saved raw traces. No USB access."""
import argparse
from html import escape
from pathlib import Path

from dip_inputs import compare, save
from dip_inputs_plot import publish
from dip_tables import db, signed, record


def group_rows(checks):
    parts = []
    limit = checks['complete_ch2']
    label = 'CH2 · 6 only' if limit == 6 else f'CH2 · 6–{limit}'
    base = checks['ch1']['mean_dB']
    groups = (('CH1 · 1–5','ch1'), ('CH2 · 1–5','ch2_first'), (label,'ch2_second'))
    for label, key in groups:
        g = checks[key]
        difference = signed(g['mean_dB']-base) if key != 'ch1' else 'Reference'
        if key == 'ch2_second' and limit == 6:
            parts.append(f'<tr><th>{label}</th><td>{db(g["mean_dB"])}</td>'
                         f'<td>{difference}</td><td>—</td><td>—</td></tr>')
            continue
        parts.append(f'<tr><th>{label}</th><td>{db(g["mean_dB"])}</td>'
                     f'<td>{difference}</td><td>{db(g["spread_dB"])}</td>'
                     f'<td>{signed(g["change_dB"])}</td></tr>')
    return ''.join(parts)


def settings_table(blocks):
    labels = ('First reading', 'Range change', 'Return', 'Longer trace')
    result = []
    for label, b in zip(labels, blocks):
        result.append(f'<tr><th>{label}</th><td>{b["mV_per_div"]}</td><td>{b["ms_per_div"]}</td>'
                      f'<td>{db(b["ch1_dB"])}</td><td>{db(b["ch2_first_dB"])}</td>'
                      f'<td>{db(b["ch2_second_dB"])}</td><td>{signed(b["second_minus_first_dB"])}</td></tr>')
    return ''.join(result)


def interrupted(items):
    if not items:
        return 'All ten new runs finished on the first attempt.'
    links = []
    for item in items:
        url = (Path(item['folder'])/'readings.log').as_uri()
        off = (Path(item['folder'])/item['off_evidence']).as_uri()
        detail = ''
        if 'shutdown_utc' in item:
            evidence = Path(item['folder'])/'recheck'
            first = escape((evidence/'shutdown.log').as_uri())
            second = escape((evidence/'second-read.json').as_uri())
            detail = (f' USB communication failed after {item["completed_steps"]} steps. '
                      f'The first shutdown could not be confirmed. A <a href="{first}">separate off command</a> '
                      f'confirmed both outputs off at {item["shutdown_utc"][11:19]} UTC. '
                      f'A <a href="{second}">second read</a> confirmed both off at {item["recheck_utc"][11:19]} UTC.')
        if 'recheck_Hz' in item:
            detail = (f' A separate read before restart found Rigol CH1 set to '
                      f'{item["recheck_Hz"]:g} Hz with both outputs off.')
        links.append(f'<a href="{escape(url)}">{escape(item["last_line"])}</a>{detail} '
                     f'<a href="{escape(off)}">Output flags</a>')
    noun = 'attempt' if len(items) == 1 else 'attempts'
    return f'Excluded {len(items)} incomplete {noun} from the means. ' + ' · '.join(links)


def page(rows, checks, conclusion):
    details = checks['passes']
    new = details[5:]
    sample = rows[5]
    primary = checks['blocks'][0]
    readings = ''.join(record(dict(r, run=f'CH{r["scope"]} · {r["run"]}'), c)
                       for r, c in zip(rows, details))
    cross = max(abs(r['ac_rms_dB'] - r['level_dB']) for r in rows)
    mean1 = primary['ch2_first_dB']
    mean2 = primary['ch2_second_dB']
    count = checks['complete_ch2']
    last = 'CH2 · 6 only' if count == 6 else f'CH2 · 6–{count}'
    status = ''
    if checks['partial']:
        status = (f'<p><strong>Paused after {count} of 10 CH2 passes.</strong> '
                  f'The second set contains {count-5} of five readings. Only complete passes enter the chart. '
                  'After a USB interruption the owner reported a black Rigol screen, no lights and no fan. '
                  'The Mac no longer detected the Rigol. The cause remains unknown. Leave the test paused.</p>')
    restart = checks.get('restart')
    if restart:
        status += (f'<p><strong>Interruption within the second CH2 set.</strong> '
                   f'Pass 7 started {restart["gap_min"]:.2f} minutes after pass 6 shut down. '
                   f'At 100 Hz the level changed from {db(rows[10]["level_dB"])} dB to {db(rows[11]["level_dB"])} dB. '
                   f'The mean of passes 7–{count} was {db(restart["mean_since_dB"])} dB. '
                   f'The second set includes pass 6 and {count-6} complete passes after the restart. '
                   f'The cause of the interruption remains unknown.</p>')
        status += (f'<p>After the owner reported that the equipment was working again, the '
                   f'<a href="resume.json">Rigol readback</a> showed both outputs off and CH1 at '
                   f'{restart["initial_vpp"]:g} Vpp. The driver set and checked 0.200 Vpp before enabling CH1. '
                   f'The <a href="resume.png">Siglent screen</a> showed CH2. '
                   f'The six <a href="resume-reference.json">earlier CH2 records</a> matched the saved trace checksums and levels.</p>')
    return rf"""<!doctype html>
<html lang="en-US"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Siglent CH1 and CH2 · Rigol CH1 fixed</title>
<link rel="stylesheet" href="../../../../docs/engineering-reader/assets/katex/katex.min.css">
<script defer src="../../../../docs/engineering-reader/assets/katex/katex.min.js"></script>
<script defer src="../../../../docs/engineering-reader/assets/katex/auto-render.min.js"></script>
<script defer src="../../../../docs/engineering-reader/assets/math.js"></script>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#ecf2f6;color:#193047;font:17px/1.52 system-ui,sans-serif}}
main{{background:white;max-width:1220px;margin:auto;padding:clamp(14px,4vw,50px)}}
header{{color:#386080;letter-spacing:.08em;font-size:.86rem;font-weight:700}}
h1,h2{{color:#0b2337;letter-spacing:-.026em;line-height:1.13}}
h1{{font-size:clamp(2rem,4.4vw,3rem);margin:.38em 0}}h2{{margin:1.5em 0 .5em}}
aside{{background:#e6f6fa;border-left:4px solid #007387;padding:1rem 1.25rem;font-size:1.14rem}}
p{{max-width:90ch}}a{{color:#005f87;text-underline-offset:.16em}}figure{{margin:1.3rem 0}}
img{{width:100%;display:block;border-radius:10px}}figcaption,footer{{margin-top:.6rem;color:#455d70;font-size:.94rem}}
.scroll,.katex-display{{overflow-x:auto}}table{{width:100%;font-size:.92rem;border-collapse:collapse;font-variant-numeric:tabular-nums}}
td,th{{padding:.62em .72em;text-align:right;white-space:nowrap;border-bottom:1px solid #daebf0}}
thead,tr:nth-child(even){{background:#f2f7fa}}th:first-child,.links{{text-align:left}}.links{{white-space:normal;min-width:160px}}
.runs tbody tr:nth-child(6),.runs tbody tr:nth-child(11){{border-top:2px solid #5d90a5}}
footer{{margin-top:2rem;border-top:1px solid #cadbe5;padding-top:.8rem}}
</style></head><body><main>
<header>SCOPE LINK &nbsp; / &nbsp; DECEMBER 25, 2026 &nbsp; / &nbsp; FB-371</header>
<h1>Compare the two Siglent inputs</h1>
<aside>{escape(conclusion)}</aside>{status}
<p>Rigol DG1022 CH1 supplied every signal. The labels CH1 and CH2 below identify the <strong>Siglent SDS1062CM inputs</strong>. Use the first 50 mV/div and 5 ms/div group for the main comparison.</p>
<figure><a href="inputs.png"><img src="inputs.png" alt="Siglent readings at 100 Hz, with mean levels from 80 to 160 Hz for each set."></a>
<figcaption>The plot aligns the five positions in each set. The sets ran at separate times. Each level is relative to the 1 kHz reference from the same pass and scope setting.</figcaption></figure>
<p><a href="inputs.png">Full-size plot</a> · <a href="inputs.csv">All {len(rows)} complete passes</a> · <a href="audit.json">Verification record</a> · <a href="../2026-12-25-ch1-return/index.html">CH1 baseline</a></p>
<h2>Check the change at 100 Hz</h2>
<div class="scroll"><table><thead><tr><th>Input · passes</th><th>Level (dB)</th><th>Change from CH1 (dB)</th><th>Spread (dB)</th><th>Last less first (dB)</th></tr></thead>
<tbody>{group_rows(checks)}</tbody></table></div>
<p>Each complete set shows the mean of five passes. A single reading has no spread or trend. Spread is the difference between the highest and lowest values. A positive change means a shallower dip.
The first CH2 pass started {checks['gap_min']:.2f} minutes after the last CH1 shutdown. The two CH2 sets were separated by {checks['break_min']*60:.1f} seconds from shutdown to the next start.
The input, BNC contact and time changed together. No temperature was recorded. These readings alone cannot isolate the cause.</p>
<h2>Compare matching scope settings</h2>
<div class="scroll"><table><thead><tr><th>Group</th><th>mV/div</th><th>ms/div</th><th>CH1 (dB)</th><th>CH2 · 1–5 (dB)</th><th>{last} (dB)</th><th>CH2 change (dB)</th></tr></thead>
<tbody>{settings_table(checks['blocks'])}</tbody></table></div>
<p>The last column subtracts the first CH2 mean from the available result for the second set. The third group returns to the original range. The fourth doubles the record length in time.</p>
<h2>Repeat the measurement</h2>
<p>Use the direct BNC connection from Rigol CH1 to the selected Siglent input. Use a 200 mVpp sine wave, 0 V offset and High Z. Use DC coupling and 1× on the scope. Keep the amplifier and Instek out of the circuit.</p>
<p>The first group starts at 1 kHz. It steps through 80, 90, 100, 110, 125 and 160 Hz. It repeats 1 kHz and 100 Hz.
The full pass has 23 steps. Each step supplies three accepted traces of 15,000 samples. Use the <a href="../../sweep/CONTEXT.md">procedure</a> for the complete sequence.</p>
<h2>Calculate the level</h2>
<p>Fit a sine and a constant offset to each accepted trace. Average the six fitted RMS readings at 100 Hz and at 1 kHz for each pass in the first group. For CH2 pass 1, divide the two mean amplitudes in scope codes.</p>
\[ L = 20\log_{{10}}\left(\frac{{{sample['rms100']:.6f}}}{{{sample['rms1000']:.6f}}}\right) \approx {sample['level_dB']:.5f}\ \mathrm{{dB}} \]
<p>Average unrounded dB readings within each set. Compare the available second set with the first five CH2 passes.</p>
\[ \Delta L = ({mean2:.7f})-({mean1:.7f}) \approx {mean2-mean1:+.5f}\ \mathrm{{dB}} \]
<h2>Trace each pass</h2>
<p>Start times are UTC. Minutes count from the first CH1 pass. The two amplitude columns show scope codes.
The AC RMS cross-check removes the mean in software. The input stayed DC coupled. The largest difference between the two methods was {cross:.5f} dB.</p>
<div class="scroll"><table class="runs"><thead><tr><th>Input · pass</th><th>Start UTC</th><th>Min</th><th>100 Hz</th><th>1 kHz</th><th>Sine fit (dB)</th><th>AC RMS (dB)</th><th>Original files</th></tr></thead>
<tbody>{readings}</tbody></table></div>
<h2>Verify the records</h2>
<p>The replay checked {checks['raw_trace_count']:,} distinct traces. The new passes accepted {sum(p['accepted'] for p in new)} traces and rejected {sum(p['rejected'] for p in new)} individual captures on timing.
A moving average over one tenth of a cycle located edges. The amplitude calculation used original samples.
{interrupted(checks['excluded'])}</p>
<p>Both Rigol outputs read off before and after every complete pass. The driver sent the local control command.
After each new pass the Siglent returned to 25 ms/div and 50 mV/div on CH2.</p>
<p><a href="initial.png">Initial scope</a> · <a href="probe.png">DC and 1×</a> · <a href="trigger.png">CH2 trigger</a> · <a href="entry.png">CH2 measurements</a> · <a href="entry.json">Initial output flags</a> · <a href="screens.log">Screen checks</a></p>
<h2>Vocabulary</h2>
<p><b>DC coupling</b> includes the steady voltage. <b>High Z</b> means a high impedance load.
<b>Vpp</b> is peak-to-peak voltage. <b>RMS</b> means root mean square. A <b>code</b> is one digitizer count.
<b>dB</b> means decibels. <b>mV/div</b> sets the vertical scale. <b>ms/div</b> sets the time scale.</p>
<footer><a href="../../setup.html">Scope Link</a> · <a href="procedure.txt">Tool versions and source checksums</a> · <a href="driver-checks.log">Offline checks</a> · <a href="attempts.txt">All starts</a> · <a href="complete.txt">Complete CH2 passes</a></footer>
</main></body></html>
"""


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('previous', type=Path)
    cli.add_argument('current', type=Path)
    cli.add_argument('--data-only', action='store_true')
    cli.add_argument('--partial', action='store_true', help='Show only complete passes from a paused second set')
    args = cli.parse_args()
    dest = args.current.resolve()
    rows, checks = compare(args.previous, dest, partial=args.partial)
    save(rows, checks, dest)
    publish(rows, dest, partial=args.partial, restart=checks.get('restart'))
    if not args.data_only:
        conclusion = (dest/'interpretation.txt').read_text().strip()
        if not conclusion:
            raise ValueError('Review the measurements first.')
        (dest/'index.html').write_text(page(rows, checks, conclusion))


if __name__ == '__main__':
    main()

