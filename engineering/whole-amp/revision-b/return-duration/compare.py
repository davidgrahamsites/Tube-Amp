"""Check the new full-level runs, then transfer only observed sensitivities from the original cases."""
import sys
import json
from math import pi
from pathlib import Path

import estimate as e
import grades
import foil
import bracket
HERE=e.HERE
E=e.E
METER=e.REV/'signal'/'bridge_budget.py'
PVCC=e.REV.parent/'simulation'/'return-mode-current.json'
sys.path.insert(0,str(METER.parent))
from bridge_budget import evaluate

SWITCH=E/'leg-linear.json'
BAND=E/'leg-bands.json'
TAGS=('low-fine','high-held','heavy-low','heavy-high','bound-low','bound-high')
ORIG=e.read(e.ORIGINAL)
EST=e.read(HERE/'estimate.json')
GRADES=e.read(HERE/'grades.json')
PULSES=e.read(e.PULSE)
OLD=ORIG['cases'][:2]
LIMITS=OLD[0]['limits_V']
BUDGET=ORIG['values']['budget']['available_A']
assert abs(BUDGET-.059600421156996736)<1e-14


def check(tag):
    x=e.read(HERE/(tag+'.json'))
    q,f,u=x['request'],x['fit'],x['results']
    ref=OLD[x['member']-1]
    side=x['member']-1
    assert side in (0,1) and x['name']==tag
    for name,h in x['inputs'].items():
        src={'tone_hold.py':e.REV/'return-match'/name,'choke-fitted.json':e.ORIGINAL}.get(name,HERE/name)
        assert e.sha(src)==h,src
    assert abs(f['initial_Vrms']-6.92688149)<.00005 and 110.6<f['trim_ohm']<4359.4
    assert q['pf']==1000 and q['low']==.7 and q['side']==side and q['hz']==20000 and q['Cf_pF']==1200
    assert f['winding']==ref['fit']['winding'] and f['bridge_dB']==ref['fit']['bridge_dB']
    assert u['limits_V']==LIMITS and u['checked_cycles']==x['cycles']-17
    for k in ('part','high','L_uH','C_nF','cal_choke_ohm','choke_ohm','room_switch_ohm','rise_K'):
        assert q[k]==ref['request'][k]
    for k in ('timing','track','bridge','stray_pF','inductor','capacitor','pot'):
        assert q['allowance'][k]==ref['request']['allowance'][k]
    assert q['allowance']['divider']==.0006
    if 'grade'in q:
        key=q['grade']
        r4,ppm,cg=grades.SPEC[key]
        if 'copper'in q:cg=q['Cg_pF']
        assert q['R4_ohm']==r4 and q['Cg_pF']==cg and q['allowance']['resistor']==[n*60e-6 for n in ppm]
        assert q['feedback_ohm']==46000 and q['allowance']['fixed']==9100
        assert grades.ends(key,20000,1200.,cg)[side]==f['corner']
        ref_peak=GRADES['comparison'][key]['endpoints'][side]['level_V']
        if 'copper'in q:
            a=q['copper']
            route=tag.split('-')[0]
            assert a['factor']==foil.K
            if route=='bound':
                path=bracket.UPPER if side else bracket.LOWER
                assert path==(a['before_at_80C_ohm'],a['pair_at_80C_ohm'])
                assert list(bracket.NOMINAL)==a['nominal_at_80C_ohm']
                fit=bracket.fixed(side,key,cg,path)
                ref_peak=fit['cycle_18_V']
                trim=fit['trim_ohm']
            else:
                assert all(abs(lhs-rhs)<1.e-12 for lhs,rhs in zip(foil.PHYSICAL[route],
                         (a['before_at_80C_ohm'],a['pair_at_80C_ohm']),strict=True))
                frame=foil.case(side,key,cg,route,a['spread'])
                ref_peak=frame['cycle_18_V']
                trim=frame['wiper']
            assert abs(f['trim_ohm']-trim)<.5
    else:
        assert q['allowance']['fixed']==5760 and q['Cg_pF']==784
        ref_peak=EST['designs']['same']['endpoints'][side]['level_V']
    sign=2*side-1
    fixed=q['allowance']['fixed']
    assert abs(f['initial_leg_ohm']-fixed-f['trim_ohm'])<1.e-8
    assert abs(f['final_leg_ohm']-fixed*(1-sign*.0006)-f['trim_ohm']*(1-sign*.006))<1.e-8
    assert abs(f['rf_ohm']-q.get('feedback_ohm',38200)*(1+sign*.0006))<1.e-8
    assert u['levels'][0]['cycle']==18 and u['levels'][-1]['cycle']==x['cycles']
    for z in u['levels']:
        assert abs(z['input_V']-1.35)<max(2e-6,6/x['steps']**2)
        assert z['margin_V']==min(z['peak_V']-LIMITS[0],LIMITS[1]-z['peak_V'])
        assert z['margin_V']>=u['minimum']['margin_V']
    for a in u['loads']:
        assert abs(a['error_W'])<1e-3 and 0<a['limits_V'][0]<=a['limits_V'][1]<15
        power=a['receiving_port_W']+sum(a['losses_W'].values())+sum(a['stored_W'].values())+a['error_W']
        assert abs(a['output_W']-power)<1e-8
        for leg,k in [('positive','P'),('negative','N')]:
            for name in ('switch','choke'):
                assert abs(a['losses_W'][name+'_'+k]-q[name+'_ohm']*a['rms_A'][leg]**2)<1e-9
    p=u['levels'][0]['peak_V']
    y=dict(peak_V=p,margin_V=u['levels'][0]['margin_V'],last_V=u['levels'][-1]['peak_V'],
           least_observed_V=u['minimum']['margin_V'],prediction_V=ref_peak,error_V=p-ref_peak)
    if ref['request']['switch_ohm']==q['switch_ohm']:
        assert abs(y['error_V'])<.012,(tag,y)
    return x,y


def supply(name,load):
    output=max(r['output_W'] for r in load)
    inlet=max(r['filter_A']for r in load)
    row=dict(name=name,demand_W=output,filter_A=inlet)
    z=json.loads(PVCC.read_text())
    assert not z['hardware_verified']
    table=evaluate(z,[row],BUDGET)
    nominal,=[v for v in table if v['rail_V']==15 and not v['right_enabled'] and not v['unmodeled_W']]
    high=max(table,key=lambda v:v['peak']['A'])
    assert high['rail_V']==14.5 and high['right_enabled'] and high['unmodeled_W']==.2
    assert abs(nominal['peak']['A']-.024-inlet-output/15)<1e-10
    largest=lambda k:max(sum(r['losses_W'][j] for j in k)for r in load)
    return dict(**row,normal_A=nominal['peak']['A'],stress_A=high['peak']['A'],
           margin_35_A=BUDGET+.035-high['peak']['A'],margin_30_A=BUDGET+.03-high['peak']['A'],
           rms_A=max(max(r['rms_A'][k]for k in ('positive','negative'))for r in load),
           peak_A=max(r['peak_A']for r in load),switch_W=largest(['switch_P','switch_N']),
           choke_W=largest(['choke_P','choke_N']),winding_W=largest(['low','high']),
           board_W=max(sum(v for k,v in r['losses_W'].items()if k.startswith('board_'))for r in load),
           sensitivity_mA=[round(1000*z['peak']['A'],7)for z in table])


def response(x):
    # Same shunt capacitance and transformer. Remove 9.98 µH and insert 6.487 µH per leg.
    q=x['request']
    z=e.read(SWITCH)['rows'][0]
    band=e.read(BAND)['rows'][0]
    assert z['key']==band['key'] and z['case']==band['case']=='1000-0.7-0-20000-1200'
    l,c=band['original']
    assert c==q['C_nF'] and q['side']==0
    old=complex(*z['final']['Y_S'])
    y=1/(1/old+2j*pi*20000*(q['L_uH']-l)*1.e-6)
    r=q['switch_ohm']+q['choke_ohm']
    return lambda added:abs((1+r*y)/(1+(r+added)*y))


def lower(x):
    p=x['results']['levels'][0]['peak_V']
    worst=p*EST['min_pulse_ratio']
    f=x['fit']
    g=f['final_leg_ohm']
    rf=f['rf_ohm']
    def feedback(extra=0.,stray=0.):
        def gain(hz,add):return abs(1+rf/(1+2j*pi*hz*rf*stray*1.e-12)/(g+add))
        return worst*gain(20000,extra)/gain(1000,0.)-LIMITS[0]
    penalties=[p-z['drop_V']-LIMITS[0]for z in PULSES['rows'][0]['aligned']]
    lo,hi=-.02,.04
    # The receive gain is proportional to terminal voltage only for this small-signal estimate.
    ratio=response(x)
    for _ in range(50):
        delta=(lo+hi)/2
        if worst*ratio(delta)>LIMITS[0]:lo=delta
        else:hi=delta
    assert abs(worst*ratio(lo)-LIMITS[0])<1e-8
    return dict(margin_376_400_424_V=penalties,min_ratio_margin_V=worst-LIMITS[0],extra_leg_ohm=lo,
          plus_5_10_mohm_V=[worst*ratio(v)-LIMITS[0]for v in (.005,.01)],
          extra_contact_ohm=rf/((1+rf/g)*LIMITS[0]/worst-1)-g,
          plus_10_50_ohm_V=[feedback(v)for v in (10,50)],
          feedback_stray_1_3_5_pF_V=[feedback(stray=v)for v in (1,3,5)])


def upper(x):
    start=x['results']['levels'][0]['peak_V']
    end=x['results']['levels'][-1]['peak_V']
    f=x['fit']
    g=f['final_leg_ohm']
    rf=f['rf_ohm']
    ref=OLD[1]['level']['fundamental_Vpk']
    held=EST['max_upper_V']
    prediction=start*held/ref
    worst=end if x['cycles']==720 else prediction
    return dict(transfer_V=prediction,linear_margin_V=LIMITS[1]-prediction,
           fixed_rise_margin_V=LIMITS[1]-(start+held-ref),
           extra_contact_ohm=rf/((1+rf/g)*LIMITS[1]/worst-1)-g,
           minus_10_50_ohm_V=[LIMITS[1]-worst*(1+rf/(g-v))/(1+rf/g)for v in (10,50)])


def compare(tags=TAGS):
    paths=[e.ORIGINAL,HERE/'estimate.json',HERE/'grades.json',e.PULSE,METER,PVCC,SWITCH,BAND,
         Path(__file__),HERE/'foil.py',HERE/'foil.json',HERE/'bracket.json',*(HERE/(tag+'.json')for tag in tags)]
    data={}
    for tag in tags:
        x,y=check(tag)
        u=x['results']
        z=dict(**y,member=x['member'],steps=x['steps'],cycles=x['cycles'],
               load=supply(tag,u['loads'][:2]),maximum=supply(tag,u['loads']),
               transfer=lower(x)if x['member']==1 else upper(x))
        data[tag]=z
    return dict(inputs={p.name:e.sha(p)for p in paths},allocation_A=BUDGET,
       reference=supply('choke:1',OLD[0]['cycles']),rows=data,hardware_verified=False,release=False)


if __name__=='__main__':
    assert __debug__
    table=compare()
    out=HERE/'comparison.json'
    if '--save'in sys.argv:
        out.write_text(json.dumps(table,allow_nan=False,indent=1)+'\n')
    assert json.loads(out.read_bytes())==table
    for name,x in table['rows'].items():
        t=x['transfer']
        guard=t.get('min_ratio_margin_V',t.get('linear_margin_V'))
        print(name,x['peak_V'],x['last_V'],guard,x['load']['normal_A'],x['load']['stress_A'])
