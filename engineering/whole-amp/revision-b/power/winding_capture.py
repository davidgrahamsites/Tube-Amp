"""Capture the actual transformer branch currents without changing the repeated-overload circuit."""
from pathlib import Path
from platform import machine
import sys
import json
import numpy as np
import double_burst as d
from double_burst import read,sha

VOLTAGES=('htct','heater','envelope','speaker','line','core','bias_tap','s_t','s_a','s_b','s_h','hv_a','hv_b')
BRANCH=('vt','va','vb','vh')
WINDINGS={'Rt':('s_t','bias_tap','vt'),'Ra':('s_a','hv_a','va'),'Rb':('s_b','hv_b','vb'),
          'Rh':('s_h','heater','vh'),'Rprimary':('line','core',None),'Rctsense':('htct','0',None)}


def fixture(root,line,steps):
    assert steps in (128,256,512,1024)
    deck,_,q=d.case(root,line,128)
    source=d.output(line,128)
    z=read(source)
    assert all(z[k]==v for k,v in q.items()) and z['end_s']==1.1 and not z['release']
    components={}
    for k,(a,b,_) in WINDINGS.items():
        x,=[s for s in deck.splitlines() if s.startswith(k+' ')]
        assert x.split()[1:3]==[a,b] and len(x.split())==4
        components[k]=float(x.split()[3])
    assert abs(components['Rt']+components['Ra']-components['Rb'])<1.e-9
    assert components['Rctsense']==d.SENSOR.SHUNT and d.SENSOR.SHUNT==.1
    deps=[Path(__file__),Path(d.__file__),Path(d.single.__file__),Path(d.single.p.rated.__file__),
          Path(d.monitor.__file__),Path(d.SENSOR.__file__),source,d.monitor.CAL]
    meta=dict(line=line,steps=steps,step_s=1.e-3/steps,end_s=d.END,fixture=q['fixture'],
         ohms=components,inputs={f.name:sha(f) for f in deps},cpu=machine(),line_hz=q['hz'],
         hardware_verified=False,release=False)
    return deck,meta


def simulate(deck,step):
    sp=d.single.p.rated.sp
    sp.load(deck)
    labels={**{k:'v('+k+')' for k in VOLTAGES},**{k:'i('+k+')' for k in BRANCH}}
    try:
        sp.cmd("option itl4=300")
        sp.cmd("save "+" ".join(labels.values()))
        sp.cmd(f"tran {step:.15g} {d.END:.12g} 0 {step:.15g}")
        t=np.array(sp.vector('time'))
        if not len(t) or t[-1]<d.END-1.e-9:
            raise RuntimeError(('Transient failed',sp.logs[-12:]))
        return dict(time=t,**{k:np.array(sp.vector(name)) for k,name in labels.items()})
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def audit(x,meta):
    t=x['time']
    assert t[0]<1.e-6 and abs(t[-1]-d.END)<1.e-9 and (np.diff(t)>0).all()
    assert max(np.diff(t))<=1.0001*meta['step_s']
    for v in x.values():assert len(v)==len(t) and np.isfinite(v).all()
    assert np.allclose(np.interp([.05,.15,.299,.35,.401,.699,.75,.801,1.099],t,x['envelope']),[0,1,1,2,1,1,2,1,1])
    e={}
    for k,(a,b,sensor) in WINDINGS.items():
        if sensor:e[k]=float(np.max(abs((x[a]-x[b])/meta['ohms'][k]-x[sensor])))
    e['ct']=float(np.max(abs(x['vt']+x['vb']+x['htct']/.1)))
    return e


def path(root,line,steps):
    return root/f'tap-energy-{line}-{steps}.npz'


def capture(root,line,steps):
    deck,meta=fixture(root,line,steps)
    cache=path(root,line,steps)
    print('winding_capture.py',line,steps,meta['fixture'],flush=True)
    if not cache.exists():
        raw=simulate(deck,meta['step_s'])
        temp=cache.with_suffix('.writing.npz')
        np.savez_compressed(temp,meta=json.dumps(meta,sort_keys=True),**raw)
        temp.replace(cache)
    else:
        with np.load(cache,allow_pickle=False) as f:
            assert meta==json.loads(str(f['meta']))
            raw={k:f[k] for k in f.files if k!='meta'}
    e=audit(raw,meta)
    print('winding_capture.py',line,steps,len(raw['time']),e,flush=True)
    assert max(e.values())<1.e-6,e


if __name__=='__main__':
    for arg in sys.argv[2:]:
        capture(Path(sys.argv[1]),*map(int,arg.split(':')))
