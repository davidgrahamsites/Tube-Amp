"""Apply time-domain signals to the unmodified wet cell and its measured output port."""
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json
import platform
import sys
import numpy as np
from wet_cell import SP,seed,read,E,sha

SENSE=['in','target','out','io','bo','be','bbas','abc','vp','vn','ref']
START=.0015
CYCLES=8
OPTS='.options method=gear maxord=2 reltol=.0001 vntol=1e-7 abstol=1e-12 itl1=110 itl4=400'
MODES={'source':('Vport',.010),'command':('VCTRL',.0001),'test':('Itest',.0001)}


class KeepDeck(Exception):
    pass


def fixture(q):
    decks=[]
    def capture(deck):
        decks.append(deck)
        raise KeepDeck
    seed.calibrated.cache_clear()
    with patch.object(SP,'load',capture):
        try:seed.calibrated(q['trim_total_ohm'],q['command_V'])
        except KeepDeck:pass
    d,=decks
    assert 'CBI bo be 1n' in d and 'CF io out 10p' in d and 'RLOAD out 0 110k' in d
    return d


def drive(deck,mode,amplitude,frequency,short):
    if short:deck=deck.replace('RLOAD out 0 110k','RLOAD out 0 10000.1')
    if mode=='idle':return deck.replace('.temp 27','.temp 27\n'+OPTS)
    label=MODES[mode][0]
    row,=[x for x in deck.splitlines() if x.startswith(label+' ')]
    source=row.split(' AC ')[0]
    value=float(source.split()[-1])
    tail=f' SIN({value} {amplitude} {frequency} {START})'
    return deck.replace(row,source+tail).replace('.temp 27','.temp 27\n'+OPTS)


def simulate(deck,optran,stop,step):
    keys={k:f'v({k})'for k in SENSE}
    keys.update(control='i(v.xota.v3)',port='i(vport)')
    SP.logs.clear()
    SP.load(deck)
    try:
        SP.cmd('save '+' '.join(keys.values()))
        SP.cmd(optran)
        SP.cmd(f'tran {step} {stop} 0 {step}')
        t=np.asarray(SP.vector('time')).copy()
        assert t.size and t[-1]>=stop-1e-10 and min(np.diff(t))>0,(t[-1:],SP.logs[-3:])
        w={k:np.asarray(SP.vector(n)).copy() for k,n in keys.items()}
    finally:
        SP.cmd('destroy all')
        SP.cmd('remcirc')
    assert all(len(y)==len(t) and np.isfinite(y).all() for y in w.values())
    for name,nominal in (('vp',15),('vn',-15),('ref',5)):
        assert max(abs(w[name]-nominal))<1.e-6
    w['C630']=w['io']-w['out']
    w['C631']=w['bo']-w['be']
    w['estimated']=(5-w['be'])/1.e4+w['C631']/1.e5+(w['bo']-w['bbas'])/1.e3-(w['abc']+15)/1.e6
    return t,w


def period(t,w,frequency,last):
    dt=1./frequency
    t0=last-dt
    u=np.r_[t0,t[(t>t0)&(t<last)],last]
    assert len(u)>=100
    s=np.exp(-2j*np.pi*frequency*(u-START))
    out={}
    for name,y in w.items():
        v=np.interp(u,t,y)
        mean=float(np.trapezoid(v,u)/dt)
        v-=mean
        z=2j*np.trapezoid(s*v,u)/dt
        record=dict(mean=mean,re=float(z.real),im=float(z.imag),
                    rms=float(np.sum((v[:-1]**2+v[1:]**2+v[:-1]*v[1:])*np.diff(u))/(3*dt))**.5)
        if name in ('C630','C631'):
            cap=1.e-11 if name=='C630' else 1.e-9
            record['i_rms_A']=float(cap*np.sqrt(np.sum(np.diff(v)**2/np.diff(u))/dt))
        out[name]=record
    return out


def collect(q,short,mode,frequency,n,scale):
    level=q['command_V']
    base=fixture(q)
    peak=0 if mode=='idle' else scale*MODES[mode][1]
    text=drive(base,mode,peak,frequency,short)
    op='optran 0 0 0 100n 200u 0' if level==3.75 else 'optran 0 0 0 1u 300u 0'
    end=START+CYCLES/frequency
    step=1./(n*frequency)
    t,w=simulate(text,op,end,step)
    # The adaptive solver can straddle the first edge. Sample an earlier quiet point.
    stamp=START-.0001
    j=int(np.searchsorted(t,stamp))
    assert t[j]<START
    idle={k:float(np.interp(stamp,t,v))for k,v in w.items()}
    assert abs(idle['target']-level)<1.e-7
    assert abs(idle['out'])<.006 and abs(idle['be']-level)<.002
    assert abs(idle['control']-idle['estimated'])<1.e-9,(level,idle)
    assert abs(idle['control']-q['control_A'])<1.e-9 if level==3.75 else abs(idle['control'])<1.e-9
    y=[period(t,w,frequency,end-lag/frequency)for lag in (2,1,0)]
    if mode not in ('test','idle'):
        src=y[-1]['in' if mode=='source' else 'target']
        assert abs(src['re']/peak-1)<.001 and abs(src['im']/peak)<.001
    return dict(command_V=level,short=short,mode=mode,f_Hz=frequency,max_step_s=step,steps=n,scale=scale,
            amplitude=peak,idle_s=stamp,deck_sha256=sha256(text.encode()).hexdigest(),optran=op,samples=len(t),
            idle=idle,cycles=y)


def jobs(rows,name):
    levels={q['command_V']:q for q in rows if q['command_V']>=3.75}
    assert set(levels)=={3.75,4.995,5}
    for freq in (1000,20000):
        for v,q in levels.items():
            for mode in (('source','command','test')if v==3.75 else ('command','test')):
                for short in ([False] if mode=='test' else [False,True]):
                    if name in ('coarse','fine','half'):
                        yield q,short,mode,freq,(200 if name=='coarse' else 400),(.5 if name=='half' else 1.)
                    elif name=='stress' and mode!='test' and (v==3.75 or mode=='command'):
                        yield q,short,mode,freq,400,np.sqrt(2.)*(1. if mode=='source' else .010)/MODES[mode][1]


def study(folder,name):
    origin=E/'loss-wet.json'
    rows=read(origin)['rows']
    device=platform.machine()
    refs=[Path(__file__),origin,Path(seed.__file__),Path(seed.cal.__file__),Path(seed.cal.base.__file__)]
    refs.extend(Path(d.split('"')[1])for d in fixture(rows[-1]).splitlines() if d.startswith('.include "'))
    src={p.name:sha(p) for p in refs}
    path=folder/f'wet-settled-{device}-{name}.json'
    if path.exists():
        report=read(path)
        assert report['inputs']==src
    else:report=dict(inputs=src,arch=device,mode=name,runs=[],hardware_verified=False,release=False)
    cases=list(jobs(rows,name))
    for i,job in enumerate(cases):
        if i<len(report['runs']):continue
        a=collect(*job)
        report['runs'].append(a)
        path.write_text(json.dumps(report,allow_nan=False)+'\n')
        print('wet_tone.py',device,name,i+1,len(cases),a['command_V'],a['mode'],a['f_Hz'],
              round(a['idle']['control']*1e6,8),flush=True)
    assert len(cases)==len(report['runs'])>0


if __name__=='__main__':
    for arg in sys.argv[2:]:study(Path(sys.argv[1]),arg)
