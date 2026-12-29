"""Offline comparison of the five latest CH2 passes with the five CH1 return passes."""
import csv
import json
from math import log10
from statistics import mean

from dip_audit import paths, require, check_period, check_pair
from dip_compare import levels, load_fit
from dip_noise import noise_summary
from dip_trend import analyze_run, utc


def verify_run(folder, number, channel, start, signatures, *, scope=1):
    row, check = analyze_run(folder, number, start, signatures, channel=channel, scope=scope)
    raw_period_fails = 0
    with (folder/'fits.csv').open(newline='') as stream:
        for entry in csv.DictReader(stream):
            trace = folder/'readings'/entry['trace']
            samples = trace.read_bytes()
            hz, ms = int(entry['Hz']), int(entry['ms_per_div'])
            check_period(samples, hz, ms, trace, moving=True)
            try:
                check_period(samples, hz, ms, trace)
            except ValueError:
                raw_period_fails += 1
    check['raw_period_flags'] = raw_period_fails
    check['moving_period_passed'] = 69
    noise = noise_summary(folder)
    require(abs(noise['full_dB']-row['level_dB']) < 1e-9, folder)
    codes = load_fit(folder/'fits.csv')
    for group in range(1,5):
        for tone in (100,1000):
            row[f'g{group}_{tone}_codes'] = mean(v for (b, _, _, _, hz, _),v in codes.items()
                                                 if b==group and hz==tone)
    response = {hz:v for (block,hz),v in levels(codes).items()
                if block==1 and hz!=1000}
    row.update(channel=channel, response=response, **noise)
    return row,check


def group(rows):
    values = [r['level_dB'] for r in rows]
    return dict(mean_dB=mean(values), low_dB=min(values), high_dB=max(values),
                spread_dB=max(values)-min(values), change_dB=values[-1]-values[0],
                trimmed_mean_dB=mean(r['trimmed_dB'] for r in rows),
                mean_residual_codes=mean(r['residual100_codes'] for r in rows),
                spike_count=sum(r['over8_100']+r['over8_1000'] for r in rows))


def contributions(data):
    """Use matched ranges. Show how each of the two tones affects the difference."""
    results = []
    for number, key in enumerate(('level_dB','block2_dB','block3_dB','block4_dB'),1):
        def gap(field, transform):
            ch2, ch1 = (mean(transform(r[field]) for r in part)
                        for part in (data[:5], data[5:]))
            return ch1-ch2
        low, ref = [gap(f'g{number}_{hz}_codes', lambda x: 20*log10(x)) for hz in (100,1000)]
        net = gap(key, float)
        require(abs(low-ref-net) < 1e-10, 'Check reference levels')
        results.append(dict(group=number, tone_dB=low, reference_dB=ref, difference_dB=net))
    return results


def compare(previous, current):
    ch2 = paths(previous/'complete.txt')
    ch1 = paths(current/'complete.txt')
    attempts = paths(current/'attempts.txt')
    require(len(ch1)==len(ch2)==5 and len(set(ch2+ch1))==10, 'Expected ten distinct runs')
    require([f for f in attempts if f in ch1]==ch1, 'Check CH1 order')
    original = json.loads((previous/'audit.json').read_text())['passes']
    require(len(original)==15, 'Use the 15-pass CH2 reference')
    start = utc(original[10]['start'])
    signatures, data, details = set(), [], []
    for i, folder in enumerate(ch2+ch1):
        channel, number = (2,11+i) if i<5 else (1,i-4)
        row, check = verify_run(folder,number,channel,start,signatures)
        if i < 5:
            saved=original[10+i]
            for key in ('directory','start','trace_sha256','fitted_dB'):
                require(saved[key]==check[key], folder)
        if details:
            require(utc(details[-1]['off_utc']) < utc(check['start']), 'Check timestamps')
        require(utc(check['start']) < utc(check['off_utc']), folder)
        data.append(row)
        details.append(check)
    require(len(signatures)==690, 'Check trace count')
    excluded = []
    for folder in attempts:
        if folder in ch1:
            continue
        log = (folder/'readings.log').read_text()
        check_pair(folder/'readings'/'after.json')
        require('Verified both outputs OFF.' in log,folder)
        excluded.append(dict(folder=str(folder),last_line=log.splitlines()[-1],
                             completed_steps=log.count(' Checked '), off_after=True))
    old, new = group(data[:5]),group(data[5:])
    return data,dict(passes=details, excluded=excluded, ch2=old, ch1=new,
                     contributions=contributions(data),
                     difference_dB=new['mean_dB']-old['mean_dB'],
                     trimmed_difference_dB=new['trimmed_mean_dB']-old['trimmed_mean_dB'],
                     gap_min=(utc(details[5]['start'])-utc(details[4]['off_utc'])).total_seconds()/60,
                     raw_trace_count=len(signatures))


def save(rows, checks, dest):
    flat=[]
    for row in rows:
        sample = {'channel':row['channel'], **row}
        response = sample.pop('response')
        sample.update({f'level_{hz}Hz_dB':db for hz,db in response.items()})
        flat.append(sample)
    with (dest/'ports.csv').open('w',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=flat[0])
        writer.writeheader()
        writer.writerows(flat)
    (dest/'audit.json').write_text(json.dumps(checks,indent=2)+'\n')

