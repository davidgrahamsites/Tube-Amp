"""Compare the proposed JP027.1 change test with direct voltage trips and retained warm data."""
from pathlib import Path
import json
import sys
from copy import deepcopy
import pin_change as model
from pin_change import EVENT
from rating_windows import LINES,close,E,read,sha
from pin_review import resources

sys.path.insert(0,str(E.parent/'commission'))
import bias_source as saved

BASE={(132,'tap'):'sweep-132-tap-one',(242,'tap'):'corner-12-A-low-35',
      (242,'diode'):'sweep-242-diode-one',(242,'bank'):'corner-3-A-low-35'}


def phase_bounds(waves):
    assert len(waves)==16
    for i,p in enumerate(waves):
        close(p['offset_s'],i/(model.RATE*16))
        assert p['before']['max_level_V']+model.PER_READING<model.ABSOLUTE
        assert p['before']['max_change_V']+2*model.PER_READING<model.CHANGE
        assert p['times']['A']<=p['times']['B']
        for key,error in [('A',.05),('B',-.05)]:
            v=p['details'][key]
            assert v['sample']>=EVENT and v['prior_sample']==v['sample']-800
            close(p['times'][key],(v['sample']+1)/4000+p['offset_s'])
            close(v['increase_V'],v['source_V']-v['previous_V'])
            assert v['absolute']==(v['source_V']+error>=-30.)
            assert v['change']==(v['increase_V']+2*error>=1.2)
            assert v['absolute'] or v['change']
    times=model.command(waves)
    return times


def check_bounds(z):
    assert z['rate']==model.RATE==saved.RATE==4000
    assert z['per_sample_V']==model.PER_READING==saved.ERROR/1.e6==.05
    assert z['change_V']==model.CHANGE==saved.CHANGE/1.e6==1.2
    assert z['history_samples']==model.LOOKBACK==saved.HISTORY==800
    assert model.ABSOLUTE==saved.UPPER/1.e6==-30
    assert (z['release'],z['hardware_verified'])==(False,False)
    assert z['dose_uA']==[20,0,0] and z['cut_V']==30
    times=phase_bounds(z['phases'])
    obs=z['observed']
    assert obs['commands_s']==times and z['attempts'][-1]['samples']==obs['samples']
    close(z['attempts'][-1]['guess_s'],times['B'])
    close(z['attempts'][-1]['observed_s'],times['B'])
    close(obs['opening_s'],times['B']+.020)
    assert z['prior']['possible_with_cap_error'] and 35<=z['prior']['hold_cap']['min_V']<=35.007
    assert obs['primary_end_Arms']<.0001 and obs['initial_error_V']<.01
    close(obs['last_s'],1.8)
    for leg,amp in [('a',20.),('b',0.)]:
        d=obs['sockets'][leg]
        close(d['command']['time_s'],times['B'])
        close(d['command']['injection_uA'],amp)
        close(d['opening']['time_s'],obs['opening_s'])
        assert max(map(abs,d['deviation'].values()))<2.e-5
        assert .8<=d['peak']['time_s']<=1.8
        assert (d['above25']['seconds']>0.)==(d['peak']['plate_W']>25.)
        for label in ('plate100_W','screen100_W','cathode100_A'):
            u=d[label]
            assert u['mean']>0 and .8<=u['end_s']<=1.8 and u['width_s']==.1
    return times


def fault(folder,label):
    line,tag,step=model.arguments(label)
    f=model.target(line,tag,step)
    if not f.exists():return None
    row=read(f)
    assert (row['line_V'],row['fault'],row['tag'],row['step_us'])==(line,model.FAULTS[tag],tag,step)
    resources(folder,row)
    times=check_bounds(row)
    source,ref,*_=model.source(folder,line,tag)
    assert model.bias.fixture_hash(source)==row['source']
    z=row['observed']
    last=row['attempts'][-1]
    assert abs(row['prior']['first_ic_V']['hold_cap']-last['seed_V'])<.01
    fixture=model.prepare(source,ref,tag,times['B'],last['seed_V'])
    assert model.bias.fixture_hash(fixture)==last['fixture']
    late=max(row['phases'],key=lambda p:p['times']['B'])
    a=z['sockets']['a']
    def high(func):return max(func(q) for q in z['sockets'].values())
    d=dict(line_V=line,fault=row['fault'],step_us=step,hash=sha(f),file=f.name,samples=z['samples'],
        seed_V=last['seed_V'],actual_reserve_V=row['prior']['hold_cap']['min_V'],bank_end_V=z['B_end_V'],
        earliest_ms=(times['A']-.8)*1000,latest_ms=(times['B']-.8)*1000,opening_ms=(z['opening_s']-.8)*1000,
        phase_span_ms=1000*(times['B']-min(v['times']['B'] for v in row['phases'])),
        max_pre_event_change_V=max(p['before']['max_change_V'] for p in row['phases']),
        final_reason=late['details']['B'],peak_W=high(lambda s:s['peak']['plate_W']),
        mean_W=high(lambda s:s['plate100_W']['mean']),screen_W=high(lambda s:s['screen100_W']['mean']),
        shunt_A=high(lambda s:s['peak_shunt_A']),seconds_over_25=high(lambda s:s['above25']['seconds']),
        source_at_request_V=a['command']['JP027_1_V'],peak_ms=1000*(a['peak']['time_s']-.8))
    if (line,tag) in BASE and step==35:
        control=E/('pin-'+BASE[line,tag]+'.json')
        meta=read(control)
        q=meta['observed']
        if 'allocation_uA' in meta:
            assert meta['allocation_uA']==[20,0]
            before,*_=model.corners.make(folder,meta['case_index'],'A','low')
            assert before.replace('Bpin_A 0 EL34_GA','Btest_EL34_GA 0 EL34_GA')==source
        else:
            assert meta['pin_uA']==[20,0] and meta['source']==row['source']
        assert meta['fault']==row['fault'] and meta['line_V']==line
        delta=abs(meta['prior']['hold_cap']['min_V']-d['actual_reserve_V'])
        assert delta<.007
        d['control']=dict(file=control.name,hash=sha(control),reserve_difference_V=delta,
            mean_W=max(v['plate100_W']['mean'] for v in q['sockets'].values()),
            latest_ms=(max(q['commands_s'].values())-.8)*1000)
    return d


def envelope(title,f,sequence,line,step):
    lo=min(v['bias_out']['min'] for v in sequence)
    hi=max(v['bias_out']['max'] for v in sequence)
    assert all(v['bias_out']['min']<=v['bias_out']['mean']<=v['bias_out']['max'] for v in sequence)
    return dict(source=title,file=f.name,sha256=sha(f),line_V=line,steps=step,raw_V=[lo,hi],
       upper_change_V=hi-lo+2*model.PER_READING,upper_value_V=hi+model.PER_READING,
       clear_of_both_in_saved_span=hi-lo+.1<1.2 and hi+.05<-30.)


def normal():
    load=read(E/'load-decision.json')
    assert len(load['rows'])==14
    for d in load['rows']:
        f=E/d['file']
        assert sha(f)==d['sha256']
        for run in read(f)['trials']:
            yield envelope('speaker '+d['input_group'],f,run['steady']['stress'],d['line_V'],run['steps_per_cycle'])
    for line in LINES:
        f=E/f'combined-offCguard-{line}.json'
        for run in read(f)['runs'][-2:]:
            yield envelope('rated resistor',f,run['steady_winding_sensor']['stress'],line,run['steps_per_cycle'])
        for step in (64,128):
            f=E/f'guard-burst-{line}-{step}.json'
            if not f.exists():continue
            q=read(f)
            assert q['steps']==step and q['line_V']==line and q['last_s']>.69999999 and len(q['blocks'])==7
            yield envelope('one overload',f,list(q['blocks'].values()),line,step)


def negative():
    source=read(model.target(132,'tap',35.))
    changes=[(('phases',0,'details','A','prior_sample'),20),(('phases',0,'details','B','increase_V'),100.),
      (('release',),True),(('hardware_verified',),True),(('rate',),8000),(('history_samples',),0),
      (('per_sample_V',),0.),(('change_V',),.1),(('observed','opening_s'),1.3),
      (('observed','sockets','a','plate100_W','width_s'),.01),(('observed','primary_end_Arms'),.015)]
    for keys,value in changes:
        q=deepcopy(source)
        leaf=q
        for k in keys[:-1]:leaf=leaf[k]
        assert leaf[keys[-1]]!=value
        leaf[keys[-1]]=value
        try:check_bounds(q)
        except AssertionError:continue
        raise AssertionError(keys)
    return len(changes)


def report(folder,complete):
    rows=[r for spec in model.TARGETS if (r:=fault(folder,spec)) is not None]
    steady=list(normal())
    pairs=[]
    for r in rows:
        if r['step_us']!=17.5:continue
        v,=[v for v in rows if v['line_V']==r['line_V'] and v['fault']==r['fault'] and v['step_us']==35.]
        pairs.append(dict(line_V=r['line_V'],delta_peak_W=r['peak_W']-v['peak_W'],
           delta_mean_W=r['mean_W']-v['mean_W'],delta_latest_ms=r['latest_ms']-v['latest_ms']))
    if complete:
        assert len(rows)==10 and len(steady)==56 and len(pairs)==2 and sum('control' in r for r in rows)==4
    files_used=[Path(__file__),Path(model.__file__),Path(saved.__file__),E/'source-comparison.json',E/'grid-faults.json',E/'load-decision.json']
    return dict(release=False,hardware_verified=False,rows=rows,steady=steady,pairs=pairs,invalid=negative(),
       phases=16*len(rows),samples=sum(q['samples'] for q in rows),hashes={v.name:sha(v) for v in files_used},
       scope='Check the effect of adding a 1.2 V rise in 200 ms. Keep the absolute trip. Saved span extrema only bound changes with both readings inside that span. No cross-line, startup, memory integrity, controller timing or protection release.')


if __name__=='__main__':
    assert sys.argv[2] in ('--write','--check','--available')
    q=report(Path(sys.argv[1]),sys.argv[2]!='--available')
    print(len(q['rows']),len(q['steady']),q['invalid'])
    print('Largest saved range including errors',max(r['upper_change_V'] for r in q['steady']))
    for r in q['rows']:print(r['line_V'],r['fault'],r['step_us'],r['latest_ms'],r['mean_W'],r['peak_W'])
    if sys.argv[2]!='--available':
        f=E/'grid-change.json'
        raw=json.dumps(q,indent=1,allow_nan=False)+'\n'
        if sys.argv[2]=='--write':f.write_text(raw)
        assert f.read_text()==raw
