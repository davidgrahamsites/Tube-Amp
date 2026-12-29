"""Set the drive for each line voltage. Check the same input at a shorter time step."""
from pathlib import Path
import json
import sys
import math
import playing as p


def power(r):
    return r['last_four_100ms'][-1]['power_W']


def shift(a):
    v=a['last_four_100ms']
    return abs(v[-1]['power_W']-v[-2]['power_W'])


def assess(a,b):
    assert a['input_mVpk']==b['input_mVpk'] and a['applied_deck_sha256']==b['applied_deck_sha256']
    delta=abs(power(a)-power(b))
    drift=max(shift(a),shift(b))
    residual=abs(power(b)-25)+delta+drift
    thd=max(q['distortion_pct'] for r in (a,b) for q in r['last_four_100ms'][-2:])
    readings=[r['steady_winding_sensor'][name] for name in ('previous','final') for r in (a,b)]
    slow=max(r['slow_A'] for r in readings)
    fast=max(r['fast_A'] for r in readings)
    watts=[r['steady_winding_sensor']['stress'][-1] for r in (a,b)]
    heat={key:max(r[side][key]['mean'] for side in 'ab' for r in watts)
          for key in ('plate_W','screen_feed_W','screen_R_W')}
    margin=min(r['last_four_100ms'][-1]['bank_and_pass']['cb506_regdiff']['min'] for r in (a,b))
    return dict(step_delta_W=delta,drift_W=drift,upper_error_W=residual,
          max_THD_pct=thd,meets_25W=residual<=.025,below_5pct=thd<5,slow_A=slow,fast_A=fast,
          no_winding_trip=slow<.275 and fast<.45,heat=heat,min_regulator_drop_V=margin,
          audio_and_winding_only=residual<=.025 and thd<5 and slow<.275 and fast<.45)


def fit(folder,line,loop=None):
    a=p.first(folder,line)
    attempts=[a]
    limits={}
    slope=2.9
    for i in range(6):
        previous=a
        v=previous['input_mVpk']
        current=power(previous)
        if current<25:
            limits['low']=v
        else:
            limits['high']=v
        x=v+max(-1.15,min(1.15,(25-current)/slope))
        if len(limits)==2 and not limits['low']<x<limits['high']:
            x=(limits['low']+limits['high'])/2
        assert 2<x<18,(line,x)
        start=p.next_seed(previous)
        a=p.analyze(folder,line,x,start,128,loop=loop)
        attempts.append(a)
        if abs(power(a)-25)<.015:
            b=p.analyze(folder,line,x,start,256,loop=loop)
            checks=assess(a,b)
            attempts.append(b)
            if checks['meets_25W']:
                break
            a=b
        if abs(x-v)>.003:
            measured=(power(a)-current)/(x-v)
            if .5<measured<10:
                slope=measured
    else:
        raise ArithmeticError(('Unresolved level or time step',line,[power(t) for t in attempts]))
    data=dict(hardware_verified=False,line_V=line,drive_mVpk=x,checks=checks,runs=attempts,
              scope='Fixed Rtrim at 21 k, 1874 ohm screen pair. The RC bias reserve and monitors load the output. K3 active with zero pickup. Average bridge. Linear magnetics. Both detector phases and three timing offsets. No installed tube, speaker or power certification.')
    out=p.m.OUT/f'playing-{line}.json'
    out.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    print('decision',line,x,checks,flush=True)


if __name__=='__main__':
    for v in sys.argv[2:]:
        fit(Path(sys.argv[1]),float(v) if '.' in v else int(v))
