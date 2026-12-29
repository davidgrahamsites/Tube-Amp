"""Apply a limited drive to one warm circuit at a time. Read the three winding currents."""
from pathlib import Path
import json
import sys
import warm as w
from warm import np,p,ph,HERE
import winding_math as heat

# Parameters are line, interval, steps per audio cycle and fraction of the original drive.
TESTS={'limited':(220,800,256,1.),'reduced':(132,400,256,.98)}
PROBES=('v(htct)','v(heater)','v(speaker)','v(envelope)','i(vt)','i(va)','i(vb)')
SEGMENTS={'Rt':'i(vt)','Ra':'i(va)','Rb':'i(vb)'}

def path(label):
    return HERE/'evidence'/f'.sample-{label}.npz'

def circuit(root,label):
    line,ms,steps,fraction=TESTS[label]
    original,meta=w.case(root,line,ms,steps,102,100)
    old=meta['command']
    prefix='Vdrive_env envelope 0 PWL('
    assert old.startswith(prefix) and old.endswith(')')
    points=old[len(prefix):-1].split()
    if fraction!=1.:
        points[1::2]=[f'{fraction*float(x):.8g}'for x in points[1::2]]
    new=prefix+' '.join(points)+')'
    deck=p.parallel.change(original,old,new) if old!=new else original
    assert deck.replace(new,old)==original
    assert 'Bfallback b_screen 0 I=max(0,V(b_screen)-10)/78400' in deck
    assert 'Boldmonitor b_screen 0 I=max(0,V(b_screen)-8)/76950' in deck
    assert 'Rctsense htct 0 .1' in deck
    assert len(points)==30 and all(float(z)>=0 for z in points)
    assert all(float(z)==fraction for z in points[5::8])
    meta.pop('paired')
    # Add one millisecond of baseline after the three complete 400 ms periods.
    # The 800 ms traces keep identical control and limited stop times.
    extra=32 if line==132 else 0
    meta.update(command=new,fixture=p.fixture_hash(deck),fraction=fraction,
                extra_samples=extra,stop_s=meta['end_s']+extra/ph.b.RATE)
    return deck,meta

def windows(end):
    return [(k/10,(k+1)/10)for k in range(2,round(10*end))]

def section(t,current,ohms,end):
    return [heat.exposure(t,current,a,b,ohms)for a,b in windows(end)]

def capture(t,read,meta):
    end=meta['end_s']
    assert t[0]<1.e-6 and abs(t[-1]-meta['stop_s'])<1.e-9 and np.all(np.diff(t)>0)
    assert np.max(np.diff(t))<=1.0001*meta['base']['step_s']
    def wave(key):
        z=read(key)
        assert len(z)==len(t) and np.isfinite(z).all()
        return z
    grid=np.arange(round(meta['stop_s']/ph.s.STEP)+1)*ph.s.STEP
    ratio=meta['fraction']
    envelope=wave('v(envelope)')
    assert np.allclose(np.interp([.05,.15,.299],t,envelope),[0,ratio,ratio])
    for a in meta['schedule_s']:
        at=[a-.001,a+.00002,a+.0001,a+.05,a+.0999,a+.10002,a+.15,a+.25]
        assert np.allclose(np.interp(at,t,envelope),ratio*np.array([1,1.01,1.02,1.02,1.02,1.01,1,1]))
    assert np.allclose(envelope[t>=end-.01],ratio)
    del envelope
    speaker=wave('v(speaker)')
    output=[w.output(t,speaker,a)for a,b in windows(end)]
    del speaker
    ref=np.interp(grid,t,wave('v(heater)')/12.)
    ct=wave('v(htct)')
    stim=np.interp(grid,t,ct)
    ct/=.1
    measures={}
    for name,probe in SEGMENTS.items():
        z=wave(probe)
        if name in ('Rt','Rb'):
            ct+=z
        measures[name]=section(t,z,meta['base']['ohms'][name],end)
        del z
    residual=float(np.max(abs(ct)))
    assert residual<1.e-6
    span=meta['period_ms']//100
    assert len(output)==3*span+1
    meta.update(accepted=len(t),pre=output[0],events=[dict(attack=output[j],
       recovery=output[j+1],tail=output[j+span-1])for j in range(1,len(output),span)],
       windows=output,windings=measures,current_error_A=residual)
    return dict(stim=stim,ref=ref,grid=grid)

def solve(root,label):
    trial,meta=circuit(root,label)
    meta['source_hash']=ph.sha(Path(__file__))
    print('reduced_drive.py start',label,meta['fixture'],flush=True)
    sp=p.rated.sp
    sp.load(trial)
    try:
        sp.cmd('option itl4=300')
        sp.cmd('save '+' '.join(PROBES))
        step=meta['base']['step_s']
        sp.cmd(f"tran {step:.15g} {meta['stop_s']:.12g} 0 {step:.15g}")
        t=np.asarray(sp.vector('time'))
        if not len(t) or t[-1]<meta['stop_s']-1.e-9:
            raise RuntimeError(('Transient failed',sp.logs[-10:]))
        samples=capture(t,lambda key:np.asarray(sp.vector(key)),meta)
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    assert meta['source_hash']==ph.sha(Path(__file__))
    np.savez_compressed(path(label),meta=json.dumps(meta),**samples)
    print('reduced_drive.py finish',label,meta['accepted'],[round(d['attack']['fundamental_W'],5)
              for d in meta['events']],flush=True)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    solve(Path(sys.argv[1]),sys.argv[2])
