"""Play an uninterrupted pulse train through the full receiving deck. Retain the end of the run."""
from pathlib import Path
from unittest.mock import patch
import sys
import json
import resource
import time
import numpy as np
from analog import fit,h,HZ,read,sha,CODES,read_source
from pulse import pwm
import currents as cm

CODE={**CODES,Path(__file__).name:sha(Path(__file__)),Path(cm.__file__).name:sha(Path(cm.__file__))}
E=h.E


def deck_for(d,t,v,khz,count):
    assert khz in (376,400,424) and pwm.CARRIER_EDGE_US==.004 and pwm.SUPPLY==15.
    period=1000/khz
    size=int(round(count*1000*khz/HZ))
    assert abs(period*size-count/HZ*1.e6)<1.e-6
    mid=period*(np.arange(size)+.5)*1.e-6
    u=np.interp(mid,t,v)
    assert mid[-1]<t[-1] and abs(u[0])<.001 and np.max(np.abs(u))<14
    u[0]=0.
    out=d
    pairs=[]
    for suffix,sign in (('p',1),('n',-1)):
        ref='src'+suffix
        old,=[s for s in d.splitlines() if s.startswith('B'+ref+' ')]
        with patch.object(pwm,'CARRIER_US',period):points=pwm.switching_leg(u,sign)
        steps=points[1:].reshape((-1,4,2))
        assert np.diff(points[:,0]).min()>.00399
        x=steps[:,:,0]
        assert min(x[:,0]-period*np.arange(size))>0 and max(x[:,3]-period*(1+np.arange(size)))<0
        volt=steps[:,:,1]
        pairs.append(np.sum(np.diff(x,axis=1)*(volt[:,:-1]+volt[:,1:])*.5,axis=1)/period)
        out=out.replace(old,pwm.pwl('V'+ref,ref,points))
    mismatch=float(np.max(abs(pairs[0]-pairs[1]-u)))
    assert mismatch<2.e-9
    return out,mid,u,mismatch


def capture(d,ns,count,probe=False):
    sp=h.SP
    end=count/HZ
    start=(count-11)/HZ
    step=ns*1.e-9
    assert start>0 and 5<=ns<=20
    sp.load(d)
    try:
        sp.cmd('option itl4=300 method=gear')
        sp.cmd('save '+' '.join(f'v({k})'for k in h.NODES)+' i(veqsense)')
        print('held_pwm.py loaded',len(d),step,start,end,flush=True)
        if probe:
            sp.cmd('tran 10n 3u 0 10n')
            assert abs(sp.vector('time')[-1]-3.e-6)<1.e-13
            print('held_pwm.py pilot',len(sp.vector('time')),resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)
            return
        sp.cmd(f'tran {step:.12g} {end:.12g} {start:.12g} {step:.12g}')
        t=np.array(sp.vector('time'))
        print('held_pwm.py finished',len(t),t[0],t[-1],flush=True)
        assert abs(t[0]-start)<step*1.0001 and abs(t[-1]-end)<1.e-10
        w={k:np.array(sp.vector('v('+k+')')) for k in h.NODES}
        w['filter_draw']=-np.array(sp.vector('veqsense#branch'))
        return t,w
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def evaluate(t,w,d,q,end):
    with patch.object(cm,'FIRST',end-4),patch.object(cm,'FINAL',end):
        result=cm.window(t,w,q,d)
    assert result['worst_cycle_balance_W']<.00015
    return result


def trial(work,ix,khz,ns,steps,count,verify,pilot):
    key=fit.NAMES[ix]
    meta,d,t,v=fit.load(fit.address(work,key))
    if pilot:
        # Exercise the large deck loader and the first pulse only. This is never model evidence.
        ta=np.linspace(0,count/HZ,80*count+1)
        ys=np.interp(np.mod(ta,t[-1]),t,v['srcp']-v['srcn'])
        ys[ta<3.e-6]=0
        ys[ta<5.e-6]=0
    else:
        doc,ta,ys=read_source(work,key,steps,count)
        assert doc['raw']==meta['trace'] and doc['initial_abs_V']<.0005
    stamp=time.monotonic()
    deck,mid,command,area=deck_for(d,ta,ys,khz,count)
    tag=f'held-drive-{key}-{khz}-{ns}-{steps}-{count}'
    print('held_pwm.py input',tag,h.rm.fixture_hash(deck)[:14],len(mid),area,flush=True)
    if pilot:return capture(deck,ns,count,True)
    path=E/(tag+'.json')
    pack=fit.address(work,tag).with_suffix('.npz')
    if not verify and not pack.exists():
        times,wave=capture(deck,ns,count)
        np.savez(pack,t=times,**wave)
        print('held_pwm.py elapsed',round(time.monotonic()-stamp,2),'peak RSS',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)
    with np.load(pack,allow_pickle=False)as z:wave={k:z[k] for k in z.files}
    times=wave.pop('t')
    assert np.min(np.diff(times))>0 and np.max(np.diff(times))<=ns*1.0001e-9
    assert times[0]<=(count-10)/HZ and abs(times[-1]-count/HZ)<1.e-10
    assert all(times.shape==a.shape and np.isfinite(a).all()for a in wave.values())
    for n in ('srcn','srcp'):assert wave[n].min()>=-1.e-7 and wave[n].max()<=15.000001
    marks=mid>=times[0]
    gain=2*float(next(s for s in d.splitlines()if s.startswith('Bsrcp ')).split('7.5+(')[1].split(')*v(signal)')[0])
    err=float(np.max(np.abs(gain*np.interp(mid[marks],times,wave['signal'])-command[marks])))
    rows=[evaluate(times,wave,d,meta['request'],j)for j in [count-5,count]]
    assert err<.0015,err
    m=[min(min(x-h.LIMITS[0],h.LIMITS[1]-x) for x in r['levels_Vpk'])for r in rows]
    obj=dict(key=key,code=CODE,fixture=h.rm.fixture_hash(deck),analog=doc,steps=steps,samples=len(times),
        cycles=count,khz=khz,ns=ns,first_s=float(times[0]),end_s=float(times[-1]),pulses=len(command),
        area_error_V=area,reference_error_V=err,limits_V=h.LIMITS,trace=sha(pack),windows=rows,
        worst_margin_V=min(m),hardware_verified=False,release=False)
    if verify:assert read(path)==json.loads(json.dumps(obj))
    else:path.write_text(json.dumps(obj,indent=1,allow_nan=False)+'\n')
    print('held_pwm.py done',tag,err,m,rows[-1]['level_Vpk'],flush=True)


if __name__=='__main__':
    assert __debug__
    for arg in sys.argv[2:]:
        if not arg.startswith('--'):trial(Path(sys.argv[1]),*map(int,arg.split(':')),'--check'in sys.argv,'--pilot'in sys.argv)
