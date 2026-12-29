"""Voltage, timing and power bounds for a separate, normally high fast permission."""
from itertools import product
from math import log
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent
WHOLE = ROOT.parents[3]
SIM = WHOLE/'simulation'
TOOLS = WHOLE/'tools'
READ = lambda file: json.loads(file.read_text())
PERMIT = READ(SIM/'preamp-run-permit.json')
OLD = READ(SIM/'preamp-cut-driver.json')
CLEAR = READ(SIM/'preamp-mains-clear.json')
ETA = .0025          # complete installed limit per ratio resistor
VMIN, VMAX = 3.3*.98,3.3*1.02
OD = .020
OFFSET = .010        # 4 mV offset, 2 mV common mode and supply, 4 mV hysteresis allowance
C = 100e-12          # total input capacitance, including the divider and trace
SENSE_LEAK = 25e-9
REF_LEAK = 100e-9    # summed comparator inputs plus board leakage
LIMIT_US = 10.
# name, top resistance, lowest healthy input, highest starting input, old lower threshold
PORTS = (
    ('raw',162000.,23.08,26.40,PERMIT['raw24_fall_V'][0]),
    ('logic',14700.,VMIN,VMAX,PERMIT['logic_fall_V'][0]),
    ('ref',8660.,2.5*.998,2.5*1.002,PERMIT['reference_presence_fall_V'][0]),
    ('control',26700.,4.75,5.25,4.65*.98))
SIGNS = (-1,1)


def reference():
    rows = []
    for a,b,c,d in product(SIGNS,repeat=4):
        top,bot = 4990*(1+a*ETA),4990*(1+b*ETA)
        v = (2.5*(1+c*.002)/top - d*REF_LEAK)/(1/top+1/bot)
        rows.append(v)
    return rows


def stages():
    # Use both 2.7 and 5 V comparator timing tables as an envelope at 3.3 V.
    # The data sheets specify delay to the switching point. Add a full capacitive
    # swing at the test sink current. Do not assume the reported typical slew.
    sink = 5e-6
    tail = lambda pf,ma: pf*1e-12*VMAX/(ma*.001-sink)*1e6
    cmp = .055 + tail(15,4)
    schmitt = .0065 + tail(50,16)
    gate = .0041 + tail(50,12)
    # Two AND stages before the Schmitt receiver. Use the spare CB-357 gate
    # to add the received permission to the old clear at the latch pin.
    chain = cmp+2*schmitt+3*gate
    low = .70
    high = 2.74
    assert max(.325,.4,.55)<low and VMIN-.35>high
    pd = 39000*1.01
    float_v = pd*(10e-6+sink)
    assert float_v<low and VMAX/(39000*.99)+sink < 100e-6
    open_us = pd*50e-12*log((VMAX-float_v)/(low-float_v))*1e6
    cmp_open_us = open_us*15/50 + 2*schmitt + 3*gate
    assert cmp_open_us < open_us
    return dict(comparator_lead_open_us=cmp_open_us,comparator_us=cmp,schmitt_us=schmitt,and_us=gate,active_us=chain,
                released_node_final_V=float_v,open_to_input_us=open_us,
                open_to_permit_us=open_us+schmitt+gate,driven_low_V=.55,low_test_V=low,
                comparator_high_min_V=VMIN-.35,high_test_V=high)


def runs(row,ref,chain):
    name,rt,vmin,vmax,old = row
    level = old*.95
    for a,b,d,e,mid in product(SIGNS,SIGNS,SIGNS,SIGNS,ref):
        top,bot = rt*(1+a*ETA),10000*(1+b*ETA)
        g = bot/(top+bot)
        r = top*g
        loss = e*SENSE_LEAK
        vt = mid + d*OFFSET
        # Positive loss draws current away from the sense node.
        static = (vt+loss*r)/g
        ready = (vt-OD+loss*r)/g
        healthy = (vt+OD+loss*r)/g
        assert level < ready < static < healthy < vmin, (name,level,ready,healthy,vmin)
        t = r*C*1e6
        driven = t*log((vmax-level)/(ready-level))
        zero = t*log(vmax/ready)
        opened = bot*C*1e6*log((vmax*g-loss*r+loss*bot)/(vt-OD+loss*bot))
        yield dict(static_V=static,full_OD_V=ready,healthy_V=healthy,top_ohm=top,bottom_ohm=bot,
                   input_leak_A=loss,threshold_V=vt,initial_V=vmax,step_V=level,tau_us=t,
                   driven_OD_us=driven,zero_OD_us=zero,open_lead_OD_us=opened,
                   permit_us=driven+chain,linear_slope_to_meet_90_V_per_ms=1000*OD/g/(90-chain-t),
                   linear_1V_per_ms_us=1000*OD/g+t+chain)


def channels():
    refs = reference()
    logic = stages()
    results = []
    for row in PORTS:
        cases = list(runs(row,refs,logic['active_us']))
        worst = max(cases,key=lambda x:x['permit_us'])
        upper = lambda k:max(x[k] for x in cases)
        lower = lambda k:min(x[k] for x in cases)
        results.append(dict(name=row[0],top_ohm=row[1],healthy_input_V=row[2],corners=len(cases),
            static_V=[lower('static_V'),upper('static_V')],guaranteed_overdrive_V=lower('full_OD_V'),
            healthy_max_required_V=upper('healthy_V'),qualifying_V=worst['step_V'],max_tau_us=upper('tau_us'),
            max_permit_us=worst['permit_us'],max_zero_us=upper('zero_OD_us')+logic['active_us'],
            open_lead_us=upper('open_lead_OD_us')+logic['active_us'],
            linear_1V_per_ms_us=upper('linear_1V_per_ms_us'),
            min_slope_V_per_ms=upper('linear_slope_to_meet_90_V_per_ms'),witness=worst))
    # Reject a lost or shorted half-reference. This coarse guard is not an accuracy test.
    low,high=[],[]
    for v,a,b,d,e in product((VMIN,VMAX),SIGNS,SIGNS,SIGNS,SIGNS):
        for rt,values in ((20000,low),(13300,high)):
            top,bot = rt*(1+a*ETA),10000*(1+b*ETA)
            values.append((v/top+d*SENSE_LEAK)/(1/top+1/bot)+e*OFFSET)
    assert max(low)+OD < min(refs) < max(refs) < min(high)-OD
    history = [r['sense_assertion_trial_s'] for r in PERMIT['rows']]
    assert sorted(set(history))==[.00002,.0001] and len(history)==64
    assert abs(CLEAR['five_volt_off_trial_s']-CLEAR['local_off_trial_s']-1e-4)<1e-14
    worst_on = max(d[k] for d in results for k in ('max_permit_us','max_zero_us','open_lead_us'))
    assert worst_on < logic['open_to_permit_us'] < LIMIT_US
    return dict(rows=results,reference_V=[min(refs),max(refs)],midpoint_guard_low_V=[min(low),max(low)],
                midpoint_guard_high_V=[min(high),max(high)],logic=logic,max_active_us=worst_on,
                max_open_output_us=logic['open_to_permit_us'],integration_us=LIMIT_US)


def power():
    # Reserve one 500 µA off-rail input increment for each logic input.
    # Six comparator outputs plus the A/B gate outputs and FAST_OK have pull-downs.
    loads = dict(comparators=6*.065,reference=.095,reference_divider=2.505/(9.98*(1-ETA)),
        midpoint_guards=sum(VMAX/((r+10)*(1-ETA)) for r in (20,13.3)), schmitt=7*.010,
        and_package=.040,logic_increment=19*.500,pulldowns=9*VMAX/(39*.99),
        leakage=19*.005,regulator=.015)
    budget = 15.
    hold = .95*PERMIT['raw24_fall_V'][0]-.8-5
    separate_hold_ms = 4.7*hold/budget
    input_loads = {name:vmax/((rt+10000)*(1-ETA))*1000 for name,rt,_,vmax,_ in PORTS}
    # Duplicate the receiver, gate increments and pin loads in this check to
    # avoid counting their current against the wrong reservoir.
    receiver = .01 + 4*.505 + .04 + VMAX/(47*.99)
    old_hold_ms = 4.7*hold/(1000*OLD['allocated_added_24V_A']+input_loads['logic']+input_loads['ref']+receiver)
    assert sum(loads.values()) < budget and min(old_hold_ms,separate_hold_ms) > .150
    return dict(current_components_mA=loads,estimated_guard_mA=sum(loads.values()),
                trial_separate_branch_mA=budget,headroom_mA=budget-sum(loads.values()),
                guard_hold_ms=separate_hold_ms,source_loading_mA=input_loads,old_hold_with_taps_ms=old_hold_ms,receiver_mA=receiver,
                separate_LDO_W=(26.4-VMIN)*.015,extra_present_on_raw_mA=budget+input_loads['raw'])


def sag(bounds):
    # Find the top-resistor range that would satisfy both tests at once.
    # Solve Vsource = Vpin + Rtop*(Vpin/Rbottom + Ileak) at each limiting corner.
    lo,hi = bounds['reference_V']
    th = [PERMIT['raw24_fall_V'][1], PERMIT['logic_fall_V'][1],
          PERMIT['reference_presence_fall_V'][1], 4.65*1.02]
    chain = bounds['logic']['active_us']
    rows = []
    for port,old_max,active in zip(PORTS,th,bounds['rows']):
        name,rt,vmin,vmax,_ = port
        x,y = lo-OFFSET-OD, hi+OFFSET+OD
        need = (old_max-x)/((x/(10000*(1+ETA))-SENSE_LEAK)*(1-ETA))
        limit = (vmin-y)/((y/(10000*(1-ETA))+SENSE_LEAK)*(1+ETA))
        ahead = active['guaranteed_overdrive_V']-old_max
        # For any monotone fall bounded by S, lag <= S*tau in source units.
        # For a continuous 1 V/ms fall, positive lead means earlier detection.
        lead_us = 1000*ahead-active['max_tau_us']-chain
        r = dict(name=name,old_max_V=old_max,minimum_top_ohm=need,maximum_top_ohm=limit,
                 fit=need<limit,overdrive_ahead_V=ahead,lead_at_1V_per_ms_us=lead_us,
                 healthy_margin_V=vmin-active['healthy_max_required_V'])
        if need < limit:
            assert need < rt < limit and ahead>0 and lead_us>0
            cases = list(runs(port,reference(),chain))
            r['max_step_from_old_max_us'] = max(q['tau_us']*log((vmax-old_max)/(q['full_OD_V']-old_max))+chain for q in cases)
            r['guaranteed_ahead_below_V_per_ms'] = 1000*ahead/(active['max_tau_us']+chain)
            assert r['max_step_from_old_max_us'] < LIMIT_US
        else:
            assert ahead<0 and lead_us<0
        rows.append(r)
    assert [r['fit'] for r in rows] == [True,False,False,False]
    baseline = list(runs(('raw',150000.,*PORTS[0][2:]),reference(),chain))
    return dict(rows=rows,earlier_raw_150k=dict(corners=len(baseline),
        min_full_OD_V=min(c['full_OD_V'] for c in baseline),max_step_us=max(c['permit_us'] for c in baseline),
        max_time_at_1V_per_ms_us=max(c['linear_1V_per_ms_us'] for c in baseline)))


def control_pullup():
    """Keep CB-357 receiver loads fixed. Is a direct 10.2 kΩ substitution valid?"""
    trials=[]
    for pull in (5600,10200):
        local,remote,line = 47000*.99,100000*.99,1000*1.01
        up = pull*1.01
        source = (4.75/up-20e-6-10e-6*local/(local+line))/(1/up+1/remote+1/(local+line))
        buf = (source-10e-6*line)*local/(local+line)
        trials.append(dict(pull_ohm=pull,source_min_V=source,buffer_min_V=buf,
                      source_margin_V=source-.7*5.25,buffer_margin_V=buf-2.74,meets_TI_pullup=pull*.99>=10000))
    assert abs(trials[0]['source_min_V']-CLEAR['receiver']['source_5V_high_min_V'])<1e-10
    assert trials[0]['source_margin_V']>0>trials[1]['source_margin_V']
    # A source-side 5 V Schmitt separates the 100 kΩ and 30.1 kΩ loads.
    # Use the old 20 µA source allowance plus 10 µA for the new input and PCB.
    supply, pull, remote, series = 4.75,10200,100000*.99,1000*1.01
    source=(supply/(pull*1.01)-30e-6)/(1/(pull*1.01)+1/remote)
    local=30100
    sink=5.25/(pull*.99)+30e-6
    line_high=(3.8-series*10e-6)*local*.99/(local*.99+series)
    line_low=.55+series*10e-6
    final=local*1.01*20e-6
    driven=series*200e-12*log((5.25-line_low)/(.7-line_low))*1e6
    opened=local*1.01*200e-12*log((5.25-final)/(.7-final))*1e6
    buffer_load=5.25/(local*.99)+10e-6
    assert source>max(.7*5.25,3.33) and line_high>2.74 and max(line_low,final)<.7
    assert sink<.001 and buffer_load<.032 and driven<1 and opened<35
    buffered=dict(source_min_V=source,margin_V=source-.7*5.25,source_sink_mA=sink*1e3,
                  local_high_V=line_high,local_low_V=line_low,local_open_V=final,
                  local_driven_us=driven,local_open_us=opened,buffer_load_mA=buffer_load*1e3)
    return dict(release_upper_V=4.65*1.02*1.025,logic_min_V=.70*5.25,
                unchanged_loads=trials,buffered=buffered)
