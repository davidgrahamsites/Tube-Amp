"""Reduce one private transient to a checked, source-bound receipt."""
from hashlib import sha256
from math import exp,sqrt,isfinite
from pathlib import Path
import sys
import json
import warm as w
from warm import HERE,ph,np
import reduced_drive as pilot
import observe as o
import rating
import phase_replay

STORE=HERE/'evidence'
CONTROL=(220,800,256,200,100)
LABELS=('control','limited','reduced')
FALSE=dict(release=False,hardware_verified=False,operation_authorized=False,rating_established=False)

def sample(label):
    if label=='control':
        return STORE/('.sample-'+w.name(*CONTROL)+'.npz')
    return pilot.path(label)

def fixture(root,label):
    if label=='control':
        _,expected=w.case(root,*CONTROL)
        gap=ph.read(root/'gap-220-800-256.json')
        assert expected['paired']==gap['fixture'] and expected['base']['fixture']==gap['parent']
        assert gap['onset_s']==expected['schedule_s'][:2]
    else:
        _,expected=pilot.circuit(root,label)
    expected['source_hash']=ph.sha(HERE/('warm.py' if label=='control' else 'reduced_drive.py'))
    return expected

def reference(line,ms,steps,label):
    source=o.ARCHIVE/f'opening-train-{line}-{ms}-{steps}.json'
    archive=ph.read(source)
    assert archive==o.records()[line,ms]
    rated=o.ARCHIVE/f'combined-offCguard-{line}.json'
    basis=ph.read(rated)
    a,b=basis['runs'][-2:]
    assert basis['checks']==rating.assess(a,b) and not basis['release']
    saved=o.ARCHIVE/f'winding-energy-{line}-{512 if line==220 else 256}.json'
    current=ph.read(saved)
    pre=next(p for p in ph.read(STORE/'nominal.json')['power']if p['line_V']==line)
    data=dict(pre=pre,rated_drive_mVpk=basis['drive_mVpk'],rated_fundamental_W=rating.power(b),
              rated_error_W=basis['checks']['upper_error_W'],pre_HV_W=current['intervals']['initial']['HV_W'])
    inputs=[source,rated,saved,STORE/'nominal.json',Path(__file__),
            *(Path(m.__file__)for m in (w,o,ph,ph.monitor,ph.win,ph.s,ph.win.inhibit,rating,phase_replay))]
    if label!='control':
        inputs.extend((Path(pilot.__file__),Path(pilot.heat.__file__)))
    hashes={f.name:ph.sha(f)for f in inputs}
    assert len(inputs)==len(hashes)
    return data,archive,hashes

def power(meta):
    selected=meta['events']
    n=meta['period_ms']//100
    pre_W=meta['pre']['fundamental_W']
    result=dict(pre_W=pre_W,pre_shortfall_W=25.-pre_W,
      command_W=[e['attack']['fundamental_W']for e in selected],
      return_W=[e['recovery']['fundamental_W']for e in selected],
      last_W=[e['tail']['fundamental_W']for e in selected])
    if 'windows' not in meta:return result
    assert len(meta['windows'])==1+3*n
    assert meta['current_error_A']<1.e-6 and len(meta['windings'])==3
    values=[]
    hv=[]
    for j,(start,stop)in enumerate(pilot.windows(meta['end_s'])):
        p=meta['windows'][j]
        assert p['start_s']==start and 0<p['fundamental_W']<=p['ac_W']+.01 and p['grid_delta_W']<.01
        values.append(p['fundamental_W'])
        energy=0.
        for key in pilot.SEGMENTS:
            q=meta['windings'][key][j]
            assert (q['start_s'],q['end_s'])==(start,stop)
            assert abs(q['W']-meta['base']['ohms'][key]*q['rms_A']**2)<1.e-9
            assert abs(q['W']*.1-q['J'])<1.e-9
            energy+=q['J']
        hv.append(energy*10)
    assert values[0]==pre_W and values[1::n]==result['command_W'] and values[n::n]==result['last_W']
    result.update(command_mean_W=sum(result['command_W'])/3,
       mean_window_W=sum(values[1:])/(3*n),shortfall_W=25.-sum(values[1:])/(3*n),
       pre_HV_W=hv[0],peak_HV_W=max(hv[1:]),repeated_HV_W=sum(hv[1:])/(3*n),
       three_period_J=sum(hv[1:])*.1)
    return result

def compare(old,options):
    result={}
    for key,item in options.items():
        prior=old['options'][key]
        delta=[a-b for a,b in zip(item['openings_A'],prior['openings_A'],strict=True)]
        result[key]=dict(old_copy_A=prior['openings_A'],direct_minus_copy_A=delta,
           original_flags=prior['flags'],third_excess_A=item['openings_A'][2]-o.OPEN,
           remaining_A={k:lim-item['replay'][k]for k,lim in o.LIMITS.items()})
    return result

def record(root,label):
    expected=fixture(root,label)
    with np.load(sample(label),allow_pickle=False)as z:
        meta=json.loads(str(z['meta']))
        grid,stim,ref=z['grid'],z['stim'],z['ref']
    assert all(meta[k]==v for k,v in expected.items())
    line,steps,ms,hz=meta['base']['line'],meta['base']['steps'],meta['period_ms'],meta['base']['line_hz']
    base,archive,hashes=reference(line,ms,steps,label)
    options=o.data(grid,stim,ref,ms,hz,archive,meta.get('extra_samples',0))
    signature=sha256()
    for arr in (grid,stim,ref):
        signature.update(np.asarray(arr,dtype='<f8').tobytes())
    return dict(**FALSE,label=label,inputs=hashes,circuit=meta,limits_A=o.LIMITS,
       sample_sha256=signature.hexdigest(),speaker=power(meta),reference=base,
       options=options,comparison=compare(archive,options),operator_hold=True,
       scope='Three warm requests and full recovery. The final carried state is a possible next opening. Retain every earlier block.')

def verify(root,z,label):
    assert all(z[k] is v for k,v in FALSE.items()) and z['operator_hold'] is True and z['label']==label
    expected=fixture(root,label)
    meta=z['circuit']
    assert all(meta[k]==v for k,v in expected.items())
    line,steps,ms=meta['base']['line'],meta['base']['steps'],meta['period_ms']
    base,archive,hashes=reference(line,ms,steps,label)
    assert z['reference']==base and hashes==z['inputs'] and z['limits_A']==o.LIMITS
    assert z['speaker']==power(meta) and len(z['sample_sha256'])==64
    assert abs(meta['source_Vpk']*1000-base['pre']['drive_mVpk'])<1.e-10
    options=z['options']
    assert list(options)==list(ph.LABELS) and z['comparison']==compare(archive,options)
    m=exp(-ms/1000)
    for key,d in options.items():
        trials=d['histories']
        assert d==dict(gain=archive['options'][key]['gain'],**o.combined(trials))
        assert [(t['phase'],t['half'])for t in trials]==[(0,0),(0,1),(1,0),(1,1)]
        for row in trials:
            assert row['opening_error_A']<1.e-10 and row['state_error_A2']<1.e-10
            ends=row['openings_A']
            assert len(ends)==4
            for start,end,q,f in zip(ends[:-1],ends[1:],row['forcing_A2'],row['fixed_A'],strict=True):
                assert abs(sqrt(m*start**2+q)-end)<1.e-10
                assert abs(sqrt(q/(1-m))-f)<1.e-10
            assert max(ends)==row['observed']['open_A']
            assert row['replay']['open_A']==max(ends[0],*row['fixed_A'])
            for band,limit in [('slow',o.SLOW),('fast',o.FAST)]:
                assert row['extra_samples']==meta.get('extra_samples',0)
                peak=max(max(row[band+'_A']),row['extra_'+band+'_A'] or 0.)
                assert (peak>=limit)==(row['first_'+band+'_sample']is not None)
                assert abs(peak-row['observed'][band+'_A'])<1.e-10
            assert all(isfinite(row['replay'][k])and row['replay'][k]+1.e-10>=x>0
                       for k,x in row['observed'].items())
    return True

def receive(root,label):
    result=record(root,label)
    verify(root,result,label)
    dest=STORE/f'{label}.json'
    if dest.exists():
        assert ph.read(dest)==result,'A repeated solve differs. Keep the original record for comparison.'
    else:
        dest.write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
    assert ph.read(dest)==result
    sample(label).unlink()
    return result

def describe(data):
    print('account.py',data['label'],data['speaker'],flush=True)
    for key,d in data['options'].items():
        print(key,[round(1000*x,5)for x in d['openings_A']],d['direct_flags'],
           [round(1000*x,5)for x in d['replay'].values()],d['replay_flags'],flush=True)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    root=Path(sys.argv[1])
    for label in sys.argv[2:]:
        if label=='--check':continue
        assert label in LABELS
        if '--check'in sys.argv:
            result=ph.read(STORE/f'{label}.json')
            verify(root,result,label)
        else:result=receive(root,label)
        describe(result)
