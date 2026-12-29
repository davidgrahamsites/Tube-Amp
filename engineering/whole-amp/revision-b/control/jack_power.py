"""Check the separate J4 branch and the bridge power order. No pin timing guarantee."""
from hashlib import sha256
from itertools import product
from math import log,exp
from pathlib import Path
import json

E=Path(__file__).resolve().parents[1]/'evidence'
SOURCE=E/'jack-drive.json'
OLD=json.loads(SOURCE.read_text())
COMMAND=OLD['driver']
PLUS=(4.75,5.25)
CONTROL=(3.135,3.465)
RAW=(16.,27.)
RLOW,RHIGH=560*.97,560*1.03
LIMIT=.012


def current():
    # Allocate all simultaneous peak demand to the new source. Do not borrow any previous reserve.
    leg=dict(led_A=PLUS[1]/RLOW,pin_A=COMMAND['maximum_drive_A'],
       gate_charge_A=CONTROL[1]/9900.,command_pull_A=CONTROL[1]/99000.,
       regulators_A=.00020,other_logic_A=.00025)
    draw=sum(leg.values())
    minimum=(PLUS[0]-1.5-.10)/RHIGH
    cold=PLUS[0]-.005*RHIGH
    gate_min=(3.035-10100.*1.e-6)*99/109.1
    assert minimum>.005 and leg['led_A']<.03 and draw<LIMIT and gate_min>2.5
    assert leg['led_A']+leg['pin_A']>.010
    led=[]
    for v,r,u,g in product(PLUS,(RLOW,RHIGH),(0.,1.5),(0.,.1)):
        i=(v-u-g)/r
        assert minimum-1.e-12<=i<=leg['led_A']+1.e-12
        led.append(dict(V=v,ohm=r,forward_V=u,sink_V=g,amps=i,watts=i*i*r))
    # All input power as an upper bound, including heat in the downstream stages.
    full=LIMIT*RAW[1]
    return dict(terms=leg,budget_A=LIMIT,draw_A=draw,spare_A=LIMIT-draw,
        old_control_free_A=OLD['remaining_from_10mA_A'],minimum_A=minimum,
        total_drop_at_5mA_V=cold,drop_reserve_V=cold-1.60,
        max_led_R_W=PLUS[1]**2/RLOW,AO3400A_min_command_V=gate_min,
        led=led,branch_W=full,reference_junction_C=70+66.2*full,
        max_heating_path_K_W=(97-70)/full,source_5_error_V=min(4.9-PLUS[0],PLUS[1]-5.1),
        shorted_pass_LED_A=(27.-1.60)/RHIGH)


def timing():
    # Screen the resistor and reserve up to 33 ohms for the selected path and wiring together.
    rows=[]
    tau=COMMAND['max_tau_s']
    low=COMMAND['low_V'][1]
    high=COMMAND['high_V'][1]
    peak=high-.3
    wait=tau*log((high-low)/(.30-low))
    assert 0<low<.30 and high<4.5+.3
    for resistance,sw,c,ic,ih,u in product((3270.,3300.),(0.,33.),(198.e-9,242.e-9),
                          (-50.e-6,50.e-6),(-50.e-6,50.e-6),CONTROL):
        r=resistance+sw
        a=-ic*r
        b=u-ih*r
        t=r*c
        assert 3267<=r<=3333 and a>=-.30 and a<.8 and b>2. and t<=tau+1.e-15
        rise=t*log((b-a)/(b-2.))
        fall=t*log((b-a)/(.8-a))
        clear=t*log((b-a)/(.3-a))
        slope=.001*(b-a)/t
        assert rise<=COMMAND['envelope_rise_s']+1.e-12
        assert fall<=COMMAND['envelope_fall_s']+1.e-12
        assert slope<=COMMAND['envelope_slew_V_per_ms'] and clear<=wait
        rows.append(dict(ohm=resistance,switch_and_wire_ohm=sw,C_F=c,low_pin_A=ic,high_pin_A=ih,
            control_V=u,low_V=a,high_V=b,rise_s=rise,fall_s=fall,pin_300mV_s=clear,slope_V_ms=slope))
    assert abs(low+(high-low)*exp(-wait/tau)-.30)<1.e-10
    # After a command, the voltage difference between the falling exponential and a linear
    # rail is convex. Its maximum on each segment occurs at a boundary.
    stress=[]
    for supply,duration,delay in product((4.5,14.25,15.,15.75),(.0001,.001,.002,.004,.005),(.0,.0001,.0005)):
        def over(t):
            power=supply*max(0.,1.-t/duration)
            v=low+(high-low)*exp(-max(0.,t-delay)/tau)
            return v-power-.30
        times={0.,min(delay,duration),duration}
        excess=max(map(over,times))
        discrete=max(over(duration*i/1000) for i in range(1001))
        assert excess+1.e-10>=discrete and (excess<=0)==(duration-delay>=wait)
        stress.append(dict(bridge_V=supply,fall_s=duration,command_delay_s=delay,
            violation_V=excess,limit_met=excess<=0))
    return dict(cases=rows,trials=stress,margin_at_absent_bridge_V=-peak,clear_before_zero_s=wait,
        voltage_after_4ms_V=low+(high-low)*exp(-.004/tau),n_violations=sum(not r['limit_met'] for r in stress),
        rise_limit_s=COMMAND['envelope_rise_s'],first_contact_margin_s=.00125-.0001-COMMAND['envelope_rise_s'],
        allowed_control_slope_ns_V=10.,asserted_min_V=min(r['high_V'] for r in rows))


def main():
    current_test=current()
    sequence=timing()
    assert len(sequence['cases'])==64 and len(sequence['trials'])==60
    out=dict(hardware_verified=False,release=False,automatic_play=False,current=current_test,timing=sequence,
        scope='Supply envelopes include the actual control level and voltage errors at the load. Hardware must bound the assumed currents, control transitions and path resistance. The external 3.3 V source stays valid through shutdown in the linear-fall comparison. No switch behavior below its minimum supply is implied. The 12 mA allowance excludes charging the local supply capacitors and faults.',
        hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),SOURCE]})
    (E/'jack-power.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
    for section in (current_test,sequence):print({k:v for k,v in section.items() if not isinstance(v,list)})


if __name__=='__main__':main()
