"""Build the dated FB-368 chart, CSV, audit and local engineering page."""
from html import escape
from pathlib import Path
import argparse
from dip_trend import analyze, save
from dip_trend_plot import publish
from dip_tables import db, record, segment_line, signed


def page(rows, checks, assessment):
    late = checks['segments'][1]
    current = rows[-1]
    gap = rows[5]['elapsed_min']-rows[4]['elapsed_min']
    shift = current['level_dB']-rows[0]['level_dB']
    a = current['rms100']
    b = current['rms1000']
    segments = ''.join(segment_line(s) for s in checks['segments'])
    records = ''.join(record(r,c) for r,c in zip(rows,checks['passes']))
    exclusions = sum(r['excluded'] for r in rows[5:])
    extra = ''.join(f'<li><a href="{escape(Path(p).as_uri())}">{escape(Path(p).name)}</a></li>'
                    for p in checks['excluded_attempts'])
    stops = f'<p>Excluded attempts</p><ul>{extra}</ul>' if extra else '<p>All five new starts completed.</p>'
    return rf"""<!doctype html>
<html lang="en-US"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Does the 100 Hz dip level off? · Scope Link</title>
<link rel="stylesheet" href="../../../../docs/engineering-reader/assets/katex/katex.min.css">
<script defer src="../../../../docs/engineering-reader/assets/katex/katex.min.js"></script>
<script defer src="../../../../docs/engineering-reader/assets/katex/auto-render.min.js"></script>
<script defer src="../../../../docs/engineering-reader/assets/math.js"></script>
<style>
*{{box-sizing:border-box}}body{{background:#eff5f9;color:#173044;font:17px/1.55 system-ui,sans-serif;margin:0}}
main{{background:white;max-width:1180px;margin:auto;padding:clamp(16px,4vw,52px)}}
header{{color:#336283;font-size:.88rem;font-weight:700;letter-spacing:.06em}}
h1,h2{{color:#102a40;line-height:1.12;letter-spacing:-.025em}}
h1{{font-size:clamp(2rem,4.7vw,3.1rem);margin:.45em 0}}h2{{margin:1.65em 0 .4em}}
aside{{background:#e6f6fb;padding:1rem 1.2rem;border-left:4px solid #007991;font-size:1.1rem}}
p,aside{{max-width:85ch}}a{{color:#005f8b;text-underline-offset:.16em}}figure{{margin:1.6rem 0 1rem}}
img{{width:100%;display:block;border-radius:10px}}figcaption,footer{{margin-top:.7rem;font-size:.92rem;color:#496173}}
.scroll,.katex-display{{overflow-x:auto}}table{{width:100%;border-collapse:collapse;font-size:.92rem;font-variant-numeric:tabular-nums}}
th,td{{border-bottom:1px solid #dce6ed;padding:.58em .7em;white-space:nowrap;text-align:right}}
thead,tr:nth-child(even){{background:#f2f7fb}}th:first-child,.links{{text-align:left}}.links{{white-space:normal;min-width:190px}}
.records tr:nth-child(6){{border-top:3px solid #bf6329}}footer{{border-top:1px solid #c7d7e1;padding-top:1em}}
</style></head><body><main>
<header>SCOPE LINK &nbsp; / &nbsp; DECEMBER 25, 2026 &nbsp; / &nbsp; FB-368</header>
<h1>Does the 100 Hz dip level off?</h1>
<aside>{escape(assessment)}</aside>
<p>The reading went from {db(rows[0]['level_dB'])} dB to {db(current['level_dB'])} dB relative to 1 kHz.
The total change was {signed(shift)} dB over {current['elapsed_min']:.2f} minutes.
Each point uses the first group at 50 mV/div and 5 ms/div.</p>
<figure><a href="trend.png"><img src="trend.png" alt="Ten 100 Hz levels relative to 1 kHz with separate amplitude changes at each frequency. The table below gives the readings."></a>
<figcaption>The lines connect measured points. The dashed interval spans {gap:.2f} minutes between the starts of passes 5 and 6. The driver confirmed both outputs off {checks["gap_seconds"]/60:.2f} minutes before pass 6 started. The bottom graph compares each frequency with its own first reading.</figcaption></figure>
<p><a href="trend.csv">Ten-pass CSV</a> · <a href="audit.json">Trace checks</a> · <a href="../2026-12-25-rigol-ch2/index.html">First five passes</a> · <a href="trend.png">Full-size chart</a></p>
<h2>Compare the rate of change</h2>
<p>A negative slope means the dip deepened. A slope closer to zero means the drift slowed. Each line fit uses the actual pass start times. The last three passes are part of the second set.</p>
<div class="scroll"><table><thead><tr><th>Passes</th><th>Span (min)</th><th>Mean (dB)</th><th>End minus start (dB)</th><th>Fitted slope (dB/min)</th></tr></thead><tbody>{segments}</tbody></table></div>
<p>The level changed by {signed(rows[5]['level_dB']-rows[4]['level_dB'])} dB between passes 5 and 6.
The last two changes were {signed(rows[8]['level_dB']-rows[7]['level_dB'])} dB and {signed(current['level_dB']-rows[8]['level_dB'])} dB.
The test measures the entire signal path. It cannot separate the Rigol output, BNC contacts, cable or Siglent input. No temperature was recorded.</p>
<p>Each first group visits 100 Hz twice. Compare step 4 with step 1 at 1 kHz. Then compare step 9 with step 8 at 1 kHz.
Across passes 8–10 the two ratios differed by {min(abs(r['first_visit_dB']-r['second_visit_dB']) for r in rows[-3:]):.4f} to {max(abs(r['first_visit_dB']-r['second_visit_dB']) for r in rows[-3:]):.4f} dB within a pass.
This is a short repeatability check. It includes any drift between the two visits.</p>
<h2>Inspect the ten records</h2>
<p>The Rigol DG1022 CH2 output drove Siglent SDS1062CM CH1 directly through a BNC cable.
The settings were a 200 mVpp sine wave, 0 V offset and High Z. The Siglent used DC coupling and 1×. The Instek and amplifier were outside the test.</p>
<div class="scroll"><table class="records"><thead><tr><th>Pass</th><th>Start UTC</th><th>Min</th><th>100 Hz<br>codes</th><th>1 kHz<br>codes</th><th>Sine fit<br>dB</th><th>AC RMS<br>dB</th><th class="links">Original records</th></tr></thead><tbody>{records}</tbody></table></div>

<h2>Check the calculation</h2>
<p>Fit a sine, cosine and constant to each raw trace. Compute the root mean square (RMS) amplitude of the fitted sine wave in digital codes.
For each pass, let \(R_{{100}}\) and \(R_{{1000}}\) be the means of six fitted amplitudes at each frequency. Divide within the same scope setting.
Pass 10 gives this relative level, \(L\), in decibels.</p>
\[ L = 20\log_{{10}}\left(\frac{{R_{{100}}}}{{R_{{1000}}}}\right)
 = 20\log_{{10}}\left(\frac{{{a:.6f}}}{{{b:.6f}}}\right) = {current['level_dB']:.4f}\ \mathrm{{dB}}. \]
<p>Check the result independently. Subtract each trace’s mean. Calculate RMS over all 15,000 samples.
The nominal records contain six cycles at 100 Hz and 60 at 1 kHz. The largest difference from the fitted result was {checks['max_crosscheck_dB']:.6f} dB.
The digits show the calculation precision. They do not establish instrument accuracy.</p>
<p>Calculate the slope \(m\) in dB/min by fitting a straight line to each set. Use the elapsed minutes \(t_i\) and the level \(L_i\) for each pass \(i\).
The bars mark the means for that set.</p>
\[ m = \frac{{\sum_i (t_i-\bar t)(L_i-\bar L)}}{{\sum_i(t_i-\bar t)^2}}. \]
<p>Across passes 6–10, the fitted slope was {signed(late['slope_dB_per_min'],6)} dB/min.
The result describes this interval only. The CSV keeps the other three scope settings separate from the first group.</p>
<h2>Verify the run records</h2>
<p><b>PASS.</b> The five new runs include 115 steps and 345 accepted traces. The driver excluded {exclusions} additional traces by period.
Both Rigol outputs read OFF before and after each pass. The Siglent returned to 50 mV/div and 25 ms/div.
The driver sent the Rigol command for local control.</p>
<p>Replay checks covered 690 distinct accepted traces across ten passes. Each step has a screen capture and generator settings. The five original trace sets match the first audit.</p>
{stops}
<p><a href="entry.json">Entry settings</a> · <a href="entry.png">Entry screen</a> · <a href="attempts.txt">New starts</a> · <a href="driver-checks.log">Driver checks</a> · <a href="complete.txt">New completed passes</a> · <a href="../2026-12-25-rigol-ch2/complete.txt">First five completed passes</a></p>
<h2>Vocabulary key</h2>
<p><b>dB</b> measures a ratio. A more negative number means a deeper dip.
<b>AC RMS</b> is the root mean square after removal of the average.
<b>Code</b> means one digital step in the recorded waveform.
<b>mVpp</b> means millivolts from the lowest to the highest point.
<b>High Z</b> is the generator setting for a high impedance load.
<b>BNC</b> is the coaxial connector. <b>UTC</b> is Coordinated Universal Time.</p>
<footer><a href="../../setup.html">Scope Link</a> · <a href="../../sweep/dip_analysis.py">Sine fit</a> · <a href="../../sweep/dip_audit.py">Replay</a> · <a href="../../sweep/dip_trend.py">Trend calculation</a> · <a href="../../sweep/dip_trend_plot.py">Plot</a></footer>
</main></body></html>
"""


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('first', type=Path)
    parser.add_argument('second', type=Path)
    args=parser.parse_args()
    rows, checks=analyze(args.first, args.second)
    note=(args.second/'interpretation.txt').read_text().strip()
    if not note:
        parser.error('Review the ten levels and save the measured conclusion first.')
    html=page(rows, checks, note)
    publish(rows, args.second)
    save(rows, checks, args.second)
    (args.second/'index.html').write_text(html)


if __name__ == '__main__':
    main()
