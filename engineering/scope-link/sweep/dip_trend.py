"""Replay dated sets of five CH2 runs. No instrument access."""
from datetime import datetime
from hashlib import sha256
from statistics import mean
import csv
import json
import re

from dip_analysis import ratio
from dip_audit import audit, paths, require
from dip_compare import levels, load_fit


def utc(stamp):
    return datetime.fromisoformat(stamp.replace('Z', '+00:00'))


def analyze_run(folder, number, start, signatures, *, channel=2, scope=1):
    table = folder / 'fits.csv'
    checks = audit(folder, table, channel, scope=scope)
    with table.open(newline='') as src:
        for r in csv.DictReader(src):
            trace = folder / 'readings' / r['trace']
            digest = sha256(trace.read_bytes()).digest()
            require(digest not in signatures, f'Repeated raw trace at {trace}')
            signatures.add(digest)
    log = (folder / 'readings.log').read_text()
    stop = re.findall(r'^(\S+) Verified both outputs OFF\.', log, re.M)
    require(len(stop) == 1, folder)
    checks['off_utc'] = stop[0]
    codes = load_fit(table)
    db = levels(codes)
    require(abs(db[1,100] - checks['fitted_dB']) < 1e-10, folder)

    def step_rms(step):
        # Each of the two 100 Hz visits has its own 1 kHz reading in group 1.
        return mean(value for (block, s, *_), value in codes.items() if block == 1 and s == step)

    row = dict(run=number, start_utc=checks['start'],
               elapsed_min=(utc(checks['start'])-start).total_seconds()/60,
               level_dB=db[1,100], rms100=checks['fitted_100_codes'],
               rms1000=checks['fitted_1000_codes'], block2_dB=db[2,100],
               block3_dB=db[3,100], block4_dB=db[4,100], ac_rms_dB=checks['raw_dB'],
               first_visit_dB=ratio(step_rms(4),step_rms(1)),
               second_visit_dB=ratio(step_rms(9),step_rms(8)),
               accepted=checks['accepted'], excluded=checks['rejected'])
    return row, checks


def segment(rows):
    """Compare end points and a straight line fit over the same time span."""
    x = [r['elapsed_min'] for r in rows]
    y = [r['level_dB'] for r in rows]
    x0, y0 = mean(x), mean(y)
    slope = sum((a-x0)*(b-y0) for a,b in zip(x,y)) / sum((a-x0)**2 for a in x)
    return dict(first=rows[0]['run'], last=rows[-1]['run'], mean_dB=y0,
                span_min=x[-1]-x[0], change_dB=y[-1]-y[0],
                spread_dB=max(y)-min(y), slope_dB_per_min=slope)


def analyze_sets(*sources):
    """Keep each group of five separate. Match past runs to the preceding audit."""
    require(len(sources) >= 2, 'Need a reference and a new set')
    require(all((d / 'complete.txt').is_file() for d in sources), 'Missing complete.txt')
    groups = [paths(d / 'complete.txt') for d in sources]
    require(all(len(batch) == 5 for batch in groups), 'Expected five complete passes per set')
    folders = [f for batch in groups for f in batch]
    require(len(set(folders)) == len(folders), 'Repeated run directory')
    attempts = paths(sources[-1] / 'attempts.txt')
    require([p for p in attempts if p in groups[-1]] == groups[-1], 'Check new set order')
    reference = json.loads((sources[-2] / 'audit.json').read_text())['passes']
    require(len(reference) == len(folders) - 5, 'Check prior audit')
    start = utc(reference[0]['start'])
    rows, details, signatures = [], [], set()
    for i, folder in enumerate(folders, 1):
        row, check = analyze_run(folder, i, start, signatures)
        if i <= len(reference):
            prior = reference[i-1]
            require(prior['trace_sha256'] == check['trace_sha256'], folder)
            require(prior['start'] == check['start'], folder)
        if details:
            require(utc(details[-1]['off_utc']) < utc(check['start']), 'Check run order')
        require(utc(check['start']) < utc(check['off_utc']), folder)
        rows.append(row)
        details.append(check)
    require(len(signatures) == 69 * len(folders), 'Trace count mismatch')
    spans = [segment(rows[i:i+5]) for i in range(0,len(rows),5)]
    spans.append(segment(rows[-3:]))
    return rows, dict(passes=details, segments=spans, raw_trace_count=len(signatures),
                      excluded_attempts=[str(p) for p in attempts if p not in groups[-1]],
                      gap_seconds=(utc(details[-5]['start'])-utc(details[-6]['off_utc'])).total_seconds(),
                      max_crosscheck_dB=max(abs(r['ac_rms_dB']-r['level_dB']) for r in rows))


def analyze(first, second):
    """Retain the original ten-pass report interface."""
    return analyze_sets(first, second)


def save(rows, checks, dest):
    with (dest/'trend.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (dest/'audit.json').write_text(json.dumps(checks,indent=2)+'\n')

