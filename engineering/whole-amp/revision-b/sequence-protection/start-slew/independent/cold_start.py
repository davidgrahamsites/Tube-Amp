"""Replay the archived full 132 V start with the active latch and an energized receiver envelope."""
import guard_trial as g
import coupled
import startup
from unittest.mock import patch
import numpy as np
import json

def envelope(raw,p):
    # This approximation represents uninterrupted negative bias during permission.
    d=g.deck.swap(raw,'Rindependent pre 0 1186200',g.detector(p))
    return g.deck.swap(d,'.end','\n'.join([g.controller(p,True),g.receiver(p,True),'.ic V(lat)=0','.end']))

def run(dry=False):
    original=g.deck.gate
    before=startup.analyze
    cmd=g.sp.cmd
    notes={}
    p=dict(corner=0,od=0.,weak=True,oc=True,limit=2.)
    def gate(*args,**kwargs):
        d=original(*args,**kwargs)
        base=g.read(g.HERE.parent/'evidence/full.json')
        assert coupled.sha256(d.encode()).hexdigest()==base['net_sha256']
        if dry:print('\n'.join(line for line in d.splitlines()if any(word in line.lower() for word in ['1186','independent',' vref','logic','alert','lat ','detect ','watch '])))
        return envelope(d,p)
    def save(line):
        if line.startswith('save i(va)'):line+=' v(lat) v(neg) v(offset) v(control) v(detect)'
        return cmd(line)
    def capture(out,start,stop,hz):
        before(out,start,stop,hz)
        t=np.asarray(g.sp.vector('time'))
        def v(n):return np.asarray(g.sp.vector('v('+n+')'))
        notes.update(samples=len(t),prearm_V=float(np.max(v('lat')[t<6.9998])),
            latch_min_on_V=float(min(v('lat')[t>=7.])),neg_max_on_V=float(max(v('neg')[t>=7.])),
            source_peak_V=float(max(v('offset'))),gate_peak_V=float(max(v('control'))),
            comparator_max_V=float(max(v('detect'))))
    with patch.object(g.deck,'gate',gate),patch.object(startup,'analyze',capture),patch.object(g.sp,'cmd',save):
        r=coupled.run(coupled.JOBS['full'],dry)
    return dict(p=p,**r,**notes)
if __name__=='__main__':
    print(run(True),flush=True)
    r=run()
    print(r['pre_end_V'],r['source_peak_V'],r['latch_min_on_V'])
    (g.E/'full.json').write_text(json.dumps(r,allow_nan=False,indent=1)+'\n')
