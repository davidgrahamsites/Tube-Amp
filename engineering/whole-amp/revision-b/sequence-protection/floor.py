"""Replay recorded 1x current only. Keep the 2x archive and the live circuit separate."""
from pathlib import Path
from math import exp,sqrt
import sys
import json
from warm import HERE,ph,np,output
import observe as o

SOURCE=HERE/'evidence'
KEYS=('release','operation_authorized','hardware_verified')
RATE,N,K=o.RATE,o.N,o.K
ZERO={k:False for k in KEYS}

def load(root,old):
    line,ms,steps=old['line_V'],old['period_ms'],old['steps']
    name=f'gap-{line}-{ms}-{steps}.npz' if ms!=400 else f'tap-energy-{line}-{steps}.npz'
    path=root/name
    assert ph.sha(path)==old['trace'],name
    with np.load(path,allow_pickle=False)as z:
        if ms==400:
            time,stim,ref=z['time'],z['htct'],z['heater']/12
            assert np.allclose(np.interp([.05,.25,.35,.45,.75,.85],time,z['envelope']),[0,1,2,1,2,1])
            speaker=output(time,z['speaker'],.2)
        else:
            time,stim,ref=z['t'],z['i'],z['reference']
            speaker=None
        end=.7+.001*ms
        assert abs(time[-1]-end)<1.e-8 and np.all(np.diff(time)>0.)
        assert np.isfinite(stim).all() and np.isfinite(ref).all()
        grid=np.arange(round(end/ph.s.STEP)+1)*ph.s.STEP
        raw=list(ph.s.adc_samples(grid,np.interp(grid,time,stim),np.interp(grid,time,ref)))
    channels=[]
    for i,(t,v,r) in enumerate(raw):
        assert len(t)==round(end*RATE) and abs(t[K]-.3-i*.5/RATE)<1.e-11
        err,masks,*_=list(ph.masks(r))[-1]
        assert err==.01 and len(masks)==2
        for j,mask in enumerate(masks):
            channels.append((i,j,v,mask))
    assert len(channels)==4
    return channels,speaker

def channel(row,gain):
    _,_,v,mask=row
    return ((abs(v)*(1+gain)/ph.s.SHUNT+ph.win.DELTA)*mask)**2

def section(blocks,first,hz,ms):
    """Bound arbitrary copies of the selected records at the same phase and half."""
    assert blocks.ndim==2 and blocks.shape[1]==N and len(blocks)>=1
    assert hz in (50,60) and ms%100==0
    w=round(RATE/hz)
    decay=np.exp(-np.arange(1,N+1)/RATE)
    m=exp(-.1)
    zero=np.stack([ph.monitor.state(q,RATE,0.)for q in blocks])
    eq=zero[:,-1]/(1-m)
    best=int(eq.argmax())
    fixed=float(eq[best])
    upper=max(first*first,fixed)
    slow=sqrt(float((zero+decay*upper).max()))
    # Every possible same-channel boundary. Compare internal windows separately.
    seam=max(float(ph.s.rolling(np.r_[x[1-w:],y[:w-1]],w).max())for x in blocks for y in blocks)
    body=max(float(ph.s.rolling(x,w).max())for x in blocks)
    forward=[sqrt(fixed+(first**2-fixed)*exp(-n*.001*ms))for n in range(4)]
    assert max(forward)<=sqrt(upper)+1.e-10
    # Verify an explicit repetition of the block with the largest endpoint.
    actual=ph.monitor.state(np.tile(blocks[best],ms//100),RATE,first**2)
    assert abs(sqrt(float(actual[-1]))-forward[1])<1.e-10
    assert abs(ph.monitor.state(blocks[best],RATE,fixed)[-1]-fixed)<1.e-10
    return dict(open_A=sqrt(upper),slow_A=slow,fast_A=sqrt(max(seam,body)),fixed_A=sqrt(fixed),
          worst_record=best,openings_A=forward,pre_fixed_A=sqrt(float(eq[0])),
          tail_fixed_A=sqrt(float(eq[1:].max())) if len(eq)>1 else None)

def boundary(current,tail):
    """Find the earliest gain equality over the measured seed and all 11 held records."""
    import math
    links=[]
    w=np.exp(-np.arange(N-1,-1,-1)/RATE)*(-math.expm1(-1/RATE))/(1-exp(-.1))
    assert abs(w.sum()-1)<1.e-12
    for a,b in zip(current,tail,strict=True):
        assert a[:2]==b[:2]
        def values(row,slice_):
            return abs(row[2][slice_])/ph.s.SHUNT*row[3][slice_],ph.win.DELTA*row[3][slice_]
        before=values(a,slice(K-N,K))
        late=values(b,slice(33*N,43*N))
        def add(u,v,weight,target,record):
            x,y,z=float(weight@(u*u)),float(weight@(u*v)),float(weight@(v*v))
            # Positive gain factor r. x r² + 2 y r + z equals the squared threshold.
            assert x>0 and z<target**2
            r=(target**2-z)/(sqrt(y*y+x*(target**2-z))+y)
            check=sqrt(float(weight@((r*u+v)**2)))
            assert abs(check-target)<1.e-12
            links.append(dict(gain=r-1,phase=a[0],half=a[1],from_record=record,
                       current_fraction_at_two_percent=r/1.02))
        add(*before,np.full(N,1/N),o.OPEN-ph.b.SPREAD,'opening 1')
        add(*before,w,o.OPEN,'pre-event copy')
        for j in range(10):
            add(*(arr[j*N:(j+1)*N]for arr in late),w,o.OPEN,f'late copy {j+1}')
    assert len(links)==48
    return min(links,key=lambda z:z['gain'])

def study(old,current,tail):
    hz,ms=old['frequency_Hz'],old['period_ms']
    split=ms*RATE//1000
    supplied=exp(-ms/1000)
    answers={}
    for key in ph.LABELS:
        prior=old['options'][key]
        gain=prior['gain']
        channels=[]
        for a,b,record in zip(current,tail,prior['trials'],strict=True):
            assert a[:2]==b[:2]
            first=channel(a,gain)
            late=channel(b,gain)
            # Same pre-event 100 ms as the original seed. Add the spread once.
            pre=first[K-N:K]
            start=sqrt(float(pre.mean()))+ph.b.SPREAD
            held=ph.monitor.state(first[K:K+split],RATE,start**2)
            baseline=ph.monitor.state(first[K:K+split],RATE,0.)[-1]
            error=max(abs(start-record['openings_A'][0]),
               abs(sqrt(float(held[-1]))-record['openings_A'][1]),
               abs(sqrt(float(baseline)/(1.-supplied))-record['periodic_opening_A']))
            assert error<1.e-10
            # 3.3 through 4.3 s. All ten intervals precede the second request.
            # Each spans five or six complete source cycles.
            selected=np.vstack([pre,late[33*N:43*N].reshape(10,N)])
            channels.append(dict(phase=a[0],half=a[1],prior_error_A=error,
                                 **section(selected,start,hz,ms)))
        z={k:max(y[k] for y in channels)for k in (*o.LIMITS,'fixed_A','pre_fixed_A','tail_fixed_A','prior_error_A')}
        z['openings_A']=list(map(max,zip(*(y['openings_A'] for y in channels),strict=True)))
        assert abs(z['openings_A'][0]-prior['openings_A'][0])<1.e-10
        z['flags']=o.flags(z)
        # Extra weighted current square allowed at the end of every complete
        # period. This is an opening constraint only. Keep slow and fast checks.
        z['extra_Q_A2']=(1-supplied)*(o.OPEN**2-z['fixed_A']**2)
        z['full_Q_A2']=(1-supplied)*prior['periodic_opening_A']**2
        z['limit_Q_A2']=(1-supplied)*o.OPEN**2
        z['original_flags']=prior['flags']
        z['original_openings_A']=prior['openings_A']
        z['original_fixed_A']=prior['periodic_opening_A']
        answers[key]=dict(gain=gain,histories=channels,**z)
    crossing=boundary(current,tail)
    assert all((x['open_A']>=o.OPEN)==(x['gain']>=crossing['gain'])for x in answers.values())
    return dict(line_V=old['line_V'],period_ms=ms,steps=old['steps'],frequency_Hz=hz,boundary=crossing,
                recorded_hash=old['trace'],options=answers)

def build(root):
    records=o.records()
    rows=[]
    power=[]
    manifest={}
    for line in (132,220,242):
        detail=ph.read(o.ARCHIVE/f'guard-burst-{line}-128.json')
        assert detail['line_V']==line and detail['factor']==2 and not detail['release']
        tail,_=load(root,records[line,4000])
        for (v,ms),old in records.items():
            if v!=line:continue
            file=o.ARCHIVE/f"opening-train-{line}-{ms}-{old['steps']}.json"
            manifest[file.name]=ph.sha(file)
            raw,speaker=load(root,old) if ms!=4000 else (tail,None)
            if speaker:
                previous=detail['blocks']['before']['fundamental_W']
                power.append(dict(line_V=line,steps=old['steps'],drive_mVpk=detail['input_mVpk'],
                                  lower_step_W=previous,**speaker))
            rows.append(study(old,raw,tail))
        manifest[f'guard-burst-{line}-128.json']=ph.sha(o.ARCHIVE/f'guard-burst-{line}-128.json')
        print('floor.py',line,[(r['period_ms'],[round(a['open_A']*1e3,4)for a in r['options'].values()])for r in rows if r['line_V']==line],flush=True)
    assert len(power)==3 and len(rows)==7
    flags=sum(bool(a['flags'])for z in rows for a in z['options'].values())
    assert flags==2 and all((bool(a['flags'])==(z['line_V']==132 and k=='CB349'))
                         for z in rows for k,a in z['options'].items())
    return dict(**ZERO,samples_per_block=N,blocks_per_half=11,continuous_simulation=False,
       model='1x detector replay. Retain each input phase and half. Keep all prior latches.',
       limits_A=o.LIMITS,prior_flags=17,flags=flags,power=power,rows=rows,inputs=manifest,
       calculator={p.name:ph.sha(p) for p in (Path(__file__),HERE/'observe.py',HERE/'warm.py')})

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    result=build(Path(sys.argv[1]))
    dest=SOURCE/'nominal.json'
    if '--check' in sys.argv:
        assert ph.read(dest)==result
    else:
        dest.write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
    print('floor.py',result['flags'],'held indications. No equipment access.')
