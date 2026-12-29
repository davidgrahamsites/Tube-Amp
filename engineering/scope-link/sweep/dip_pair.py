"""FB-380. Replay both Rigol outputs on Siglent CH2 using saved records only."""
import csv
import json
from statistics import mean

import dip_inputs
from dip_audit import paths, require
from dip_compare import PLAN
from dip_ports import group, verify_run
from dip_trend import utc


def _attempts(root, channel):
    """Keep interrupted attempts separate from the ten verified passes."""
    runs = paths(root/'complete.txt')
    attempts = paths(root/'attempts.txt')
    require(len(runs) == 10 and len(set(attempts)) == len(attempts), root)
    require([p for p in attempts if p in runs] == runs, f'Check CH{channel} run order')
    excluded = []
    for i, folder in enumerate(attempts):
        if folder in runs:
            continue
        log = (folder/'readings.log').read_text()
        require(f'Rigol CH{channel} to Siglent CH2' in log, folder)
        skip = dip_inputs._excluded(folder)
        if 'recheck_utc' in skip and i+1 < len(attempts):
            following = (attempts[i+1]/'readings.log').read_text()
            require(utc(skip['recheck_utc']) < utc(following.split()[0]), folder)
        excluded.append(skip)
    return runs, excluded


def _blocks(rows):
    """Compare like settings. A negative difference means CH2 read lower."""
    blocks = []
    for n, field in enumerate(('level_dB', 'block2_dB', 'block3_dB', 'block4_dB'), 1):
        mv, ms, _ = PLAN[n]
        values = [r[field] for r in rows]
        a, b, c, d = (mean(values[i:i+5]) for i in range(0, 20, 5))
        first, second = mean(values[:10]), mean(values[10:])
        blocks.append(dict(group=n, mV_per_div=mv, ms_per_div=ms,
                           ch1_first_dB=a, ch1_second_dB=b, ch2_first_dB=c, ch2_second_dB=d,
                           ch1_dB=first, ch2_dB=second, difference_dB=second-first))
    return blocks


def _baseline(previous, excluded):
    """Read just the Siglent CH2 portion of the prior 15-pass report."""
    saved = json.loads((previous/'audit.json').read_text())
    with (previous/'inputs.csv').open(newline='') as stream:
        table = list(csv.DictReader(stream))
    require(not saved['partial'] and saved['complete_ch2'] == 10, 'Prior CH2 set incomplete')
    require(len(table) == len(saved['passes']) == 15, 'Check the prior 15 passes')
    require(saved['excluded'] == excluded, 'Prior interrupted attempts changed')
    if saved['restart'] is not None:
        require(dip_inputs._restart(previous, saved['passes']) == saved['restart'],
                'Prior restart evidence changed')
    return saved, table[5:]


def analyze(previous, current):
    """Return 20 flat rows and the replay audit. Each source is numbered 1–10."""
    old, prior_excluded = _attempts(previous, 1)
    new, excluded = _attempts(current, 2)
    require(len(set(old + new)) == 20, 'Repeated pass folder')
    saved, reference = _baseline(previous, prior_excluded)
    passes = saved['passes']
    prior_origin, origin = utc(passes[0]['start']), utc(passes[5]['start'])
    rows, details, signatures = [], [], set()
    for i, folder in enumerate(old + new):
        channel, number = 1 + i//10, 1 + i%10
        row, check = verify_run(folder, number, channel, origin, signatures, scope=2)
        require(utc(check['start']) < utc(check['off_utc']), folder)
        if details:
            require(utc(details[-1]['off_utc']) < utc(check['start']), 'Overlapping passes')
        response = row.pop('response')
        row = {'channel': channel, 'scope': 2, **row}
        row.update({f'level_{hz}Hz_dB': value for hz, value in response.items()})
        if channel == 1:
            require(check == passes[i+5], f'Prior trace or audit changed at {folder}')
            # The earlier CSV measured time from the first Siglent CH1 pass.
            elapsed = (utc(check['start'])-prior_origin).total_seconds()/60
            old_row = dict(row, elapsed_min=elapsed)
            require({k: str(v) for k, v in old_row.items()} == reference[i],
                    f'Prior table changed at {folder}')
        rows.append(row)
        details.append(check)

    require(len(signatures) == 20 * 69, 'Expected 1,380 distinct traces')
    sets = []
    for i in range(0, 20, 5):
        gap = None
        if i:
            gap = (utc(details[i]['start'])-utc(details[i-1]['off_utc'])).total_seconds()/60
        summary = group(rows[i:i+5])
        if i < 10:
            key = 'ch2_first' if i == 0 else 'ch2_second'
            require(summary == saved[key], f'Prior summary changed at {key}')
        sets.append(dict(summary, channel=rows[i]['channel'], scope=2,
                         first=rows[i]['run'], last=rows[i+4]['run'], gap_min=gap))
    blocks = _blocks(rows)
    # In the prior report CH2 named the Siglent input. Here it names the Rigol output.
    for block, prior in zip(blocks, saved['blocks'], strict=True):
        for key in ('group', 'mV_per_div', 'ms_per_div'):
            require(block[key] == prior[key], 'Prior scope setting changed')
        for half in ('first', 'second'):
            require(block[f'ch1_{half}_dB'] == prior[f'ch2_{half}_dB'], 'Prior block mean changed')
    return rows, dict(passes=details, sets=sets, blocks=blocks, excluded=excluded,
                      prior_excluded=prior_excluded, prior_restart=saved['restart'],
                      gap_min=sets[2]['gap_min'], baseline_verified=True,
                      raw_trace_count=len(signatures), new_trace_count=sum(r['accepted'] for r in rows[10:]),
                      max_crosscheck_dB=max(abs(r['level_dB']-r['ac_rms_dB']) for r in rows))


def save(rows, audit, current):
    """Save only the new comparison. Preserve the original reports and raw traces."""
    require(not (current/'inputs.csv').exists(), 'Select the new comparison folder')
    require(len(rows) == len(audit['passes']) == 20 and audit['baseline_verified'],
            'Require all 20 verified passes')
    with (current/'pair.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (current/'audit.json').write_text(json.dumps(audit, indent=2)+'\n')
