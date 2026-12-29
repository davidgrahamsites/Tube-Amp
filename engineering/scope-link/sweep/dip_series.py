"""Rebuild the FB-362 report and plot from completed, verified files. No USB."""
from html import escape
from pathlib import Path
import json
import argparse
from math import floor, ceil
from statistics import mean
from dip_audit import replay, require, check_pair
from dip_compare import compare, publish


def link(file, title):
    return f'<a href="{escape(file.as_uri())}">{escape(title)}</a>'


def record(d, label):
    root = Path(d['directory'])
    frames = root / 'readings'
    files = [(root/'fits.csv', 'Fits'), (frames/'1-4-50mV-5ms-100Hz.png', '100 Hz'),
             (frames/'1-1-50mV-5ms-1000Hz.png', '1 kHz'), (root/'readings.log', 'Log'),
             (frames/'after.json', 'Output states'), (frames/'off.png', 'Off screen')]
    links = ' · '.join(link(p, title) for p, title in files)
    return (f'<tr><th>{label}</th><td>{d["start"][11:19]}</td>'
            f'<td>{d["fitted_100_codes"]:.4f}</td><td>{d["fitted_1000_codes"]:.4f}</td>'
            f'<td>{d["fitted_dB"]:.4f}</td><td>{d["raw_dB"]:.4f}</td>'
            f'<td>{d["rejected"]}</td><td class="links">{links}</td></tr>')



def drift_plot(passes):
    """Plot each tone relative to its own first pass to show reference motion."""
    series = [('fitted_100_codes', '100 Hz', '#b84a15'), ('fitted_1000_codes','1 kHz','#035e92')]
    def changes(key):
        return [100*(r[key]/passes[0][key]-1) for r in passes]
    values = [n for k,_,_ in series for n in changes(k)]
    lo, hi = min(values), max(values)
    step = next(s for s in (.02,.05,.1,.2,.5,1,2,5,10,20,50) if 6*s >= hi-lo)
    bottom, top = floor(lo/step), ceil(hi/step)
    def y(p): return 63+202*(top-p/step)/max(1,top-bottom)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 810 320" role="img" aria-label="Amplitude change from pass 1 by test frequency" font-family="system-ui,sans-serif" font-size="16" fill="#13334a">',
             '<text x="28" y="29" font-weight="650">Amplitude change from pass 1 (%)</text>']
    for i in range(bottom,top+1):
        at = y(i*step)
        parts.append(f'<path d="M95 {at}H634" stroke="#bed2de"/><text x="80" y="{at+5}" text-anchor="end">{i*step:.2f}</text>')
    for i in range(5):
        parts.append(f'<text x="{95+134*i}" y="300" text-anchor="middle">Pass {i+1}</text>')
    for key,label,color in series:
        vals = changes(key)
        coords = [(95+i*134,y(v)) for i,v in enumerate(vals)]
        points = ' '.join(f'{x},{py:.2f}' for x,py in coords)
        parts.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="3"/>')
        for (x,py),v in zip(coords, vals):
            parts.append(f'<circle cx="{x}" cy="{py:.2f}" r="5" fill="{color}"><title>{label} {v:+.3f}%</title></circle>')
        parts.append(f'<text x="649" y="{coords[-1][1]+5:.1f}" fill="{color}" font-weight="650">{label}  {vals[-1]:+.3f}%</text>')
    return ''.join(parts)+'</svg>'


def render(data, table):
    passes = data['passes']
    levels = [r for r in table if r['Hz'] == 100]
    a = levels[0]
    first = passes[0]
    ratio = 10**(a['CH2_mean_dB']/20)
    prior = 10**(a['CH1_dB']/20)
    n = sum(x['rejected'] for x in passes)
    retry = sum(x['generator_retries'] for x in passes)
    delta = max(abs(x['fitted_dB'] - x['raw_dB']) for x in [*passes, data['reference']])
    rows = ''.join(record(d, f'CH2 · {i}') for i,d in enumerate(passes, 1))
    stops = ' · '.join(link(Path(p), Path(p).name) for p in data['excluded'])
    drift = passes[-1]['fitted_dB'] - first['fitted_dB']
    trend = 'The dip deepened on every pass.' if all(
        a1['fitted_dB'] > a2['fitted_dB'] for a1,a2 in zip(passes,passes[1:])) else ''
    mean_db = mean(d['fitted_dB'] for d in passes)
    require(abs(mean_db - a['CH2_mean_dB']) < 1e-10, 'Check comparison')
    return rf"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>100 Hz check · Rigol CH2 into Siglent CH1</title>
<link rel="stylesheet" href="../../../../docs/engineering-reader/assets/katex/katex.min.css">
<script defer src="../../../../docs/engineering-reader/assets/katex/katex.min.js"></script>
<script defer src="../../../../docs/engineering-reader/assets/katex/auto-render.min.js"></script>
<script defer src="../../../../docs/engineering-reader/assets/math.js"></script>
<style>
body{{margin:0;background:#eff4f8;color:#122b40;font:17px/1.55 system-ui,sans-serif}}
main{{max-width:1100px;margin:auto;background:white;padding:clamp(1rem,4vw,3rem)}}
h1,h2{{line-height:1.13;letter-spacing:-.03em}}h1{{font-size:clamp(2rem,4.5vw,3.2rem);margin:.46em 0}}h2{{margin:1.6em 0 .45em}}
p,aside{{max-width:85ch}}a{{color:#005e91;text-underline-offset:3px}}strong,th{{color:#103855}}
small,figcaption{{color:#455f70;font-size:.9rem}}small{{font-weight:700;letter-spacing:.06em}}
aside{{padding:1rem 1.3rem;border-left:4px solid #087c91;background:#e8f7fb;font-size:1.1rem}}
figure{{margin:1.8rem 0 0}}img{{width:100%;height:auto;border-radius:10px}}.scroll,.katex-display{{overflow-x:auto}}
table{{border-collapse:collapse;font-size:.91rem;width:100%;font-variant-numeric:tabular-nums}}
th,td{{padding:.62rem .52rem;text-align:right;white-space:nowrap;border-bottom:1px solid #d9e5ee}}
thead,tr:nth-child(even){{background:#f1f6fa}}th:first-child,.links{{text-align:left}}.links{{white-space:normal;min-width:190px}}
details{{margin:1.2rem 0;overflow-wrap:anywhere}}summary{{cursor:pointer;font-weight:650}}footer{{border-top:1px solid #b9cbd8;margin-top:2rem;padding-top:1rem}}
</style></head>
<body><main><small>BENCH RECORD &nbsp; / &nbsp; 25 DEC 2026 &nbsp; / &nbsp; FB-362</small>
<h1>How much did the 100 Hz dip change?</h1>
<aside><strong>Rigol CH2 gave a smaller dip in all five passes.</strong>
The mean was {mean_db:.4f} dB. The earlier CH1 reading was {a['CH1_dB']:.4f} dB.
The difference was {a['delta_dB']:+.4f} dB. Both used Siglent CH1 at 50 mV/div and 5 ms/div.</aside>
<p>The mean level corresponds to a 100 Hz amplitude of {100*ratio:.2f}% of the 1 kHz reference on CH2.
It was {100*prior:.2f}% on CH1. The five CH2 readings spanned {a['CH2_spread_dB']:.4f} dB.
{trend} The change from the first pass to the last was {drift:+.4f} dB.</p>
<figure><a href="comparison.png"><img src="comparison.png" alt="Six traces from 80 to 160 Hz. The table compares both Rigol outputs at 100 Hz over four scope settings."></a>
<figcaption>Each point uses the 1 kHz level in its own group. The lines connect measured points. Open the chart to enlarge it.</figcaption></figure>
<p><a href="comparison.csv">All 17 frequency and range combinations</a> · <a href="audit.json">Trace checks</a> · <a href="../2026-12-23-dip/index.html">23 December CH1 reference</a></p>
<h2>Track the level in time order</h2>
<p>The first group used 50 mV/div and 5 ms/div. Each amplitude below is the mean of six sine fits.
The unit is one digital step in the Siglent recording. The last two level columns compare two ways to measure the same traces.</p>
<div class="scroll"><table><thead><tr><th>Rigol</th><th>Start UTC</th><th>100 Hz<br>codes</th><th>1 kHz<br>codes</th><th>Sine fit<br>dB</th><th>AC RMS<br>dB</th><th>Rejected<br>traces</th><th class="links">Original records</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<figure style="max-width:870px">{drift_plot(passes)}
<figcaption>Both levels use the first group. Compare each frequency with its own amplitude on pass 1. A falling 1 kHz reference can hide part of a drop at 100 Hz.</figcaption></figure>
<p>The 100 Hz fitted amplitude changed by {passes[-1]['fitted_100_codes']-first['fitted_100_codes']:+.4f} codes from pass 1 to 5.
The 1 kHz reference changed by {passes[-1]['fitted_1000_codes']-first['fitted_1000_codes']:+.4f} codes. The time trend limits the comparison with CH1 on a different day.</p>
<h2>Check the cause</h2>
<p>The same Siglent input showed a dip with both outputs. Changing to 100 mV/div changed the mean CH2 reading by {levels[1]['CH2_mean_dB']-mean_db:+.4f} dB.
Returning to 50 mV/div put the mean within {abs(levels[2]['CH2_mean_dB']-mean_db):.4f} dB of the first group. These settings ran in sequence, so drift can affect that comparison too.</p>
<p>The generator port, its BNC contact and the test time changed together. The test cannot identify a faulty output, a scope error or an oxidized contact.
Instrument warm-up is one possible cause of the drift. Temperature was not measured.</p>
<p><strong>Next check.</strong> Repeat this sequence once the level is stable.
With both outputs off, move only the Rigol end back to CH1. Leave Siglent CH1 and its settings unchanged.
Repeat on CH2 after another shutdown. Compare adjacent readings. If the change follows the port, repeat with a second cable to check the connection.</p>
<h2>Verify the measurements</h2>
<p>Rigol DG1022 CH2 drove Siglent SDS1062CM CH1 over a direct BNC cable.
Use a 200 mVpp sine wave, 0 V offset and High Z. The scope used DC coupling and 1×. The Instek and the amplifier were outside this test.</p>
<p>Each pass covered 23 steps in four groups. Each step has a generator readback, a screen and three accepted 15,000-sample traces.
The driver checked the active output and confirmed the other output was off.
It allowed more time for the signal to settle than the CH1 run. It also checked each cycle.
It rejected {n} traces by period in the five passes. Frequency command retries totaled {retry}.
All 345 accepted records passed the replay. Both output flags read OFF after each pass. The scope returned to 50 mV/div and 25 ms/div. The driver sent the local control command.</p>
<p>Fit a sine, cosine and constant to each trace. Divide the fitted peak amplitude by the square root of two to get root mean square (RMS) amplitude.
Average the RMS amplitudes at each frequency within the group. Divide the 100 Hz mean by the 1 kHz mean. Convert the ratio to decibels (dB).
For pass 1, the first group gives</p>
\[ L = 20\log_{{10}}\left(\frac{{R_{{100}}}}{{R_{{1000}}}}\right)
= 20\log_{{10}}\left(\frac{{{first['fitted_100_codes']:.6f}}}{{{first['fitted_1000_codes']:.6f}}}\right)
= {first['fitted_dB']:.4f}\ \mathrm{{dB}}. \]
<p>Average the five levels in dB. Subtract the earlier CH1 level to get the difference. Keep each range separate.
For an independent check, subtract each record’s mean. Calculate RMS from all samples over six nominal cycles at 100 Hz and 60 at 1 kHz.
The largest difference between methods was {delta:.6f} dB in the first group across all six runs. The extra digits check the arithmetic. They do not establish instrument accuracy.</p>
<details open><summary>Excluded attempts and checks</summary>
<p>The first attempt stopped before the first settled waveform. The log confirmed both outputs off.
The session closed during the next attempt. It saved no readings. The <a href="recheck.json">new entry check</a> showed both outputs off before the five runs began.</p>
<p>{stops}</p>
<p><a href="entry.json">Original settings</a> · <a href="entry.png">Entry screen</a> · <a href="recheck.png">Restart screen</a> · <a href="attempts.txt">All attempts</a> · <a href="complete.txt">Completed runs</a> · <a href="offline.log">Software checks</a></p></details>
<h2>Vocabulary key</h2>
<p><b>Vpp</b> means the voltage from the lowest to highest point. <b>High Z</b> is the generator setting for a high impedance load. <b>BNC</b> is the coaxial connector. <b>AC RMS</b> is the root mean square after removal of the average. <b>dB</b> expresses a ratio. Negative values mean a lower amplitude than the reference. <b>Spread</b> is the highest level minus the lowest.</p>
<footer><a href="../../setup.html">Scope Link</a> · <a href="../../sweep/dip_analysis.py">Sine fit</a> · <a href="../../sweep/dip_audit.py">Replay checks</a> · <a href="../../sweep/dip_compare.py">Comparison</a> · <a href="../../sweep/dip_series.py">Report source</a></footer>
</main></body></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('target', type=Path)
    args = parser.parse_args()
    dest = args.target
    data = replay(args.reference, dest)
    ignored = [Path(p) for p in data['excluded']]
    require(len(ignored) == 2, 'Review excluded attempts before publishing this dated record')
    require('No settled CH1 waveform.' in (ignored[0]/'readings.log').read_text(), 'Check stop')
    check_pair(ignored[0]/'readings'/'after.json')
    require(not (ignored[1]/'readings.log').read_text().strip() and not (ignored[1]/'readings').exists(), 'Check restart')
    check_pair(dest/'recheck.json')
    table = compare(args.reference / 'fits.csv', [Path(r['directory'])/'fits.csv' for r in data['passes']])
    require(all(v['fitted_dB'] > data['reference']['fitted_dB'] for v in data['passes']), 'Review the channel conclusion')
    page = render(data, table)
    publish(table, dest)
    (dest/'audit.json').write_text(json.dumps(data, indent=2)+'\n')
    (dest/'index.html').write_text(page)


if __name__ == '__main__':
    main()
