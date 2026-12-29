"""Report fitted 6.5 µH endpoints with both voltage limits, winding heat and supply current."""
from pathlib import Path
import sys
import json
import leg_fit as fit
from leg_fit import v
from leg_trial import E,sha,read,rm,account
from carrier_record import budget

PILOT=E/'choke-screen.json'
FULL=E/'choke-fitted.json'


def check(row):
    q=row['request']
    assert row['case']==v.identity(q)
    f=row['fit']
    delay=q['allowance']
    assert abs(f['initial_Vrms']-rm.TARGET)<.00005
    assert 110.6<f['trim_ohm']<.894*delay['pot']-110.6
    sign=q['side']*2-1
    assert abs(f['final_leg_ohm']-(delay['fixed']*(1-sign*delay['divider'])+
                   f['trim_ohm']*(1-sign*delay['track'])))<1.e-8
    assert f['rf_ohm']==rm.RF*(1+sign*delay['divider'])
    assert f['bridge_dB']==20+sign*delay['bridge']
    ratio=1+q['rise_K']*.00393
    for wire,r in [('Rlowcopper',q['low']),('Rhighcopper',q['high'])]:
        assert abs(f['winding'][wire]-r*ratio)<1.e-9
    lo,hi=rm.LIMITS[str(q['hz'])]
    voltage=row['level']['fundamental_Vpk']
    assert min(voltage-lo,hi-voltage)==row['margin_V']
    load=account.load_case(row)
    for c in row['cycles']:
        legs=c['rms_A']
        loss=c['losses_W']
        for label,name in [('P','positive'),('N','negative')]:
            assert abs(legs[name]**2*q['switch_ohm']-loss['switch_'+label])<1.e-10
            assert abs(legs[name]**2*q['choke_ohm']-loss['choke_'+label])<1.e-10
        for wire,name in [('Rlowcopper','low'),('Rhighcopper','high')]:
            assert abs(legs[name]**2*f['winding'][wire]-loss[name])<1.e-10
    def highest(*keys):
        return max(sum(c['losses_W'][k] for k in keys) for c in row['cycles'])
    return dict(**load,voltage_Vpk=voltage,lower_V=voltage-lo,upper_V=hi-voltage,
                trim_ohm=f['trim_ohm'],choke_pair_W=highest('choke_P','choke_N'),
                coil_W=highest('low','high'),switch_pair_W=highest('switch_P','switch_N'),
                final_cycle_change_V=row['level']['last_cycle_change_V'])


def summary(rows):
    loads=[check(r)for r in rows]
    result=account.budget_cases(loads)
    assert len(loads)==len({x['name'] for x in loads})
    for scenario in result['scenarios']:
        rail=scenario['rail_V']
        level=result['available_A']
        def current(r):
            return (scenario['pvcc_A']+scenario['analog_and_protection_A']+r['filter_A']+
                     (r['demand_W']+scenario['unmodeled_W'])/rail)
        assert abs(max(map(current,loads))-scenario['peak']['A'])<1.e-10
        assert sum(current(r)>level for r in loads)==scenario['over']
        scenario['over_plus_30mA']=sum(current(r)>level+.03 for r in loads)
        scenario['plus_30mA_headroom_A']=level+.03-scenario['peak']['A']
    keys=('peak_A','coil_W','choke_pair_W','switch_pair_W','demand_W','error_W','final_cycle_change_V','rms_leg_A')
    binding={k:max(loads,key=lambda q:q[k])['name']for k in keys}
    margin=min(loads,key=lambda q:q['margin_V'])
    return dict(loads=loads,budget=result,max_case=binding,minimum=margin,
          passed=sum(q['margin_V']>=0 for q in loads),failed=sum(q['margin_V']<0 for q in loads))


def run(folder,mode):
    meter=v.Session(folder)
    deps=[Path(m.__file__)for m in (v,fit,budget,account)]+[Path(__file__)]
    initial=[meter.get(q,True)for q in list(v.planned('screen'))[:2]]
    assert initial[0]['margin_V']>0>initial[1]['margin_V']
    start=[meter.get(q,True)for q in fit.cases('screen')]
    if mode=='screen':
        rows=start
        selected=rows
        extra=dict(rejected_fit=initial,rejected_budget=summary(initial))
        out=PILOT
    else:
        assert mode=='full' and read(PILOT)['cases']==start
        deps.append(PILOT)
        fine=[meter.get(q,True)for q in fit.cases('fine')]
        audio=[meter.get(q,True)for q in fit.cases('audio')]
        errors=[]
        for a,b in zip(start,fine,strict=True):
            assert a['request']==dict(b['request'],steps=1200)
            assert a['fit']==b['fit']
            u=check(a)
            w=check(b)
            errors.append(dict(case=b['case'],difference_V=w['voltage_Vpk']-u['voltage_Vpk'],
                    change_W=w['demand_W']-u['demand_W'],fine_margin_V=w['margin_V']))
        selected=rows=fine+audio
        assert len(fine)==18 and len(audio)==36
        extra=dict(step_comparison=errors,first_sweep=PILOT.name)
        out=FULL
    if '--decks'in sys.argv:
        for row in (initial+rows if mode=='screen'else rows):
            assert v.build(folder,row['request'])[-1]==row['fit']
    values=summary(selected)
    item=dict(inputs={p.name:sha(p) for p in deps},generator=meter.inputs,reported=meter.fb,cases=rows,
         values=values,limits_V=rm.LIMITS,calibration_Vrms=rm.TARGET,release=False,hardware_verified=False,
         method='Freeze each selected specimen after low-level calibration at 1 kHz. Check the two opposing corners of each trial separately. Use the maximum demand across the last two cycles. The bridge is averaged. Source and switching waveforms are separate studies.',**extra)
    if '--check'in sys.argv:assert read(out)==item
    else:out.write_text(json.dumps(item,indent=1,allow_nan=False)+'\n')
    print('leg_review.py',mode,values['passed'],values['failed'],values['minimum']['name'],values['minimum']['margin_V'])


if __name__=='__main__':run(Path(sys.argv[1]),sys.argv[2])
