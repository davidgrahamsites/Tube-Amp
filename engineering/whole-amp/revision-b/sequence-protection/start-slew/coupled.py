"""Test the gate trial in the archived T06 cold-start adapter. Rebuild hashes before solving."""
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import sys
import json
import numpy as np
import deck
import startup

DIR=deck.HERE/'evidence'
MODEL=Path.home()/'Library/Caches/RenegadeEngineering/current/model/us1m'
BEFORE=deck.HERE.parent/'program/evidence/start-abrupt.json'
original=json.loads(BEFORE.read_text())
PREVIOUS=original['actual']['case']
JOBS={'late':dict(PREVIOUS,end=7.025),'healthy':dict(line=132,step=25e-6,end=7.025),'full':dict(line=132,step=50e-6,end=14.)}
class Stop(Exception):pass

def run(job,dry=False):
    assert sha256(MODEL.read_bytes()).hexdigest()==original['inputs']['us1m']
    apply=startup.modify
    analyze=startup.analyze
    hashes={}
    def route(raw,settings):
        before=apply(raw,settings)
        source=deck.programmed(before,149700)
        if settings.get('control'):
            assert sha256(before.encode()).hexdigest()==original['reference']
            assert sha256(source.encode()).hexdigest()==original['candidate']
        trial=deck.gate(source,{'law':'fet'},start=7.,off=max(8.,settings['end']+1.) if settings['end']>8 else 8.)
        hashes.update(source_sha256=sha256(source.encode()).hexdigest(),trial_sha256=sha256(trial.encode()).hexdigest())
        if dry:raise Stop
        return trial
    def report(out,start,stop,hz):
        assert start==7.
        analyze(out,start,stop,hz)
        def v(k):return np.asarray(startup.m.sp.vector(k))
        t=v('time')
        mask=t>=start
        if not out['limits_met']:mask&=(t-start)<=out['first_violation_s']
        delta=(v('v(xpre.regin)')-v('v(pre)'))[mask]
        i=v('@b.xpre.breg[i]')[mask]
        out.update(post_samples=int(mask.sum()),input_A=float(np.max(abs(v('i(vmeasure)')[mask]))),
              over_13V_A=float(np.max(abs(i[delta>13]))) if np.any(delta>13) else 0.,
              end_drop_V=float((v('v(screen)')-v('v(aftercut)'))[mask][-1]))
    with patch.object(startup,'modify',route),patch.object(startup,'analyze',report):
        try:row=startup.run(job,MODEL)
        except Stop:
            assert dry
            return hashes
    assert not dry and row['net_sha256']==hashes['trial_sha256']
    return dict(**hashes,**row)
if __name__=='__main__':
    for tag,job in JOBS.items():print(tag,run(job,True),flush=True)
    for tag,job in JOBS.items():
        if len(sys.argv)>1 and tag not in sys.argv[1:]:continue
        out=run(job)
        print(tag,out['limits_met'],out['regulator'],out['cutoff'],flush=True)
        (DIR/(tag+'.json')).write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
