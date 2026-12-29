"""Publish the FB-370 comparison after offline verification. No instrument access."""
import argparse
from html import escape
from pathlib import Path
from statistics import mean
from dip_ports import compare,save
from dip_ports_plot import publish
from dip_tables import db, signed, record

GROUPS = (('First',50,5,'level_dB'),('Range change',100,5,'block2_dB'),
          ('Return',50,5,'block3_dB'),('Longer record',50,10,'block4_dB'))


def range_table(rows, parts):
    cells=[]
    for (name,mv,ms,key), part in zip(GROUPS,parts):
        first = [r[key] for r in rows[:5]]
        second = [r[key] for r in rows[5:]]
        cells.append(f'<tr><th>{name}</th><td>{mv}</td><td>{ms}</td>'
                     f'<td>{db(mean(first))}</td><td>{db(mean(second))}</td>'
                     f'<td>{signed(part["tone_dB"])}</td><td>{signed(part["reference_dB"])}</td>'
                     f'<td>{signed(mean(second)-mean(first))}</td></tr>')
    return ''.join(cells)


def detail(r,c):
    return record(dict(r,run=f'CH{r["channel"]} · {r["run"]}'),c)


def stopped(c):
    folder = Path(c['folder'])
    screenshots = sorted((folder/'readings').glob('*-unsettled.png'))
    links = [(folder/'readings.log','Log'),(folder/'readings'/'after.json','Output flags')]
    links.extend((p,'Scope screen') for p in screenshots)
    media = ' · '.join(f'<a href="{escape(f.as_uri())}">{text}</a>' for f,text in links)
    return (f'<li>{escape(folder.name)} · {c["completed_steps"]} complete steps. '
            f'{escape(c["last_line"])} {media}</li>')


def page(rows, checks, conclusion):
    previous, current = checks['ch2'],checks['ch1']
    old,new = previous['mean_dB'],current['mean_dB']
    delta = checks['difference_dB']
    elapsed = rows[5]['elapsed_min']-rows[4]['elapsed_min']
    example = rows[5]
    details = checks['passes']
    flags = sum(c['raw_period_flags'] for c in details[5:])
    rejects = sum(c['rejected'] for c in details[5:])
    worst = max(abs(r['trim_shift_dB']) for r in rows)
    outliers = sum(r['over8_100']+r['over8_1000'] for r in rows[5:])
    excluded = ''.join(stopped(c) for c in checks['excluded'])
    attempts = f'<ul>{excluded}</ul>' if excluded else ''
    table = ''.join(detail(r,c) for r,c in zip(rows,details))
    return rf"""<!doctype html>
<html lang="en-US"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rigol CH1 versus CH2 · 100 Hz bench check</title>
<link rel="stylesheet" href="../../../../docs/engineering-reader/assets/katex/katex.min.css">
<script defer src="../../../../docs/engineering-reader/assets/katex/katex.min.js"></script>
<script defer src="../../../../docs/engineering-reader/assets/katex/auto-render.min.js"></script>
<script defer src="../../../../docs/engineering-reader/assets/math.js"></script>
<style>
*{{box-sizing:border-box}}body{{background:#eff4f8;color:#173146;font:17px/1.55 system-ui,sans-serif;margin:0}}
main{{background:white;max-width:1200px;margin:auto;padding:clamp(16px,4vw,52px)}}
header{{color:#336283;font-size:.85rem;font-weight:700;letter-spacing:.06em}}
h1,h2{{color:#102a40;line-height:1.13;letter-spacing:-.025em}}
h1{{font-size:clamp(2rem,4.4vw,3rem);margin:.45em 0}}h2{{margin:1.6em 0 .4em}}
a{{color:#005f8b;text-underline-offset:.16em}}aside{{background:#e7f6fb;padding:1rem 1.25rem;border-left:4px solid #007991;font-size:1.13rem}}
p,aside{{max-width:89ch}}figure{{margin:1.5rem 0 1rem}}img{{display:block;width:100%;border-radius:12px}}
figcaption,footer{{font-size:.93rem;color:#415d72;margin-top:.7rem}}.scroll,.katex-display{{overflow-x:auto}}
table{{width:100%;border-collapse:collapse;font-size:.92rem;font-variant-numeric:tabular-nums}}
th,td{{border-bottom:1px solid #dce6ed;padding:.62em .75em;white-space:nowrap;text-align:right}}
thead,tr:nth-child(even){{background:#f2f7fb}}th:first-child,.links{{text-align:left}}.links{{white-space:normal;min-width:165px}}
.records tr:nth-child(6){{border-top:2px solid #bd6229}}footer{{border-top:1px solid #c7d7e1;padding-top:1em}}
li{{overflow-wrap:anywhere}}summary{{cursor:pointer;font-weight:650;color:#075277}}
</style></head><body><main>
<header>SCOPE LINK &nbsp; / &nbsp; DECEMBER 25, 2026 &nbsp; / &nbsp; FB-370</header>
<h1>How do the two Rigol outputs compare?</h1>
<aside>{escape(conclusion)}</aside>
<p>At 50 mV/div and 5 ms/div the mean 100 Hz levels were <b>{db(new)} dB on CH1</b> and <b>{db(old)} dB on CH2</b> relative to 1 kHz.
The difference was {signed(delta)} dB. The spread from highest to lowest was {current['spread_dB']:.4f} dB on CH1 and {previous['spread_dB']:.4f} dB on CH2.</p>
<figure><a href="ports.png"><img src="ports.png" alt="Rigol CH1 return passes 1 through 5 and CH2 passes 11 through 15. The chart compares 100 Hz levels and mean responses near the dip."></a>
<figcaption>Match by order in each set. These measurements were taken at separate times. The start of the first complete CH1 pass followed the start of CH2 pass 15 by {elapsed:.2f} minutes. Each pass uses its own 1 kHz reference.</figcaption></figure>
<p><a href="ports.csv">All ten readings and frequencies</a> · <a href="audit.json">Verification record</a> · <a href="../2026-12-25-ch2-recheck/index.html">Original CH2 series</a> · <a href="ports.png">Full-size chart</a></p>
<h2>Check the effect of the scope settings</h2>
<div class="scroll"><table><thead><tr><th>Group</th><th>mV/div</th><th>ms/div</th><th>CH2 mean (dB)</th><th>CH1 mean (dB)</th><th>Δ 100 Hz</th><th>Δ 1 kHz</th><th>Net Δ (dB)</th></tr></thead><tbody>{range_table(rows,checks['contributions'])}</tbody></table></div>
<p>Each Δ column gives CH1 minus CH2 in dB. Compare amplitudes only within the same scope setting.
Subtract the 1 kHz difference from the 100 Hz difference to get the net change. A negative result means the dip was deeper on CH1.
The test included both the generator output and the scope input. The cable moved to a different output. The measurements were made at different times. No temperature was recorded. This comparison cannot establish which part caused the dip.</p>
<h2>Verify the settings</h2>
<p>The Rigol DG1022 drove Siglent SDS1062CM CH1 directly by BNC. The Rigol used a 200 mVpp sine wave, 0 V offset and High Z.
The Siglent used <a href="coupling.log">DC coupling</a> and 1×. The Instek and amplifier were outside the signal path.</p>
<p>The first group used a 1 kHz reference, then 80, 90, 100, 110, 125 and 160 Hz. It returned to 1 kHz and 100 Hz.
The gaps were 10, 10, 10, 15 and 35 Hz from 80 to 160 Hz. The scope held 5 ms/div for the first three groups and 10 ms/div for the last.
Each 15,000-sample record covers 12 divisions. The sample spacing was 4 µs at 5 ms/div and 8 µs at 10 ms/div. Each step used three accepted records.</p>
<h2>Calculate the dip</h2>
<p>Fit a sine wave and a constant offset to each original trace. Average six fitted RMS amplitudes at each of the two frequencies in the first group.
For CH1 pass 1, divide the mean at 100 Hz by the mean at 1 kHz.</p>
\[ L=20\log_{{10}}\left(\frac{{{example['rms100']:.6f}}}{{{example['rms1000']:.6f}}}\right)={example['level_dB']:.5f}\ \mathrm{{dB}} \]
<p>Take the arithmetic mean of the five decibel readings for each output. Subtract the CH2 mean from the CH1 mean. Use unrounded values for this calculation.</p>
\[ \Delta L = \overline{{L}}_{{\mathrm{{CH1}}}}-\overline{{L}}_{{\mathrm{{CH2}}}} =
({new:.7f}) - ({old:.7f}) \approx {delta:+.5f}\ \mathrm{{dB}} \]
<h2>Check each reading</h2>
<p>Times are UTC on December 25, 2026. Elapsed minutes start at CH2 pass 11.
The 100 Hz and 1 kHz columns use scope codes at 50 mV/div. The AC RMS check subtracts the mean of each trace before measuring its level. The hardware stayed DC coupled.</p>
<div class="scroll"><table class="records"><thead><tr><th>Rigol · pass</th><th>Start UTC</th><th>Min</th>
<th>100 Hz</th><th>1 kHz</th><th>Sine fit (dB)</th><th>AC RMS (dB)</th><th>Original records</th></tr></thead>
<tbody>{table}</tbody></table></div>
<h2>Check the records</h2>
<p>All ten passes had 23 steps each. The replay verified {checks['raw_trace_count']} distinct accepted traces. Each complete CH1 pass had 69.
The five complete CH1 passes excluded {rejects} individual captures that failed the period check.
Both outputs read off after every pass. The driver sent the local control command and restored 25 ms/div and 50 mV/div on the scope.</p>
<p>The excluded starts stopped on irregular edge timing. A short spike can produce an extra crossing.
For the new CH1 passes, the driver used a moving average over one tenth of the expected cycle to find edges. It kept the original samples for amplitude.
All ten passes passed the revised timing check. The original timing check flagged {flags} of 345 accepted CH1 traces on replay.</p>
<p>A separate amplitude check found {outliers} CH1 samples more than eight scope codes from the fitted sine wave at 100 Hz or 1 kHz in the first group.
Omitting such samples for this check changed the result by at most {worst:.6f} dB across all ten passes. The plot includes all accepted samples.</p>
<details><summary>Excluded starts and output checks ({len(checks['excluded'])})</summary>
{attempts}</details>
<h2>Vocabulary</h2>
<p><b>DC coupling</b> preserves the average voltage and the changing signal. <b>High Z</b> is the generator setting for a high impedance load.
<b>Vpp</b> is peak-to-peak voltage. <b>RMS</b> means root mean square. A <b>code</b> is one digitizer count.
<b>dB</b> means decibels. A negative level here means the measured amplitude was lower than at 1 kHz.
<b>mV/div</b> sets the vertical scale. <b>ms/div</b> sets the horizontal scale.</p>
<footer><a href="../../setup.html">Scope Link</a> · <a href="entry.json">Initial Rigol state</a> ·
<a href="entry.png">Initial scope screen</a> · <a href="driver-checks.log">Driver checks</a> · <a href="timing-checks.log">Timing checks</a> ·
<a href="attempts.txt">All starts</a> · <a href="complete.txt">Complete CH1 runs</a> ·
<a href="../../sweep/CONTEXT.md">Rebuild instructions</a></footer>
</main></body></html>
"""


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('previous', type=Path)
    cli.add_argument('current', type=Path)
    cli.add_argument('--data-only', action='store_true')
    args = cli.parse_args()
    destination = args.current.resolve()
    rows, checks = compare(args.previous, destination)
    save(rows, checks, destination)
    publish(rows, destination)
    if not args.data_only:
        conclusion = (destination/'interpretation.txt').read_text().strip()
        if not conclusion:
            raise ValueError('Review the results and enter a conclusion first.')
        (destination/'index.html').write_text(page(rows, checks, conclusion))


if __name__ == '__main__':
    main()

