"""Carry the eight-part guard load into the paired warm rating without changing the older monitor."""
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json
import sys
import numpy as np
import off_rating as off
from off_rating import model,c,p

E=p.m.OUT
KEY='offCguard'
DRIVER=E/'guard-power.json'
FAULTS=E/'guard-faults.json'
HASHES={q.name:sha256(q.read_bytes()).hexdigest() for q in
    (Path(__file__),Path(off.__file__),Path(model.__file__),Path(c.__file__),DRIVER,FAULTS)}
STAMP=sha256(json.dumps(HASHES,sort_keys=True).encode()).hexdigest()
RMIN=78400
NAMES=('fallback_ma','old_monitor_ma')


def guarded(folder,line,loop):
    d=off.modified(folder,line,loop)
    legs=json.loads(DRIVER.read_text())['eight_at_375_with_100uA']
    assert legs['nominal_ohm']*(1.-legs['tolerance'])==RMIN
    assert d.count('/86100')==3
    assert 'Bfallback b_screen 0 I=max(0,V(b_screen)-10)/86100' in d
    assert 'Boldmonitor b_screen 0 I=max(0,V(b_screen)-8)/76950' in d
    # Change the real current sink, the monitor and the bookkeeping expression together.
    d=d.replace('/86100','/'+str(RMIN))
    assert d.count('Bfallback ')==1 and d.count('Boldmonitor ')==1
    return d.replace('\n.end\n',f'\n* load comparison {STAMP}\n.end\n')


def measure(t,w,end,f):
    record=off.capture(t,w,end,f)
    i=t>=end-.1
    assert np.sum(i)>1000
    def mean(x):
        return float(np.trapezoid(x[i],t[i])/(t[-1]-t[i][0]))
    a=w['fallback_ma']
    b=w['old_monitor_ma']
    assert np.all(np.isfinite(a)) and np.all(np.isfinite(b))
    assert np.max(np.abs(.001*a[i]*RMIN+10-(.001*b[i]*76950+8)))<.001
    record['guard']=dict(resistance_ohm=RMIN,clamp_V=10.,mean_mA=mean(a),max_mA=float(max(a[i])),
        raw_min_V=float(min(a[i])*.001*RMIN+10.),old_monitor_mA=mean(b),
        extra_at_same_rail_mA=mean(a)*(1.-RMIN/86100.),mean_W=mean(a*a)*1.e-6*RMIN)
    return record


def run(folder,line):
    reference=E/f'combined-offC-{line}.json'
    old=json.loads(reference.read_text())
    assert old['checks']['audio_and_winding_only'] and old['controls']==list(model.VERSIONS['C'])
    extra=tuple(q for q in model.NODES+NAMES if q not in p.LATE+p.rated.NODES)
    with patch.dict(c.OPTIONS,{KEY:model.VERSIONS['C']}),patch.object(c,'NET',model.trial_input),\
         patch.object(p,'net',guarded),patch.object(p,'capture',measure),\
         patch.object(p,'LATE',p.LATE+extra),patch.object(p.rated,'run_transient',off.checked):
        c.trial(folder,line,KEY,old['drive_mVpk'])
    dst=E/f'combined-{KEY}-{line}.json'
    data=json.loads(dst.read_text())
    assert data['runs'][0]['input_mVpk']==old['drive_mVpk']
    prior=old['runs'][-2]
    first=data['runs'][0]
    assert first['steps_per_cycle']==prior['steps_per_cycle']==128
    assert first['applied_deck_sha256']!=prior['applied_deck_sha256']
    data.update(hashes={**HASHES,reference.name:sha256(reference.read_bytes()).hexdigest()},
        matched_128_W=dict(before=c.r.power(prior),after=c.r.power(first)),
        monitor='Use 78.4 kΩ to a 10 V clamp. Preserve the other 76.95 kΩ path to 8 V. The first 128-step trial uses the old drive level. Initial seed states can differ. Check late-window drift independently.',
        hardware_verified=False,release=False)
    dst.write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    for token in sys.argv[2:]:
        run(Path(sys.argv[1]),float(token) if '.' in token else int(token))
