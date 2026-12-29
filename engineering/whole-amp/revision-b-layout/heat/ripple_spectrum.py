"""Resolve reservoir ripple by frequency. Use waveform current only, never the leakage resistor."""
from pathlib import Path
import sys
import json
import numpy as np
from positions import E,read,sha
from reservoir import inputs,PART,RATE,MIN_K

BANDS=((0,None),(50,.80),(120,1.),(500,1.2),(1000,1.25),(10000,1.4))
SEGMENT=.100
N=65536
F=1/SEGMENT


def break_down(vector):
    n=len(vector)
    assert n%2==0
    coefficients=np.fft.rfft(vector)/n
    rms2=2*abs(coefficients)**2
    rms2[[0,-1]]*=.5
    # Parseval includes the mean and the real Nyquist term once.
    assert abs(rms2.sum()-np.mean(vector**2))<1.e-12
    dc=float(coefficients[0].real)
    rms2[0]=0.
    ac=float(np.sum(rms2)**.5)
    f=np.arange(len(rms2))*F
    rows=[]
    equiv2=0.
    for i,(lo,ratio) in enumerate(BANDS):
        hi=BANDS[i+1][0] if i+1<len(BANDS) else None
        sel=(f>=lo)&(f<hi if hi is not None else True)
        band=float(np.sum(rms2[sel]))
        eq=band**.5/ratio if ratio else None
        if eq is not None:equiv2+=eq**2
        rows.append(dict(from_Hz=lo,below_Hz=hi,factor=ratio,rms_A=band**.5,equivalent_A=eq))
    assert abs(sum(row['rms_A']**2 for row in rows)-ac*ac)<1.e-12
    effective=(equiv2+(rows[0]['rms_A']/MIN_K)**2)**.5
    assert effective-1.e-9<=ac/MIN_K
    leaders=sorted(range(1,len(f)),key=lambda j:rms2[j],reverse=True)[:10]
    return dict(mean_A=dc,ac_rms_A=ac,total_rms_A=(ac*ac+dc*dc)**.5,covered_at_120_Hz_A=equiv2**.5,
        provisional_at_120_Hz_A=effective,provisional_fraction=effective/RATE,low_factor_fraction=ac/MIN_K/RATE,
        all_one_can_fraction=2*effective/RATE,groups=rows,dominant=[(float(f[j]),float(rms2[j]**.5)) for j in leaders])


def sample(t,y,end):
    begin=end-SEGMENT
    interior=(t>begin)&(t<end)
    u=np.r_[begin,t[interior],end]
    z=np.interp(u,t,y)
    assert min(np.diff(u))>0
    # The direct integral matches the measurement code. Also integrate the square
    # of the piecewise linear current exactly to check the resampling error.
    direct=(np.trapezoid(z*z,u)/SEGMENT)**.5
    linear=(np.diff(u)@(z[1:]**2+z[1:]*z[:-1]+z[:-1]**2)/(3*SEGMENT))**.5
    x=np.interp(begin+np.arange(N)*(SEGMENT/N),t,y)
    hi=break_down(x)
    lo=break_down(x[::2])
    diff=abs(hi['provisional_at_120_Hz_A']-lo['provisional_at_120_Hz_A'])
    assert diff<5.e-5 and abs(hi['total_rms_A']-linear)<5.e-5,(diff,hi['total_rms_A'],linear)
    hi.update(start=begin,end=end,adaptive_rms_A=float(direct),linear_rms_A=float(linear),
              resolution_delta_A=diff,minimum_step_s=float(min(np.diff(u))),maximum_step_s=float(max(np.diff(u))))
    return hi


def analyze(path):
    fields=path.stem.split('-')
    assert fields[:2]==['heat','raw']
    _,_,line,n,end,prefix=fields
    f=E/f'loss-waves-{line}-{n}.json'
    data=read(f)
    assert data['fixture'].startswith(prefix) and data['steps']==int(n)
    with np.load(path) as raw:
        t=raw['t']
        y=raw['y']
        assert max(abs(y-raw['z']))<1.e-7
    checks=[]
    for window in data['windows']:
        stop=window['end_s']
        r=sample(t,y,stop)
        for k in ['C29','C30']:
            assert abs(window['cards'][k]['rms_A']-r['adaptive_rms_A'])<1.e-9
        checks.append(r)
    summary=inputs(data)
    assert abs(checks[-1]['adaptive_rms_A']-summary['terminal_rms_A'])<1.e-9
    assert abs(checks[-1]['end']-float(end))<1.e-7
    return dict(line_V=data['line_V'],fixture=data['fixture'],steps=int(n),trace=sha(path),
                evidence=f.name,evidence_hash=sha(f),windows=checks)


def check():
    # Test each frequency region. Retain an out-of-range 20 Hz component.
    t=np.arange(N)*SEGMENT/N
    hz=[20,100,400,500,1000,10000]
    y=.031+sum(np.sin(2*np.pi*f*t)*.02*(i+1)*2**.5 for i,f in enumerate(hz))
    q=break_down(y)
    expect=sum((.02*(i+1)/(r or MIN_K))**2 for i,(_,r) in enumerate(BANDS))**.5
    assert abs(q['mean_A']-.031)<1.e-8 and abs(q['provisional_at_120_Hz_A']-expect)<1.e-8
    for i,row in enumerate(q['groups']):assert abs(.02*(i+1)-row['rms_A'])<1.e-9
    k=np.r_[0.,np.sort(np.random.default_rng(993).random(15000)),1.]*SEGMENT
    probe=sample(k,np.sin(2*np.pi*100*k)*.1*2**.5,SEGMENT)
    assert abs(probe['provisional_at_120_Hz_A']-.125)<1.e-5
    print('ripple_spectrum.py analytical test',expect,probe['provisional_at_120_Hz_A'])


def main(folder):
    sources=[Path(__file__),Path(__file__).with_name('reservoir.py'),Path(__file__).with_name('ripple_capture.py')]
    cases=[]
    for path in sorted((folder/'ripple').glob('heat-raw-*.npz')):
        item=analyze(path)
        cases.append(item)
        q=item['windows'][-1]
        print('ripple_spectrum.py',item['line_V'],item['steps'],q['ac_rms_A'],q['provisional_at_120_Hz_A'],q['dominant'][:3])
    assert {120,132,220,235.4}<=set(row['line_V'] for row in cases)
    rec=dict(inputs={f.name:sha(f) for f in sources},part=PART,windows_s=SEGMENT,fft_length=N,
       bins_Hz=F,rated_A=RATE,rated_Hz=120,results=cases,release=False,hardware_verified=False,
       assumption='Each band uses the lower frequency multiplier until the next listed frequency. Below 50 Hz remains open. Use 0.8 there for the provisional value only. Exclude DC. No warranty between listed frequencies.')
    (E/'reservoir-ripple.json').write_text(json.dumps(rec,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    check()
    if len(sys.argv)>1:main(Path(sys.argv[1]))
