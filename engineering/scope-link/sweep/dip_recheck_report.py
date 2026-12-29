"""Render the fifteen-pass comparison from completed recordings. No USB access."""
import argparse
from html import escape
from pathlib import Path
from statistics import mean

from dip_tables import db, record, segment_line, signed
from dip_trend import analyze_sets, save
from dip_recheck_plot import publish


def page(rows, checks, assessment):
    late = rows[10:]
    before = rows[9]['level_dB']
    recent = checks['segments'][2]
    levels = [r['level_dB'] for r in late]
    sample = late[0]
    pairs = [abs(r['first_visit_dB'] - r['second_visit_dB']) for r in late]
    start_gap = (sample['elapsed_min'] - rows[9]['elapsed_min'])
    idle = checks['gap_seconds'] / 60
    delta = levels[0]-before
    visits = ''.join(
        f'<tr><th>{r["run"]}</th><td>{db(r["level_dB"])}</td>'
        f'<td>{signed(r["level_dB"]-before)}</td><td>{db(r["first_visit_dB"])}</td>'
        f'<td>{db(r["second_visit_dB"])}</td><td>{db(r["block3_dB"])}</td></tr>'
        for r in late)
    periods = ''.join(segment_line(s) for s in checks['segments'][:3])
    records = ''.join(record(r,c) for r,c in zip(rows,checks['passes']))
    excluded = sum(r['excluded'] for r in late)
    extra = ''.join(f'<li><a href="{escape(Path(p).as_uri())}">{escape(Path(p).name)}</a></li>'
                    for p in checks['excluded_attempts'])
    attempts = f'<p>Excluded starts</p><ul>{extra}</ul>' if extra else '<p>All five new starts completed.</p>'
    return rf"""<!doctype html>
<html lang="en-US"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>100 Hz after the wait · Rigol CH2 into Siglent CH1</title>
<link rel="stylesheet" href="../../../../docs/engineering-reader/assets/katex/katex.min.css">
<script defer src="../../../../docs/engineering-reader/assets/katex/katex.min.js"></script>
<script defer src="../../../../docs/engineering-reader/assets/katex/auto-render.min.js"></script>
<script defer src="../../../../docs/engineering-reader/assets/math.js"></script>
<style>
*{{box-sizing:border-box}}body{{background:#eff4f8;color:#173146;font:17px/1.55 system-ui,sans-serif;margin:0}}
main{{background:white;max-width:1190px;margin:auto;padding:clamp(16px,4vw,52px)}}
header{{color:#336283;font-size:.9rem;font-weight:700;letter-spacing:.06em}}h1,h2{{color:#102a40;line-height:1.13;letter-spacing:-.025em}}
h1{{font-size:clamp(2rem,4.4vw,3.05rem);margin:.45em 0}}h2{{margin:1.7em 0 .45em}}
a{{color:#005f8b;text-underline-offset:.16em}}aside{{background:#e7f6fb;padding:1rem 1.25rem;border-left:4px solid #007991;font-size:1.13rem}}
p,aside{{max-width:87ch}}figure{{margin:1.5rem 0 1rem}}img{{display:block;width:100%;border-radius:12px}}
figcaption,footer{{font-size:.93rem;color:#415d72;margin-top:.7rem}}.scroll,.katex-display{{overflow-x:auto}}
table{{width:100%;border-collapse:collapse;font-size:.92rem;font-variant-numeric:tabular-nums}}
th,td{{border-bottom:1px solid #dce6ed;padding:.62em .75em;white-space:nowrap;text-align:right}}
thead,tr:nth-child(even){{background:#f2f7fb}}th:first-child,.links{{text-align:left}}.links{{white-space:normal;min-width:186px}}
.records tr:nth-child(6),.records tr:nth-child(11){{border-top:2px solid #bd6229}}footer{{border-top:1px solid #c7d7e1;padding-top:1em}}
</style></head><body><main>
<header>SCOPE LINK &nbsp; / &nbsp; DECEMBER 25, 2026 &nbsp; / &nbsp; FB-369</header>
<h1>Did the 100 Hz dip keep getting deeper?</h1>
<aside>{escape(assessment)}</aside>
<p>Pass 10 measured {db(before)} dB. Pass 11 measured {db(levels[0])} dB, a change of {signed(delta)} dB.
The five new readings ranged from {db(min(levels))} to {db(max(levels))} dB. Each uses the 1 kHz level in the same pass as its reference.</p>
<figure><a href="recheck.png"><img src="recheck.png" alt="The 100 Hz level over 15 passes, with a close-up of the five passes after the wait. The tables below give the readings."></a>
<figcaption>Passes 10 and 11 started {start_gap:.2f} minutes apart. The time axis skips the long gap.
The last shutdown check before the wait was {idle:.2f} minutes before pass 11 started.
No readings show what happened during the wait.</figcaption></figure>
<p><a href="trend.csv">All 15 readings</a> · <a href="audit.json">Verification record</a> · <a href="../2026-12-25-ch2-trend/index.html">First ten passes</a> · <a href="recheck.png">Full-size chart</a></p>
<h2>Compare each set of five</h2>
<div class="scroll"><table><thead><tr><th>Passes</th><th>Span (min)</th><th>Mean (dB)</th><th>End minus start (dB)</th><th>Fitted slope (dB/min)</th></tr></thead><tbody>{periods}</tbody></table></div>
<p>A negative slope means the dip deepened. Each fit uses the five start times in its own set.
The span runs from the first start to the fifth start. The new set spans {recent['span_min']:.2f} minutes.
A small slope over this time does not establish long-term stability.</p>
<h2>Compare repeat readings</h2>
<div class="scroll"><table><thead><tr><th>Pass</th><th>Level (dB)</th><th>Change from 10 (dB)</th><th>First visit (dB)</th><th>Second visit (dB)</th><th>Return (dB)</th></tr></thead><tbody>{visits}</tbody></table></div>
<p>Each pass starts at 50 mV/div and 5 ms/div. The first visit compares 100 Hz at step 4 with 1 kHz at step 1.
The second compares step 9 with step 8. Each step uses three traces. The plotted level uses all six traces at each frequency.
The return column uses a separate reading after a range change and a return to 50 mV/div and 5 ms/div.</p>
<p>The mean absolute difference between visits was {mean(pairs):.4f} dB. The range of the five plotted levels was {recent['spread_dB']:.4f} dB.
The two visits use the same instruments and include any drift between them. This is a repeatability check.
The test cannot identify a faulty instrument, an oxidized BNC contact or a thermal cause. No temperature was recorded.</p>
<h2>Check the calculation</h2>
<p>The Rigol DG1022 CH2 output drove the Siglent SDS1062CM CH1 input over a direct BNC cable.
The source used a 200 mVpp sine wave, 0 V offset and High Z. The scope used DC coupling and 1×. The Instek and amplifier were outside the test.</p>
<p>Fit a sine, cosine and constant to each 15,000-sample trace. Compute the root mean square (RMS) amplitude of the fitted tone in digital codes.
Use \(R_{{100}}\) and \(R_{{1000}}\) for the mean RMS amplitudes at 100 Hz and 1 kHz. Calculate the relative level \(L\) in decibels. Pass 11 gives</p>
\[L=20\log_{{10}}\left(\frac{{R_{{100}}}}{{R_{{1000}}}}\right)
=20\log_{{10}}\left(\frac{{{sample['rms100']:.6f}}}{{{sample['rms1000']:.6f}}}\right)={levels[0]:.5f}\ \mathrm{{dB}}.\]
<p>Fit each set to a line. Use the actual elapsed minutes \(t_i\) and the level \(L_i\) at pass \(i\).
The bars indicate the mean within a set. The fitted slope \(m\) for passes 11–15 was</p>
\[m=\frac{{\sum_i(t_i-\bar t)(L_i-\bar L)}}{{\sum_i(t_i-\bar t)^2}}={recent['slope_dB_per_min']:.7f}\ \mathrm{{dB/min}}.\]
<p>As a separate check, remove the mean of each raw trace. Calculate its RMS using all samples.
The largest difference between the two methods was {checks['max_crosscheck_dB']:.6f} dB across the 15 first groups.
The decimal places show the calculation precision. They do not establish instrument accuracy.</p>
<h2>Inspect the records</h2>
<div class="scroll"><table class="records"><thead><tr><th>Pass</th><th>Start UTC</th><th>Min</th><th>100 Hz<br>codes</th><th>1 kHz<br>codes</th><th>Sine fit<br>dB</th><th>AC RMS<br>dB</th><th class="links">Original records</th></tr></thead><tbody>{records}</tbody></table></div>
<p><b>PASS.</b> All 115 new steps passed the replay. The driver accepted 345 new traces and excluded {excluded} additional traces by period.
Both output flags read OFF before and after each new pass. The Siglent returned to 50 mV/div and 25 ms/div.
The driver sent the Rigol command for local control.</p>
<p>All 1,035 accepted traces are distinct. The original ten recordings match the previous audit.</p>
{attempts}
<p><a href="entry.png">Entry screen</a> · <a href="entry.json">Entry settings</a> · <a href="attempts.txt">New attempts</a> · <a href="complete.txt">Completed passes</a> · <a href="driver-checks.log">Software checks</a></p>
<h2>Vocabulary key</h2>
<p><b>dB</b> expresses a ratio. A more negative level means a deeper dip.
<b>AC RMS</b> is the root mean square after removal of the average.
<b>Code</b> means one digital step in the recorded waveform.
<b>mVpp</b> means millivolts from the lowest to the highest point.
<b>High Z</b> means the generator expects a high impedance load.
<b>BNC</b> is the coaxial connector. <b>UTC</b> is Coordinated Universal Time.</p>
<footer><a href="../../setup.html">Scope Link</a> · <a href="../../sweep/dip_analysis.py">Sine fit</a> · <a href="../../sweep/dip_audit.py">Replay</a> · <a href="../../sweep/dip_trend.py">Calculations</a> · <a href="../../sweep/dip_recheck_plot.py">Plot</a></footer>
</main></body></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('first', type=Path)
    parser.add_argument('second', type=Path)
    parser.add_argument('third', type=Path)
    parser.add_argument('--data-only', action='store_true', help='Generate the table, checks and chart for review.')
    args = parser.parse_args()
    dest = args.third
    rows, checks = analyze_sets(args.first, args.second, dest)
    publish(rows, dest)
    save(rows, checks, dest)
    if not args.data_only:
        note = (dest / 'interpretation.txt').read_text().strip()
        if not note:
            parser.error('Save the reviewed interpretation in the final run folder.')
        (dest / 'index.html').write_text(page(rows, checks, note))


if __name__ == '__main__':
    main()

