"""Run one L1 sensitivity at the unchanged T06 startup boundary."""
from pathlib import Path
from hashlib import sha256
import json
import sys
from itertools import product
from unittest.mock import patch
import numpy as np

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
import simulate
import highline_cases as cases
import highline_limits

E=ROOT/'evidence'


def models():
    for line in (132,242,108,198):
        yield f'{line}-rated',(line,8,77.05)
        for l,r in product((85,115),repeat=2):
            yield f'{line}-{l}-{r}',(line,round(8*l/100,2),round(77.05*r/100,5))


def limits(deck,henry):
    old='Lch choke screen 8\n'
    assert deck.count(old)==1
    return deck.replace(old,f'Lch choke screen {henry}\n')


def expected(line,henry,ohm,method=11):
    ref=simulate.LINES[line]
    text=cases.regenerate((line,ref,'direct',method,0,'reference'))
    z=f'Rch main choke {ref}\n'
    assert text.count(z)==1
    return limits(text.replace(z,f'Rch main choke {ohm}\n'),henry)


def solve(line,henry,ohm,method=11):
    reference=simulate.boot.simulate
    local=simulate.local
    observer=simulate.observe
    def observe(get,mode):
        report=observer(get,mode)
        t=get('time')
        current=get('i(lch)')
        before=t<7
        above=np.abs(current)>.150
        first=int(np.argmax(above))
        peak=int(np.argmax(np.abs(current)))
        loss=ohm*np.trapezoid(current**2,t)
        entries=np.flatnonzero(np.diff(np.r_[False,above,False].astype(int)))
        upper=sum(t[min(b,len(t)-1)]-t[max(a-1,0)] for a,b in entries.reshape(-1,2))
        lower=sum(t[b-1]-t[a] for a,b in entries.reshape(-1,2))
        return dict(report,L1=dict(peak_A=abs(current[peak]),at_s=t[peak],
                    before_A=max(abs(current[before])),after_A=max(abs(current[~before])),
                    first_above_s=t[first] if above.any() else None,
                    total_loss_J=loss,stored_peak_J=.5*henry*current[peak]**2,
                    dwell_upper_s=upper,dwell_lower_s=lower,excursions=len(entries)//2))
    def vary(v,r,setting,mode):
        assert r==simulate.LINES[v]
        return reference(v,ohm,setting,mode)
    with patch.object(simulate,'local',lambda deck,mode: limits(local(deck,mode),henry)), \
         patch.object(simulate.boot,'simulate',vary),patch.object(simulate,'observe',observe), \
         patch.object(simulate,'SAVE',simulate.SAVE+' i(lch)'):
        rec=simulate.run(line,method=method)
    return dict(rec,inductance_H=henry,resistance_ohm=ohm)


def check(row,spec):
    line,henry,ohm=spec
    r=row['result']
    assert row['mode']=='direct' and row['resolution_ns']==0
    assert row['method'] in (11,12,13)
    assert (row['line_V'],row['inductance_H'],row['resistance_ohm'])==spec
    assert r['DCR_ohm']==ohm and r['case']['line']==line
    h=sha256(expected(*spec,row['method']).encode()).hexdigest()
    assert r['net_sha256']==r['trial_sha256']==h
    x=row['observed']['L1']
    assert abs(x['peak_A']-r['max_A'])<1e-7
    assert abs(ohm*r['rms_A']**2-r['winding_W'])<1e-9
    assert x['dwell_lower_s']-1e-8<=r['above_150mA_s']<=x['dwell_upper_s']+1e-8
    return highline_limits.check(row)


if __name__=='__main__':
    assert __debug__
    key=sys.argv[1]
    design=dict(models())[key]
    method=int(sys.argv[2])
    row=solve(*design,method)
    name=E/(key+'.json')
    body=json.dumps(row,allow_nan=False,indent=1)+'\n'
    if sys.argv[3:]==['--save']:
        name.write_text(body)
    assert name.read_text()==body
    print(key,row['result']['max_A'],check(row,design),flush=True)
