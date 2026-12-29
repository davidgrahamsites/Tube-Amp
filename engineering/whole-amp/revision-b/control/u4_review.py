"""Reconcile the U4 pin bank and hold paths. Keep numerical checks distinct from fault outcomes."""
from pathlib import Path
import json
from hashlib import sha256
from math import isclose
from collections import Counter
from itertools import product

E=Path(__file__).resolve().parents[1]/'evidence'
READ='power-packages pin-capacitance u4-fault u4-start u4-compare u4-resolution u4-validation u4-inhibit'.split()
ALLOW=1.e-5


def sha(f):
    return sha256(f.read_bytes()).hexdigest()


def read():
    files={key:E/(key+'.json') for key in READ}
    by={key:json.loads(f.read_text()) for key,f in files.items()}
    hashes={f.name:sha(f) for f in files.values()}
    for key,data in by.items():
        for name,value in data.get('hashes',{}).items():
            path=E/name if (E/name).exists() else Path(__file__).with_name(name)
            if path.exists():assert sha(path)==value,(key,name)
    return by,hashes


def capacitance(package,prior):
    parts={p['ref']:p for p in package['parts']}
    pins={k:v['pins'] for k,v in parts.items()}
    nodes={n:sorted(k for k,p in pins.items() if k.startswith('C') and n in p.values())
           for n in ('U4_FILTERED_IN','+12V','U4_COMP','U4_SET')}
    assert nodes=={'U4_FILTERED_IN':['C202','C241'],'+12V':['C203','C204','C223','C243','C245','C247'],
                  'U4_COMP':['C240'],'U4_SET':[]}
    for n,cs in nodes.items():
        for k in cs:assert pins[k]=={'1':n,'2':'GND'}
    assert pins['R244']=={'1':'U4_ILIM','2':'U4_COMP'}
    assert parts['C203']['value']==parts['C223']['value']=='100n'
    assert parts['C204']['value']=='100u'
    assert all(parts[k]['mpn']==prior['part'] for k in ('C243','C245','C247'))
    assert parts['U211']['mpn']=='TLV1805DBVR'
    assert pins['U211']['6']=='+12V' and pins['U4']['6']=='U4_ENABLE'
    low_record,=[r for r in prior['results'] if r['max_voltage']==13.2]
    low=low_record['sensitivity'][-1]['with_extra_loss_uF']
    high=3*10*1.10*1.15*(1+prior['unbiased_upper_percent']/100)
    bulk=prior['C204_operating_screen_uF']
    assert bulk==[80,110] and prior['U4_trial_uF']==[90,150]
    small=.2
    assert all(isclose(u,v) for u,v in zip(prior['U4_output_uF'],[low+80,high+110+small]))
    total=[low+80,high+110+2*small]
    large=high+120+2*small
    assert 90<total[0]<total[1]<150<large<160
    return dict(direct=nodes,unbiased_3x_upper_uF=high,biased_3x_low_uF=low,
        maximum_each_C203_C223_uF=small,minimum_both_assumed_uF=0,
        C204_range_uF=bulk,corrected_direct_uF=total,margin_to_150_uF=150-total[1],
        C204_120_upper_uF=large,nominal_input_uF=22.33,nominal_direct_uF=130.2,
        scope='The upper estimate now includes the comparator bypass. The lower estimate credits neither small part. The 1 uF downstream breaker bypass is separated by the assumed switch and is outside this direct sum. Verify the remote parts and all operating limits separately.')


def numerical(by):
    initial=by['u4-start']['rows']
    coarse=by['u4-fault']['starts']['rejected']
    replay=by['u4-compare']['rows']
    groups=by['u4-resolution']['comparisons']
    anchors=by['u4-validation']['rows']
    assert len(initial)==384 and [q['index'] for q in coarse]==[50,51]
    assert len(replay)==34 and len({q['new'] for q in replay})==34
    bydeck={t['new']:t for t in replay}
    assert all(q['original']==initial[q['index']]['deck_sha256'] for q in replay)
    assert all(q['voltage_ok'] and q['current_ceiling_ok'] for q in replay)
    pull=[q for q in replay if q['actual_pullup']]
    assert Counter(q['case']['output_uF'] for q in pull)=={90:10,150:10,160:10}
    assert [x['index'] for x in groups]==[50,51]
    for g,t in zip(groups,coarse,strict=True):
        assert g['raw']['source']==g['tight']['source']==g['fine']['source']==t['hash']
        assert g['tight']['options']==g['fine']['options']
        assert [g[q]['step_us'] for q in ['raw','tight','fine']]==[3,.5,.25]
        assert g['raw']['stages'][1]['excess_A']>ALLOW
        assert all(s['excess_A']<=ALLOW for z in ('tight','fine') for s in g[z]['stages'])
    assert len(anchors)==len({v['trace_sha256'] for v in anchors})==8
    comparisons=[]
    for v in anchors:
        q=bydeck[v['same_physical_input']]
        assert all(v[k]==q[k] for k in ('index','actual_pullup','step_us','case'))
        active={1,2}-{'first':{1},'second':{2},'both good':set()}[q['case']['shorted']]
        assert {s['stage'] for s in v['stages']}==active
        assert 11.4<=v['late_V'] and v['peak_V']<=12.6
        for s in v['stages']:
            z=s['worst']
            exact=min(v['case']['limit'],max(0.,(min(z['input_V'],z['command_V'])-z['output_V'])/.1))
            assert isclose(exact,z['computed_A'],abs_tol=1.e-12)
            assert isclose(abs(z['probe_A']-exact),s['maximum_error_A'],abs_tol=1.e-12)
            assert s['maximum_error_A']<=ALLOW and s['error_above_10uA']==0 and s['excess_A']<=ALLOW
        comparisons.append(dict(index=v['index'],output_uF=v['case']['output_uF'],R242=v['actual_pullup'],
             step_us=v['step_us'],samples=v['samples'],active=sorted(active),
             printed_A=max(s['reported_residual_A'] for s in v['stages']),
             sampled_A=max(s['maximum_error_A'] for s in v['stages'])))
    assert len({q['index'] for q in replay if q['actual_pullup']})==20
    return dict(accepted_voltage_original=sum(x['settled'] for x in initial),original_flags=coarse,
        coarse_raw_excess_A=[g['raw']['stages'][1]['excess_A'] for g in groups],
        peak_V_change=[g['change']['maximum_V'] for g in groups],
        max_stage_power_change_W=max(abs(g['change'][f'stage{i}_peak_W']) for i in (1,2) for g in groups),
        replays=len(replay),R242_cases=len(pull),pullup_min_late_V=min(q['observed']['v_gate'] for q in pull),
        pullup_max_V=max(q['observed']['max_gate'] for q in pull),pullup_max_A=max(q['observed']['draw_gate'] for q in pull),
        matched=comparisons,time_points=sum(q['samples'] for q in comparisons),
        active_stages=sum(len(q['active']) for q in comparisons),timed_out=by['u4-resolution']['unscored'],
        scope='Use accepted raw time points for this 10 uA model comparison. Keep the different printed expression results unresolved. No claim between samples or outside the eight sets. Preserve the earlier two failures.')

def fault_matrix(block,bank):
    rows=block['rows']
    assert len(rows)==len({r['applied'] for r in rows})==20
    assert {(r['rail'],r['index']) for r in rows}==set(product((16.,27.),range(10)))
    result=[]
    for r in sorted(rows,key=lambda row:(row['index'],row['rail'])):
        m=r['measure']
        duration,pause,pulses,timer,fault=r['stimulus']
        assert abs(m['t_final']-.55)<1.e-7
        j=r['index']
        assert r['archived']!=r['applied']
        value=bank['corrected_direct_uF'][1] if r['rail']==16. else bank['corrected_direct_uF'][0]+.16
        assert isclose(r['direct_output_uF'],value)
        pre=11.4<=m['bus_before_V']<=12.6 and m['u4_before_V']>=13 and m['u5_before_V']>=8
        normal=pre and max(m['latched_before'],m['latchB_before'])<.01 and m['max_bus_V']<=12.6
        late=max(abs(m[k]) for k in ('bus_end','min_bus_late_V','max_bus_recovery_V'))
        recovered=m['min_bus_late_V']>11.4 and m['max_bus_recovery_V']<=12.6
        both=min(m['latchA'],m['latchB'])>.99
        upstream=m['first_fuse_end']<.01 and m['efpin_end']<.8
        q=dict(rail_V=r['rail'],index=j,fault=fault,pattern=[duration,pause,pulses],timer=timer,
               normal_start=normal,peak_last_V=late,A_enable_V=m['enable_end'],B_shutdown_V=m['efpin_end'],
               duration_any_latched_s=m['trip_duration_s'],latch_A=m['latchA'],latch_B=m['latchB'])
        if j in (4,9):
            q['decision']='wrong supply'
            assert not pre
        else:
            assert normal and m['short_bus_max_V']<.1
            if j==2:
                assert recovered and m['trip_duration_s']==0
                q['decision']='short pulse recovered'
            elif j==3:
                assert recovered and both and min(m['first_fuse_end'],m['enable_end'])>.99
                assert m['enable_end']>1.32 and m['efpin_end']>=2.
                q['decision']='both wires lost'
            else:
                assert late<.01
                if j in (0,5,7):
                    assert upstream and m['latchB']>.99 and m['min_B_vdd_after']>15 and m['upstream_inhibited_s']>.2
                    q['decision']='B removed supply'
                else:
                    assert m['latchA']>.99 and m['enable_end']<.4 and m['first_fuse_end']>.99
                    q['decision']='A disabled U4'
        result.append(q)
    used=[r['measure'] for r in rows if r['index'] not in (4,9)]
    ranges={k:[min(m[k] for m in used),max(m[k] for m in used)] for k in (
       'u4_before_V','u5_before_V','bus_before_V','max_before_feed_A','peak_before_safe_A',
       'peak_R242_A','short_bus_max_V','energy_J')}
    assert max(v['peak_last_V'] for v in result if v['decision'].startswith(('A ','B ')))<.01
    return dict(observations=result,counts=Counter(q['decision'] for q in result),pre_and_stress=ranges,
        scope='Read both actuator voltages and the late bus. A released channel without supply is not credited as a latched actuator. The cases with B on the downstream tap have no valid initial 12 V bus. Keep these negative controls out of the trip count.')


def main():
    d,files=read()
    banks=capacitance(d['power-packages'],d['pin-capacitance'])
    comparisons=numerical(d)
    controls=fault_matrix(d['u4-inhibit'],banks)
    files[Path(__file__).name]=sha(Path(__file__))
    result=dict(hardware_verified=False,release=False,hashes=files,bank=banks,current=comparisons,shutdown=controls,
        scope='Separate startup, surge and inhibit models. No board, purchase, fixture or power approval. Keep both shutdown paths independent, prove their continuity before arming and require a new enable after supply loss.')
    print(banks['corrected_direct_uF'],comparisons['time_points'],controls['counts'],controls['pre_and_stress'])
    (E/'u4-review.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':main()
