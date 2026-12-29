"""Publish the FB-380 two-output comparison. Read only saved instrument data."""
import argparse
import csv
from html import escape
import json
from pathlib import Path
from statistics import mean

from dip_audit import require
from dip_pair import analyze, save
from dip_pair_plot import plot
from dip_tables import db, signed, record


def summary_table(sets):
    parts = []
    for s in sets:
        parts.append(f'<tr><th>CH{s["channel"]} · {s["first"]}–{s["last"]}</th>'
                     f'<td><b>{db(s["mean_dB"])}</b></td><td>{db(s["low_dB"])}</td>'
                     f'<td>{db(s["high_dB"])}</td><td>{db(s["spread_dB"])}</td>'
                     f'<td>{signed(s["change_dB"])}</td></tr>')
    return ''.join(parts)


def ranges(blocks):
    parts = []
    for name, b in zip(('Initial', 'Range change', 'Return', 'Longer record'), blocks, strict=True):
        parts.append(f'<tr><th>{name}</th><td>{b["mV_per_div"]}</td><td>{b["ms_per_div"]}</td>'
                     f'<td>{db(b["ch1_dB"])}</td><td>{db(b["ch2_dB"])}</td>'
                     f'<td>{signed(b["difference_dB"])}</td></tr>')
    return ''.join(parts)


def prior_input(folder):
    """Read the five most recent passes on each Rigol output with Siglent CH1."""
    with (folder/'ports.csv').open(newline='') as f:
        prior = list(csv.DictReader(f))
    log = json.loads((folder/'audit.json').read_text())['passes']
    require(len(prior) == len(log) == 10, 'Check the earlier Siglent CH1 comparison')
    for i, (r, p) in enumerate(zip(prior, log)):
        require(int(r['channel']) == p['source'] == (2 if i < 5 else 1), 'Rigol reference')
        require(p.get('scope',1) == 1 and p['off_after'] and r['start_utc'] == p['start'], 'Reference timing')
        require(abs(float(r['level_dB']) - p['fitted_dB']) < 1e-9, 'Reference level')
    return [mean(float(r['level_dB']) for r in prior if int(r['channel']) == ch) for ch in (1, 2)]


def matrix(old, sets):
    parts = []
    for i in range(2):
        new = sets[2*i+1]['mean_dB']
        parts.append(f'<tr><th>Rigol CH{i+1}</th><td>{db(old[i])}</td>'
                     f'<td>{db(new)}</td><td>{signed(new - old[i])}</td></tr>')
    return ''.join(parts)


def interrupted(items):
    paragraphs = []
    for x in items:
        folder = Path(x['folder'])
        log = escape((folder/'readings.log').as_uri())
        off = escape((folder/x['off_evidence']).as_uri())
        evidence = ''
        clipped = folder/'readings'/'1-1-50mV-5ms-1000Hz-unsettled.bin'
        if clipped.exists():
            data = clipped.read_bytes()
            rails = data.count(0)+data.count(255)
            if rails:
                frame = escape(clipped.with_suffix('.png').as_uri())
                readback = escape((clipped.parent/'1-1-50mV-5ms-1000Hz.json').as_uri())
                evidence = (f'The <a href="{frame}">first 1 kHz trace</a> reached the digitizer limits '
                            f'on {rails:,} of {len(data):,} samples. The '
                            f'<a href="{readback}">Rigol setting</a> read 200 mVpp. '
                            'Clipping prevents an accurate amplitude reading. The cause is unknown. ')
        weak = folder/'readings'/'1-2-50mV-5ms-80Hz-unsettled.bin'
        if weak.exists():
            data = weak.read_bytes()
            frame = escape(weak.with_suffix('.png').as_uri())
            source = escape((weak.parent/'1-2-50mV-5ms-80Hz.json').as_uri())
            evidence += (f'The <a href="{source}">generator reported 80 Hz</a>. '
                         f'The <a href="{frame}">scope trace</a> spanned counts {min(data)} to {max(data)}. '
                         'No usable 80 Hz reading was present. The source of the signal loss is unknown. ')
        paragraphs.append(f'<p>{evidence}<a href="{log}">{escape(x["last_line"])}</a> '
                          f'<a href="{off}">Shutdown check</a></p>')
    return ''.join(paragraphs)


def page(rows, audit, old, conclusion):
    details, sets, blocks = audit['passes'], audit['sets'], audit['blocks']
    fresh = details[10:]
    example = rows[10]
    first, second = sets[2]['mean_dB'], sets[3]['mean_dB']
    runs = ''.join(record(dict(r, run=f'CH{r["channel"]} · {r["run"]}'), c)
                   for r, c in zip(rows, details, strict=True))
    restart = audit['prior_restart']
    require(restart and restart['first_after'] == 7, 'Reference interruption')
    elapsed = audit['gap_min']
    n = len(audit['excluded'])
    rejection = 'attempt' if n == 1 else 'attempts'
    return rf"""<!doctype html>
<html lang="en-US"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rigol CH2 to Siglent CH2 · 100 Hz response</title>
<link rel="stylesheet" href="../../../../docs/engineering-reader/assets/katex/katex.min.css">
<script defer src="../../../../docs/engineering-reader/assets/katex/katex.min.js"></script>
<script defer src="../../../../docs/engineering-reader/assets/katex/auto-render.min.js"></script>
<script defer src="../../../../docs/engineering-reader/assets/math.js"></script>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#eaf1f6;color:#17344b;font:17px/1.5 system-ui,sans-serif}}
main{{background:white;max-width:1220px;margin:auto;padding:clamp(14px,4vw,52px)}}
header{{color:#36627b;letter-spacing:.08em;font-size:.86rem;font-weight:700}}
h1,h2{{color:#0b2337;letter-spacing:-.026em;line-height:1.13}}
h1{{font-size:clamp(2rem,4.4vw,3rem);margin:.38em 0}}h2{{margin:1.45em 0 .55em}}
aside{{background:#e6f6fa;border-left:4px solid #007387;padding:1rem 1.25rem;font-size:1.12rem}}
p{{max-width:92ch}}a{{color:#005f87;text-underline-offset:.16em}}figure{{margin:1.25rem 0}}
img{{width:100%;display:block;border-radius:10px}}figcaption,footer{{margin-top:.6rem;color:#455d70;font-size:.94rem}}
.scroll,.katex-display{{overflow-x:auto}}table{{width:100%;font-size:.91rem;border-collapse:collapse;font-variant-numeric:tabular-nums}}
td,th{{padding:.6em .7em;text-align:right;white-space:nowrap;border-bottom:1px solid #daebf0}}
thead,tr:nth-child(even){{background:#f1f7fa}}th:first-child,.links{{text-align:left}}.links{{white-space:normal;min-width:165px}}
.runs tbody tr:nth-child(5n+6){{border-top:2px solid #5d90a5}}footer{{margin-top:2rem;border-top:1px solid #cadbe5;padding-top:.8rem}}
</style></head><body><main>
<header>SCOPE LINK &nbsp; / &nbsp; DECEMBER 25, 2026 &nbsp; / &nbsp; FB-380</header>
<h1>Rigol CH2 to Siglent CH2</h1>
<aside>{escape(conclusion)}</aside>
<p>The Siglent SDS1062CM stayed on <b>CH2</b>. The plot compares ten new Rigol DG1022 CH2 passes with the ten previous CH1 passes. Each point uses a 1 kHz reference from the same pass at 50 mV/div and 5 ms/div.</p>
<figure><a href="pair.png"><img src="pair.png" alt="Four sets of five passes with the same Siglent input. Individual 100 Hz levels and mean responses from 80 to 160 Hz."></a>
<figcaption>Each set contains five complete passes. A more negative level indicates a deeper dip. The first Rigol CH2 pass started {elapsed:.2f} minutes after the last Rigol CH1 shutdown.</figcaption></figure>
<p><a href="pair.png">Full-size plot</a> · <a href="pair.csv">20 passes in CSV</a> · <a href="audit.json">Verification record</a> · <a href="../2026-12-25-siglent-ch2/index.html">Previous comparison</a></p>
<h2>Compare the four sets at 100 Hz</h2>
<div class="scroll"><table><thead><tr><th>Rigol · passes</th><th>Mean (dB)</th><th>Low (dB)</th><th>High (dB)</th><th>Spread (dB)</th><th>Last minus first (dB)</th></tr></thead>
<tbody>{summary_table(sets)}</tbody></table></div>
<p>Spread is the highest reading minus the lowest reading. In the earlier Rigol CH1 test, {restart['gap_min']:.1f} minutes elapsed between passes 6 and 7. The two new sets on Rigol CH2 were {sets[3]['gap_min']*60:.1f} seconds apart, from shutdown to the next start.</p>
<h2>Check the effect of the scope settings</h2>
<p>Each column uses ten passes on the indicated Rigol output. The difference is CH2 minus CH1. A positive value means the CH2 dip was shallower.</p>
<div class="scroll"><table><thead><tr><th>Group</th><th>mV/div</th><th>ms/div</th><th>Rigol CH1 (dB)</th><th>Rigol CH2 (dB)</th><th>Difference (dB)</th></tr></thead>
<tbody>{ranges(blocks)}</tbody></table></div>
<h2>Compare all four connections</h2>
<p>Use the last five complete passes on each connection at 50 mV/div and 5 ms/div. The <a href="../2026-12-25-ch1-return/index.html">earlier Siglent CH1 series</a> ran several hours before the Siglent CH2 tests.</p>
<div class="scroll"><table><thead><tr><th>Source</th><th>Siglent CH1 (dB)</th><th>Siglent CH2 (dB)</th><th>CH2 input minus CH1 input (dB)</th></tr></thead><tbody>{matrix(old,sets)}</tbody></table></div>
<p>The tests ran at different times. Moving the cable changed a BNC contact. No temperature was recorded. The readings alone cannot isolate the source of the dip.</p>
<h2>Check the signal and calculate the level</h2>
<p>The direct BNC connection used a 200 mVpp sine wave, 0 V offset and High Z. Siglent CH2 used DC coupling and the 1× cable setting. The first group visited 1 kHz, 80, 90, 100, 110, 125 and 160 Hz, then repeated 1 kHz and 100 Hz. Each complete pass covered 23 steps across four groups. Each step kept three traces of 15,000 samples.</p>
<p>Fit a sine wave and a constant offset to each accepted trace. Average the six RMS amplitudes at each of the two reference frequencies within the first group. For Rigol CH2 pass 1, divide the 100 Hz amplitude by the 1 kHz amplitude.</p>
\[ L=20\log_{{10}}\left(\frac{{{example['rms100']:.6f}}}{{{example['rms1000']:.6f}}}\right)\approx {example['level_dB']:.5f}\ \mathrm{{dB}} \]
<p>Average the unrounded dB readings in each set. Subtract the first Rigol CH2 mean from the second Rigol CH2 mean.</p>
\[ \Delta L=({second:.7f})-({first:.7f})\approx {second-first:+.5f}\ \mathrm{{dB}} \]
<h2>Verify each pass</h2>
<p>Time starts with Rigol CH1 pass 1. The 100 Hz and 1 kHz columns give RMS amplitudes in digitizer counts. The AC RMS check subtracts the mean from each saved trace in software. The largest difference from the sine fit was {audit['max_crosscheck_dB']:.5f} dB.</p>
<div class="scroll"><table class="runs"><thead><tr><th>Rigol · pass</th><th>Start UTC</th><th>Minutes</th><th>100 Hz</th><th>1 kHz</th><th>Sine fit (dB)</th><th>AC RMS (dB)</th><th>Original files</th></tr></thead><tbody>{runs}</tbody></table></div>
<h2>Check exclusions and shutdown</h2>
<p>The replay checked {audit['raw_trace_count']:,} distinct traces. The new passes accepted {audit['new_trace_count']} traces and rejected {sum(c['rejected'] for c in fresh)} individual captures on timing. Only the period check used a moving average. The fit used the original samples. The comparison excludes {n} incomplete {rejection} from the new series.</p>
{interrupted(audit['excluded'])}
<p>Both Rigol outputs read off before and after every complete pass. The driver sent the local control command. The Siglent returned to 25 ms/div and 50 mV/div on CH2.</p>
<p><a href="entry.png">Initial scope</a> · <a href="entry.json">Initial output flags</a> · <a href="screens.log">Screen checks</a> · <a href="attempts.txt">All starts</a> · <a href="complete.txt">Verified passes</a></p>
<h2>Vocabulary</h2>
<p><b>DC coupling</b> includes steady voltage. <b>High Z</b> indicates a high impedance load. <b>Vpp</b> means volts peak to peak. <b>RMS</b> means root mean square. A <b>digitizer count</b> is one digital amplitude step. <b>dB</b> means decibels. <b>mV/div</b> sets the vertical scale. <b>ms/div</b> sets the time scale.</p>
<footer><a href="../../setup.html">Scope Link</a> · <a href="procedure.txt">Tool versions and source checksums</a> · <a href="driver-checks.log">Offline checks</a> · <a href="../../sweep/CONTEXT.md">Test procedure</a></footer>
</main></body></html>"""


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('previous', type=Path)
    cli.add_argument('current', type=Path)
    cli.add_argument('--data-only', action='store_true')
    args = cli.parse_args()
    dest = args.current.resolve()
    screens = (dest/'screens.log').read_text()
    require('PASS 230 measurement screens and 20 entry and shutdown screens.' in screens,
            'Replay all ten screen records before publishing.')
    rows, audit = analyze(args.previous, dest)
    old = prior_input(dest.parent/'2026-12-25-ch1-return')
    save(rows, audit, dest)
    plot(rows, dest/'pair.png')
    if not args.data_only:
        conclusion = (dest/'interpretation.txt').read_text().strip()
        require(conclusion, 'Review the readings first.')
        (dest/'index.html').write_text(page(rows, audit, old, conclusion))


if __name__ == '__main__':
    main()

