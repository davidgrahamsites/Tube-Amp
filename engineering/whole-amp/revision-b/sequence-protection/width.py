"""Keep the 220 V circuit and compare a 99 ms request with its full return."""
from pathlib import Path
import sys,json
import warm
from warm import HERE,ph,p,np
import train_math as timing
from train_math import o,pilot
import account

DATA=HERE/'evidence'
CONTROL=DATA/'limited.json'
WIDTH=99
PERIOD=800
TAIL_US=40
STOP=2.701
END=2.700
STEP=timing.STEP
RETURN=TAIL_US*1.e-6
RATIO=1.02

def identity(root):
    old=ph.read(CONTROL)
    assert account.verify(root,old,'limited')
    original,base=pilot.circuit(root,'limited')
    assert base['command']==old['circuit']['command'] and base['fixture']==old['circuit']['fixture']
    assert base['period_ms']==PERIOD and base['stop_s']==.3+3*PERIOD/1000
    prefix='Vdrive_env envelope 0 PWL('
    raw=base['command'][len(prefix):-1].split()
    at=list(map(float,raw[::2]))
    for index,start in enumerate(base['schedule_s']):
        pos=5+4*index
        assert abs(at[pos]-(start+.100))<1.e-12 and abs(at[pos+1]-(start+.100+RETURN))<1.e-12
        for point in (pos,pos+1):raw[2*point]=f'{at[point]-.001:.5f}'
    replacement=prefix+' '.join(raw)+')'
    deck=p.parallel.change(original,base['command'],replacement)
    assert p.parallel.change(deck,replacement,base['command'])==original
    new=list(map(float,raw[::2]))
    assert [n for n,(q,r)in enumerate(zip(at,new,strict=True))if q!=r]==[5,6,9,10,13,14]
    assert raw[1::2]==base['command'][len(prefix):-1].split()[1::2]
    keys=(account,timing,o,timing.floor,pilot,pilot.heat,warm,p,p.rated.sp,ph,ph.s,ph.monitor,ph.offline)
    files=[Path(__file__),CONTROL,DATA/'edges.json',*[Path(q.__file__)for q in keys]]
    hashes={x.name:ph.sha(x)for x in files}
    assert len(hashes)==len(files)
    return deck,dict(**account.FALSE,inputs=hashes,original=base['fixture'],fixture=p.fixture_hash(deck),
        original_command=base['command'],command=replacement,source=base['base'],
        line_V=220,Hz=50,period_ms=PERIOD,return_start_ms=WIDTH,
        return_end_ms=WIDTH+TAIL_US/1000,initial_s=base['schedule_s'],source_Vpk=base['source_Vpk'],
        stop_s=STOP,event_end_s=END,extra_samples=timing.EXTRA)

def marks(t,env,starts):
    # Compare both baseline sample positions with the actual envelope.
    rows=timing.endpoints(WIDTH,PERIOD,TAIL_US)
    for q in rows:
        tick=(np.arange(PERIOD*STEP)+q['shift_samples'])/o.RATE
        q['verified_events']=[]
        for n,a in enumerate(starts):
            measured=np.interp(tick+a,t,env)
            surface=np.array([0.,RETURN,WIDTH*.001,WIDTH*.001+RETURN])
            predicted=np.interp(tick,surface,[1.,RATIO,RATIO,1.])
            error=float(np.max(abs(measured-predicted)))
            assert error<1.e-6
            first=int(np.flatnonzero(tick>=WIDTH*.001)[0])
            full=int(np.flatnonzero((tick>=WIDTH*.001)&(measured<=1.+1.e-7))[0])
            assert first==q['fall_start']==3168 and full==q['width']
            assert max(measured[first:full])>1.+1.e-5
            q['verified_events'].append(dict(number=n+1,onset_s=a,return_start=first,
                baseline=full,largest_envelope_error=error))
        q['width_margin']=o.N-q['width']
        q['recovery_margin']=q['recovery']-ph.win.inhibit.MIN_RECOVERY
    return rows

def capture(t,read,meta):
    assert len(t)>0 and t[0]<1.e-6 and abs(t[-1]-STOP)<1.e-9
    assert np.min(np.diff(t))>0 and np.max(np.diff(t))<=1.0001*meta['source']['step_s']
    def wave(key):
        z=read(key)
        assert np.isfinite(z).all()and len(z)==len(t)
        return z
    starts=meta['initial_s']
    env=wave('v(envelope)')
    markers=marks(t,env,starts)
    assert np.max(np.abs(env[t>=END-.1]-1.))<1.e-8
    del env
    v=wave('v(speaker)')
    speaker=timing.speaker(t,v,starts,WIDTH,PERIOD)
    for event,a in zip(speaker['events'],starts,strict=True):
        x,y=pilot.heat.window(t,v,a,a+.09904)
        first=np.trapezoid(y,x)/.09904
        second=timing.sum_of_squares(x,y)/.09904
        event['full_edge_AC_W']=float((second-first**2)/8.)
        event['full_edge_load_J']=float(second*.09904/8.)
    del v
    grid=np.arange(round(STOP/ph.s.STEP)+1)*ph.s.STEP
    heater=np.interp(grid,t,wave('v(heater)')/12.)
    ct=wave('v(htct)')
    stim=np.interp(grid,t,ct)
    ct/=.1
    energy={}
    for key,probe in pilot.SEGMENTS.items():
        z=wave(probe)
        if key in ('Rt','Rb'):ct+=z
        r=meta['source']['ohms'][key]
        rows=pilot.section(t,z,r,END)
        direct=pilot.heat.exposure(t,z,.3,END,r)
        assert abs(sum(q['J']for q in rows[1:])-direct['J'])<1.e-9
        energy[key]=dict(ohm=r,sequence=direct,windows=rows)
        del z
    mismatch=float(np.max(abs(ct)))
    assert mismatch<1.e-6
    return (grid,stim,heater),dict(markers=markers,accepted=len(t),speaker=speaker,energy=energy,
        average_W=sum(v['sequence']['W']for v in energy.values()),current_error_A=mismatch)

def compare(record):
    old=ph.read(CONTROL)
    out=record['data']
    primary=record['indicators']['equal_end']
    before=old['speaker']
    windows=out['speaker']['windows_100ms']
    assert len(windows)==25
    assert abs(windows[0]['fundamental_W']-before['pre_W'])<1.e-9
    change={}
    for k in ph.LABELS:
        reference=old['options'][k]
        current=primary[k]
        assert abs(reference['openings_A'][0]-current['openings_A'][0])<1.e-10
        change[k]=dict(opening_delta_A=[a-b for a,b in zip(current['openings_A'],reference['openings_A'],strict=True)],
            direct_delta_A={name:current['direct'][name]-reference['direct'][name]for name in o.LIMITS},
            replay_delta_A={name:current['replay'][name]-reference['replay'][name]for name in o.LIMITS})
    w=[q['fundamental_W']for q in windows[1::8]]
    h=RATIO
    difference=.001*(h*h-1)
    original=(.1-RETURN)*(h*h-1)+2*RETURN*((1+h+h*h)/3-1)
    return dict(change=change,compared_s=END,earlier_marker=3200,
        earlier_width_counting_fall=[3202,3201],trial_first_100ms_W=w,
        first_100ms_change_W=[a-b for a,b in zip(w,before['command_W'],strict=True)],
        average_winding_change_W=out['average_W']-before['repeated_HV_W'],
        mean_window_change_W=out['speaker']['mean_100ms_fundamental_W']-before['mean_window_W'],
        excess_squared_drive_reduction_s=difference,reduction_percent=100*difference/original,
        squared_pickup_reduction_V2s=.5*difference*record['source_Vpk']**2)

def run(root):
    deck,meta=identity(root)
    print('width.py start',meta['fixture'],flush=True)
    sp=p.rated.sp
    sp.load(deck)
    try:
        sp.cmd('option itl4=300')
        sp.cmd('save '+' '.join(pilot.PROBES))
        h=meta['source']['step_s']
        sp.cmd(f'tran {h:.15g} {STOP:.12g} 0 {h:.15g}')
        t=np.asarray(sp.vector('time'))
        if not len(t)or t[-1]<STOP-1.e-9:
            raise RuntimeError(('Incomplete width run',sp.logs[-10:]))
        samples,out=capture(t,lambda key:np.asarray(sp.vector(key)),meta)
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    meta.update(data=out,indicators=timing.meter(*samples,220,PERIOD))
    return meta

def check(root,d):
    _,ref=identity(root)
    assert all(d[k]==v for k,v in ref.items())
    assert d['data']['accepted']>500000 and d['data']['current_error_A']<1.e-6
    for a,b in zip(d['data']['markers'],timing.endpoints(WIDTH,PERIOD,TAIL_US),strict=True):
        assert all(a[x]==y for x,y in b.items())and len(a['verified_events'])==3
    for key,values in d['indicators'].items():
        assert set(values)==set(ph.LABELS)
        for r in values.values():
            assert r['direct_flags']==o.flags(r['direct'])and r['replay_flags']==o.flags(r['replay'])
            assert len(r['histories'])==4 and len(r['openings_A'])==4
        print('width.py checked',key,values['CB349']['openings_A'],values['CB349']['replay'])
    comp=compare(d)
    print('width.py',d['data']['accepted'],d['data']['average_W'],comp['first_100ms_change_W'])
    return comp

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    root=Path(sys.argv[1])
    path=DATA/'width.json'
    if '--preview'in sys.argv:
        print('width.py dry',identity(root)[1]['command'],timing.check())
    elif '--check'in sys.argv:
        data=ph.read(path)
        assert check(root,data)==data['comparison']
    else:
        data=run(root)
        data['comparison']=check(root,data)
        if path.exists():assert ph.read(path)==data
        else:
            path.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,indent=1)+'\n')
            assert ph.read(path)==data
