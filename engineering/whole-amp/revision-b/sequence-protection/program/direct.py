"""Run one continuous 132 V sequence after the separate 25 W test."""
from pathlib import Path
import sys
import divider,steady,train_math as math
from divider import warm,ph,np,p,STORE,FALSE,ARCHIVE
from train_math import pilot,o,EXTRA
STOP=1.501

# Width includes a 40 microsecond rise and a 40 microsecond fall.
TESTS={'short':(20,1.02),'full':(100,1.002)}
SIGNALS=('b_pre','cb506_regdiff','cb506_pass','bias_out','b_screen')
PROBES=pilot.PROBES+tuple(f'v({key})'for key in SIGNALS)
EDGE=.00004

def command(schedule,width,ratio):
    points=[(0,0),(.1,0),(.104,1)]
    for t in schedule:
        stop=t+width/1000
        points.extend(((t,1),(t+EDGE,ratio),(stop-EDGE,ratio),(stop,1)))
    assert all(a[0]<b[0]for a,b in zip(points,points[1:]))
    return 'Vdrive_env envelope 0 PWL('+' '.join(f'{t:.5f} {v:g}'for t,v in points)+')'

def build(root,key):
    width,ratio=TESTS[key]
    old,info=warm.case(root,132,400,256,102,100)
    assert info['source_Vpk']*1000==steady.DRIVE and info['load_ohm']==8
    schedule=info['schedule_s']
    assert np.allclose(schedule,[.3,.7,1.1])and info['base']['line_hz']==60
    replacement=command(schedule,width,ratio)
    new=p.parallel.change(divider.edit(old),info['command'],replacement)
    back=p.parallel.change(new,replacement,info['command'])
    assert back==divider.edit(old)
    modules=(warm,divider,steady,math,pilot,pilot.heat,o,math.floor,p,p.parallel,p.rated.sp,ph,ph.s,ph.offline,ph.monitor)
    paths=[Path(__file__),ARCHIVE/'opening-train-132-400-256.json',*[Path(m.__file__)for m in modules]]
    hashes={x.name:ph.sha(x)for x in paths}
    assert len(hashes)==len(paths)
    return new,dict(**FALSE,inputs=hashes,label=key,source=info['base'],old_drive=info['command'],
        original=info['fixture'],trial=p.fixture_hash(new),source_mVpk=steady.DRIVE,
        command=replacement,width_ms=width,ratio=ratio,schedule_s=schedule,step_s=info['base']['step_s'],
        edge_s=EDGE,stop_s=STOP,extra_samples=EXTRA,markers=math.endpoints(width,400))

def prerequisite(root):
    rows=[]
    for steps in (128,256):
        path=STORE/f'rated-{steps}.json'
        d=ph.read(path)
        steady.check(root,d,steps)
        rows.append(d['rating'])
    check=steady.rating.assess(*rows)
    assert check['audio_and_winding_only'],check
    return {f'rated-{n}.json':ph.sha(STORE/f'rated-{n}.json')for n in (128,256)}

def acquire(t,read,record):
    assert len(t)and t[0]<1.e-6 and abs(t[-1]-STOP)<1.e-9
    assert np.min(np.diff(t))>0 and np.max(np.diff(t))<=1.0001*record['step_s']
    def get(name):
        z=read(name)
        assert np.isfinite(z).all()and len(z)==len(t)
        return z
    width,ratio=record['width_ms'],record['ratio']
    envelope=get('v(envelope)')
    for a in record['schedule_s']:
        b=a+width/1000
        probe=[a-.001,a+EDGE/2,a+.0001,b-.0001,b-EDGE/2,b,b+.0001,a+.399]
        wanted=[1,(1+ratio)/2,ratio,ratio,(1+ratio)/2,1,1,1]
        assert np.max(abs(np.interp(probe,t,envelope)-wanted))<1.e-6
    assert np.max(abs(envelope[t>1.4]-1))<1.e-8
    del envelope
    speaker=math.speaker(t,get('v(speaker)'),record['schedule_s'],width,400)
    readings={}
    for name in SIGNALS:
        z=get(f'v({name})')[t>=.2]
        readings[name]=[float(min(z)),float(max(z))]
        del z
    readings['fallback_A']=[max(0,v-10)/78400 for v in readings['b_screen']]
    grid=np.arange(round(STOP/ph.s.STEP)+1)*ph.s.STEP
    heater=np.interp(grid,t,get('v(heater)')/12.)
    ct=get('v(htct)')
    stim=np.interp(grid,t,ct)
    ct/=.1
    windings={}
    for key,probe in pilot.SEGMENTS.items():
        z=get(probe)
        if key in ('Rt','Rb'):ct+=z
        ohm=record['source']['ohms'][key]
        rows=pilot.section(t,z,ohm,1.5)
        direct=pilot.heat.exposure(t,z,.3,1.5,ohm)
        assert abs(sum(r['J']for r in rows[1:])-direct['J'])<1.e-9
        windings[key]=dict(ohm=ohm,start=rows[0],sequence=direct,windows=rows[1:])
        del z
    error=float(np.max(abs(ct)))
    assert error<1.e-6
    return (grid,stim,heater),dict(speaker=speaker,voltage_ranges=readings,accepted=len(t),
              windings=windings,mean_winding_W=sum(r['sequence']['W']for r in windings.values()),
              current_error_A=error)

def solve(root,key):
    circuit,trial=build(root,key)
    prior=prerequisite(root)
    sp=p.rated.sp
    print('direct.py start',key,trial['trial'],flush=True)
    sp.load(circuit)
    try:
        sp.cmd('option itl4=300')
        sp.cmd('save '+' '.join(PROBES))
        h=trial['step_s']
        sp.cmd(f'tran {h:.15g} {STOP:.12g} 0 {h:.15g}')
        t=np.asarray(sp.vector('time'))
        if not len(t)or t[-1]<STOP-1.e-9:
            raise RuntimeError(('Incomplete transient',sp.logs[-10:]))
        samples,output=acquire(t,lambda name:np.asarray(sp.vector(name)),trial)
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    return dict(**trial,prerequisite=prior,output=output,indicators=math.meter(*samples,132,400))

def verify(root,key,d):
    _,reference=build(root,key)
    assert all(d[k]==v for k,v in reference.items())
    assert d['prerequisite']==prerequisite(root)
    result=d['output']
    assert result['accepted']>300000 and result['current_error_A']<1.e-6
    assert len(result['speaker']['events'])==3
    for mode,values in d['indicators'].items():
        assert set(values)==set(ph.LABELS)
        for label,r in values.items():
            assert r['direct_flags']==o.flags(r['direct'])and r['replay_flags']==o.flags(r['replay'])
            assert len(r['histories'])==4 and len(r['openings_A'])==4
        print('direct.py checked',mode,values['CB349']['openings_A'],values['CB349']['replay'],flush=True)
    print('direct.py model',result['accepted'],result['speaker']['pre']['fundamental_W'],
          [r['event']['fundamental_W']for r in result['speaker']['events']],result['mean_winding_W'],flush=True)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    root,key=Path(sys.argv[1]),sys.argv[2]
    if '--preview'in sys.argv:
        print('direct.py dry',build(root,key)[1]['command'],math.check())
    else:
        path=f'train-{key}.json'
        result=ph.read(STORE/path)if '--check'in sys.argv else solve(root,key)
        verify(root,key,result)
        divider.save(path,result,'--check'in sys.argv)
