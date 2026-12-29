"""Test 220 V with a 99.960 ms high endpoint and 100.000 ms complete event."""
from pathlib import Path
import json,sys
import width as prior
import command_edges as markers
from width import np,p,ph,DATA,CONTROL,PERIOD,RATIO,STOP,END,STEP,pilot,timing,o

SOURCE=DATA/'width.json'
OUTPUT=DATA/'synchronous.json'
US=100000
WIDTH=US//1000

def identity(root):
    before=ph.read(CONTROL)
    first,base=pilot.circuit(root,'limited')
    assert prior.account.verify(root,before,'limited')
    assert base['fixture']==before['circuit']['fixture']and base['period_ms']==PERIOD==800
    old=base['command']
    header='Vdrive_env envelope 0 PWL('
    words=old[len(header):-1].split()
    changed=[]
    for i,at in enumerate(base['schedule_s']):
        for n,delay in enumerate((.100,.10004)):
            field=(5+4*i+n)*2
            assert abs(float(words[field])-at-delay)<1.e-12
            words[field]=f'{at+delay-.00004:.5f}'
            changed.append(field)
    candidate=header+' '.join(words)+')'
    assert [i for i,(x,y) in enumerate(zip(old[len(header):-1].split(),words,strict=True))if x!=y]==changed
    deck=p.parallel.change(first,old,candidate)
    assert p.parallel.change(deck,candidate,old)==first
    files=[Path(__file__),CONTROL,DATA/'edges.json',DATA/'markers.json',
       *[Path(m.__file__)for m in (markers,prior,prior.account,timing,o,timing.floor,
          pilot,pilot.heat,prior.warm,p,p.rated.sp,ph,ph.s,ph.monitor,ph.offline)]]
    hashes={q.name:ph.sha(q)for q in files}
    assert len(hashes)==len(files)
    return deck,dict(**prior.account.FALSE,inputs=hashes,original=base['fixture'],fixture=p.fixture_hash(deck),
        original_command=old,command=candidate,source=base['base'],line_V=220,Hz=50,
        period_ms=PERIOD,return_start_ms=99.96,return_end_ms=100,initial_s=base['schedule_s'],
        source_Vpk=base['source_Vpk'],stop_s=STOP,event_end_s=END,extra_samples=timing.EXTRA)

def capture(t,read,meta):
    assert t[0]<1.e-6 and abs(t[-1]-STOP)<1.e-9
    assert np.min(np.diff(t))>0 and np.max(np.diff(t))<=1.0001*meta['source']['step_s']
    def wave(key):
        z=read(key)
        assert np.isfinite(z).all()and len(z)==len(t)
        return z
    starts=meta['initial_s']
    env=wave('v(envelope)')
    edge=markers.measure(t,env,starts,PERIOD,US,RATIO)
    assert np.max(np.abs(env[t>=END-.1]-1.))<1.e-8
    del env
    speaker=timing.speaker(t,wave('v(speaker)'),starts,WIDTH,PERIOD)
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
    return (grid,stim,heater),dict(markers=edge,accepted=len(t),speaker=speaker,energy=energy,
        average_W=sum(v['sequence']['W']for v in energy.values()),current_error_A=mismatch)

def control(root):
    alternative=ph.read(SOURCE)
    assert prior.check(root,alternative)==alternative['comparison']
    return alternative

def compare(doc,alternative):
    old=ph.read(CONTROL)
    out=doc['data']
    primary=doc['indicators']['equal_end']
    actual=doc['indicators']['measured_reference']
    assert abs(out['speaker']['pre']['fundamental_W']-old['speaker']['pre_W'])<1.e-9
    powers=[x['event']['fundamental_W']for x in out['speaker']['events']]
    assert all(abs(a-b['fundamental_W'])<1.e-9 for a,b in zip(
        powers,out['speaker']['windows_100ms'][1::8],strict=True))
    def diff(base,baseline,heat):
        changes={}
        for k in ph.LABELS:
            now,ref=primary[k],base[k]
            assert abs(now['openings_A'][0]-ref['openings_A'][0])<1.e-10
            changes[k]=dict(opening_A=[a-b for a,b in zip(now['openings_A'],ref['openings_A'],strict=True)],
                 **{name:{j:now[name][j]-ref[name][j]for j in o.LIMITS}for name in ('direct','replay')})
        return dict(power_W=[a-b for a,b in zip(powers,baseline,strict=True)],
                    heat_W=out['average_W']-heat,current_delta=changes)
    a=diff(old['options'],old['speaker']['command_W'],old['speaker']['repeated_HV_W'])
    b=diff(alternative['indicators']['equal_end'],alternative['comparison']['trial_first_100ms_W'],
           alternative['data']['average_W'])
    assert doc['source']==alternative['source']
    return dict(against_full_100040us=a,against_short_99040us=b,
        observation_W=powers,alternative_sha256=ph.sha(SOURCE),
        actual_copy_margins_A={k:{j:o.LIMITS[j]-actual[k]['replay'][j]for j in o.LIMITS}for k in ph.LABELS})

def run(root):
    deck,meta=identity(root)
    sp=p.rated.sp
    print('synchronous.py start',meta['fixture'],flush=True)
    sp.load(deck)
    try:
        sp.cmd('option itl4=300')
        sp.cmd('save '+' '.join(pilot.PROBES))
        h=meta['source']['step_s']
        sp.cmd(f'tran {h:.15g} {STOP:.12g} 0 {h:.15g}')
        t=np.asarray(sp.vector('time'))
        if not len(t)or t[-1]<STOP-1.e-9:
            raise RuntimeError(('Incomplete synchronous run',sp.logs[-10:]))
        samples,out=capture(t,lambda key:np.asarray(sp.vector(key)),meta)
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    meta.update(data=out,indicators=timing.meter(*samples,220,PERIOD))
    return meta

def check(root,d,alternative):
    _,ref=identity(root)
    assert all(d[k]==v for k,v in ref.items())
    assert d['data']['accepted']>500000 and d['data']['current_error_A']<1.e-6
    source=markers.synthetic(US,PERIOD,RATIO)
    for a,b in zip(d['data']['markers'],source,strict=True):
        assert all(a[x]==y for x,y in b.items()if x!='errors')
        assert max(a['errors'])<markers.EPS and len(a['errors'])==3
        assert a['width']==3200 and a['recovery']==22400
    for key,values in d['indicators'].items():
        assert set(values)==set(ph.LABELS)
        for r in values.values():
            assert r['direct_flags']==o.flags(r['direct'])and r['replay_flags']==o.flags(r['replay'])
            assert len(r['histories'])==4 and len(r['openings_A'])==4
        print('synchronous.py checked',key,values['CB349']['openings_A'],values['CB349']['replay'])
    comp=compare(d,alternative)
    print('synchronous.py',d['data']['accepted'],d['data']['average_W'],comp['observation_W'])
    return comp

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    root=Path(sys.argv[1])
    if '--preview'in sys.argv:
        print('synchronous.py source',identity(root)[1]['command'],markers.check())
    elif '--check'in sys.argv:
        data=ph.read(OUTPUT)
        assert check(root,data,control(root))==data['comparison']
    else:
        old=control(root)
        data=run(root)
        data['comparison']=check(root,data,old)
        if OUTPUT.exists():assert ph.read(OUTPUT)==data
        else:
            OUTPUT.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,indent=1)+'\n')
            assert ph.read(OUTPUT)==data
