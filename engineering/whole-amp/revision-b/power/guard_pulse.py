"""Recheck the unfiltered screen guard pulse at primary interruption.

Keep both diode paths at full duty. Observe the shared branch at native solver times.
"""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from unittest.mock import patch
import numpy as np
import weld

m=weld.m
sp=m.sp


def refine(folder,case,step):
    cmd=sp.cmd
    shot={}
    def observe(line):
        v=cmd(line)
        if line.startswith('tran '):
            t=np.asarray(sp.vector('time'))
            i=np.asarray(sp.vector('i(vguard)'))
            diff=np.asarray(sp.vector('v(screen)'))-np.asarray(sp.vector('v(main)'))
            frequency=60 if case['source_V']<150 else 50
            cut=1/frequency+.020
            assert t[-1]>.44999 and np.isfinite(i).all() and np.min(np.diff(t))>0
            def area(y):return float(np.trapezoid(y,t))
            def peak(mask):
                idx=np.flatnonzero(mask)
                k=idx[np.argmax(i[idx])]
                return dict(A=float(i[k]),at_s=float(t[k]),before_s=float(t[k]-t[k-1]),
                            after_s=float(t[min(k+1,len(t)-1)]-t[k]),V=float(diff[k]))
            shot.update(count=len(t),cut_command_s=cut,pre=peak(t<cut),post=peak(t>=cut),
                        min_A=float(min(i)),abs_peak_A=float(max(abs(i))),
                        reverse_V=float(max(-diff)),integral_A2s=area(i*i),
                        positive_energy_J=area(np.maximum(0.,diff*i)),
                        avg_abs_A=area(abs(i))/(t[-1]-t[0]),peak_positive_W=float(max(diff*i)),
                        abs_charge_C=area(abs(i)))
        return v
    with patch.object(sp,'cmd',observe):
        fit=weld.trial((folder,dict(case,step_s=step)))
    assert abs(fit['max_raw_guard_A']-max(shot['pre']['A'],shot['post']['A']))<1e-9
    return dict(native=shot,sampled=fit)


def run(folder):
    source=m.OUT/'weld.json'
    old=json.loads(source.read_text())
    choices=[r for r in old['rows'] if r['case']['interrupt']]
    assert len(choices)==6
    events=[]
    for r,step in product(choices,(20.e-6,5.e-6,1.25e-6)):
        row=refine(folder,r['case'],step)
        if step==20.e-6:
            assert row['sampled']['hash']==r['hash']
            assert abs(row['sampled']['max_raw_guard_A']-r['max_raw_guard_A'])<1.e-6
        events.append(row)
        print('event',len(events),row['native']['post']['A'],row['native']['positive_energy_J'],flush=True)
    doc=dict(hardware_verified=False,release=False,
        description='Primary disconnect after one cycle plus 20 ms. Read native solver samples. Do not assign an ideal switch spike to a rated pulse.',
        hashes={q.name:sha256(q.read_bytes()).hexdigest() for q in (Path(__file__),Path(weld.__file__),source,folder/'us1m')},
        events=events)
    (m.OUT/'guard-pulse.json').write_text(json.dumps(doc,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
