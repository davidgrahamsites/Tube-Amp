"""FB-371. Compare the two Siglent inputs with Rigol CH1 fixed. Offline only."""
import csv
import json
from statistics import mean

from dip_audit import check_pair, paths, require
from dip_compare import PLAN
from dip_ports import group, verify_run
from dip_trend import utc


def _blocks(rows):
    """Compare only like settings. Each reading uses its own block's 1 kHz reference."""
    sets = rows[:5], rows[5:10], rows[10:]
    fields = ('level_dB', 'block2_dB', 'block3_dB', 'block4_dB')
    blocks = []
    for number, field in enumerate(fields, 1):
        mv, ms, _ = PLAN[number]
        base, first, second = (mean(r[field] for r in batch) for batch in sets)
        blocks.append(dict(group=number, mV_per_div=mv, ms_per_div=ms,
                           ch1_dB=base, ch2_first_dB=first, ch2_second_dB=second,
                           first_minus_ch1_dB=first-base, second_minus_ch1_dB=second-base,
                           second_minus_first_dB=second-first))
    return blocks


def _excluded(folder):
    """Preserve an interrupted start separately. Require both output flags off."""
    log = (folder/'readings.log').read_text()
    require('Stopped.' in log, folder)
    info = dict(folder=str(folder), last_line=log.splitlines()[-1],
                completed_steps=log.count(' Checked '), off_after=True)
    if 'OFF unconfirmed' in log:
        # Keep the original failure visible. Require the separate shutdown
        # record and a second independent output read after USB recovery.
        recheck = folder/'recheck'
        stop = (recheck/'shutdown.log').read_text()
        entry = (recheck/'second-read.log').read_text()
        check_pair(folder/'readings'/'before.json')
        check_pair(recheck/'outputs.json')
        check_pair(recheck/'second-read.json')
        require('Rigol CH1 to Siglent CH2' in log and 'Both outputs OFF on entry.' in log, folder)
        require('Verified both outputs OFF.' in stop and 'Rigol outputs [false, false]' in entry, folder)
        last = [line.split()[0] for line in log.splitlines() if ' OFF attempt ' in line]
        require(last and utc(last[-1]) < utc(stop.split()[0]) < utc(entry.split()[0]), folder)
        return dict(info, off_evidence='recheck/outputs.json', original_off_confirmed=False,
                    shutdown_utc=stop.split()[0], recheck_utc=entry.split()[0])
    if (folder/'readings'/'after.json').exists():
        check_pair(folder/'readings'/'after.json')
        require('Verified both outputs OFF.' in log, folder)
        return dict(info, off_evidence='readings/after.json')
    # A failed initial setup has no in-run shutdown record. Require an
    # independent off read before the next run. Keep both raw records.
    check_pair(folder/'readings'/'before.json')
    require(info['completed_steps'] == 0 and 'Both outputs OFF on entry.' in log
            and 'Rigol CH1 to Siglent CH2' in log and 'Vpp, ON' not in log
            and 'Stopped. DG1022 settings differ.' in log, folder)
    recheck = folder/'recheck'
    pair = check_pair(recheck/'outputs.json')
    readback = (recheck/'entry.log').read_text()
    require('Both outputs OFF on entry.' in readback and
            'Rigol CH1 to Siglent CH2' in readback, recheck)
    require(utc(log.split()[0]) < utc(readback.split()[0]), recheck)
    return dict(info, off_evidence='recheck/outputs.json',
                recheck_utc=readback.split()[0], recheck_Hz=pair[0]['frequencyHz'])


def _restart(current, details):
    """Validate the six saved runs and the independent post-interruption read."""
    prior = json.loads((current/'resume-reference.json').read_text())
    old = prior['previous_ch2']
    require(len(old) == 6, 'Expected six pre-interruption CH2 passes')
    for saved, check in zip(old, details[5:11]):
        for key in ('directory', 'start', 'trace_sha256', 'fitted_dB'):
            require(saved[key] == check[key], f'Changed CH2 evidence at {check["directory"]}')
    require(prior['last_recorded_utc'] == details[10]['off_utc'], 'Check pass 6 shutdown')
    entry = check_pair(current/'resume.json')
    record = (current/'resume.log').read_text()
    require('Both outputs OFF on entry.' in record and 'Rigol CH1 to Siglent CH2' in record, current)
    stop, start = utc(details[10]['off_utc']), utc(details[11]['start'])
    require(stop < utc(record.split()[0]) < start, 'Check recovery read timing')
    return dict(checked_utc=record.split()[0], gap_min=(start-stop).total_seconds()/60,
                initial_vpp=entry[0]['amplitude'], previous_passes=len(old),
                first_after=7, shift_dB=details[11]['fitted_dB']-details[10]['fitted_dB'],
                mean_since_dB=mean(c['fitted_dB'] for c in details[11:]))


def compare(previous, current, *, partial=False):
    """Require all ten CH2 runs unless explicitly publishing a paused second set."""
    baseline = paths(previous/'complete.txt')
    runs = paths(current/'complete.txt')
    attempts = paths(current/'attempts.txt')
    require(len(baseline) == 5, 'Expected five CH1 passes')
    require((6 <= len(runs) < 10) if partial else len(runs) == 10, 'Check CH2 pass count')
    require(len(set(baseline+attempts)) == len(baseline+attempts), 'Repeated run directory')
    require([p for p in attempts if p in runs] == runs, 'Check CH2 pass order')
    prior = json.loads((previous/'audit.json').read_text())['passes']
    require(len(prior) == 10, 'Use the FB-370 comparison for the CH1 baseline')
    reference = prior[-5:]
    start = utc(reference[0]['start'])
    excluded = [_excluded(p) for p in attempts if p not in runs]
    for skip in excluded:
        if 'recheck_utc' in skip:
            i = next(i for i, f in enumerate(attempts) if str(f) == skip['folder'])
            if partial and i+1 == len(attempts):
                continue
            require(i+1 < len(attempts), 'No subsequent start')
            following = attempts[i+1]
            require(utc(skip['recheck_utc']) < utc((following/'readings.log').read_text().split()[0]),
                    'Expected OFF verification before restart')
    rows, details, signatures = [], [], set()
    for i, folder in enumerate(baseline+runs):
        scope, number = (1, i+1) if i < 5 else (2, i-4)
        row, check = verify_run(folder, number, 1, start, signatures, scope=scope)
        if scope == 1:
            require(check == reference[i], f'CH1 baseline changed at {folder}')
        if details:
            require(utc(details[-1]['off_utc']) < utc(check['start']), 'Check run order')
        require(utc(check['start']) < utc(check['off_utc']), folder)
        row['scope'] = scope
        rows.append(row)
        details.append(check)
    require(len(signatures) == len(rows) * 69, 'Expected 69 distinct accepted traces per pass')

    def gap(index):
        stop = utc(details[index-1]['off_utc'])
        return (utc(details[index]['start'])-stop).total_seconds()/60

    restart = _restart(current, details) if len(runs)>6 and (current/'resume-reference.json').exists() else None
    return rows, dict(restart=restart, partial=partial, complete_ch2=len(runs), passes=details, excluded=excluded, raw_trace_count=len(signatures),
                      gap_min=gap(5), break_min=gap(10), blocks=_blocks(rows),
                      ch1=group(rows[:5]), ch2_first=group(rows[5:10]), ch2_second=group(rows[10:]))


def save(rows, checks, current):
    """Write the fitted amplitudes, original trace links and replay checks."""
    table = []
    for row in rows:
        item = {'channel': row['channel'], 'scope': row['scope'], **row}
        response = item.pop('response')
        item.update({f'level_{hz}Hz_dB': level for hz, level in response.items()})
        table.append(item)
    with (current/'inputs.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    (current/'audit.json').write_text(json.dumps(checks, indent=2)+'\n')
