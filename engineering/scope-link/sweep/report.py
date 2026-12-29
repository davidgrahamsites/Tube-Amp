"""Build an offline report from a prior sweep and four complete sets of measurements."""
import argparse
import csv
import json
import math
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from html import escape
from pathlib import Path
from urllib.parse import quote

import audit
import compare

HERE = Path(__file__).resolve().parent
READER = HERE.parents[2] / 'docs/engineering-reader'
RUNS = Path.home() / 'Documents/Scope Link Runs'
LABELS = ['Prior', 'Run 1', 'Run 2', 'Run 3', 'Run 4']


def as_time(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def verify(roots):
    if len(set(roots)) != 5:
        raise ValueError('Choose five distinct complete run folders.')
    summaries, digests = [], set()
    for name, root in zip(LABELS, roots):
        check, files = audit.audit(root)
        if summaries and as_time(check['first']) <= as_time(summaries[-1]['last']):
            raise ValueError('Supply the prior run first. Use capture order for all four repeats.')
        traces = tuple(item[1] for item in files)
        if traces in digests:
            raise ValueError(f'{name} duplicates an entire earlier waveform sequence.')
        digests.add(traces)
        check['label'] = name
        check['sha256'] = {stem: dict(trace=raw, screen=png) for stem, raw, png in files}
        summaries.append(check)
    return summaries


def excluded(roots, summaries):
    """Include only saved unsuccessful attempts in this comparison interval."""
    first = summaries[0]['first'][:19].replace(':', '-') + 'Z'
    last = summaries[-1]['last'][:19].replace(':', '-') + 'Z'
    for status in sorted(RUNS.glob('*-Audio-Sweep-*/status.txt')):
        folder = status.parent
        if not first <= folder.name[:20] <= last or folder in roots or (folder/'sweep.csv').exists():
            continue
        log = folder/'readings.log'
        count = log.read_text().count(' Recorded ') if log.exists() else None
        yield dict(folder=folder.name, status=status.read_text().strip(), recorded=count)


def table(headings, rows, label):
    head = ''.join(f'<th scope="col">{v}</th>' for v in headings)
    body = ''.join('<tr><th scope="row">' + row[0] + '</th>' +
                   ''.join(f'<td>{v}</td>' for v in row[1:]) + '</tr>' for row in rows)
    return (f'<div class="scroll" tabindex="0" role="region" aria-label="{label}">'
            f'<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')


def render(out, roots, records, attempts, rows):
    def url(file):
        if file.is_relative_to(RUNS) and not out.is_relative_to(RUNS):
            return file.as_uri()
        return quote(os.path.relpath(file, out), safe='/')

    def link(file, title):
        return f'<a href="{url(file)}">{escape(title)}</a>'

    def names_at(field, v):
        points = [f"{r['rigol_Hz']:g}" for r in rows if math.isclose(r[field], v, abs_tol=1e-8)]
        return ', '.join(points) + ' Hz' if len(points) <= 5 else f'{len(points)} frequencies'

    def optional_files(root, names):
        return ' · '.join(link(root/key, title) for key, title in names if (root/key).is_file())

    source, incidents = [], []
    for name, root, rec in zip(LABELS, roots, records):
        files = [('sweep.csv', 'Means'), ('captures.csv', '93 readings'), ('readings.log', 'Log')]
        if rec['shutdown'] == 'automatic':
            state = 'Automatic OFF'
            files += [('readings/after.json', 'OFF'), ('readings/off.png', 'Final screen')]
        elif rec['shutdown'] == 'independent':
            state = '<a href="#recovery">Independent OFF</a>'
            recovery = [('status.txt', 'Status'), ('independent-off.log', 'Recovery log'),
                        ('readings/independent-off.json', 'Both output states'),
                        ('readings/independent-off.png', 'Final screen')]
            for key, _ in recovery:
                if not (root/key).is_file():
                    raise ValueError(f'Missing recovery evidence for {name} · {key}')
            incidents.append(
                f'<aside class="notice"><strong>FAIL · {name} automatic shutdown.</strong> '
                f'The last reading was saved at {escape(rec["last"][11:23])} UTC. '
                'The app then failed to confirm CH1 OFF. All 93 readings were complete before this failure. '
                'A separate OFF command and an independent readback confirmed both Rigol outputs OFF. '
                'The comparison includes all 31 points from this run.'
                f'<br>{optional_files(root, recovery)}</aside>')
        else:
            raise ValueError(f'Unknown shutdown result for {name}.')
        source.append([name, rec['first'][:19].replace('T',' '), rec['last'][11:19],
                       str(rec['retry']), f"{rec['max_error_pct']:.3f}%", state, optional_files(root, files)])
    evidence = table(['Record', 'First read UTC', 'Last UTC', 'Retries', 'Max Hz error', 'Shutdown', 'Evidence'],
                     source, 'Capture records')
    alerts = '<section id="recovery">'+''.join(incidents)+'</section>' if incidents else ''
    captures = []
    for name, root in zip(LABELS, roots):
        cells = []
        with (root/'captures.csv').open(newline='') as stream:
            for item in csv.DictReader(stream):
                frame = root/item['screen']
                cells.append([f"{float(item['rigol_Hz']):g}", item['read'], item['utc'][11:23],
                              f"{float(item['scope_Hz']):g}", f"{float(item['min_mV']):g}",
                              f"{float(item['max_mV']):g}", f"{float(item['mVpp']):g}",
                              link(frame,'Screen'), link(frame.with_suffix('.bin'),'Trace')])
        captures.append(f'<details><summary>{name} · 93 individual readings</summary>' +
                        table(['Set Hz', 'Read', 'UTC', 'Scope Hz', 'Min mV', 'Max mV', 'mVpp', 'PNG', 'Codes'],
                              cells, name+' individual readings') + '</details>')

    rejected = []
    for attempt in attempts:
        folder = RUNS/attempt['folder']
        links = optional_files(folder, [('status.txt', 'Status'), ('readings.log', 'Log'),
                                         ('partial.csv', 'Partial CSV'), ('frequency-check.log', 'Frequency check'), ('preflight.log', 'Preflight check')])
        n = attempt['recorded']
        label = f'{n} points saved' if n is not None else 'Count unavailable'
        rejected.append(f'<li><strong>{escape(folder.name[:20])} · {label}</strong><br>'
                        f'{escape(attempt["status"])}<br>{links}</li>')
    stopped = '<ul>'+''.join(rejected)+'</ul>' if rejected else '<p>No separate stop records found.</p>'
    means = table(['Hz', *LABELS, 'Mean', 'Spread', 'Change', 'Change dB'],
                  [[f"{r['rigol_Hz']:g}", *[f'{r[k]:.2f}' for k in
                    ('prior_mean_mVpp', 'run1_mean_mVpp', 'run2_mean_mVpp', 'run3_mean_mVpp',
                     'run4_mean_mVpp', 'mean_mVpp', 'spread_mVpp')],
                    f"{r['delta_to_prior_mVpp']:+.2f}", f"{r['delta_to_prior_dB']:+.3f}"] for r in rows],
                  'All frequency points')
    peak = max(r['spread_mVpp'] for r in rows)
    spread_db = max(r['spread_dB'] for r in rows)
    identical = sum(r['spread_mVpp'] == 0 for r in rows)
    change = max(abs(r['delta_to_prior_mVpp']) for r in rows)
    lowest = min(r['mean_mVpp'] for r in rows)
    m = {r['rigol_Hz']: r for r in rows}
    hundred, reference = m[100], m[1000]
    low_raw = min(item['raw_100'] for item in records[1:])
    high_raw = max(item['raw_100'] for item in records[1:])
    max_location = 'at '+names_at('spread_mVpp', peak) if peak else 'across the band'
    h = hundred['mean_mVpp']
    ref = reference['mean_mVpp']
    equation = (rf'\(20\log_{{10}}({h:.4f}/{ref:.4f}) \approx {hundred["mean_dB_re_1kHz"]:.3f}\)'
                if (READER/'assets/katex/katex.min.js').exists()
                else f'20 log₁₀({h:.4f}/{ref:.4f}) ≈ {hundred["mean_dB_re_1kHz"]:.3f}')
    assets = url(READER/'assets')
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Scope Link · Four direct BNC sweeps</title>
<link rel="stylesheet" href="{assets}/reader.css">
<link rel="stylesheet" href="{assets}/katex/katex.min.css">
<script defer src="{assets}/katex/katex.min.js"></script>
<script defer src="{assets}/katex/auto-render.min.js"></script>
<script defer src="{assets}/math.js"></script>
<style>
header{{background:#0a1929;border-color:#268d98}}header a{{color:#acebf6}}
body{{background:#edf2f6;color:#142b41}}a,.eyebrow{{color:#035e78}}figure{{margin:1.5rem 0}}
img{{display:block;width:100%;height:auto;border-radius:.6rem}}figcaption{{font-size:.91em;margin-top:.5rem}}
.scroll{{overflow:auto;max-height:35rem;max-width:100%}}table{{display:table;white-space:nowrap;
font-variant-numeric:tabular-nums;font-size:.9em;border-collapse:separate;border-spacing:0}}
th,td{{text-align:right;padding:.45rem .5rem;border-color:#d6e1e9}}th{{background:#ecf3fa}}
thead th{{position:sticky;top:0;z-index:2}}th:first-child{{position:sticky;left:0;text-align:left}}
thead th:first-child{{z-index:3}}tbody tr:hover{{background:#def4fb}}
.check{{background:#e8f6fb;border-color:#14728a}}p,li,summary{{overflow-wrap:anywhere}}
.notice{{margin:1rem 0}}.notice strong{{color:#8a3907}}.math{{padding:.4rem 0}}@media print{{.scroll{{max-height:none}}}}
</style></head><body>
<header><nav aria-label="Evidence">{link(HERE.parent/'setup.html','Scope Link')}
<a href="#levels">All frequencies</a><a href="#records">Run records</a>
<a href="#attempts">Excluded attempts</a><a href="#key">Vocabulary key</a></nav></header>
<main><p class="eyebrow">Bench record · {escape(records[1]['first'][:10])} UTC · 20 Hz to 20 kHz</p>
<h1>Four direct BNC sweeps</h1>
<p>All four repeat means matched at <strong>{identical} of 31 frequencies</strong>.
The largest spread was <strong>{peak:.2f} mVpp</strong> {max_location}.
The largest spread in decibels was {spread_db:.3f} dB.
The four-run mean differed from the prior run by at most {change:.2f} mVpp.</p>
{alerts}
<p>Rigol DG1022 CH1 drove Siglent SDS1062CM CH1 through one BNC cable.
The generator setting was a 200 mVpp sine with 0 V offset and High Z.
The scope used DC coupling, 1× and 50 mV per division.
The amplifier and power supply were outside the test path.</p>
<figure><a href="comparison.png"><img src="comparison.png" alt="Four repeat means and spread from 20 Hz to 20 kHz. The largest spread was {peak:.2f} mVpp."></a>
<figcaption>Open the chart to enlarge it. Circles show the prior run. Diamonds show the mean of four new runs.
The lower panel excludes the prior run. <a href="comparison.csv">Download all 31 comparisons</a>.</figcaption></figure>
<h2>Check the 100 Hz reading</h2>
<p>The lowest four-run mean was {lowest:.2f} mVpp at {names_at('mean_mVpp', lowest)}.
At 100 Hz the prior run measured {hundred['prior_mean_mVpp']:.2f} mVpp.
The four new means ranged from {hundred['min_mVpp']:.2f} to {hundred['max_mVpp']:.2f} mVpp.
Their average was {h:.2f} mVpp. At 1 kHz it was {ref:.2f} mVpp.</p>
<p>Divide the 100 Hz mean by the 1 kHz mean. Convert this voltage ratio to decibels.</p>
<div class="math">{equation} dB</div>
<p>The separate raw trace check used complete cycles. It removed the average code and calculated the root mean square (RMS).
The four RMS results at 100 Hz ranged from {low_raw:.3f} to {high_raw:.3f} dB relative to each run’s own 1 kHz result.
The prior result was {records[0]['raw_100']:.3f} dB.</p>
<p>These readings describe the connected instruments and cable. They cannot isolate the source of a change.
No calibration or amplifier response check was performed.</p>
<h2 id="levels">All 31 frequencies</h2>
<p>Each run entry averages three peak-to-peak voltages. Each voltage equals the screen maximum minus the minimum.
The mean and spread use the four repeats only. Change is the mean minus the prior result.
The final column uses 20 times the base-10 logarithm of the mean divided by the prior result.
Voltages are in mVpp. Calculations use unrounded values.</p>
{means}
<h2 id="records">Run records</h2>
<p class="check"><strong>Measurement data · 372 repeat readings and 93 prior readings verified.</strong>
The audit checked frequency order, generator settings, screen files, voltage arithmetic and whole-cycle RMS.
All recorded frequencies were within 1% of the requested values. The shutdown column identifies how the final OFF state was verified.</p>
<p>Open a run to compare its readings with the original screens and sample codes.
The source links use the saved run folders on this Mac.
Times are UTC. The retry count covers busy screen reads. The audit lists rejected pairs, repeated setpoints and repeated OFF commands separately. <a href="audit.json">Audit details and file fingerprints</a>.</p>
{evidence}
{''.join(captures)}
<h2 id="attempts">Excluded attempts</h2>
<p>These preflight checks and partial runs do not affect the comparison. Each link opens the original record.</p>
{stopped}
<h2>Calculation files</h2>
<p>{link(HERE/'audit.py','Evidence checks')} · {link(HERE/'compare.py','Comparison and chart')} · {link(HERE/'report.py','Report generator')}</p>
<section id="key" aria-label="Report vocabulary"><h2>Vocabulary key</h2><dl>
<dt>BNC and CH1</dt><dd>BNC is the coaxial cable connector. CH1 is channel one.</dd>
<dt>Hz and kHz</dt><dd>Hertz means cycles per second. One kilohertz equals 1,000 Hz.</dd>
<dt>V, mV and mVpp</dt><dd>One volt equals 1,000 millivolts. Millivolts peak to peak measure the full voltage swing.</dd>
<dt>High Z, DC and 1×</dt><dd>High Z selects a high-impedance load. DC coupling retains the direct voltage component. The scope applies no probe multiplier.</dd>
<dt>dB and RMS</dt><dd>Decibels express a ratio. Root mean square measures the effective signal level.</dd>
<dt>Spread</dt><dd>The highest of four means minus the lowest at the same frequency.
Spread in dB compares the highest mean with the lowest by voltage ratio.</dd>
<dt>UTC</dt><dd>Coordinated Universal Time.</dd>
</dl></section></main></body></html>"""


def publish(roots, records, out):
    attempts = list(excluded(roots, records))
    rows = list(compare.compare(compare.read_sweep(roots[0]/'sweep.csv'),
                                [compare.read_sweep(r/'sweep.csv') for r in roots[1:]]))
    out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        stage = Path(tmp)
        subprocess.run([sys.executable, '-B', compare.__file__,
                        *(r/'sweep.csv' for r in roots), stage], check=True)
        payload = dict(completed=records, excluded=attempts,
                       automatic_shutdown_failures=[r['label'] for r in records if r['shutdown']=='independent'],
                       repeat_readings=sum(r['readings'] for r in records[1:]))
        (stage/'audit.json').write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False)+'\n')
        (stage/'index.html').write_text(render(out, roots, records, attempts, rows), encoding='utf-8')
        for name in ('comparison.csv', 'comparison.png', 'audit.json', 'index.html'):
            (stage/name).replace(out/name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prior', type=Path)
    parser.add_argument('repeats', type=Path, nargs=4)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    roots = [(p.parent if p.name == 'sweep.csv' else p).resolve() for p in [args.prior, *args.repeats]]
    out = args.destination.resolve()
    if out in roots:
        parser.error('Use a separate evidence folder for the comparison.')
    try:
        publish(roots, verify(roots), out)
    except (ValueError, OSError, KeyError) as exc:
        parser.error(str(exc))
    print(out/'index.html')


if __name__ == '__main__':
    main()
