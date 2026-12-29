"""Integrate the actual pulse traces and compare the common idle current with an exact RLC case."""
from pathlib import Path
import sys,json
import numpy as np
import cables as c
from cables import HERE,ROOT,E,read,sha
R=ROOT.parent/'revision-b'
RE=R/'evidence'
sys.path.insert(0,str(R/'return-ripple'))
import network as ripple
import exact
NAMES=('L1','L2','low','C17','C18','rail','dc')
MODES=('J2','C20','C21')


def moments(p,m,low,rail,dc):
    return np.stack([p,m,low,p-low,m+low,rail,dc])


def idle(khz,Rf,Rs,L,C):
    # Two identical PWM outputs have the same idle current and zero winding current.
    # Use a centered square wave smoothed by the 4 ns ramp before sampling.
    count=16384
    k=np.arange(1,count//2)
    hz=k*khz*1.e3
    s=2j*np.pi*hz
    v=15*np.sinc(k/2)*np.cos(k*np.pi)*np.sinc(4.e-9*hz)
    current=v/(Rf+Rs+s*L+1/(s*C))
    a=np.fft.irfft(np.r_[0,current,0]*count/2)
    drive=np.fft.irfft(np.r_[15,v,0]*count/2)
    y=moments(a,a,a*0,2*drive*a/15,np.ones(count))
    mom=y@y.T/count
    reference=exact.response(ripple.Leg(L,C,Rf,Rs),khz*1.e3,15.,4.e-9)
    assert abs(np.sqrt(mom[0,0])-reference['leg_rms_A'])<1.e-7
    assert abs(15*mom[5,6]-2*mom[0,0]*(Rf+Rs))<1.e-8
    return mom


def waveform(path,meta,deck,check,cycles=(14,18)):
    assert sha(path)==meta['sha'] and not meta['hardware_verified'] and not meta['release']
    def ohm(name):
        s,=[l for l in deck.splitlines()if l.startswith(name+' ')]
        return float(s.split()[-1])
    def crop(x):return np.interp(t,ts,x)
    a=(cycles[0]-1)/20000
    b=cycles[1]/20000
    with np.load(path,allow_pickle=False)as f:
        ts=f['t']
        t=np.r_[a,ts[(ts>a)&(ts<b)],b]
        assert ts[0]<=a and ts[-1]>=b-1.e-10 and np.diff(t).min()>0
        vp,vn=crop(f['srcp']),crop(f['srcn'])
        p=(vp-crop(f['legp']))/ohm('Rbridgep')
        n=(vn-crop(f['legn']))/ohm('Rbridgen')
        low=(crop(f['fp'])-crop(f['aftercu']))/ohm('Rlowcopper')
    # 3-point Gauss quadrature is exact for each quartic product of linearly interpolated v and i.
    mom=np.zeros((7,7))
    dt=np.diff(t)/(b-a)
    for x,w in zip((.5-np.sqrt(.15),.5,.5+np.sqrt(.15)),(5/18,4/9,5/18),strict=True):
        def val(z):return (1-x)*z[:-1]+x*z[1:]
        ip,im=val(p),val(n)
        bus=(val(vp)*ip+val(vn)*im)/15
        y=moments(ip,im,val(low),bus,np.ones_like(dt))
        mom+=(y*(dt*w))@y.T
    assert np.linalg.eigvalsh(mom).min()>-1.e-10
    assert abs(mom[5,6]*15-check['watts']['output_W'])<1.e-8
    for i,k in enumerate(NAMES[:5]):
        assert abs(mom[i,i]**.5-check['channels'][k]['rms_A'])<1.e-9
    return mom


def fit_case(key):
    group,ix=key.split(':')
    if group=='choke':return read(RE/'choke-fitted.json')['cases'][int(ix)-1]
    assert group=='cross'
    return read(RE/'pair-cross.json')['rows'][int(ix)-1]['record']


def record(work,code,khz):
    # Preserve checked 10 ns conditions. Use the 5 ns runs to bound time-step error separately.
    new=code.startswith('bound-')
    if new:
        cache=work/'fitted-drive'
        stem='pwm-'+code
        info,=[r for r in read(RE/'fitted-switching.json')['cases'] if r['key']==code and r['khz']==khz]
        trial=info['pulse']
        ref=dict(request=info['request'],fit=info['calibration'],case=code)
        key=code
    else:
        cache=work/'driven'
        key=code.replace(':','-')
        stem='aligned-'+key
        info,=[r for r in read(RE/'driven.json')['rows'] if r['key']==code and r['khz']==khz]
        trial=info['pwm']
        ref=fit_case(code)
    q=ref['request']
    m=read(cache/(key+'.json'))
    assert m['request']==q and ref['fit']['transient']==m['fixture']
    assert m['trace']==trial['meta']['source_trace'] and q['hz']==20000
    deck=(cache/(key+'.cir')).read_text()
    check=trial['reading']
    p=cache/(stem+f'-{khz}-10.npz')
    gram=waveform(p,trial['meta'],deck,check)
    item=dict(case=ref['case'],request=q,fit=ref['fit'],cycles=[dict(filter_A=check['watts']['filter_A'])])
    return gram,item,trial['meta']['sha'],check['watts']['receiving_port_W']


if __name__=='__main__':
    work=Path(sys.argv[1])
    for k in (376,400,424):
        z=idle(k,.012745625,.11,6.5e-6,680.e-9)
        print('excitation.py',k,'idle',round(z[0,0]**.5,7))
        for code in sys.argv[2:]:
            z,a,_,_=record(work,code,k)
            print('excitation.py',k,code,round(z[5,5]**.5,7),round(z[5,-1],7))
