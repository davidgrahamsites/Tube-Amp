"""Replay the 20 kHz command as centered pulses. Keep the averaged deck and every load fixed."""
from pathlib import Path
from unittest.mock import patch
import json
import sys
import numpy as np
import command as source
from command import h,HZ,INITIAL,read,sha
import check_return_pedal_pwm as pwm
import return_playing_stimulus as stimulus

CARRIERS=(376,400,424)
CODE={p.name:sha(p)for p in [Path(__file__),Path(source.__file__),Path(pwm.__file__),Path(stimulus.__file__)]}


def fixture(deck,t,w,khz):
    assert khz in CARRIERS and pwm.CARRIER_EDGE_US==.004 and pwm.SUPPLY==15.
    assert INITIAL==18 and HZ==20000
    stop=INITIAL*1e6/HZ
    period=1000/khz
    pulses=int(np.ceil(stop/period-1.e-10))
    centers=period*(np.arange(pulses)+.5)
    # At 376 kHz the last partial pulse is centered beyond the stop. Take the same phase one tone earlier.
    samples=(centers-(centers>stop)*(1e6/HZ))*1.e-6
    cmd=np.interp(samples,t,w['srcp']-w['srcn'])
    assert min(samples)>=0 and max(samples)<t[-1] and np.max(abs(cmd))<15
    pulse_deck=deck
    area=[]
    scale=[]
    for suffix,sign in (('p',1),('n',-1)):
        k='src'+suffix
        line,=[s for s in deck.splitlines()if s.startswith('B'+k+' ')]
        factor=float(line.split('7.5+(')[1].split(')*v(signal)')[0])
        assert np.max(abs(w[k]-7.5-factor*w['signal']))<1.e-7
        scale.append(factor)
        with patch.object(pwm,'CARRIER_US',period):
            pairs=pwm.switching_leg(cmd,sign)
        edge=pairs[1:].reshape(-1,4,2)
        u=edge[:,:,0]
        assert np.min(u[:,0]-np.arange(pulses)*period)>0 and np.max(u[:,3]-(1+np.arange(pulses))*period)<0
        width=(np.diff(u,axis=1)*(edge[:,1:,1]+edge[:,:-1,1])*.5).sum(axis=1)
        area.append(width/period)
        assert max(abs(area[-1]-7.5-sign*cmd/2))<1.e-8
        pulse_deck=h.rm.trial.change(pulse_deck,line,pwm.pwl('V'+k,k,pairs))
    delta=float(max(abs(area[0]-area[1]-cmd)))
    assert delta<1.e-8 and scale[0]==-scale[1]
    assert all('Bsrc'+k+' 'not in pulse_deck for k in ('p','n'))
    assert abs(15/HZ*khz*1000-round(15/HZ*khz*1000))<1.e-10
    return pulse_deck,samples,cmd,scale[0]*2,delta


def base(folder,key,khz,ns):
    assert ns in (5,10,20)
    p=source.base(folder,key)
    return p.with_name(f'wave-{p.name}-{khz}-{ns}')


def test(folder,key,khz,ns,verify):
    p=base(folder,key,khz,ns)
    path=p.with_suffix('.json')
    npz=p.with_suffix('.npz')
    meta,deck,t,w=source.load(source.base(folder,key))
    d,samples,command,gain,error=fixture(deck,t,w,khz)
    full=round(1e9/(ns*HZ))
    assert abs(full*ns*HZ*1.e-9-1.)<1.e-9
    print('pulse.py input',key,khz,ns,h.rm.fixture_hash(d)[:12],error,flush=True)
    if not verify and not npz.exists():
        tt,ww=h.capture(d,full,INITIAL)
        np.savez(npz,t=tt,**ww)
        result=dict(key=key,code=CODE,source_trace=meta['trace'],fixture=h.rm.fixture_hash(d),sha=sha(npz),
            khz=khz,ns=ns,step_limit=full,edge_ns=4,start_V=0,pulses=len(samples),
            area_error_V=error,cycles=INITIAL,release=False,hardware_verified=False)
        path.write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
    m=read(path)
    assert (m['key'],m['khz'],m['ns'],m['step_limit'])==(key,khz,ns,full)
    assert not m['release']and not m['hardware_verified']and m['sha']==sha(npz)
    assert m['fixture']==h.rm.fixture_hash(d)and m['source_trace']==meta['trace']and m['code']==CODE
    assert m['area_error_V']==error and m['pulses']==len(command) and m['cycles']==INITIAL
    with np.load(npz,allow_pickle=False)as f:
        tt=f['t']
        assert tt[0]==0 and abs(tt[-1]-INITIAL/HZ)<1.e-10 and np.min(np.diff(tt))>0
        assert np.max(np.diff(tt))<=ns*1.0001e-9
        assert all(f[k].shape==tt.shape and np.isfinite(f[k]).all()for k in w)
        delta=max(abs(gain*np.interp(samples,tt,f['signal'])-command))
        level=h.rm.trial.levels(tt,f['fx_return'],HZ)
        print('pulse.py done',key,khz,ns,len(tt),float(delta),level['fundamental_Vpk'],flush=True)
        assert delta<.001


if __name__=='__main__':
    for arg in sys.argv[2:]:
        if arg=='--check':continue
        a,b,khz,ns=arg.split(':')
        test(Path(sys.argv[1]),a+':'+b,int(khz),int(ns),'--check'in sys.argv)
