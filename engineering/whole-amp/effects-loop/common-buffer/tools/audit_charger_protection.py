"""Audit the separate pin currents, mixer limits, and cold-rail controls."""
from pathlib import Path
import json

BASE=Path(__file__).resolve().parents[1]
AUX=BASE.parents[1]/'aux-supply'


def read(name, folder=BASE):
    return json.loads((folder/'results'/f'{name}.json').read_text())


def main():
    loss=read('charger-loss')
    assert len(loss['rows'])==90 and len(loss['refined'])==4
    get=lambda d:next(r for r in loss['rows'] if r['temp_C']==125 and r['setpoint_V']==2.075
                      and r['storage_scale']==1 and r['reverse_window_us']==d)
    assert get(0)['floor_after_loss_us']>1000 and get(1)['floor_after_loss_us']<.2
    blocker=read('passive-blocker')
    assert len(blocker['rows'])==72 and len(blocker['reverse_op'])==12
    assert next(r['reverse_A'] for r in blocker['reverse_op'] if r['temp_C']==25 and r['reverse_V']==15)>.00015
    reg=read('regulator-bank')['rows']
    assert len(reg)==128
    start=[r['measurements'] for r in reg if r['mode']=='startup']
    assert len(start)==32 and all(.02<r['ready']<.085 and r['endv']>2.04 for r in start)
    shorts=[r['measurements'] for r in reg if r['mode']!='startup']
    assert .16e-6<max(r['qreverse'] for r in shorts)<.18e-6
    assert max(r['outreverse'] for r in shorts)<.09 and max(r['feedreverse'] for r in shorts)>7
    upper=read('regulator-bias')['rows']
    assert len(upper)==81 and all(r['completed'] for r in upper)
    assert all(abs(r['gain_dB'])<=.5 and r['thd_pct']<=1 for r in upper if r['fixture']=='audio')
    assert max(r.get('event_peak_V',r.get('quiet_peak_V',0)) for r in upper)<.7
    mixer=read('integrated-charger')['rows']
    assert len(mixer)==48 and all(r['passed']==1 and r['residual_V']<=1 for r in mixer)
    assert max(abs(r['residual_V']-r['prior_ngspice_V']) for r in mixer if r['mode']=='control')<.004
    optical=read('optical-ready')
    assert sum(r['permit_play'] for r in optical['truth_table'])==1
    assert .11<optical['conditional_raw_A']<.115
    cold=read('cold-reservoir',AUX)
    assert len(cold['rows'])==1152 and len(cold['refined'])==18
    assert max(r['steady_drift_V'] for r in cold['early_examples'])>.8
    assert any(not r['passed'] and r['nominal_uF']==44000 for r in cold['refined'])
    power=read('rail-power-budget',AUX)
    large=[r for r in power['rows'] if r['nominal_uF']==44000]
    assert len(power['rows'])==1152 and len(large)==576 and all(r['passed'] for r in large)
    assert len(power['refined'])==9 and all(r['passed'] for r in power['refined'])
    assert 17.504 < min(r['negative_magnitude_V']['min'] for r in power['refined']) < 17.505
    assert all(any(not r['passed'] for r in power['rows'] if r['nominal_uF']==cap) for cap in (22000,30000,36000))
    islands=read('regulated-island')['rows']
    assert len(islands)==164 and all(r['completed'] for r in islands)
    audio=[r for r in islands if r['fixture']=='audio']
    assert len(audio)==56 and all(abs(r['gain_dB'])<=.5 for r in audio)
    assert sorted(r['target_Vpk'] for r in audio if r['thd_pct']>1)==[42.7,85,135]
    assert all(r['charger_pair_pF']==[20,20] for r in audio if r['thd_pct']>1)
    for r in islands:
        key={'finite':'mixer_residual_V','charged':'quiet_peak_V','burst':'event_peak_V'}.get(r['fixture'])
        if key:
            assert r[key]<=1
    assert sum(r.get('quiet_peak_V',0)>.7 for r in islands)==1
    assert sum(r.get('event_peak_V',0)>.7 for r in islands)==3
    led=read('ready-overvoltage')
    assert sum(r['led_enabled'] for r in led['settled_logic'])==1
    assert 2.97 < led['min_feed_for_recommended_on_V'] < 2.98
    assert led['max_fault_current_mA']<8 and led['max_fault_LED_power_mW']<14
    trials=read('bridge-pedestal')['rows']
    groups={(r['pedestal_top_kohm'],r['pedestal_arm_kohm']) for r in trials}
    assert len(trials)==24 and len(groups)==6 and all(r['completed'] for r in trials)
    assert all(max(r['thd_pct'] for r in trials if (r['pedestal_top_kohm'],r['pedestal_arm_kohm'])==g)>1 for g in groups)
    damper=read('winding-damper-loaded')['rows']
    assert len(damper)==164 and all(r['completed'] for r in damper)
    assert max(r.get('thd_pct',0) for r in damper)<.84 and max(abs(r.get('gain_dB',0)) for r in damper)<.47
    assert sum(r.get('mixer_residual_V',0)>1 for r in damper)==16
    assert sum(r.get('quiet_peak_V',0)>.7 for r in damper)==2 and sum(r.get('event_peak_V',0)>.7 for r in damper)==3
    rect=read('schottky-bridge',AUX)['rows']
    assert len(rect)==72 and max(d['reverse_V'] for r in rect for d in r['diodes'])<55
    assert max(r['positive_V']['max'] for r in rect)<27
    assert min(r['U4_min_V'] for r in rect)<13
    heat=read('cascade-heat',AUX)['rows']
    options=[o for r in heat for o in r['options']]
    assert len(heat)==36 and len(options)==1440
    adopted=[o for o in options if o['U4_ohm']==7.8 and o['U5_ohm']==20]
    assert len(adopted)==72 and all(o['passed'] for o in adopted)
    assert min(o['U4_min_V'] for o in adopted)>13.07 and min(o['U5_min_V'] for o in adopted)>8.27
    assert 99.72 < max(max(j.values()) for o in adopted for j in o['junctions_C'].values()) < 99.73
    terminal=read('terminal-capacitance-loaded')['rows']
    assert len(terminal)==164 and all(r['completed'] for r in terminal)
    assert sum(abs(r.get('gain_dB',0))>.5 for r in terminal)==3
    assert max(r.get('thd_pct',0) for r in terminal)<.91
    assert max(r.get('mixer_residual_V',0) for r in terminal)<1
    assert max(max(r.get('quiet_peak_V',0),r.get('event_peak_V',0)) for r in terminal)<.67
    loaded=read('regulated-mixer')['rows']
    assert len(loaded)==48 and all(r['passed'] for r in loaded)
    assert .993<max(r['residual_V'] for r in loaded if r['mode']=='depleted')<.994
    comparisons=[abs(r['residual_V']-x['mixer_residual_V']) for r in loaded if r['mode']=='control'
        for x in terminal if x['fixture']=='finite' and x['charger_pair_pF']==[20,20]
        and x['forced_temp_C']==r['temp_C'] and x['sign']==r['sign'] and x['phase_deg']==r['phase_deg']
        and abs(x['terminal_pF']-r['cap_pF'])<1e-7]
    assert len(comparisons)==8 and max(comparisons)<.002
    band=read('loaded-audio-band')['rows']
    assert len(band)==128 and sum(r['passed'] for r in band)==96
    swept=read('filter-balance')['rows']
    assert len(swept)==120 and not any(a['passed'] and b['passed'] for a,b in zip(swept[::2],swept[1::2]))
    precision=read('filter-balance-precision')['rows']
    assert len(precision)==48
    for entry,mid,fb in [(620,100,39249),(560,150,39100)]:
        choice=[r for r in precision if (r['entry_pF'],r['middle_pF'],r['local_pF'],r['feedback_ohm'],r['divider_arm_tolerance'])==(entry,mid,82,fb,.001)]
        assert len(choice)==2 and all(r['passed'] for r in choice)
    cooling=read('logic-heatsink',AUX)['rows']
    assert len(cooling)==1152 and all(r['passed'] for r in cooling)
    assert 97.48 < max(r['U4_C'] for r in cooling) < 97.50
    assert 94.68 < max(r['U5_C'] for r in cooling) < 94.69
    faults=read('filter-faults')['rows']
    assert len(faults)==60 and all(r['completed'] for r in faults)
    good=[r for r in faults if r['filter_components']==[560,150,82,39100]]
    assert len(good)==30 and all(abs(r.get('gain_dB',0))<=.5 and r.get('thd_pct',0)<=1 and
        r.get('mixer_residual_V',0)<=1 and r.get('quiet_peak_V',0)<=.7 and r.get('event_peak_V',0)<=.7 for r in good)
    assert sum(r.get('thd_pct',0)>1 for r in faults)==2
    receiver=read('receiver-tolerances')['rows']
    assert len(receiver)==2048
    assert len({(r['temp_C'],r['harness_pF'],r['contact_pF'],tuple(r['L']),tuple(r['C']),tuple(r['divider'])) for r in receiver})==2048
    assert -.496<min(r['low_dB'] for r in receiver)<-.495
    assert .4989<max(r['high_dB'] for r in receiver)<.4991
    short=read('receiver-regulator-fault')['rows']
    assert len(short)==48 and all(r['passed'] for r in short)
    for mode,peak in [('control',.985565),('full',.901656),('depleted',.985986)]:
        group=[r for r in short if r['mode']==mode]
        assert len(group)==16 and abs(max(r['residual_V'] for r in group)-peak)<.00001
    resistor=read('isolation-resistance')['rows']
    assert len(resistor)==48
    selected=[r for r in resistor if r['feedback_ohm']==39100]
    assert max(r['high_dB'] for r in selected if r['RISO_ohm']==2970)>.529
    assert min(r['low_dB'] for r in selected if r['RISO_ohm']==3030)<-.544
    trade=read('isolation-trade')
    assert len(trade['band'])==64 and sum(r['high_dB']>.5 for r in trade['band'])==4
    assert len(trade['switched'])==52 and sum(r.get('thd_pct',0)>1 for r in trade['switched'])==2
    shortlist=read('output-filter-shortlist')
    assert len(shortlist['band'])==256 and len(shortlist['switched'])==32
    assert all(r['completed'] for r in shortlist['switched'])
    heater=read('output-resistor-heat')['rows']
    assert len(heater)==54 and sum(r['case_budget_C']>=76 for r in heater)==9
    assert 3.25<max(r['bank_W'] for r in heater)<3.251
    for r in heater:
        assert abs(60+5*(r['PA_W']+.8)-r['case_budget_C'])<1e-8
    band=read('four-resistor-band')['rows']
    assert len(band)==4096 and sum(r['high_dB']>.5 or r['low_dB']<-.5 for r in band)==100
    max_row=max(band,key=lambda r:r['high_dB'])
    assert (max_row['harness_pF'],max_row['contact_pF'])==(500,30) and .5670<max_row['high_dB']<.5672
    short=read('four-resistor-faults')['rows']
    assert len(short)==64 and all(r['passed'] for r in short)
    assert .9904<max(r['residual_V'] for r in short)<.9905
    path=read('pa-tray-path')
    assert len(path['rows'])==32 and 4.797<path['max_case_to_air_at_60_K_W']<4.798
    bank=read('output-film-bank')
    assert bank['nominal_ohm']==16*137+4*133 and bank['guarded_steady_part_W']<.4
    assert .76<max(r['seconds_above_general_mode'] for r in bank['guarded_step'])<.761
    for name,count in [('crossed-filter-search',216),('drive-centering',288),('winding-centering',384)]:
        assert len(read(name)['rows'])==count
    windings=read('winding-event-check')['rows']
    assert len(windings)==72 and all(r['completed'] for r in windings)
    pair=[r for r in windings if r['windings']==['395','825']]
    assert len(pair)==24 and .7013<max(r.get('quiet_peak_V',0) for r in pair)<.7014
    witness=read('winding-witness-395-825')
    assert len(witness['band'])==768 and all(r['low_dB']>=-.5 and r['high_dB']<=.5 for r in witness['band'])
    assert len(witness['quiet'])==32 and .6962<max(r['quiet_peak_V'] for r in witness['quiet'])<.6963
    assert len(witness['pulses'])==16 and all(r['completed'] and r['mixer_residual_V']<=1 for r in witness['pulses'])
    assert max(x['peak_V'] for r in witness['pulses'] for x in r['coil_peaks'])<144
    audio=read('short-winding-audio')['rows']
    assert len(audio)==160 and all(r['completed'] and abs(r.get('gain_dB',0))<=.5 and
        r.get('thd_pct',0)<=1 and r.get('event_peak_V',0)<=.7 for r in audio)
    reg=read('short-winding-regulator')['rows']
    assert len(reg)==64 and all(r['passed'] for r in reg)
    energy=read('guarded-repeat-energy')['rows'][-1]
    assert .8727<energy['asymptotic_part_W']<.8728
    h=read('short-winding-heat')
    assert len(h['rows'])==54 and sum(r['case_budget_C']>76 for r in h['rows'])==6
    caps=read('mixer-cap-ratings')
    assert caps['combined_upper_pct']<1.3 and len(caps['parts'])==4
    assert all(c['finite_node_limit_V']<c['DC_rating_V'] for c in caps['parts'])
    harness=read('intermediate-harness')['rows']
    assert len(harness)==924 and sum(r['high_dB']>.5 for r in harness)==4
    feedback=read('foil-divider-stress')['rows']
    assert len(feedback)==18 and max(x['mean_W'] for r in feedback for x in r['parts'])<.088
    two_solvers=read('quiet-solver-agreement')['rows']
    assert len(two_solvers)==8 and sum(r['ltspice_V']>.7 for r in two_solvers)==3
    centered=read('centered-gain')
    for name,count in [('corners',4096),('interior',924),('peak',1984)]:
        assert len(centered[name])==count
        assert all(-.5<=r['low_dB']<=r['high_dB']<=.5 for r in centered[name])
    tones=read('centered-tones')['rows']
    assert len(tones)==96 and all(r['completed'] and abs(r['gain_dB'])<=.5 and r['thd_pct']<=1 for r in tones)
    assert .4974<max(r['gain_dB'] for r in tones)<.4975
    damping=read('quiet-damping')['rows']
    assert len(damping)==48 and max(r['ltspice_V'] for r in damping if r['added_bank_ohm']==.15)>.7
    assert max(r['ltspice_V'] for r in damping if r['added_bank_ohm']>=.18)<.672
    quiet=read('qualified-damping-quiet')['rows']
    assert len(quiet)==64 and .6742<max(r['ltspice_V'] for r in quiet)<.6743
    regulator=read('qualified-damping-regulator')['rows']
    assert len(regulator)==128 and all(r['passed'] and r['completed_s']>.003 and r['residual_V']<=1 for r in regulator)
    assert .9893<max(r['residual_V'] for r in regulator)<.9894
    pulse=read('damping-resistor-pulse')['rows']
    assert len(pulse)==18 and 15.14<max(r['bulk_group_peak_W'] for r in pulse)<15.15
    assert max(r['bulk_group_J'] for r in pulse)<.0074
    compact=read('compact-damper')
    assert len(compact['rows'])==32 and .6660<max(r['ltspice_V'] for r in compact['rows'])<.6661
    assert compact['worst_rectangle_J']<compact['calculator_short_pulse_J'] and .012<compact['crossover_s']
    playing=read('playing-banks')['rows']
    assert len(playing)==24 and all(r['completed'] and abs(r['gain_dB'])<=.5 and r['thd_pct']<=1 for r in playing)
    assert 2.0356<min(pair[0] for r in playing for pair in r['bank_envelopes_V'].values())<2.0357
    foil=read('foil-capacitance')['rows']
    assert len(foil)==128 and all(-.5<=r['low_dB']<=r['high_dB']<=.5 for r in foil)
    for label,field,reference in [('peak','high_dB',max(r['high_dB'] for r in centered['peak'])),
                                  ('low','low_dB',min(r['low_dB'] for r in centered['corners']))]:
        subset=[r for r in foil if r['reference']==label]
        assert len({tuple(r['body_pF']) for r in subset})==64
        control=next(r for r in subset if not any(r['body_pF']))
        assert abs(control[field]-reference)<2e-6
    combined=read('compact-regulator')['rows']
    assert len(combined)==32 and all(r['passed'] and r['completed_s']>.003 for r in combined)
    assert .9884<max(r['residual_V'] for r in combined)<.9885
    counts=read('cutoff-delay-budget')
    for count in range(2,7):
        faults=[r for r in counts['faults'] if r['count']==count]
        starts=[r for r in counts['starts'] if r['count']==count]
        assert len(faults)==4 and len(starts)==3
        assert not (all(r['below_limit'] for r in faults) and all(r['meets_CB007_timeouts'] for r in starts))
    revised=read('tight-cutoff')
    assert len(revised['threshold_corners_V'])==32 and min(revised['trip_range_V'])>320
    assert len(revised['rows'])==16 and 349.246<max(r['spice_peak_V'] for r in revised['rows'])<349.248
    assert all(abs(r['spice_peak_V']-r['analytic_peak_V'])<.0006 for r in revised['rows'])
    assert all(r['meets_CB007_timeouts'] for r in revised['starts'])
    assert 3.935<max(r['reached_300V_s'] for r in revised['starts'])<3.936
    assert 12.695<revised['guarded_output']['stored_J']<12.696
    starts=read('precharge-stress')
    for ohms,misses in ((8200,70),(6800,0)):
        rows=[r for r in starts['interior'] if r['precharge_ohm']==ohms]
        assert len(rows)==101 and sum(r['time_300_s']>4 for r in rows)==misses
    faults=read('precharge-faults')['rows']
    assert len(faults)==25 and max(abs(r['t300']-r['reference_s']) for r in faults if 't300' in r)<.00004
    state=read('precharge-interlock')
    assert state['sequence']['normal']['play']==[False,False,True]
    assert not any(state['sequence']['welded']['play']) and not any(state['sequence']['stuck_open']['play'])
    for key,rows in [('precharge-comparator','rows'),('qualified-monitor','transitions')]:
        nominal=read(key)[rows]
        assert len(nominal)==8 and all(min(r['normal'],r['normal_again'],r['closed'])>4 and
              max(r['open'],r['open_again'],r['veto'])<.2 for r in nominal)
    cold=read('cold-monitor-inputs')
    assert len(cold['pin_faults'])==19 and max(r['max_V'] for r in cold['pin_faults'])<5.41
    assert cold['max_start_s']<3.904 and cold['worst_reference_backfeed_V']<.253
    pulses=read('qualified-monitor')['common_mode']
    assert len(pulses)==48 and sum(r['wrong_s']>1e-8 for r in pulses)==16
    conditioned=read('bypass-filter')
    assert len(conditioned['steady'])==48 and all(
        r['filtered_min_V']>3.33 if r['actual_drop_V']<8 else r['filtered_max_V']<1.51 for r in conditioned['steady'])
    assert len(conditioned['changes'])==8 and all(0<r['open_s']<148e-6 and 0<r['close_s']<209e-6 for r in conditioned['changes'])
    regulated=read('monitored-regulator')
    assert len(regulated['loops'])==27 and all(r['dc_gain_dB']>0 and len(r['crossings'])==1 and
        r['crossings'][0]['margin_deg']>=45 for r in regulated['loops'])
    assert len(regulated['steps'])==32 and all(305<=r['minimum_V']<=r['maximum_V']<=320 and
        r['stop_s']>=1.5 and r['pass_peak_W']<3.04 for r in regulated['steps'])
    window=read('raw-window')['rows']
    assert len(window)==45 and all(r['guaranteed_veto'] for r in window if r['raw_V']==550)
    assert all(r['guaranteed_valid'] for r in window if r['fault']=='intact' and 340<=r['raw_V']<=450)
    assert sum(r['old_upper_only_can_enable'] for r in window if r['raw_V']==550)==2
    parts=read('raw-divider-parts')
    assert parts['designs'][0]['stress'][-1]['max_W']>.29
    assert parts['designs'][1]['stress'][-1]['max_W']<.108
    refs=read('raw-reference-faults')
    assert len(refs['faults'])==52 and all(r['guaranteed_upper_veto'] for r in refs['faults'] if r['raw_V']>=475)
    assert all(.000065<r['available_min_A']<=r['available_max_A']<.001 for r in refs['normal'])
    assert all(r['guaranteed_veto'] for r in refs['window']['rows'] if r['raw_V']==550)
    decay=read('rearm-discharge')['rows']
    assert len(decay)==25 and sum(r['analytic_s'] is None for r in decay)==4
    assert all((r['simulated_s'] is None if r['analytic_s'] is None else
        abs(r['simulated_s']-r['analytic_s'])<.000063) for r in decay)
    loaded=read('raw-monitor-load',AUX)['rows']
    assert len(loaded)==36 and all(r['positive']['min']>=16 and r['positive']['max']<=27 and
        r['negative']['min']>=17.5 and r['negative']['max']<=30 and r['winding_rms_A']<=1.67 for r in loaded)
    assert sum(v['U4_min_V']<13 for r in loaded for v in r['thermal'])==4
    headroom=read('monitor-u4-margin',AUX)['rows']
    assert len(headroom)==288 and all(r['U4_min_V']>=13 and r['U5_min_V']>=8 and
        max(r['junction_C'].values())<100 for r in headroom)
    raw=read('raw-surge-sensor')
    assert len(raw['pins'])==96 and max(r['highest'] for r in raw['pins'])>26 and min(r['lowest'] for r in raw['pins'])<-23
    assert len(raw['timing'])==64 and all(0<r['since_edge_s']<.00011 for r in raw['timing'])
    assert len(raw['normal'])==32 and all(r['minimum']>.7*r['logic_V'] for r in raw['normal'])
    pin=read('pin-surge-detector')['rows']
    assert len(pin)==96 and all(329.9<r['PA_at_detect_V']<330 and r['output_at_331_V']<.3*r['logic_V'] for r in pin)
    old=read('interruption-charge')['rows']
    assert len(old)==96 and sum(r['peak']>=350 for r in old)==2
    revised=read('feed-interruption-margin')
    assert len(revised['interruption'])==96 and all(abs(r['peak']-r['analytic_V'])<.001 and r['peak']<349 for r in revised['interruption'])
    assert len(revised['starts'])==101 and all(r['time_60_s']<1 and r['time_300_s']<4 for r in revised['starts'])
    assert len(revised['loops'])==54 and all(len(r['crossings'])==1 and r['crossings'][0]['margin_deg']>45 for r in revised['loops'])
    assert len(revised['steps'])==32 and all(305<r['minimum_V']<r['maximum_V']<320 for r in revised['steps'])
    filtered=read('raw-filter-faults')
    candidate=[r for r in filtered['pins'] if r['tap_pF']>2000]
    assert len(candidate)==176 and all(-.3<r['lowest']<=r['highest']<5.5 for r in candidate)
    assert len(filtered['normal'])==32 and all(r['minimum']>.7*r['logic_V'] for r in filtered['normal'])
    assert len(filtered['timing'])==64 and max(r['since_edge_s'] for r in filtered['timing'])<.000125
    assert len(filtered['interruption'])==4 and max(r['peak'] for r in filtered['interruption'])<340
    returns=read('raw-return-fault')['rows']
    assert len(returns)==48 and all((r['highest']>5.5 if r['routing']=='two paired returns' else
        -.3<r['lowest'] and 2.54<r['surged']<=r['highest']<5.5) for r in returns)
    controls=read('cutoff-capture-controls')['rows']
    assert len(controls)==4 and all(r['origin']=='simulation' and r['metrics']['sampled_peak_below_350V'] for r in controls)
    assert [r['metrics']['interruption_within_10ms'] for r in controls]==[True,True,False,False]
    cases=read('cutoff-source-controls')['rows']
    assert len(cases)==6 and all(r['origin']=='simulation' for r in cases)
    m=[r['metrics'] for r in cases]
    assert [r['interruption_within_10ms'] for r in m]==[True,None,False,None,True,False]
    assert all(abs(m[i]['elapsed_upper_s']-.00200135)<2e-8 for i in (0,1,3,4))
    assert m[2]['confirmed_forward_after_off_s'] and m[2]['measured_peak_PA_V']>353
    assert m[3]['settled_open_by_s'] and m[3]['measured_peak_PA_V']<334
    assert m[5]['elapsed_lower_s']>.0129
    contacts=read('cutoff-contact-faults')
    assert len(contacts['rows'])==16
    for r in contacts['rows']:
        assert (r['crossed_350_s'] is not None)==r['main_welded']
        assert (r['feed_at_10ms_A']>.01)==r['main_welded']
        assert abs(r['end_V']-r['analytic_end_V'])<.002
    room=contacts['low_voltage_fixture']
    assert room['main_open_ceiling_A']<room['precharge_only_A'][0]<room['precharge_only_A'][1]<room['both_on_A'][0]
    split=read('split-regulator-sinks',AUX)
    assert split['input_observations']==288 and len(split['rows'])==64
    assert max(r['prior_70C_restricted_U4_C'] for r in split['rows'])>107.9
    for part in ('U4','U7'):
        assert max(r['temperatures_C']['70C_3_5_0.5'][part] for r in split['rows'])>100
    assert max(max(r['temperatures_C']['70C_2.5_4.5_0.5'].values()) for r in split['rows'])<98.84
    limits=read('u4-current-limit',AUX)['rows']
    assert len({(r['case'],r['ambient_setting_C'],r['cap_uF'],r['pin1_ohm']) for r in limits})==48
    assert len(limits)==48 and all(r['status']=='finished' for r in limits)
    for r in limits:
        if r['pin1_ohm']=='lifted':
            assert r['run_V']<.4 and r['final_V']<.3
        else:
            assert 11.98<r['restored_min_V']<12.02 and r['short_peak_A']>r['reg_peak_A']
        if r['pin1_ohm']==1800:
            assert .453<r['fault_out_A']<.454 and .011<r['fault_energy_J']<.022
    assert max(r['fault_out_A'] for r in limits if r['pin1_ohm']=='ground')>2.39
    thermal=read('u4-thermal-trip',AUX)
    assert len(thermal['thresholds'])==32
    assert all(101<r['crossing_C']<123.37 and 62<r['load_uA']<64 for r in thermal['thresholds'])
    assert next(r for r in thermal['thermal'] if r['source']=='high')['without_transfer_C']>132
    assert len({(r['source'],r['ambient_C'],r['control'],r['cap_uF']) for r in thermal['shutdown']})==36
    for r in thermal['shutdown']:
        if r['control']!='never':
            assert .350<r['enable_v']<.353 and 0<r['hold_w']<.00062
        if r['control']=='hold':
            assert 0<r['end_w']<.000007
        else:
            assert .453<r['end_out_a']<.454 and r['end_w']>5.67
    veto=read('u4-cutoff-veto',AUX)['rows']
    assert len({(r['case'],r['ambient_C'],r['output_uF'],r['driver_input_nF_each'],r['loss'],r['path']) for r in veto})==100
    for r in veto:
        assert .0108<r['initial_a']<.01204 and r['held_raw']>16
        assert .002<r['fast_fall']<r['dc_fall'] and r['added_raw_a']<.0057
        if r['path']=='shorted switch' or r['loss']=='recover':
            assert r['end_a']>.01
        else:
            assert 0<r['off_time']-r['rail_fall']<(.000926 if r['driver_input_nF_each']==100 else .00862)
            assert max(r['end_a'],r['bypass_end_a'])<10e-6
    replay=read('veto-supply-load',AUX)['rows']
    assert len(replay)==36 and len({r['deck'] for r in replay})==32
    assert all(r['positive_V']['min']>=16 and r['negative_V']['min']>=17.5 and
               r['winding_rms_A']<1.67 and r['kcl_error_A']<1e-5 for r in replay)
    for record in replay:
        assert {r['tolerance'] for r in record['rows']}=={.05,.08}
        for r in record['rows']:
            assert r['U4_input_min_V']>=13 and r['U5_input_min_V']>=8 and max(r['junction_C'].values())<100
    rearm=read('u4-rearm',AUX)
    assert len({(r['source'],r['held_logic_V'],r['clearing'],r['arm']) for r in rearm['rows']})==48
    for r in rearm['rows']:
        masked=r['clearing']=='both masked'
        assert r['before_q']==1 and .011<r['before_i']<.012
        assert r['rail_return']>11.98 and r['recovered_bus']>15.6
        assert r['after_recovery_q']==int(masked) and (r['after_recovery_i']>.01)==masked
        armed=r['arm']=='fresh edge' or (masked and r['arm']=='held clock')
        assert r['final_hv_q']==r['final_run_q']==int(armed)
        assert (r['final_i']>.01)==(r['final_bypass']>.01)==armed
        if not masked:
            assert .002<r['clear_s']<r['q_fall_s']<.002130
    assert len(rearm['clock_controls'])==4 and all(r['initial']==1 and r['cleared']==0 and
        r['on_return']==int(r['routing']=='gate clock') for r in rearm['clock_controls'])
    assert len(rearm['divider_controls'])==4 and all(10.60<r['rail_threshold_V']<10.97 and
        13.50<r['bus_threshold_V']<14 and r['before_i']>.01 and r['final_i']==0 and
        r['after_recovery_q']==0 for r in rearm['divider_controls'])
    supply=read('rearm-supply-load',AUX)
    assert supply['extra_regulated_5V_A']==.0015 and len(supply['rows'])==36
    assert all(r['winding_rms_A']<1.67 and r['positive_V']['min']>=16 and r['negative_V']['min']>=17.5 and
        all(c['U4_input_min_V']>13.06 and c['U5_input_min_V']>8.06 and max(c['junction_C'].values())<100
            for c in r['rows']) for r in supply['rows'])
    joints=read('regulator-joints',AUX)
    temps=joints['max_junction_C']
    assert joints['observations']==72 and joints['distinct_decks']==32
    assert max(temps['joint_and_sinks'].values())<97<temps['pads_only']['U7']
    assert temps['primary_reverts']['U4']>97 and temps['secondary_reverts']['U7']>97
    for device in temps['baseline']:
        maximum=max(c['junction_C'][device] for r in supply['rows'] for c in r['rows'])
        assert abs(temps['baseline'][device]-maximum)<1e-8
    reset=read('held-logic-reset',AUX)
    assert len(reset['rows'])==18 and len(reset['timing_controls'])==4
    for r in reset['rows']:
        clear_expected=r['fault'] in ('discharge','rail off') and r['sense']=='divider'
        assert r['cold_q']==0 and r['armed']==1 and r['cold_clr_v']<.2
        assert r['cleared_on_return']==int(not clear_expected)
        assert r['end_hv']==r['end_run']==int(not clear_expected or r['clock']=='fresh')
    for c in reset['timing_controls']:
        if c['ambient_C']==70:
            assert c['reset_before_V']>3 and c['delay_s'] is None
        else:
            lo,hi=(.012,.028) if c['CT_pF']==0 else (.00075,.00175)
            assert lo<c['delay_s']<hi and c['reset_before_V']<.2
    reset_supply=read('reset-supply-load',AUX)
    assert abs(reset_supply['extra_regulated_5V_A']-.0016)<1e-10
    assert len(reset_supply['rows'])==36 and all(r['winding_rms_A']<1.67 and
        r['kcl_error_A']<1e-5 and len(r['rows'])==2 and all(
        s['U4_input_min_V']>=13 and s['U5_input_min_V']>=8 and max(s['CB115_target_junction_C'].values())<97
        for s in r['rows']) for r in reset_supply['rows'])
    feed=read('held-driver-feed',AUX)
    assert len(feed['rows'])==56 and len(feed['late_commands'])==16
    assert .0113<feed['lm317l_control']['settled']<.0115
    for r in feed['rows']:
        if r['fault']=='weld':
            assert r['valley']>.011
        elif r['fault']=='sense open':
            assert r['final_bus']<.1
        elif r['loss']=='startup':
            assert r['below_two']<10e-6 and r['end']>.011
        else:
            assert r['valley']<10e-6 and r['end']>.011 and .002<r['last_led']<.00316
    assert all(r['late_peak']>.011 and 1e-6<r['late_charge']<5.4e-6 for r in feed['late_commands'])
    print('Verified charger-short currents, optical logic, cold-rail failures and both mixer solvers.')


if __name__=='__main__':
    main()
