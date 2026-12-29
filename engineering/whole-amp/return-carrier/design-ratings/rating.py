"""Replay G reference load and explicitly perturb it with K analog current."""
from physical import ROOT,KROOT,read
import csv


def rating():
    trans=KROOT/'revision-g/transitions/evidence'
    mode=read(trans/'summary.json')
    with (trans/'cold.csv').open() as f:
        start=[q for q in csv.DictReader(f) if q['copies']=='2' and float(q['rise_ms'])>=1]
    src=read(KROOT/'revision-g/flow/evidence/sources.json')
    heat=read(KROOT/'revision-g/flow/evidence/heat.json')
    feed=read(ROOT/'revision-b-layout/carrier-feed/evidence/active-feed.json')
    base=read(ROOT/'revision-b/evidence/bridge-budget.json')['available_A']*1000
    budget=mode['budget_mA']
    assert abs(budget-base-39)<1e-9
    trials=feed['supply']['points']
    approved=[x for x in trials if x['after_J1102_ohm']==0.75 and x['drop_V']==0.25]
    assert len(approved)==2 and all(x['all_met'] for x in approved)
    for x in approved:
        assert abs(x['J1102_V']-x['J2_V']-budget*.00075)<1e-8
    cases=[x for x in mode['static'] if x['led']=='four' and not x['right_on'] and x['play_floor_met']]
    baseline=max(cases,key=lambda x:x['J2_mA'])
    assert abs(src['J2_A']*1000-baseline['J2_mA'])<1e-8
    assert abs(src['J2_A']*src['J2_V']-src['transfer_W']-heat['total_W'])<1e-8
    krows=[]
    for rail in ('low','high'):
        data=read(KROOT/('feedback-response/evidence/'+rail+'.json'))
        krows.extend(data['rows'])
    k_idle=max(x['bias']['VA_A']for x in krows)
    delta=max(0,k_idle-src['filter_A'])*1000
    play=baseline['J2_mA']+delta
    short=base+baseline['V3_short_increment_mA']+delta
    assert short<budget and play<budget
    assert len(start)==1280 and max(float(x['J2_aligned_mA']) for x in start)<budget
    cold=mode['cold']['dual']
    stopped=mode['active_leakage'][0]
    peak=cold['maxima']['J2_peak_mA']
    assert peak>budget and cold['fast_raw_edge']['J2_aligned_mA']>2*budget
    assert min(x['margin_at_0V4_mV'] for x in mode['control']['cases'])<0
    return dict(base_mA=base,budget_mA=budget,chosen_feed=approved,feed_cases=len(trials),
                passing_feed=sum(x['all_met'] for x in trials),stress=baseline,
                G_analog_mA=src['filter_A']*1000,K_idle_mA=k_idle*1000,
                additional_mA=delta,play_sensitivity_mA=play,V3_short_sensitivity_mA=short,
                remaining_mA=budget-short,hot_leakage_limit_uA=stopped['spare_uA'],
                stopped_reference=stopped,paired_1ms=len(start),cold_maxima=cold['maxima'],
                fast_mA=cold['fast_raw_edge']['J2_aligned_mA'],
                G_input_W=src['source_W'],G_transfer_W=src['transfer_W'],G_heat_W=heat['total_W'],
                G_copper_W=heat['copper_W'],G_U2_W=heat['power_W']['U2'],
                G_peak_C=max(q['peak_C']for q in heat['mode']['restricted']['layers']),
                G_leg_rms_A=src['leg_rms_A'],G_winding_rms_A=src['winding_rms_A'])
