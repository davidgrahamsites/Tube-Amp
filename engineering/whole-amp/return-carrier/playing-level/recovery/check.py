"""Accept only completed runs of the exact four archived commands. Report misses separately."""
import json
from fixture_k import *
from transformer import ratios
from compare_ac import solve,compare

JOBS={'783':2,'781':2,'780H':3,'780L':3,'fullH':2,'fullL':3}
def path_for(name,step):
    tail='-low' if JOBS[name]==2 else ''
    return OUT/f'{name}-{step}{tail}.json'

def validate(name,step,item):
    assert item['step_ns']==step and item['label']==name
    assert not item['hardware_verified'] and not item['release']
    assert item.get('reference_index',3)==JOBS[name]
    assert item['cycles']==list(range(14,19))
    assert item['points']>int(STOP/(step*1.e-9)) and abs(item['stop_s']-STOP)<1.e-12
    assert item['max_step_s']<=step*1.0001e-9 and item['area_error_V']<1.e-8
    assert len(item['gates_V'])==4 and max(v[1]for v in item['gates_V'].values())<-10
    assert max(item['winding_error_V'])<1.e-7 and item['primary_error_V']<1.e-7
    lo,hi=LIMITS['20000']
    assert len(item['fund_Vpk'])==5
    margins=[min(x-lo,hi-x)for x in item['fund_Vpk']]
    assert item['margin_V']==margins and (min(margins)>=0)==item['passed']
    old=read(reference(name))
    assert old['completed']==False and item['analog']==old['analog']
    assert item['pulses']==old['pulse_count'] and item['carrier_kHz']==old['carrier_kHz']
    if not name.startswith('full'):assert item['receiver']==old['receiver']
    if item['bank_pF']==780:assert item['cards']==old['cards_sha256']
    return min(margins)

def controls():
    records=read(OUT/'ac.json')
    assert {(x['case'],x['reference_index'])for x in records}=={(k,i)for k in list(JOBS)[:4]for i in (2,3)}
    for a in records:
        assert a['points']==161 and a['ac']['peak_speaker_V']>0.01
        for key in ('ac','dc'):
            t=a[key]
            assert max(t['voltage_delta_V'].values())<2.e-5 and t['voltage_delta_V']['speaker']<1.e-6
            assert t['secondary_balance_A']<1.e-9 and t['power_imbalance_VA']<1.e-9
            assert t['current_delta_A']<2.e-7 and t['magnetizing_delta_A']<2.e-7
    return dict(points=sum(i['points']for i in records),speaker_delta_V=max(i['ac']['voltage_delta_V']['speaker']for i in records),
                power_residual_VA=max(i['ac']['power_imbalance_VA'] for i in records),
                port_residual_A=max(i['ac']['secondary_balance_A']for i in records))

def reject():
    # Test sign orientation independently. A reversed current must fail the loaded comparison.
    rec=read(path_for('780H',10))
    for field,value in [('stop_s',6.63e-7),('cards','wrong'),('passed',False),('primary_error_V',.0014)]:
        try:validate('780H',10,dict(rec,**{field:value}))
        except AssertionError:continue
        raise AssertionError(field)
    case='heavier'
    data=sw.board()
    trim,_=sw.calibrate(data,case,(1198.,780.))
    d=sw.variant(sw.fixture(data,case,'held',trim,bank=(1198.,780.)),12500,'active')
    x=reciprocal(d,3)
    y=x.replace('FLPA OT_4 SEC_HIGH ELPA','FLPA SEC_HIGH OT_4 ELPA')
    assert x!=y
    _,ac,f=solve(d,None)
    _,fault,g=solve(y,3)
    assert np.array_equal(f,g)
    t=compare((ac,fault),f,3)
    assert t['secondary_balance_A']>1.e-4 and t['voltage_delta_V']['speaker']>.01
    print('Rejected early stop, changed pulses, false verdict, unequal voltages and reversed current.')

def evaluate():
    ac=controls()
    reject()
    expected={'783':False,'781':False,'780H':True,'780L':True,'fullH':True,'fullL':True}
    evidence=[OUT/'ac.json',OUT/'diagnose.json']
    runs={}
    for name,ref in JOBS.items():
        steps=(10,) if name=='fullL' else (10,5)
        for step in steps:
            p=path_for(name,step)
            item=read(p)
            validate(name,step,item)
            assert item['passed']==expected[name] and all((m>=0)==expected[name]for m in item['margin_V'])
            runs[name,step]=item
            evidence.append(p)
            print(p.name,min(item['margin_V']),flush=True)
    def delta(a,b):
        assert a['cards']==b['cards'] and a['analog']==b['analog']
        return max(abs(x-y)for x,y in zip(a['fund_Vpk'],b['fund_Vpk']))
    step_deltas={k:delta(runs[k,10],runs[k,5])for k in JOBS if (k,5)in runs}
    boundary={f'{key}-{step}':delta(runs['780'+key,step],runs['full'+key,step])for key,step in [('H',10),('H',5),('L',10)]}
    assert max(step_deltas.values())<.001 and max(boundary.values())<.001
    inputs=[]
    for k in list(JOBS)[:4]:
        old=read(reference(k))
        inputs.append(reference(k))
        assert all(sw.sha(sw.WHOLE / name)==digest for name,digest in old['files'].items())
    scripts=sorted(ROOT.glob('*.py'))
    trial=dict(C4_C5_C6_pF=1198,C7_C8_C9_pF=780,trim_references=['C6','C9'],C150_pF=22,
               includes_board_capacitance=True,physical_selection=False)
    assert all(runs[k,10]['bank_pF']==trial['C7_C8_C9_pF'] for k in ('780H','780L','fullH','fullL'))
    return dict(archived_cases=4,accepted_level=2,completed_cases=4,comparison=ac,trial=trial,
                step_deltas_V=step_deltas,boundary_deltas_V=boundary,limits_Vpk=LIMITS['20000'],
                primary_error_V=max(x['primary_error_V'] for x in runs.values()),
                winding_error_V=max(max(x['winding_error_V'])for x in runs.values()),
                gate_max_V=max(v[1]for x in runs.values()for v in x['gates_V'].values()),
                files={str(p.relative_to(sw.HERE)):sw.sha(p)for p in scripts+inputs+evidence},
                release=False,hardware_verified=False)

def rebind():
    for name,ref in JOBS.items():
        d,inputs=prepare(name)
        digest=fingerprint(reciprocal(d,ref))
        for step in ((10,)if name=='fullL' else (10,5)):
            item=read(path_for(name,step))
            assert item['deck']==digest and all(item[k]==v for k,v in inputs.items())
        print('Pulse source and receiving circuit verified',name,flush=True)

if __name__=='__main__':
    assert __debug__ and len(sys.argv)==2 and sys.argv[1] in ('--save','--check','--rebind')
    record=evaluate()
    path=OUT/'summary.json'
    if sys.argv[1]=='--save':
        path.write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')
    assert read(path)==record
    if sys.argv[1]=='--rebind':rebind()
    print('All original pulse cases covered. See the signed margins for the level results.')
