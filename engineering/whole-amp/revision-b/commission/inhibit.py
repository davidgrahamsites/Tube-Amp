"""Check a saved sequence for a repeat that should have been withheld. No live outputs."""
from pathlib import Path
import json
import math
import sys
import winding_events as events

# Engineering reserve for these 100 ms stress models only. Keep both independent trip levels.
OPEN_LIMIT=.264
MIN_RECOVERY=9600
MAX_WIDTH=3200
assert (events.w.RATE,events.w.SLOW,events.w.FAST)==(32000,.275,.450)


def range_high(pair):
    lo,hi=pair
    if not (0<=lo<=hi and math.isfinite(hi)):raise ValueError('Missing current interval')
    return hi


def inspect(view):
    """Process in time order. A trip, missing coverage or earlier block stays latched in this file."""
    if any(view[k] is not False for k in ('hardware_verified','release','operation_authorized')):
        raise ValueError('Inspect only offline captures')
    if view['summary']['recorded_rate_Hz']!=events.w.RATE:raise ValueError('Unknown sample rate')
    rows=view['segments']
    if len(rows)<5 or [k['stage'] for k in rows]!=['before']+['event','recovery']*(len(rows)//2):
        raise ValueError('Incomplete event sequence')
    if not all(p['stop']==q['first'] for p,q in zip(rows,rows[1:])):
        raise ValueError('Missing samples between events')
    reasons=[]
    states=[]
    if view['thermal_lead']['comparison']!='below':reasons.append('thermal lead')
    for r in rows:
        idx=r['event']
        n=r['stop']-r['first']
        if r['stage']=='recovery' and n<MIN_RECOVERY:reasons.append(f'recovery {idx} incomplete')
        if r['stage']=='event':
            start={side:range_high(r['halves'][side]['prior_A']) for side in ('positive','negative')}
            if n>MAX_WIDTH or n<=0:reasons.append(f'event {idx} outside test duration')
            if max(start.values())>=OPEN_LIMIT:reasons.append(f'event {idx} opening state')
            states.append(dict(event=idx,start_index=r['first'],opening_high_A=start,
                      inhibit=bool(reasons),reasons_at_start=reasons.copy()))
        for band in ('fast','slow'):
            if r[band]['comparison']!='below':
                reasons.append(f"{band} {r[band]['comparison']} in {r['stage']} {idx}")
    return dict(scope='Check a historical recording only. A clear opening comparison does not grant permission.',
        release=False,operation_authorized=False,hardware_verified=False,threshold_A=OPEN_LIMIT,
        trip_limits_A=[events.w.FAST,events.w.SLOW],minimum_recovery_samples=MIN_RECOVERY,events=states,
        complete_recovery=not any('incomplete' in reason for reason in reasons),latched=bool(reasons),
        reasons_at_end=reasons,hashes={k:view[k] for k in ('csv_sha256','metadata_sha256','events_sha256')})


def read(data,meta,markers):
    return inspect(events.read(data,meta,markers))


if __name__=='__main__':
    if len(sys.argv)!=4:raise SystemExit('Supply a continuous CSV, its metadata and its marker JSON')
    print(json.dumps(read(*map(Path,sys.argv[1:])),indent=1,allow_nan=False))
