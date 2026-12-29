"""Verify all recovered traces and compare previous passing cases. No simulation here."""
from collections import Counter
import json
from pathlib import Path
from hashlib import sha256
import sys
import replay
import precision
import adapter

HERE=adapter.HERE
E=replay.E
def sha(path):return sha256(path.read_bytes()).hexdigest()
def read(name):return json.loads((E/(name+'.json')).read_text())
def digest(x):return replay.digest(x)
def peak(data,field,group='actual'):
    return max(abs(r[group].get(field,0)) for r in data)

def verify_change(before,after,job):
    """Only two exact substitutions are allowed. Reverse both and verify every untouched byte."""
    p=job['case']
    restored=after
    if p.get('law',3)!='fet':
        assert restored.count('gate_offset')==2
        restored=restored.replace('Edrop gate_offset 0 sense aftercut 1\n','')
        restored=restored.replace('V(gate_offset)','V(sense,aftercut)')
    if p.get('fault')=='Dshort':
        value=p.get('sink',68)
        old=f'Rsink1 control a1 {value}\nRwire a1 k1 .01'
        new=f'Rsink1 control k1 {value+.01:.2f}'
        assert before.count(old)==1 and restored.count(new)==1
        restored=restored.replace(new,old)
    assert before==restored and before!=after

def verify_rows():
    direct=list(replay.jobs())
    tighter=list(precision.specs())
    sets=[]
    for tag,jobs in (('lane',direct),('precision',tighter)):
        items=[]
        for lane in (0,1):
            rows=read(f'{tag}-{lane}')
            for r,j in zip(rows,jobs[lane::2],strict=True):
                assert r['job']==j
                before,after=replay.transform(j)
                verify_change(before,after,j)
                if tag=='precision':
                    b,after=precision.settings(j)
                    assert before==b
                assert r['before']==digest(before) and r['after']==digest(after)
                if 'stop' in r:
                    assert tag=='precision'
                    continue
                a=r['actual']
                m=r['meter']
                assert a['circuit_sha256']==r['after'] and a['case']==j['case']
                assert a['max_step_s']==j['step'] and m['max_dt_s']<=j['step']+1e-12
                assert a['end_s']==m['last_s'] and abs(a['end_s']-.02035)<1e-9
                assert a['samples']>20000 and abs(a['reg_delta_V']-m['regulator_abs_V'])<1e-9
                assert a['port_kcl_A']<2e-6 and abs(a['parallel_Qerr_C'])<5e-9
                assert max(a['input_A'],a['switch_A'],a['reg_A'])<.1
                assert a['reg_delta_V']<40 and a['over13_A']==0 and a['pass_gate_V']<20
                assert a['max_switch_gate_V']<30 and a['switch_V']<950
                assert a['opening_us']<150 and a['current_after_150us_A']<1e-4
                assert abs(a['active_endpoint_drop_V'])<20
                if 'offset_residual_V' in m:assert m['offset_residual_V']<1e-8
                if 'wire_drop_V' in m:assert m['wire_drop_V']>0 and m['pair_split_V']<1e-12
                items.append(r)
        sets.append(items)
    direct,tight=sets
    repaired=[r for r in direct if r['job']['index']in replay.TARGETS]
    controls=[r for r in direct if r['job']['index']in replay.CONTROLS]
    assert len(controls)==14 and len(repaired)==42 and len(set(r['job']['id']for r in repaired))==42
    assert Counter(r['job']['index']for r in repaired)=={i:7 for i in replay.TARGETS}
    return repaired,controls,tight

def pair(rows,i,t):
    a,=[r for r in rows if r['job']['index']==i and r['job']['step']==t*1e-6 and
        not r['job']['case'].get('trap') and not r['job']['case'].get('be')]
    return a

KEYS=('input_A','switch_A','reg_A','reg_delta_V','switch_J','opening_us')
def deviations(a,b):
    return {k:abs(a[k]-b[k]) for k in KEYS}
def largest(rows):
    return {k:max(r[k] for r in rows) for k in KEYS}

def compare_tolerance(rows,controls):
    import roots,refine
    data=read('roots-0')+read('roots-1')
    baseline=[];tight=[]
    for r in data:
        j=r['job']
        values=tuple(r['tolerance'])
        before,after=refine.set_error(j,*values)
        assert digest(before)==r['before'] and digest(after)==r['after']
        a=r['actual'];m=r['meter']
        assert a['circuit_sha256']==r['after'] and abs(a['end_s']-.02035)<1e-9
        assert m['bracket_A']<1e-12 and m['root_check_A']<2e-11
        assert m['series_error_V']<2e-11 and m['offset_residual_V']<1e-10
        assert max(a['input_A'],a['switch_A'],a['reg_A'])<.1 and a['reg_delta_V']<40
        assert a['port_kcl_A']<2e-6 and abs(a['parallel_Qerr_C'])<5e-9
        assert a['current_after_150us_A']<1.e-4 and a['opening_us']<150
        assert a['pass_gate_V']<20 and a['max_switch_gate_V']<30
        if values==roots.TIGHT:
            assert m['root_error_A']<1e-6 and m['switch_residual_A']<20e-6
            tight.append(r)
        else:
            assert values==roots.ORIGINAL
            match=pair(rows+controls,j['index'],j['step']*1e6)
            assert match['after']==r['after']
            assert all(match['actual'][k]==v for k,v in a.items() if k!='case')
            baseline.append(r)
    assert len(tight)==len(baseline)==14
    delta=largest([deviations(r['actual'],pair(baseline,r['job']['index'],
        r['job']['step']*1e6)['actual']) for r in tight])
    assert delta['input_A']<1.e-5 and delta['switch_A']<1.e-5
    return dict(original_root_error_A=peak(baseline,'root_error_A','meter'),
        tight_root_error_A=peak(tight,'root_error_A','meter'),
        original_raw_equation_A=peak(baseline,'switch_residual_A','meter'),
        tight_raw_equation_A=peak(tight,'switch_residual_A','meter'),
        series_voltage_error_V=peak(tight,'series_error_V','meter'),
        offset_error_V=peak(tight,'offset_residual_V','meter'),
        max_port_kcl_A=peak(tight,'port_kcl_A'),max_charge_error_C=peak(tight,'parallel_Qerr_C'),
        tighter_relative_change=delta)

def probes():
    import strict,refine
    outcomes={}
    for variant in ('cccs','helper'):
        samples=read(variant)
        assert len(samples)==6
        for r in samples:
            assert r['hash']==digest(adapter.route(r['index'],variant))
        outcomes[variant]=[r['index'] for r in samples if 'incomplete' in r]
    examples=[]
    for lane in (0,1):
        for r in read(f'strict-probe-{lane}'):
            assert 'stop'in r and r['after']==digest(strict.recast(r['job'],r['name'])[1])
            examples.append(r['name'])
    assert len(examples)==6
    outcomes['strict_case60_failed_recasts']=examples
    individual=[read('absolute-0'),read('absolute-1')]
    for r in read('probe-0')+read('probe-1')+individual:
        assert r['after']==digest(refine.set_error(r['job'],*r['tolerance'])[1])
    outcomes['single_tolerance']=[dict(settings=r['tolerance'],reached_end='actual'in r)for r in individual]
    return outcomes

def report():
    previous=adapter.HERE.parent/'evidence'
    original=json.loads((previous/'summary.json').read_text())
    assert original['total_attempts']==133 and original['completed']==91
    for name,h in original['records'].items():assert sha(previous/name)==h
    for name,h in original['scripts'].items():assert sha(previous.parent/name)==h
    repaired,controls,extreme=verify_rows()
    assert not extreme and all('stop' in r for r in read('precision-0')+read('precision-1'))
    by_case={}
    for i in replay.TARGETS:
        a=pair(repaired,i,1.)['actual']
        b=pair(repaired,i,.25)['actual']
        rows=[r for r in repaired if r['job']['index']==i]
        by_case[i]=dict(original_stops=[r['job']['id']for r in rows],
            peaks={k:peak(rows,k)for k in KEYS},gear_differences=deviations(a,b))
    paired=largest([q['gear_differences']for q in by_case.values()])
    assert max(paired['input_A'],paired['switch_A'])<2e-5 and paired['opening_us']<.25
    prior=largest([deviations(pair(controls,i,1.)['actual'],replay.ROWS[i])for i in replay.CONTROLS])
    assert max(prior['input_A'],prior['switch_A'])<3.e-11
    return dict(physical_change=False,hardware_verified=False,release=False,
        historical_attempts=133,historical_complete=91,historical_interrupted=42,
        completed_replacements=42,covered_settings=133,completed_controls=14,
        per_case=by_case,max_gear_change=paired,max_control_change=prior,
        peak={k:peak(repaired,k) for k in KEYS+('port_kcl_A','parallel_Qerr_C','pass_gate_V',
            'max_switch_gate_V','current_after_150us_A','switch_only_W')},
        meter={k:peak(repaired,k,'meter')for k in ('offset_residual_V','wire_drop_V','pair_split_V')},
        supplemental=dict(stricter_all_stopped=14,relative_only_completed=14,matched_baselines=14,
             probes=probes(),comparison=compare_tolerance(repaired,controls)),
        original_summary_sha256=sha(previous/'summary.json'),
        scripts={p.name:sha(p)for p in sorted(HERE.glob('*.py'))},
        results={p.name:sha(p)for p in sorted(E.glob('*.json'))if p.name!='summary.json'})

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Use assertions.')
    data=json.loads(json.dumps(report(),allow_nan=False))
    dest=E/'summary.json'
    if '--record' in sys.argv and not dest.exists():
        dest.write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
    assert data==read('summary')
    print('T06 recovery verified. Six cases, 42 settings, 14 controls and 14 refined checks.')
    print(data['supplemental'])
