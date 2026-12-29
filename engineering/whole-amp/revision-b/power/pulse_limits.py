"""Check the guarded 100 ms overload and both socket meters against their original circuits."""
from pathlib import Path
from itertools import product
from math import isfinite
from copy import deepcopy
import json
import sys
import guard_burst as b
import repeat_sensor as history
import socket_meter
from rating_windows import E,LINES,read,sha,close,files

EDGES=dict(before='before',clipped='clipped',immediate='initial_return',late='late_return')
TERMS=('plate_feed_residual_A','grid_feed_residual_A','cathode_residual_A')
LEGS=('a','b')


def original(q,line,step):
    assert q['line_V']==line and q['steps']==step and q['factor']==2. and not q['release'] and not q['hardware_verified']
    assert q['old_drive']==(line in (108,242)) and q['hz']==(60 if line<150 else 50)
    assert q['first_s']<1.e-6 and abs(q['last_s']-.7)<1.e-9 and q['samples']>100000
    files(q['sources'])
    assert set(q['blocks'])==set(b.b.LABELS) and len(q['cutoff'])==4
    assert max(v[1] for v in q['cutoff'].values())<-10
    assert set(q['electrodes'])==set(EDGES)|{'quiet_early','quiet_late'}
    times={'before':(.2,.3),'clipped':(.3,.4),'immediate':(.4,.5),'late':(.6,.7)}
    integration={}
    for stage,key in EDGES.items():
        m=q['electrodes'][stage]
        source=q['blocks'][key]
        assert (m['start_s'],m['stop_s'])==times[stage] and m['points']>1000
        close(m['Bplus_V'],source['b_main']['mean'])
        close(m['bias_grid_V'],source['bias_grid']['mean'])
        close(source['total_ac_W'],(source['speaker']['rms']**2-source['speaker']['mean']**2)/8)
        # The endpoint average of v² exceeds the integral of the linear voltage
        # squared by sum(dt*(v2-v1)²)/(6*R*T). The ratio is at most 3.
        exact=source['speaker']['rms']**2/8
        delta=m['total_load_W']-exact
        assert -1.e-8<=delta<=2*exact+1.e-8 and exact>0
        integration[stage]=dict(linear_voltage_W=exact,endpoint_excess_W=delta,excess_pct=100*delta/exact)
        assert 0<source['fundamental_W']<=source['total_ac_W']+.003
        for leg in LEGS:
            s=m[leg]
            close(s['plate_peak_V'],source[leg]['plate_V']['max'])
            close(s['plate_feed_W'],source[leg]['plate_W']['mean'])
            assert s['cathode_A']<=s['cathode_peak_A'] and 0<=s['positive_grid_us']<=100000.
        guard=source['guard']
        assert 0<=guard['min_mA']<=guard['max_mA']
        assert .0784*guard['min_mA']**2<=guard['average_W']<=.0784*guard['max_mA']**2
    residuals=[abs(m[k][t]) for m in q['electrodes'].values() for k in LEGS for t in TERMS]
    assert max(residuals)<2e-6
    det=q['detectors']
    assert len(det)==6 and {(z['phase'],z['skew_s']) for z in det}==set(product((0,1),(-.00025,0.,.00025)))
    for v in det:
        for key,limit in [('thermal',.275),('fast',.45)]:
            m=v[key]
            assert m['limit_A']==limit and .2999<=m['peak_s']<=.7
            assert (m['peak_A']>=limit)==(m['first_s'] is not None)
    bounds={}
    for name in ('fast','thermal'):
        peak=max((v[name] for v in det),key=lambda z:z['peak_A'])
        bounds[name]=dict(**peak,margin_A=peak['limit_A']-peak['peak_A'],
                          added_gain_pct=100*(peak['limit_A']/peak['peak_A']-1))
    clip=q['blocks']['clipped']
    before=q['blocks']['before']
    end=q['blocks']['late_return']
    def high(key):return max(q['electrodes']['clipped'][leg][key] for leg in LEGS)
    target=read(E/f'combined-offCguard-{line}.json')['drive_mVpk']
    assert q['input_mVpk']==(b.b.INPUT[line] if q['old_drive'] else target)
    return dict(integration=integration,step=step,line_V=line,drive_mVpk=q['input_mVpk'],resistor_difference_mVpk=q['input_mVpk']-target,
        samples=q['samples'],fixture=q['fixture'],highest_current_residual_A=max(residuals),
        before_W=before['fundamental_W'],clipped_W=clip['fundamental_W'],clipped_total_W=clip['total_ac_W'],
        clipped_THD_pct=clip['harm2to10_pct'],late_W=end['fundamental_W'],change_W=end['fundamental_W']-before['fundamental_W'],
        late_THD_pct=end['harm2to10_pct'],gain_change_pct=100*((end['fundamental_W']/before['fundamental_W'])**.5-1),
        guard_peak_W=max(v['guard']['average_W'] for v in q['blocks'].values()),
        max_bias_source_V=max(k['bias_out']['max'] for k in q['blocks'].values()),detectors=bounds,
        clipped={k:high(k) for k in ('plate_W','plate_peak_V','screen_W','screen_peak_V','cathode_A','cathode_peak_A',
                 'grid_peak_A','grid_max_V','positive_grid_us','grid_charge_C')},
        screen_resistor_W=max(clip[leg]['screen_R_W']['mean'] for leg in LEGS),
        screen_resistor_peak_W=max(clip[leg]['screen_R_W']['max'] for leg in LEGS),
        max_plate_V=max(v[leg]['plate_V']['max'] for v in q['blocks'].values() for leg in LEGS))


def observer(q,z):
    assert not z['hardware_verified'] and not z['release']
    for key in ['fixture','samples','steps','line_V']:assert z[key]==q[key]
    files(z['hashes'])
    lo,hi,periods=socket_meter.trial()
    assert z['thresholds_A']==[lo,hi] and z['inputs_A']==[0.,.125]
    all_rc=[]
    diss=[]
    for tag,shunt,stop in [('a','R110','R36'),('b','R111','R37')]:
        u=z['outputs'][tag]
        assert (u['shunt'],u['stopper'])==(shunt,stop) and len(u['blocks'])==7
        assert sorted(r['tau_s'] for r in u['RC'])==periods
        for r in u['RC']:
            close(lo-r['upper_125mA_initial_A'],r['earliest_margin_A'])
            close(hi-r['upper_125mA_initial_A'],r['latest_margin_A'])
            assert r['peak_A']-1.e-10<=r['upper_A']<=r['upper_125mA_initial_A']+1.e-10
            all_rc.append(r)
        for k,name in ((2,'before'),(3,'clipped'),(4,'immediate'),(6,'late')):
            close(u['blocks'][k]['sense_average_A'],q['electrodes'][name][tag]['sense_A'])
        for i,item in enumerate(u['blocks']):
            close(item['start_s'],i/10)
            close(item['stop_s'],(i+1)/10)
            assert item['sense_average_A']**2<=item['shunt_W']+1.e-10
            assert item['grid_stop_W']<=item['stop_peak_V']**2/1500.+1.e-10
            diss.append(item)
    return dict(raw_shunt_peak_A=max(d['peak_abs_shunt_A'] for d in diss),
        shunt_100ms_W=max(d['shunt_W'] for d in diss),stopper_100ms_W=max(d['grid_stop_W'] for d in diss),
        stopper_peak_V=max(d['stop_peak_V'] for d in diss),filter_zero_A=max(h['upper_A'] for h in all_rc),
        filter_125_A=max(h['upper_125mA_initial_A'] for h in all_rc),
        after_attack_A=max(h['peak_after_attack_125mA_initial_A'] for h in all_rc),trip_min_A=lo,
        earliest_margin_A=min(h['earliest_margin_A'] for h in all_rc))


def repeats(q,z):
    r=z['repeated']
    assert r['calibration_sha256']==sha(history.CAL) and r['adapter_sha256']==sha(Path(history.SENSOR.__file__))
    assert len(r['original_errors_A'])==6 and max(r['original_errors_A'])<1.e-10
    assert r['periodic_count']==432 and r['limit_A']==.275 and r['history_s']==1.
    g=r['groups']
    expected={(key,period,fill) for key in history.CORNERS for period in history.PERIODS
           for fill in (('none',) if period==.4 else ('before','late'))}
    assert len(g)==len(expected)==36
    assert {(v['corner'],v['period_s'],v['fill']) for v in g}==expected
    bounds={}
    for v in g:
        assert 0<=v['crossing_cases']<=6 and bool(v['crossing_cases'])==(v['first_s'] is not None)
        assert (v['first_s'] is None)==(v['first_burst'] is None)
        assert isfinite(v['periodic_A']) and v['periodic_A']>=0
        if v['periodic_A']>.275:assert v['crossing_cases']
        if v['first_s'] is not None:
            assert v['first_burst']==1+int(v['first_s']/v['period_s']+.0000001)
        if v['period_s']==.4:
            bounds[v['corner']]={k:v[k] for k in ('periodic_A','first_A','first_s','first_burst','crossing_cases')}
    close(bounds['earlier_bound']['first_A'],max(v['thermal']['peak_A'] for v in q['detectors']))
    return dict(replays=r['periodic_count'],short=bounds,high=[{k:v[k] for k in
        ('period_s','fill','periodic_A','first_burst','first_s','crossing_cases')} for v in g if v['corner']=='high'])

def negatives(ref):
    cases=[(('line_V',),242),(('steps',),32),(('hz',),50),(('factor',),1.),(('release',),True),
           (('hardware_verified',),True),(('first_s',),.02),(('last_s',),.6),(('samples',),50),
           (('input_mVpk',),9.),(('blocks','clipped','total_ac_W'),-1.),
           (('electrodes','clipped','a','plate_peak_V'),200.),
           (('electrodes','late','b','grid_feed_residual_A'),.001),
           (('detectors',1,'phase'),7),(('detectors',2,'thermal','limit_A'),.3)]
    for keys,val in cases:
        a=deepcopy(ref)
        z=a
        for k in keys[:-1]:z=z[k]
        assert z[keys[-1]]!=val
        z[keys[-1]]=val
        try:original(a,108,64)
        except AssertionError:continue
        raise AssertionError(keys)
    return len(cases)


def run(folder,complete):
    out=[]
    paths=[Path(__file__),Path(b.__file__),Path(history.__file__),Path(socket_meter.__file__),
           Path(__file__).with_name('socket_burst.py')]
    missing=[]
    group={}
    for line,step in product(LINES,(64,128)):
        file=E/f'guard-burst-{line}-{step}.json'
        second=E/f'socket-burst-{line}-{step}.json'
        if not file.exists():
            missing.append(file.name)
            continue
        v=read(file)
        assert 'incomplete' not in v
        if folder:
            _,_,source=b.setup(folder,line,step)
            assert all(v[k]==value for k,value in source.items())
        paths.append(file)
        record=original(v,line,step)
        if second.exists():
            sock=read(second)
            assert sock['hashes'][file.name]==sha(file)
            record.update(socket=observer(v,sock),repeated=repeats(v,sock))
            paths.append(second)
        elif line not in (108,242) or step==128:
            missing.append(second.name)
        group.setdefault(line,[]).append(record)
        out.append(record)
    changes=[]
    for line,items in group.items():
        if len(items)!=2:continue
        a,d=items
        assert a['fixture']==d['fixture'] and (a['step'],d['step'])==(64,128)
        get=lambda k:abs(a[k]-d[k])
        changes.append(dict(line_V=line,clipped_W=get('clipped_W'),recovered_W=get('late_W'),
                       plate_V=get('max_plate_V'),THD_points=get('clipped_THD_pct'),
                       thermal_A=abs(a['detectors']['thermal']['peak_A']-d['detectors']['thermal']['peak_A'])))
    if complete:
        assert not missing and len(out)==14 and len(changes)==7,missing
        assert sum('socket' in q for q in out)==12
    return dict(hardware_verified=False,release=False,rows=out,changes=changes,missing=missing,
         two_step_pairs=len(changes),max_input_error_mVpk=max(abs(q['resistor_difference_mVpk']) for q in out),
         samples=sum(v['samples'] for v in out),negative_controls=negatives(read(E/'guard-burst-108-64.json')),
         hashes={q.name:sha(q) for q in paths},sensor_histories=sum(q['repeated']['replays'] for q in out if 'repeated' in q),
         scope='One 100 ms high input on the 8 ohm circuit. Only the monitor consumes repeated samples. Original 108 and 242 V drives retained. No repeated circuit solution, winding test, allowable duty or screen release.')


if __name__=='__main__':
    assert len(sys.argv) in (2,3) and sys.argv[1] in ('--available','--write','--check')
    if sys.argv[1]=='--write':assert len(sys.argv)==3
    q=run(Path(sys.argv[2]) if len(sys.argv)>2 else None,sys.argv[1]!='--available')
    print(q['samples'],q['negative_controls'],q['two_step_pairs'],q['sensor_histories'])
    for r in q['rows']:
        print(r['line_V'],r['step'],r['clipped_W'],r['detectors']['thermal']['peak_A'],
              r.get('repeated',{}).get('short',{}).get('high'))
    if sys.argv[1]!='--available':
        path=E/'pulse-limits.json'
        out=json.dumps(q,indent=1,allow_nan=False)+'\n'
        if sys.argv[1]=='--write':path.write_text(out)
        assert path.read_text()==out
