"""Integrate reverse voltage and turn-on current on the validated AC bridge decks."""
from pathlib import Path
from unittest.mock import patch
from platform import machine
import numpy as np
import sys
import rectifiers as r
from rectifiers import SP,aux,E,read,dump,sha
from rectifier_jobs import compare
sys.path.insert(0,str(r.R/'power'))
import winding_extrema as extrema


def positive_mean(t,v):
    """Integrate the positive part on a linear segment. Split both signs at zero."""
    pos=np.maximum(0.,v)
    total=np.trapezoid(pos,t)
    j=np.flatnonzero((v[:-1]*v[1:])<0.)
    a,b=abs(v[j]),abs(v[j+1])
    error=np.sum((t[j+1]-t[j])*a*b/(a+b))*.5
    return float((total-error)/(t[-1]-t[0]))


ORIGINAL=r.extract
ARMS={'D201':('ac1','bridge_p'),'D202':('ac2','bridge_p'),
      'D203':('bridge_n','ac1'),'D204':('bridge_n','ac2')}


def measure(result):
    record=ORIGINAL(result)
    time=np.asarray(SP.vector('time'))
    start=int(np.searchsorted(time,5.8))
    t=time[start:]
    assert np.all(np.diff(time)>0) and 0<=time[0]<.00001
    weights=.5*np.diff(t)/(t[-1]-t[0])
    def mean(x):return float(weights@(x[1:]+x[:-1]))
    def node(k):return np.asarray(SP.vector('v('+k+')'))[start:]
    measured={}
    for k,(a,b) in ARMS.items():
        q=record['diode'][k]
        current=np.asarray(SP.vector('@'+k.lower()+'[id]'))
        i=current[start:]
        term=node(a)-node(b)
        # Recover the series arm at the exact integration points. The original solver stored die power.
        resistance=(mean(term*i)-q['steady_W'])/mean(i*i)
        die=term-resistance*i
        reverse=np.maximum(-die,0.)
        assert -.000001<resistance<.5,(k,resistance)
        assert abs(max(reverse)-q['reverse_steady_V'])<1.e-5,(k,max(reverse),q['reverse_steady_V'])
        assert abs(mean(i)-q['mean_A'])<1.e-8 and abs(mean(i*i)**.5-q['rms_A'])<1.e-8
        assert abs(max(current)-q['peak_zero_phase_A'])<1.e-5
        # Keep the first 100 ms separate from the final 200 ms. Integrate all current in each 10 ms window.
        j=int(np.searchsorted(time,.1))+1
        a_t=time[:j]
        raw=current[:j]
        exact=extrema.m.exposure(a_t,raw,a_t[0],.1,1.)
        top=extrema.fast(a_t,raw,a_t[0]+.01,.1,100.)
        area=top['peak_A']**2*.01
        assert area<=exact['A2s']+1.e-10
        voltage=positive_mean(t,-die)
        assert 0.<voltage<=mean(reverse)+1.e-10
        measured[k]=dict(arm_ohm=resistance,average_reverse_V=voltage,trap_reverse_V=mean(reverse),
            reverse_time_fraction=mean((die<0.).astype(float)),peak_reverse_V=float(max(reverse)),
            first_peak_A=float(max(raw)),first_100ms_A2s=exact['A2s'],trap_excess_A2s=exact['trap_minus_linear_A2s'],
            peak_10ms_A2s=area,start_s=top['time_s']-.01,interior=top['interior'],
            charge_C=float(np.trapezoid(np.r_[raw[:-1],np.interp(.1,a_t,raw)],np.r_[a_t[:-1],.1])),first_sample_s=float(a_t[0]))
    record['capture']=measured
    return record


def run(folder,limit=0):
    source=E/'loss-rectifier.json'
    h={p.name:sha(p) for p in [source,Path(__file__),Path(r.__file__),aux.SOURCE,Path(extrema.__file__),Path(extrema.m.__file__)]}
    original=read(source)
    assert original['reader_hash']==h['rectifiers.py']
    assert original['source_hash']==sha(aux.SOURCE)
    reference=read(aux.SOURCE)
    deps={p.name:sha(p) for p in aux.INPUTS}
    assert all(deps.get(k)==v for k,v in reference['hashes'].items())
    rows=reference['rows']
    seen={}
    tmp=folder/'reverse-bias'
    tmp.mkdir(exist_ok=True)
    jobs=[454,102,0,272]+list(range(len(rows)))
    manifest=aux.TRIAL.trial_manifest()
    with patch.object(aux.TRIAL,'trial_manifest',lambda:manifest),patch.object(r,'extract',measure):
        for i in jobs:
            row=rows[i]
            key=row['digest']
            if key in seen:continue
            cache=tmp/(key[:24]+'.json')
            rec=read(cache) if cache.exists() else {}
            if rec.get('inputs')!=h:
                new=r.play(row)
                assert new['model_hash']==key
                compare(original['rows'][i],new)
                rec=dict(inputs=h,digest=key,measures=new['capture'],machine=machine())
                dump(cache,rec)
                print('bridge_reverse.py',i,len(seen)+1,round(new['capture']['D201']['average_reverse_V'],5),flush=True)
            assert rec['digest']==key
            seen[key]=rec['measures']
            if len(seen)==limit:return
    assert len(seen)==336 and len(rows)==464
    all_cases=[]
    for i,row in enumerate(rows):
        z=seen[row['digest']]
        q=original['rows'][i]
        assert q['model_hash']==row['digest'] and q['index']==i
        assert all(abs(z[k]['peak_reverse_V']-q['diode'][k]['reverse_steady_V'])<.002 for k in ARMS)
        all_cases.append(dict(index=i,digest=row['digest'],diodes=z))
    info=dict(inputs=h,cases=all_cases,hardware_verified=False,release=False,
        scope='Integrate the negative part of die voltage over the last settled 200 ms. Compare the first sample to 100 ms of the zero-phase start separately. Integrate squared linear current with all interior candidates in the sliding 10 ms window. No reverse leakage model is added to the electrical solution. No minimum fuse or surge rating follows from these trials.')
    dump(E/'bridge-reverse.json',info)
    print('bridge_reverse.py full',len(all_cases),len(seen),flush=True)


if __name__=='__main__':run(Path(sys.argv[1]),int(sys.argv[2]) if len(sys.argv)>2 else 0)
