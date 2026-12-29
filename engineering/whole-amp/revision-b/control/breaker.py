"""Evaluate a TPS26601 test circuit at the U5 branch. Do not infer fault clearance from a timer alone."""
import json
from itertools import product
from pathlib import Path
from hashlib import sha256

OUT=Path(__file__).resolve().parents[1]/'evidence'
SOURCE=OUT/'feeds.json'


def limits(top,bottom,window):
    points=[edge*(1+top*x/(bottom*y))+bias*top*x for edge,x,y,bias in
        product(window,(.9975,1.0025),(.9975,1.0025),(-1e-7,1e-7))]
    return [min(points),max(points)]


def thresholds():
    uvlo=limits(76800.,10000.,(1.175,1.225))
    uvlow=limits(76800.,10000.,(1.08,1.125))
    ov=limits(105000.,10000.,(1.17,1.225))
    ovr=limits(105000.,10000.,(1.085,1.125))
    assert max(uvlo)<11.4 and min(ov)>13.2 and max(ovr)<13.2
    control=15.75
    assert control>13.2
    return dict(uv_rise_V=uvlo,uv_fall_V=uvlow,ov_rise_V=ov,ov_fall_V=ovr,default_UVLO_worst_V=control,
      maximum_loaded_12V_A=.000390+13.2/.9975*(1/86800+1/115000)+.000010)


def trip_design():
    # TI equation 4 gives +30 mA. TI's 120 k point is 73 mA typical. Test both offsets and an extra low limit.
    choices=[]
    for k in (48.7,36.5,30.1,26.7,24.9,22.1):
        low,high=[12./(k*q) for q in (1.0025,.9975)]
        cb_low=.45*low
        cb_high=1.2*high+.03
        rising=5.5e-6*25.5/.9e-6
        minimum=4.e-6*23.75/1.1e-6
        maximum_charging=rising*130.e-6
        peak=.172+maximum_charging
        minimum_short=11.4/(18.21367+.25+.01)
        choices.append(dict(kohm=k,current_A=12/k,equation4_A=12/k+.03,cb_low_A=cb_low,cb_high_A=cb_high,
            fast_A=1.87*12/k+.015,source_only_A=.172,minimum_short_A=minimum_short,
            nominal_latch_margin_A=12/k+.03-peak,ramp_V_s=[minimum,rising],startup_ms=[1000*11.4/rising,1000*13.2/minimum],
            charge_A=maximum_charging,peak_A=peak,allowed_cap_uF=(cb_low-.172)/rising*1e6,
            low_gap_A=cb_low-peak,high_gap_A=minimum_short-cb_high,screen=cb_low>peak and minimum_short>cb_high))
    return choices


def latch():
    currents=[]
    for sign in (-1,1):
        edge=2.5+sign*(.012*2.5+.0065+.020)
        upper=11700*(1+sign*.0025)
        lower=10000*(1-sign*.0025)
        currents.append(edge*(1+upper/lower)+sign*2.e-7*upper)
    zero=1/(1/(11700*.9975)+1/(10000*.9975))
    stand=(11.4-.6-2.6)*zero/(zero+8200*1.01)
    up=11700*.9975
    lo=10000*1.0025
    bleed=820*1.05
    z=1/(1/(up+bleed)+1/lo)
    back=13.2*z/(z+8200*.99)*bleed/(up+bleed)
    low_i=(11.4-2.53)/(27400*1.01)
    high_i=(13.2-2.47)/(27400*.99)
    extra=.0004+high_i+thresholds()['maximum_loaded_12V_A']
    loading=5.25/(21700*.9975)
    assert currents[0]>5.25 and currents[1]<5.57 and stand>edge and back<.5
    return dict(trip_V=currents,hold_V=stand,min_overdrive_V=stand-edge,possible_feed_V=back,reference_A=[low_i,high_i],
         extra_direct_A=extra,extra_logic_A=loading,extra_combined_A=extra+loading,gate_30nC_in_10us_A=30e-9/10e-6,
         current_high_gate_A=2*13.2/100000+13.2/(8200*.99))


def fault_runs(choice,pair):
    tests=[]
    for bus,path,active,delay in product((11.4,13.2),(.08,.25),('both','R803 bypass','R804 bypass'),(.004,.008)):
        for a,b in product(pair,repeat=2):
            v1=.001 if active=='R803 bypass' else a/2
            v2=.001 if active=='R804 bypass' else b/2
            amps=bus/(path+v1+v2+.01)
            # The external 1 uF is directly across the output. Allow 20% high.
            cap=.5*1.2e-6*bus**2
            watts=amps**2*max(v1,v2)
            tests.append(dict(bus_V=bus,efuse_ohm=path,state=active,delay_s=delay,R803_ohm=v1,R804_ohm=v2,initial_A=bus/(v1+v2+.01),
                prospective_A=amps,above_cb=amps>choice['cb_high_A'],above_typical_fast=amps>choice['fast_A'],
                worst_resistor_W=watts,first_uF_J=cap,resistor_J=watts*delay+cap,on_W=amps**2*path,
                linear_W=bus**2/(4*(v1+v2+.01)),linear_J=delay*bus**2/(4*(v1+v2+.01))))
    return tests


def run():
    d=json.loads(SOURCE.read_text())
    use='further' if 'further' in d else 'first'
    selected=next(k for k in d[use]['snapshots'] if k['pair']=='3.00 screened' and k['U5']=='8.2 screened')
    assert selected['peak_U5_A']<.172
    choices=trip_design()
    chosen=next(x for x in choices if x['screen'])
    assert chosen['kohm']==26.7
    faults=fault_runs(chosen,selected['installed_U5_ohm'])
    assert all(t['above_cb'] for t in faults)
    bounds={k:max(w[k] for w in faults) for k in ['initial_A','prospective_A','worst_resistor_W','resistor_J','linear_W','linear_J']}
    bounds.update(two_W=max(w['worst_resistor_W'] for w in faults if w['state']=='both'),
        below_trip_one_W=chosen['cb_high_A']**2*selected['installed_U5_ohm'][1]/2,
        peak_branch_A=selected['peak_U5_A'],above_typical_fast=sum(t['above_typical_fast'] for t in faults))
    result=dict(hardware_verified=False,source=use,source_sha256=sha256(SOURCE.read_bytes()).hexdigest(),
        method='Screen MODE open. Use 45 percent of the current setting as a conservative low trial. Use 120 percent plus 30 mA as a high trial. Neither is a guaranteed part limit. Let the branch carry a hard fault without fast-trip relief for 4 or 8 ms. Treat a constant-resistance on state and a linear pass state separately.',
        thresholds=thresholds(),choices=choices,selected=chosen,overvoltage=latch(),faults=faults,bounds=bounds)
    (OUT/'breaker.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    print(chosen,latch(),thresholds(),bounds)


if __name__=='__main__':
    run()
