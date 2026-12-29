"""Compare identical 1 kHz windows around a large input on the warm complete circuit."""
from pathlib import Path
from unittest.mock import patch
from hashlib import sha256
import sys
import json
import numpy as np
import off_rating as off
from off_rating import p,model,c,cutoff

INPUT={108:10.99445,198:11.02205,120:9.682,220:9.67737,132:9.396,235.4:9.45812,242:9.384135}
LABELS=('initial_quiet','attack','before','clipped','initial_return','middle_return','late_return')


def source(folder,line,factor):
    warm=p.m.OUT/f'playing-{line}.json'
    ref=json.loads(warm.read_text())['runs'][-1]
    seed=p.next_seed(ref)
    seed['grade_half']=seed['cl_p1']/2
    assert 'mid' in seed
    del seed['mid']
    with patch.dict(c.OPTIONS,{'offC':model.VERSIONS['C']}),patch.object(c,'NET',model.trial_input):
        d=p.parallel.hot.hot.driven_deck(off.modified(folder,line,'offC'),INPUT[line])
    d=p.parallel.change(d,p.rated.one_line(d,'.ic '),
                         '.ic '+' '.join(f'v({n})={v:.15g}' for n,v in seed.items()))
    assert d.count('V(envelope)*sin(6283.185307179586*time)')==1
    env=f'Vdrive_env envelope 0 PWL(0 0 .1 0 .104 1 .3 1 .30004 {factor} .4 {factor} .40004 1)'
    return p.parallel.change(d,p.rated.one_line(d,'Vdrive_env '),env),warm

def trip(t,w,hz):
    sense=p.meters.sensor
    scale=p.meters.amp.read(p.meters.SIM/'winding-calibration.json')
    grid=np.arange(round(.7/sense.STEP)+1)*sense.STEP
    offset=(sense.OFFSET_V+sense.ADC_FS/2/(2**23-1))/sense.SHUNT
    shunt,heater=[np.interp(grid,t,w[n]) for n in ('htct','heater')]
    rows=[]
    for phase,(times,volts,ref) in enumerate(sense.adc_samples(grid,shunt,heater/12)):
        a=abs(volts)*(1+sense.GAIN_ERROR)/sense.SHUNT+offset
        for skew in (-sense.PHASE_SKEW,0.,sense.PHASE_SKEW):
            pos=np.interp(times-skew,times,ref)>=0
            tf,fast,ts,slow=sense.detectors((a*pos,a*~pos),times,hz,False)
            assert len(tf)==len(fast) and len(ts)==len(slow) and len(ts)>10000
            row=dict(phase=phase,skew_s=skew)
            for name,arr,tt,limit in [('fast',fast,tf,sense.FAST_A),('thermal',slow,ts,scale['selected']['threshold_A'])]:
                ix=tt>=.2999
                tt=tt[ix]
                v=arr[ix]*scale['high_scale']
                row[name]=dict(limit_A=limit,peak_A=float(max(v)),peak_s=float(tt[np.argmax(v)]),
                               first_s=float(tt[v>=limit][0]) if (v>=limit).any() else None)
            rows.append(row)
    return rows


def capture(t,w,k,r):
    lo=k/10
    hi=(k+1)/10
    x=np.r_[lo,t[(t>lo)&(t<hi)],hi]
    a={n:np.interp(x,t,b) for n,b in w.items()}
    dt=np.diff(x)
    def stats(y):
        l,h=y[:-1],y[1:]
        mean=float(np.sum((l+h)*dt)*5)
        square=float(np.sum(dt*(l*l+l*h+h*h))*10/3)
        return dict(mean=mean,rms=square**.5,min=float(min(y)),max=float(max(y)))
    one={n:stats(a[n]) for n in ('pickup','speaker','external_send','fx_return','mix_out','bias_out','bias_grid',
          'b_main','b_screen','b_pre','cb506_regdiff','screen_mon','pass_heat','el34_ga','el34_gb','tone_feed','snub')}
    for side in 'ab':
        v=a['ot_p'+side]
        c=a['k_'+side]
        s=a['el34_s'+side]
        i=(a['p'+side+'_w']-v)/r
        j=(a['screen_limited']-s)/1874
        one[side]=dict(plate_W=stats(i*(v-c)),plate_V=stats(v-c),gk_V=stats(a['el34_g'+side]-c),
                       screen_feed_W=stats(j*(s-c)),screen_R_W=stats(j*j*1874),screen_V=stats(s-c),
                       plate_A=stats(i),screen_feed_A=stats(j))
    one['damper_W']=stats((a['ot_4']-a['snub'])**2/4.7)
    v=one['speaker']
    samp=np.interp(lo+np.arange(51200)/512000.,x,a['speaker'])
    h=np.abs(np.fft.rfft(samp))*2**.5/len(samp)
    one.update(total_ac_W=(v['rms']**2-v['mean']**2)/8.,fundamental_W=float(h[100]**2/8),
               harm2to10_pct=float(np.linalg.norm(h[200:1001:100])*100/h[100]) if h[100]>.01 else None,
               max_step_s=float(max(dt)))
    return one


def run(folder,line,steps,factor):
    deck,ref=source(folder,line,factor)
    r=float(p.rated.one_line(deck,'RPA ').split()[-1])
    assert float(p.rated.one_line(deck,'RPB ').split()[-1])==r
    freq=60 if line<150 else 50
    files=[Path(__file__),ref,p.meters.SIM/'winding-calibration.json']+[Path(a.__file__) for a in
            (p,p.rated,p.meters,p.meters.sensor,off,model,c,cutoff)]
    row=dict(line_V=line,hz=freq,steps=steps,factor=factor,input_mVpk=INPUT[line],release=False,hardware_verified=False,
             fixture=p.fixture_hash(deck),sources={f.name:sha256(f.read_bytes()).hexdigest() for f in files})
    target=p.m.OUT/f'burst-{line}-{steps}-{factor:g}.json'
    if target.exists() and all((json.loads(target.read_text())).get(k)==v for k,v in row.items()):
        return
    nodes=tuple(dict.fromkeys(p.rated.NODES+p.rated.SLOW_NODES+p.LATE+p.parallel.BANK_PROBES+
                              p.parallel.rating.PROBES+model.NODES+cutoff.INNER+('envelope',)))
    print('start',target.name,len(nodes),flush=True)
    try:
        t,w=p.rated.run_transient(deck,nodes,.7,steps,.7)
    except RuntimeError as e:
        if 'Transient did not complete' not in str(e):raise
        row.update(incomplete=str(e)[:640])
        print('incomplete',row['incomplete'],flush=True)
    else:
        assert t[0]<1e-6 and t[-1]>=.7-1e-9 and np.all(np.diff(t)>0)
        assert all(np.isfinite(a).all() for a in w.values())
        assert np.allclose(np.interp([.05,.15,.299,.35,.401,.699],t,w['envelope']),[0,1,1,factor,1,1])
        row.update(samples=len(t),cutoff=cutoff.verify(w),detectors=trip(t,w,freq),
                   blocks={name:capture(t,w,k,r) for k,name in enumerate(LABELS)})
        print('done',line,[(u['total_ac_W'],u['harm2to10_pct']) for u in row['blocks'].values()],flush=True)
    target.write_text(json.dumps(row,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    for line in sys.argv[4:]:
        run(Path(sys.argv[1]),float(line) if '.' in line else int(line),int(sys.argv[2]),float(sys.argv[3]))
