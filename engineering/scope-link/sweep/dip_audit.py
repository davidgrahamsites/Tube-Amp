"""Replay the four diagnostic groups from disk. Never open an instrument port."""
from pathlib import Path
from statistics import mean
from math import sqrt
from hashlib import sha256
import csv
import json
import re
import dip_analysis as fits
from dip_compare import PLAN, load_fit


def require(condition, message):
    if not condition:
        raise ValueError(str(message))


def check_period(samples, hz, ms, trace, *, moving=False):
    period = 15000 * 1000 / (12 * hz * ms)
    edges = []
    ready = False
    width = max(1, int(period/10)) if moving else 1
    total = 0
    for i, code in enumerate(samples):
        total += code
        if i >= width:
            total -= samples[i-width]
        if i+1 < width:
            continue
        if total < 119*width:
            ready = True
        elif ready and total >= 132*width:
            edges.append(i)
            ready = False
    require(len(edges) >= 2, trace)
    gaps = [b - a for a, b in zip(edges, edges[1:])]
    require(abs(mean(gaps) / period - 1) < 0.015, trace)
    require(max(abs(n - period) for n in gaps) < max(0.025 * period, 6), trace)


def check_pair(filename):
    pair = json.loads(filename.read_text())
    require([p['channel'] for p in pair] == [1, 2], filename)
    require(all(p['outputOn'] is False for p in pair), filename)
    return pair


def audit(root, table, channel, *, scope=1, legacy=False):
    """Recompute all fits. Cross-check 100 Hz with RMS after removing the mean."""
    folder = root / 'readings'
    log = (root / 'readings.log').read_text()
    moving = "Period check: moving mean over 1/10 cycle, unfiltered amplitudes." in log
    before, after = [check_pair(folder / (phase + '.json')) for phase in ('before', 'after')]
    require(channel in (1, 2) and scope in (1, 2) and (not legacy or channel == scope == 1), root)
    if not legacy:
        route = f'Rigol CH{channel} to Siglent CH{scope}'
        require(re.findall(r'Rigol CH\d+ to Siglent CH\d+', log) == [route], f'{root} expected {route}')
        for phrase in ['Both outputs OFF on entry.',
                       'Verified both outputs OFF.', 'Restored 25000 us/div, 50 mV/div',
                       'Sent local control. USB polling stopped.']:
            require(log.count(phrase) == 1, f'{root} missing {phrase}')
        require('OFF unconfirmed' not in log and 'Stopped.' not in log, root)
        idle, source = 2 - channel, channel - 1
        require(before[idle] == after[idle], root)
        require(after[source] == dict(channel=channel, frequencyHz=1000, amplitude=0.2,
                                     waveform='SIN', outputOn=False, unit='VPP',
                                     offsetV=0, loadOhms='High Z'), root)
    expected = [f'{b}-{s}-{mv}mV-{ms}ms-{hz}Hz' for b, (mv, ms, tones) in PLAN.items()
                for s, hz in enumerate(tones, 1)]
    require(re.findall(r' Checked (\S+)', log) == expected, root)
    for name in [*expected, 'before', 'off']:
        require((folder / (name + '.png')).read_bytes().startswith(b'\x89PNG\r\n\x1a\n'), name)
    load_fit(table)
    rows = fits.analyze(root, channel)
    with table.open(newline='') as f:
        saved = list(csv.DictReader(f))
    require(saved == [{k: str(v) for k, v in row.items()} for row in rows], table)
    fitted, raw = ({100: [], 1000: []} for _ in range(2))
    digest = sha256()
    for row in rows:
        path = folder / row['trace']
        samples = path.read_bytes()
        digest.update(samples)
        hz = row['Hz']
        if not legacy:
            check_period(samples, hz, row['ms_per_div'], path, moving=moving)
        if row['block'] == 1 and hz in raw:
            # Full records contain exactly 6 and 60 nominal cycles respectively.
            avg = mean(samples)
            raw[hz].append(sqrt(mean((x - avg)**2 for x in samples)))
            fitted[hz].append(row['RMS_codes'])
    rms100, rms1k = mean(fitted[100]), mean(fitted[1000])
    rejected = list(folder.glob('*-rejected-*.bin'))
    return dict(directory=str(root), source=channel, scope=scope, steps=len(expected),
                accepted=len(rows), rejected=len(rejected), trace_sha256=digest.hexdigest(),
                generator_retries=len(list(folder.glob('*-rejected.json'))),
                start=log.splitlines()[0].split()[0], off_before=True, off_after=True,
                max_residual_ratio=max(r['residual_codes']/r['RMS_codes'] for r in rows),
                fitted_100_codes=rms100, fitted_1000_codes=rms1k,
                fitted_dB=fits.ratio(rms100, rms1k),
                raw_dB=fits.ratio(mean(raw[100]), mean(raw[1000])))


def paths(file):
    return [Path(s).resolve(strict=True) for s in file.read_text().splitlines() if s]


def replay(reference, target):
    runs = paths(target / 'complete.txt')
    attempts = paths(target / 'attempts.txt')
    require(len(set(runs)) == len(runs) == 5, 'Require five distinct runs')
    require([p for p in attempts if p in runs] == runs, 'Check run order')
    prior = audit(paths(reference / 'records.txt')[0], reference / 'fits.csv', 1, legacy=True)
    checks = [audit(p, p / 'fits.csv', 2) for p in runs]
    require(len({r['trace_sha256'] for r in [prior, *checks]}) == 6, 'Repeated recording')
    return dict(reference=prior, passes=checks, excluded=[str(p) for p in attempts if p not in runs])

