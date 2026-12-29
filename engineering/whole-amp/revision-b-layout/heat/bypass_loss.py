"""Resolve five unmodeled input capacitors with a fixed raw-source ripple. Do not alter the supply model."""
from pathlib import Path
from math import sqrt
import sys
import json
import numpy as np
from positions import E,R,read,sha,positions,geometry
from bypass_wave import CASES,name

# DC feed load stays in the main replay. These are separate AC branches.
GROUPS={'control':('vpos',0.,('C209','C242')),'positive':('vpos',6.,('C202','C241')),'negative':('vneg',0.,('C212',))}
PARTS={'C202':(330.e-9,'U4_FILTERED_IN'),'C209':(330.e-9,'CTRL_RAW'),'C241':(22.e-6,'U4_FILTERED_IN'),
       'C242':(22.e-6,'CTRL_RAW'),'C212':(47.e-6,'NEG_RAW')}
N=65536
SPAN=.2


def match():
    idx={v['ref']:v for v in positions().values()}
    pads=geometry('power')
    for k,(v,net) in PARTS.items():
        assert {p[1] for p in pads[k]['pads']}=={net,'GND'}
        token=idx[k]['value'].split()[0]
        assert abs(v-float(token.replace('n','e-9').replace('u','e-6')))<1.e-12
    assert sum(float(idx[k]['value']) for k in ('R801','R802'))==GROUPS['positive'][1]
    return {k:idx[k]['mpn'] for k in PARTS}


def series(q,f):
    # Return complex peak coefficients divided by sqrt(2), omitting the DC and Nyquist bins.
    n=len(q)
    a=np.fft.rfft(q)/n
    assert abs(abs(a[0])**2+abs(a[-1])**2+2*np.sum(abs(a[1:-1])**2)-np.mean(q**2))<1.e-9
    v=a[1:-1]*np.sqrt(2.)
    w=2j*np.pi*np.fft.rfftfreq(n,f/n)[1:-1]
    return v,w


def network(samples,refs,feed,film,can,span=SPAN):
    u,f=series(samples,span)
    esr={k:film if PARTS[k][0]<1.e-6 else can for k in refs}
    adm={k:1./(esr[k]+1./(f*PARTS[k][0])) for k in refs}
    node=u/(1+feed*sum(adm.values()))
    rows={}
    total=np.zeros_like(u)
    for k,y in adm.items():
        current=node*y
        total+=current
        square=float(np.vdot(current,current).real)
        rows[k]=dict(cap_F=PARTS[k][0],ohm=esr[k],current_A=sqrt(square),series_W=esr[k]*square)
    receive=float(np.vdot(total,u).real)
    feed_heat=float(np.vdot(total,total).real)*feed
    err=receive-feed_heat-sum(r['series_W'] for r in rows.values())
    assert abs(err)<1.e-9
    return dict(parts=rows,feed_rms_A=float(np.linalg.norm(total)),input_W=receive,feed_extra_W=feed_heat,
       loss_error_W=err,terminal_rms_V=float(np.linalg.norm(u)),node_rms_V=float(np.linalg.norm(node)))


def wave(raw,node,n,start=5.8):
    t=raw['t']
    value=raw[node]
    assert t[0]<=start and t[-1]>start+SPAN-1.e-8
    y=np.interp(start+SPAN*np.arange(n+1)/n,t,value)
    # Remove the tiny endpoint drift before taking a periodic derivative. Report that correction.
    drift=float(y[-1]-y[0])
    u=y[:-1]-np.arange(n)*drift/n
    return u,dict(raw_drift_V=drift,mean_V=float(np.mean(y[:-1])),swing_V=float(np.ptp(y)),
                   max_step_s=float(np.max(np.diff(t))),samples=len(t))


def trial(raw,a,b):
    record={}
    for key,(node,r,refs) in GROUPS.items():
        u,info=wave(raw,node,N)
        result=network(u,refs,r,a,b)
        low=network(u[::2],refs,r,a,b)
        err=max(abs(v['series_W']-low['parts'][k]['series_W']) for k,v in result['parts'].items())
        assert err<1.e-5,(key,err)
        record[key]=dict(**result,sampling_delta_W=err,trace=info)
    return record


def expand(data):
    result={k:v['series_W'] for z in data.values() for k,v in z['parts'].items()}
    assert set(result)==set(PARTS)
    for k in ('R801','R802'):result[k]=data['positive']['feed_extra_W']/2
    assert abs(sum(result.values())-sum(z['input_W'] for z in data.values()))<1.e-9
    return result


def check():
    t=np.arange(4096)*SPAN/4096
    u=15.+np.sqrt(2.)*.65*np.sin(2*np.pi*100*t)
    x=network(u,['C241'],6.,.1,.5)
    peak=.65/abs(6.5+1./(2j*np.pi*100*22.e-6))
    assert abs(x['feed_rms_A']-peak)<1.e-12
    assert abs(x['parts']['C241']['series_W']-peak**2*.5)<1.e-12
    print('bypass_loss.py one branch',peak,flush=True)


def run(folder):
    parts=match()
    base=Path(__file__)
    source=R/'evidence/jack-budget.json'
    wavepath=base.with_name('bypass_wave.py')
    files=[source,wavepath,base,E/'b1-positions.csv',E/'power-geometry.json',E/'thermal-responses.json']
    table=read(files[-1])
    ids=[r[1] for r in table['order']]
    assert table['grid_mm']==1. and table['reciprocal_error_K_W']<1.e-5
    rows=[]
    for i in CASES:
        q=read(source)['rows'][i]
        f=name(folder,i)
        with np.load(f) as v:
            assert str(v['reader'])==sha(wavepath)
            assert str(v['source'])==sha(source) and str(v['model'])==q['digest']
            raw={a:v[a] for a in ('t','vpos','vneg')}
        for film,can in ((.1,.5),(.1,.1),(.5,2.),(.5,5.)):
            result=trial(raw,film,can)
            extra=expand(result)
            # Inject all incremental ESR and feed heat at the pads for this check.
            rise=sum(p*np.array(table['rows'][ids.index(ref)]['lands_K_W']) for ref,p in extra.items())
            hot=int(np.argmax(rise))
            rows.append(dict(index=i,fixture=q['digest'],line_V=q['line_V'],raw=sha(f),film_ohm=film,can_ohm=can,
                     branches=result,extra_W=extra,total_W=sum(extra.values()),mean_pad_rise_K=float(rise[hot]),ref=ids[hot]))
        print('bypass_loss.py',i,rows[-4]['extra_W'],rows[-4]['mean_pad_rise_K'],flush=True)
    out=dict(inputs={p.name:sha(p) for p in files},hardware_verified=False,release=False,part=parts,rows=rows,
      method='Linear periodic response of B1 input bypass capacitors. Fixed raw voltage. Nominal 6 Ω resistive feed only. Ignore regulator input impedance, cable inductance, DC leakage, changing capacitance and loading of the original deck. Exclude from the operating sum.')
    (E/'bypass-ripple.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    check()
    if len(sys.argv)>1:run(Path(sys.argv[1]))
