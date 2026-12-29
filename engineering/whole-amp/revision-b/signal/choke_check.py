"""Keep the known 20 kHz choke rejections and compare the 15 V load at fixed current."""
from pathlib import Path
import json
import sys
import carrier_record as account
from carrier_record import jobs,load_case,budget_cases,sha,read,identity,E

FILE=E/'choke-check.json'


def point(folder,x,kind,meter):
    trial=meter.query(x,kind,True)
    _,_,deck=jobs.snap.deck(folder,x)
    for side in ('p','n'):
        if kind!='reference':deck=jobs.rm.replace(deck,'Rbridge'+side,jobs.cm.SWITCH+jobs.VARIANTS[kind])
    assert jobs.rm.fixture_hash(deck)==trial['deck']
    req=x['request']
    load=load_case(trial)
    limits=x['result']['limits_V']
    assert abs(min(trial['peak_V']-limits[0],limits[1]-trial['peak_V'])-load['margin_V'])<1.e-9
    modes=budget_cases([load])['scenarios']
    nominal,=[s for s in modes if not s['right_enabled']and not s['unmodeled_W']and s['rail_V']==15.]
    chosen=max(trial['cycles'],key=lambda t:t['output_W'])
    copper=sum(chosen['losses_W'][k]for k in ('choke_P','choke_N'))
    return dict(record=trial,request=req,limits_V=limits,load=load,nominal=nominal,chokes_W=copper,
        fixed_current_without_choke_loss_A=nominal['peak']['A']-copper/15.)


def assemble(folder):
    meter=jobs.Cache(folder)
    pairs=[]
    for row,kind in zip(jobs.snap.jobs(folder,['screen']),('warm','typical')):
        base=point(folder,row,'reference',meter)
        after=point(folder,row,kind,meter)
        assert base['load']['margin_V']>0>after['load']['margin_V']
        assert base['record']['key']==after['record']['key']
        assert base['record']['deck']!=after['record']['deck']
        assert base['nominal']['additional_A']>0
        pairs.append(dict(case=identity(row),before=base,after=after))
    assert pairs[0]['before']['record']==read(account.PILOT)['record']
    return dict(inputs={**meter.inputs,account.PILOT.name:sha(account.PILOT),
          **budget_cases([pairs[0]['before']['load']])['inputs'],Path(__file__).name:sha(Path(__file__))},
          hardware_verified=False,release=False,pairs=pairs,method='Repeat the recorded 1 kHz trim. For the 20 kHz sensitivity change only the choke resistance after calibration. The subtraction at unchanged current is an accounting comparison. A physical replacement requires recalibration, new current and an independent thermal check.')


if __name__=='__main__':
    z=assemble(Path(sys.argv[1]))
    if '--check'in sys.argv:assert read(FILE)==z
    else:FILE.write_text(json.dumps(z,indent=1,allow_nan=False)+'\n')
    for p in z['pairs']:
        for y in (p['before'],p['after']):
            print(p['case'],y['record']['variant'],*[y['record'][k]for k in ('peak_V','margin_V')],y['chokes_W'],
               y['nominal']['peak']['A'],y['fixed_current_without_choke_loss_A'])
