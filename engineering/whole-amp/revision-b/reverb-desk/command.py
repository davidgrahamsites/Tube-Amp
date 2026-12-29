"""Compare physical contact states, sampled commands and the two switch paths."""
from collections import Counter
from itertools import product
from math import exp, log
from sources import REV, read, selector

def validate_chain(parts):
    # TI TS5A3159, SCDS174D pages 3 and 16. Low = COM to NC, high = COM to NO.
    paths = {
        'U632':('TS5A3159DBV','GND GND VREF5 LEVEL_SOURCE VREF5 WET_PWM'),
        'U633':('TS5A3159DBV','LEVEL_SLOW GND LEVEL_FAST WET_TARGET VREF5 WET_ENABLE'),
        'R645':('47k','WET_PWM GND'), 'R646':('47k','WET_ENABLE GND'),
        'R647':('47k','LEVEL_SOURCE LEVEL_SLOW'), 'R648':('1.8k','VREF5 LEVEL_FAST'),
        'C632':('1u','WET_TARGET GND'), 'R610':('10k','WET_BUF WET_MUTE'),
        'R616':('560','OUT_BUF OUT_AC')}
    for ref,(value,ports) in paths.items():
        assert parts[ref]['value']==value and parts[ref]['pins']==dict(
            (str(n),net) for n,net in enumerate(ports.split(),1)),ref
    assert parts['U631']['pins']['3']=='WET_TARGET'
    assert parts['K3']['pins']=={'1':'+12V','16':'COIL_REV','11':'GND','6':'GND',
                                  '13':'WET_AC','4':'WET_MUTE','8':'','9':''}
    return len(paths)+2

def route(expression, jack, tag, knob, position, rev, stuck=None):
    # Physical PC0 is one combined bit. An open far end leaves a plug in the jack.
    sn_closed = jack=='empty' if stuck is None else stuck
    pc0 = expression and not sn_closed
    fault = 'healthy' if jack=='pedal' else 'unplugged'
    count, good = selector.controls(tag,position,fault)
    off = selector.Command()
    for i in range(selector.REARM):
        out = off.tick(expression=pc0,inserted=pc0,knob=selector.ref.panel(knob),
                       wet=count,valid=bool(good),rev_q=rev)
        if i<selector.REARM-1:
            assert not out['enable'] and out['count']==0
    return out

def routes():
    saved = read(REV/'evidence/selector.json')
    assert selector.audit()==saved['static'] and len(saved['static'])==72
    known = {(r['tag'],r['expression'],r['inserted'],r['knob'],r['pedal']):r['count']
             for r in saved['static']}
    totals = Counter()
    values = (0,.5,1)
    for tag,mode,jack,knob,x,rev in product((0,8200),(False,True),
            ('empty','pedal','open_end'),values,values,(False,True)):
        row = route(mode,jack,tag,knob,x,rev)
        expected = 'panel' if not mode or jack=='empty' else 'fault' if jack=='open_end' else 'pedal'
        demand = 0 if not rev or expected=='fault' else known[tag,mode,jack=='pedal',knob,x]
        assert row['mode']==expected and row['count']==demand
        assert row['K3']==rev and row['enable']==(rev and expected!='fault')
        if rev and expected=='pedal' and x!=.5:
            assert row['count']==int(512*x)
        totals[expected if rev else 'off'] += 1
    # These two failures must stay visible, even with valid converter codes.
    closed = route(True,'pedal',0,1,0,True,True)
    opened = route(True,'empty',0,1,0,True,False)
    assert closed['count']==512 and closed['mode']=='panel'
    assert opened['count']==0 and opened['mode']=='fault'
    return dict(previous_checks=len(known),cases=sum(totals.values()),routes=dict(totals),
                PC0_open_V=5*1e6/1047000,stuck_closed_heel_count=closed['count'],
                stuck_open_empty_count=opened['count'],stuck_open_mode=opened['mode'])

def wiring(parts):
    checked = validate_chain(parts)
    audio = read(REV/'evidence/wet-verified.json')
    levels = {r['target_V']:r for r in audio['rows'] if r['K3_shunts']=='open'}
    adc = read(REV/'evidence/pedal.json')['normal']['faults']['short_tip_ring']
    assert adc['wet']==12906 and adc['cases']==32256
    # Open at the connector leaves the local pull-down attached. Keep VREF5 alive.
    rows = []
    for pwm,enable in product((0,1,'open'),repeat=2):
        source = parts['U632']['pins']['1' if pwm==1 else '3']
        path = parts['U633']['pins']['1' if enable==1 else '3']
        wet = source=='GND' and path=='LEVEL_SLOW'
        assert wet==(pwm==1 and enable==1)
        target = 0. if wet else 5.
        rows.append(dict(pwm=pwm,enable=enable,path=path,target_V=target,
                         wet_ratio_at_1k=levels[target]['wet_ratio_1k']))
    # Nominal 47 k at both logic inputs. Independent high-side leakage is unknown.
    fast = 1800*1.01+5
    slow = 47000*1.01+2*5
    def clear(r,leak):
        floor = leak*r
        tau = 1.1e-6*r
        return dict(ohm=r,leak_uA=leak*1e6,floor_mV=1000*floor,
                    residual_19ms_mV=1000*(floor+(5.25-floor)*exp(-.019/tau)),
                    to_5mV_ms=None if floor>=.005 else 1000*tau*log((5.25-floor)/(.005-floor)))
    checks = [clear(r,i) for r in (fast,slow) for i in (0,1e-6,3e-6)]
    old = read(REV/'evidence/selector.json')['fast']
    assert abs(checks[1]['residual_19ms_mV']-old['worst_residual_mV'])<1e-10
    assert checks[1]['residual_19ms_mV']<5<checks[3]['residual_19ms_mV']
    assert checks[2]['to_5mV_ms'] is None and checks[4]['to_5mV_ms'] is None
    return dict(components=checked,logic=rows,release=checks,slow_5mV_limit_nA=5e6/slow,
                standard_short=adc,prior_dry_change_dB=audio['max_dry_delta_dB'],
                prior_strict_monotonic=audio['strict_monotonic_1k'])
