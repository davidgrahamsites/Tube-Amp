"""Use the 78.4 kΩ fallback and the same 100 ms overload at seven nominal line points."""
from pathlib import Path
from unittest.mock import patch
from hashlib import sha256
import json
import sys
import numpy as np
import playing_burst as b
import guard_rating as g
import pulse_windows as pw
from guard_rating import p
from rating_windows import LINES


def setup(folder,line,steps):
    assert line in LINES and steps in (64,128,256)
    rated=g.E/f'combined-offCguard-{line}.json'
    target=json.loads(rated.read_text())
    assert target['checks']['audio_and_winding_only'] and not target['release']
    original=g.E/f'burst-{line}-64-2.json'
    # Preserve the earlier drive settings for the two exact waveform comparisons.
    old=json.loads(original.read_text()) if line in (108,242) else None
    drive=old['input_mVpk'] if old is not None else target['drive_mVpk']
    hz=60 if line<150 else 50
    with patch.dict(b.INPUT,{line:drive}):
        deck,ref=b.source(folder,line,2.)
    if old is not None:
        assert p.fixture_hash(deck)==old['fixture'] and old['hz']==hz
        assert drive==b.INPUT[line] and old['factor']==2. and not old['release']
    with patch.object(g.off,'modified',lambda *_:deck):
        model=g.guarded(folder,line,'offC')
    assert model.replace('/78400','/86100').replace(f'* load comparison {g.STAMP}\n','')==deck
    sources=[ref,rated,Path(__file__),p.meters.SIM/'winding-calibration.json']+[
        Path(x.__file__) for x in (b,p,p.rated,p.meters,p.meters.sensor,b.cutoff,pw)]
    if old is not None:sources.append(original)
    hashes={**g.HASHES,**{f.name:sha256(f.read_bytes()).hexdigest() for f in sources}}
    if old is not None:assert all(hashes[k]==digest for k,digest in old['sources'].items())
    row=dict(line_V=line,hz=hz,steps=steps,factor=2.,input_mVpk=drive,old_drive=old is not None,
             release=False,hardware_verified=False,fixture=p.fixture_hash(model),sources=hashes)
    nodes=tuple(dict.fromkeys(p.rated.NODES+p.rated.SLOW_NODES+p.LATE+p.parallel.BANK_PROBES+
                   p.parallel.rating.PROBES+b.model.NODES+b.cutoff.INNER+g.NAMES+pw.nodes(model)+('envelope',)))
    return model,nodes,row


def analyze(t,w,model,row):
    assert t[0]<1.e-6 and t[-1]>=.7-1.e-9 and np.all(np.diff(t)>0)
    assert all(np.isfinite(v).all() for v in w.values())
    assert np.allclose(np.interp([.05,.15,.299,.35,.401,.699],t,w['envelope']),[0,1,1,2,1,1])
    r=float(p.rated.one_line(model,'RPA ').split()[-1])
    assert float(p.rated.one_line(model,'RPB ').split()[-1])==r==90.52235
    m=w['fallback_ma']
    q=w['old_monitor_ma']
    assert np.max(abs(np.maximum(w['b_screen']-10,0)-78.4*m))<.001
    assert np.max(abs(np.maximum(w['b_screen']-8,0)-76.95*q))<.001
    blocks={}
    for k,name in enumerate(b.LABELS):
        one=b.capture(t,w,k,r)
        left,right=k/10,(k+1)/10
        x=np.r_[left,t[(t>left)&(t<right)],right]
        a=np.interp(x,t,m)
        one['guard']=dict(min_mA=float(min(a)),max_mA=float(max(a)),
                          average_W=float(.0784*np.trapezoid(a*a,x)*10.))
        blocks[name]=one
    row.update(samples=len(t),first_s=float(t[0]),last_s=float(t[-1]),cutoff=b.cutoff.verify(w),
               detectors=b.trip(t,w,row['hz']),blocks=blocks,electrodes=pw.readout(t,w,row['hz']))


def run(folder,line,steps):
    model,nodes,row=setup(folder,line,steps)
    path=g.E/f'guard-burst-{line}-{steps}.json'
    print('guard_burst.py',line,steps,len(nodes),flush=True)
    if path.exists():
        prev=json.loads(path.read_text())
        if 'blocks' in prev and all(prev[k]==v for k,v in row.items()):return
    try:
        t,w=p.rated.run_transient(model,nodes,.7,steps,.7)
    except RuntimeError as exc:
        if 'Transient did not complete' not in str(exc):raise
        row['incomplete']=str(exc)[:640]
    else:
        analyze(t,w,model,row)
    path.write_text(json.dumps(row,allow_nan=False,indent=1)+'\n')
    if 'incomplete' in row:raise RuntimeError(row['incomplete'])
    print('guard_burst.py',line,steps,row['blocks']['clipped']['fundamental_W'],
          max(z['thermal']['peak_A'] for z in row['detectors']),flush=True)


if __name__=='__main__':
    from speaker_cases import choose
    for count in sys.argv[3:]:run(Path(sys.argv[1]),choose(sys.argv[2]),int(count))
