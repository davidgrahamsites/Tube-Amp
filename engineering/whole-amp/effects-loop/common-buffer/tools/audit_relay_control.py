"""Check relay interlocks, auxiliary power and their retained fault controls."""
import csv
from hashlib import sha256
import json


def check_relay_control(results):
    def read(name):
        return json.loads((results/(name+'.json')).read_text())

    veto=read('u4-cutoff-veto')['rows']
    assert len({(r['case'],r['ambient_C'],r['output_uF'],r['driver_input_nF_each'],r['loss'],r['path']) for r in veto})==100
    for r in veto:
        assert .0108<r['initial_a']<.01204 and r['held_raw']>16
        assert .002<r['fast_fall']<r['dc_fall'] and r['added_raw_a']<.0057
        if r['path']=='shorted switch' or r['loss']=='recover':
            assert r['end_a']>.01
        else:
            assert 0<r['off_time']-r['rail_fall']<(.000926 if r['driver_input_nF_each']==100 else .00862)
            assert max(r['end_a'],r['bypass_end_a'])<10e-6
    replay=read('veto-supply-load')['rows']
    assert len(replay)==36 and len({r['deck'] for r in replay})==32
    assert all(r['positive_V']['min']>=16 and r['negative_V']['min']>=17.5 and
               r['winding_rms_A']<1.67 and r['kcl_error_A']<1e-5 for r in replay)
    for record in replay:
        assert {r['tolerance'] for r in record['rows']}=={.05,.08}
        for r in record['rows']:
            assert r['U4_input_min_V']>=13 and r['U5_input_min_V']>=8 and max(r['junction_C'].values())<100
    rearm=read('u4-rearm')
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
    supply=read('rearm-supply-load')
    assert supply['extra_regulated_5V_A']==.0015 and len(supply['rows'])==36
    assert all(r['winding_rms_A']<1.67 and r['positive_V']['min']>=16 and r['negative_V']['min']>=17.5 and
        all(c['U4_input_min_V']>13.06 and c['U5_input_min_V']>8.06 and max(c['junction_C'].values())<100
            for c in r['rows']) for r in supply['rows'])
    joints=read('regulator-joints')
    temps=joints['max_junction_C']
    assert joints['observations']==72 and joints['distinct_decks']==32
    assert max(temps['joint_and_sinks'].values())<97<temps['pads_only']['U7']
    assert temps['primary_reverts']['U4']>97 and temps['secondary_reverts']['U7']>97
    for device in temps['baseline']:
        maximum=max(c['junction_C'][device] for r in supply['rows'] for c in r['rows'])
        assert abs(temps['baseline'][device]-maximum)<1e-8
    reset=read('held-logic-reset')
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
    reset_supply=read('reset-supply-load')
    assert abs(reset_supply['extra_regulated_5V_A']-.0016)<1e-10
    assert len(reset_supply['rows'])==36 and all(r['winding_rms_A']<1.67 and
        r['kcl_error_A']<1e-5 and len(r['rows'])==2 and all(
        s['U4_input_min_V']>=13 and s['U5_input_min_V']>=8 and max(s['CB115_target_junction_C'].values())<97
        for s in r['rows']) for r in reset_supply['rows'])
    feed=read('held-driver-feed')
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
    base_clamp=read('relay-base-clamp')
    assert len(base_clamp['reference_controls'])==2 and all(
        .00102<r['release']<.00104 and .00201<r['sink']<.00203 for r in base_clamp['reference_controls'])
    clamp=base_clamp['rows']
    assert len(clamp)==110 and all('unresolved' not in r for r in clamp)
    late=[r for r in clamp if r['stimulus'] in ('0','0.01','0.1','3') and r['base_uF'] and not r['fault']]
    assert len(late)==32 and max(r['whole_fault'] for r in late)<10e-6
    assert max(r.get('starting_led',0) for r in clamp)>.0076
    assert all(r['off']>.010 for r in clamp if r['fault'])
    assert all(0.002<r['last_led']<.002035 for r in clamp if r['stimulus']=='on before loss')
    load=[r for trial in read('clamp-supply-load')['rows'] for r in trial['rows']]
    assert len(load)==72 and min(r['U5_input_min_V'] for r in load)<8
    assert max(r['U5_18ohm']['junction_C']['U7'] for r in load)>97
    assert min(r['U4_input_min_V'] for r in load)>13
    assert all(r['U5_19p1ohm']['input_min_V']>8 and max(r['U5_19p1ohm']['junction_C'].values())<97 for r in load)

    permit=read('relay-emitter-permit')['rows']
    assert len(permit)==354 and all('unresolved' not in r for r in permit)
    collector=[r for r in permit if r['location']=='collector']
    edge=[r for r in collector if not r['fault'] and r['stimulus']=='clear late']
    assert len(edge)==24 and max(r['whole_fault'] for r in edge if r['shunt_nF'])<2e-9
    assert max(r['whole_fault'] for r in edge if not r['shunt_nF'])>.0032
    assert min(r['gate_low'] for r in collector if r['fault']=='series welded')<-24
    assert all(r['starting_led']<10e-6 for r in permit if not r['fault'] and 'starting_led' in r)
    assert all(.0109<r['off']<.0111 for r in permit if r['stimulus']=='fresh command')
    assert max(r['last_led'] for r in collector if r['shunt_nF'] and r['stimulus']=='on before loss')<.00202655

    discharge=read('driver-reservoir-discharge')['rows']
    assert len(discharge)==192 and all('unresolved' not in r for r in discharge)
    passive=[r for r in discharge if r['discharge']=='passive' and not r['fault']]
    assert len(passive)==60 and max(r.get('starting_led',0) for r in passive)<10e-6
    assert max(r['short_peak'] for r in passive if r['event']=='short at 3')<10e-6
    assert max(r['short_charge'] for r in passive if r['event']=='short at 1')>0.97e-6
    assert max(r['feed_r_loss'] for r in discharge if r['discharge']=='active' and r['fault']=='feed welded')>1
    load=[s for v in read('reservoir-bleed-supply')['rows'] for s in v['rows']]
    assert len(load)==72 and min(s['U4_input_min_V'] for s in load)<13
    assert max(s['U4_7p2_U5_19p1']['junction_C']['U4'] for s in load)>97
    assert all(s['U4_7p4_U5_19p1']['U4_input_min_V']>13 and s['U4_7p4_U5_19p1']['U5_input_min_V']>8
               and max(s['U4_7p4_U5_19p1']['junction_C'].values())<97 for s in load)

    check_pulse_file(results, 'driver-reservoir-discharge', 'relay-pulse-reference', passive)
    dual=read('dual-relay-load')
    assert len(dual['rows'])==66 and len(dual['two_commands'])==20 and len(dual['dc_controls'])==8
    assert all(r['led1']>.01 and r['led2']>.01 for r in dual['dc_controls'])
    assert all(min(r['head1'],r['head2'])>5 for r in dual['dc_controls'] if r['feed_ohm']==330)
    assert all((r['min_headroom_V']>=5)==(r['feed_ohm']==330) for r in dual['bounds'])
    for b in (r for r in dual['bounds'] if r['feed_ohm']==330):
        assert b['minimum_LED_A']>.010 and 2*b['max_programmed_A']<.025
        assert .25<b['hard_input_short_feed_W']<3
    for r in dual['two_commands']:
        if r['event']=='fresh command':
            assert min(r['off'],r['second_final'])>.010
        else:
            assert max(r['off'],r['second_final'])<10e-6
    selected=[r for r in dual['rows'] if not r['fault']]
    assert max(r['short_peak'] for r in selected if r['event']=='short at 3')<10e-6
    check_pulse_file(results, 'dual-relay-load', 'relay-pulse-reference-330',selected)


def check_pulse_file(results, source, stem, passive):
    # Audit the distributed CSV itself so the reference stays reproducible
    # after numeric formatting and file transfer.
    pulse_file=results/(stem+'.csv')
    pulse_receipt=json.loads((results/(stem+'.json')).read_text())
    assert sha256(pulse_file.read_bytes()).hexdigest()==pulse_receipt['csv_sha256']
    assert sha256((results/(source+'.json')).read_bytes()).hexdigest()==pulse_receipt['source_sha256']
    profiles={}
    with pulse_file.open(newline='') as stream:
        for point in csv.DictReader(stream):
            key=tuple(float(point[k]) for k in ('raw_V','temperature_C','short_delay_ms'))
            profiles.setdefault(key,[]).append((float(point['time_from_rail_loss_s']),float(point['simulated_LED_A'])))
    refs={(r['raw_V'],r['temperature_C'],float(r['event'].split()[-1])):r
          for r in passive if r['event'].startswith('short at ')}
    assert profiles.keys()==refs.keys() and len(profiles)==16
    for key,points in profiles.items():
        assert points[0][0]==-25e-6 and points[-1][0]==.0042
        assert all(a[0]<b[0] for a,b in zip(points,points[1:]))
        pulse=[p for p in points if p[0]>=key[-1]/1000]
        assert pulse[0][0]==key[-1]/1000
        integral=sum((b[0]-a[0])*(a[1]+b[1])/2 for a,b in zip(pulse,pulse[1:]))
        assert abs(integral-refs[key]['short_charge'])<2.1e-9
        assert abs(max(i for t,i in pulse)-refs[key]['short_peak'])<1e-6
