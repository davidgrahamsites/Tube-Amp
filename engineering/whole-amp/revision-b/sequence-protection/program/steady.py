"""Use the original warm 132 V rating method on the two programming values."""
from pathlib import Path
from unittest.mock import patch
import sys
import divider
from divider import HERE,STORE,ARCHIVE,ph,p,np,FALSE
import rating_source as source
from rating_source import g
import rating
import steady_meter

LINE=132
END=.9
STOP=.901
PREV=ARCHIVE/'combined-offCguard-132.json'
OLD=ph.read(PREV)
DRIVE=OLD['drive_mVpk']
SEED=OLD['runs'][-1]['initial_slow_nodes_V']

def original(root):
    assert all(x['input_mVpk']==DRIVE and x['initial_slow_nodes_V']==SEED for x in OLD['runs'][-2:])
    assert rating.assess(*OLD['runs'][-2:])==OLD['checks'] and OLD['checks']['audio_and_winding_only']
    d,_=source.model_at(root,LINE)
    source.check_base(d)
    assert source.digest(d,DRIVE,SEED)==OLD['runs'][-1]['applied_deck_sha256']
    changed=divider.edit(d)
    source.check_base(changed)
    return changed

def identity(root,steps):
    assert steps in (128,256)
    changed=original(root)
    keys=(source,g,g.off,g.model,g.c,g.off.cutoff,p,p.parallel,p.rated,p.rated.sp,p.meters,
          rating,steady_meter,divider,steady_meter.floor,steady_meter.o,ph,ph.s)
    files=[Path(__file__),PREV,ARCHIVE/'opening-train-132-400-256.json',*[Path(x.__file__)for x in keys]]
    hashes={x.name:ph.sha(x)for x in files}
    assert len(hashes)==len(files)
    return changed,dict(**FALSE,line_V=132,Hz=60,steps=steps,inputs=hashes,drive_mVpk=DRIVE,
      reference=OLD['runs'][-1]['applied_deck_sha256'],candidate=source.digest(changed,DRIVE,SEED),
      upper_ohm=divider.UPPER,lower_ohm=divider.LOWER,rating_end_s=END,reference_end_s=STOP)

def sample(deck,nodes,end,steps,keep,record):
    assert p.fixture_hash(deck)==record['candidate'] and end==END and keep==.405
    assert len(set(nodes))==len(nodes) and steps==record['steps']
    sp=p.rated.sp
    sp.load(deck)
    names=tuple(nodes)+g.off.cutoff.INNER
    try:
        sp.cmd('option itl4=300')
        sp.cmd('save '+' '.join('v('+k+')'for k in names))
        h=1./(1000*steps)
        sp.cmd(f'tran {h:.15g} {STOP:.12g} 0 {h:.15g}')
        t=np.asarray(sp.vector('time'))
        if not len(t)or t[-1]<STOP-1.e-9:
            raise RuntimeError(('Transient failed',sp.logs[-12:]))
        assert t[0]<1.e-6 and abs(t[-1]-STOP)<1.e-9
        assert np.min(np.diff(t))>0 and np.max(np.diff(t))<1.0001*h
        def wave(key):
            z=np.asarray(sp.vector(f'v({key})'))
            assert np.isfinite(z).all() and len(z)==len(t)
            return z
        # Check off-state gate limits on the whole transient. Retain only
        # the last 405 ms for the ordinary audio and heat calculations.
        inner=g.off.cutoff.verify({k:wave(k)for k in g.off.cutoff.INNER})
        i=int(np.searchsorted(t,end-keep))-1
        j=int(np.searchsorted(t,end))
        assert 0<i<j<len(t)
        cut=np.r_[t[i:j],end]
        grid=np.arange(round(STOP/ph.s.STEP)+1)*ph.s.STEP
        feed={}
        waves={}
        for key in nodes:
            v=wave(key)
            waves[key]=np.r_[v[i:j],np.interp(end,t,v)]
            if key in ('htct','heater'):feed[key]=np.interp(grid,t,v)
            del v
        g.off.MONITOR.clear()
        g.off.MONITOR.update(inner=inner,samples=j+1,first=float(t[0]),last=end)
        record.update(samples=len(t),rating_samples=j+1,guard_samples=len(t)-j-1)
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    record['current']=steady_meter.forward(grid,feed['htct'],feed['heater']/12.)
    return cut,waves

def solve(root,steps):
    changed,base=identity(root,steps)
    report=dict(base)
    def warm(deck,seed):
        d=p.parallel.change(deck,p.rated.one_line(deck,'.ic '),
                            '.ic '+' '.join(f'v({n})={v:.15g}' for n,v in seed.items()))
        return p.parallel.change(d,'Vdrive_env envelope 0 PWL(0.00000000 0 0.40000000 0 0.50000000 1)',
                                  'Vdrive_env envelope 0 PWL(0 0 .004 1)')
    def instrument(t,w,end):
        return g.measure(t,w,end,60)
    def trial(*args):
        return sample(*args,report)
    nodes=tuple(dict.fromkeys(p.rated.NODES+p.LATE+g.model.NODES+g.NAMES))
    rpa=float(p.rated.one_line(changed,'RPA ').split()[-1])
    assert rpa==float(p.rated.one_line(changed,'RPB ').split()[-1])==90.52235
    print('steady.py start',steps,base['candidate'],flush=True)
    with patch.object(p.rated,'NODES',nodes),patch.object(p.rated,'warm_source',warm),\
            patch.object(p.rated,'run_transient',trial),patch.object(p,'RPA',rpa,create=True):
        result=p.parallel.evolve(changed,DRIVE,SEED,END,steps,winding_sensor=instrument)
    assert result['applied_deck_sha256']==report['candidate']
    assert identity(root,steps)[1]==base
    report['rating']=result
    return report

def check(root,z,steps):
    _,info=identity(root,steps)
    assert all(z[k]==v for k,v in info.items())
    r=z['rating']
    assert r['applied_deck_sha256']==info['candidate'] and r['initial_slow_nodes_V']==SEED
    assert r['duration_s']==END and z['samples']==z['rating_samples']+z['guard_samples']
    assert z['guard_samples']>100 and len(r['last_four_100ms'])==4
    assert r['steady_winding_sensor']['cutoff']['last']==END
    assert len(z['current'])==4
    for y in z['current'].values():
        assert y['flags']==steady_meter.o.flags(y['bounds'])
        assert len(y['actual_A'])==7 and max(y['actual_A'])<=y['bounds']['open_A']+1.e-10
    print('steady.py checked',steps,rating.power(r),r['last_four_100ms'][-1]['distortion_pct'],
          z['current']['CB349']['bounds'],z['current']['CB349']['flags'],flush=True)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    root=Path(sys.argv[1])
    for flag in sys.argv[2:]:
        if flag.startswith('--'):continue
        steps=int(flag)
        name=f'rated-{steps}.json'
        report=ph.read(STORE/name) if '--check'in sys.argv else solve(root,steps)
        check(root,report,steps)
        divider.save(name,report,'--check'in sys.argv)
