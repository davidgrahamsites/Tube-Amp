"""Read existing evidence only. Recompute each voltage and RMS and check the generator and shutdown."""
import csv
import hashlib
import json
import math
from pathlib import Path
import sys
from statistics import mean
from analyze import whole_cycle_level
from compare import FREQUENCIES, read_sweep

def check(value, reason):
    if not value:
        raise ValueError(reason)

def audit(root):
    src = root / 'readings'
    log = (root / 'readings.log').read_text()
    check(log.count(' Recorded ') == 31, 'Incomplete log')
    shutdown = 'automatic'
    final = 'after'
    if 'Stopped.' in log:
        # Recovery is separate evidence. Never treat a late OFF as an automatic pass.
        check(log.count('Stopped.') == 1 and 'Stopped. CH1 OFF unconfirmed.' in log
              and log.index('Stopped.') > log.index('Recorded 31 20000.0 Hz'), 'Stopped before last tone')
        proof = (root / 'independent-off.log').read_text().splitlines()
        check(len(proof) >= 2 and proof[0].endswith(' Sent OUTP OFF')
              and proof[1].endswith(' Verified both outputs OFF.')
              and log.split('Stopped.')[0].splitlines()[-1].split()[0] < proof[0].split()[0] < proof[1].split()[0],
              'Missing or invalid independent shutdown record')
        check((root/'status.txt').is_file() and (src/'independent-off.png').read_bytes()[:4]==bytes([137,80,78,71]),
              'No independent shutdown screen or status')
        shutdown, final = 'independent', 'independent-off'
    else:
        check('Rigol CH1 OFF verified.' in log and 'Stopping.' not in log, 'Missing normal shutdown')
    for phase in ['before', final]:
        pair = json.loads((src / (phase+'.json')).read_text())
        check([r['channel'] for r in pair] == [1, 2] and all(r['outputOn'] is False for r in pair),
              phase+' output state')
    summary = read_sweep(root / 'sweep.csv')
    with (root / 'captures.csv').open() as fh:
        readings = list(csv.DictReader(fh))
    check(len(readings)==93, 'Need 93 readings')
    last, first = '', readings[0]['utc']
    raw_levels = {}
    seen = set()
    fingerprints = []
    errors = []
    for i,hz in enumerate(FREQUENCIES):
        number = f'{i+1:02}'
        [setpoint] = json.loads((src / (number+'.json')).read_text())
        check(setpoint == dict(channel=1, outputOn=True, frequencyHz=hz, amplitude=0.2, offsetV=0,
                               loadOhms='High Z', unit='VPP', waveform='SIN'), 'Generator mismatch '+number)
        check(f'Recorded {number} {float(hz)} Hz' in log, 'Point missing '+number)
        levels,peaks = [],[]
        for j,entry in enumerate(readings[3*i:3*i+3],1):
            name = f'{number}-{j}'
            check(float(entry['rigol_Hz'])==hz and int(entry['read'])==j,'Reading order '+name)
            check(entry['utc'] > last and (entry['utc']+' '+name+'.png') in log, 'Wrong timestamp '+name)
            last = entry['utc']
            f = float(entry['scope_Hz'])
            errors.append(100*abs(f/hz-1))
            check(errors[-1]<1, 'Tone mismatch '+name)
            lo = float(entry['min_mV'])
            hi = float(entry['max_mV'])
            check(lo<0<hi and hi-lo==float(entry['mVpp']), 'Peak calculation '+name)
            peaks.append(hi-lo)
            check(entry['screen']==f'readings/{name}.png', 'Screen path '+name)
            image = (root / entry['screen']).read_bytes()
            check(image[:8]==b'\x89PNG\r\n\x1a\n', 'PNG signature '+name)
            data = (src / (name+'.bin')).read_bytes()
            check(len(data)==15000, 'Trace length '+name)
            levels.append(whole_cycle_level(data))
            check(abs(levels[-1]-float(entry['raw_AC_RMS_codes']))<1e-5, 'RMS '+name)
            digest = hashlib.sha256(data).hexdigest()
            seen.add(digest)
            fingerprints.append((name, digest, hashlib.sha256(image).hexdigest()))
        raw_levels[hz] = mean(levels)
        check(abs(summary[hz][0]-mean(peaks))<1e-5,'Peak average '+number)
    for hz,value in raw_levels.items():
        check(abs(20*math.log10(value/raw_levels[1000])-summary[hz][1])<1e-5, 'RMS ratio '+str(hz))
    return dict(directory=root.name,first=first,last=last,frequencies=len(summary),readings=len(readings),
                distinct_traces=len(seen),retry=log.count('Retry screen read.'),max_error_pct=max(errors),
                rejected_pairs=len(list(src.glob('*-rejected-*.bin'))),
                retried_setpoints=len(list(src.glob('*-rejected.json'))),
                retried_off=log.count('Sending OFF again.'),
                minimum_hz=min(summary,key=lambda x:summary[x][0]),at_100=summary[100][0],at_1k=summary[1000][0],
                relative_100=20*math.log10(summary[100][0]/summary[1000][0]),
                raw_100=summary[100][1],off=True,shutdown=shutdown),fingerprints

if __name__=='__main__':
    for folder in sys.argv[1:]:
        print(json.dumps(audit(Path(folder))[0]))
