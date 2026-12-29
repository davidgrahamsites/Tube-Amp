"""Replay the two reservoir charge decisions with the preamp initially disabled."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
from itertools import product
import json
from math import exp
from pathlib import Path

import numpy as np

from check_charge_agreement import decide, sample
from check_charge_winding_permit import TIMES
from check_early_rail_start import SIM, change_supply
from check_five_volt_heater_feed import add_heater_feed
from check_ht_precharge import simulate
from check_main_winding_supply import WARM_HEATER_A
from check_screen_start_clamp import SHA,read_model


REQUEST=7.
END=8.


def circuit(net,selector,corner,heater_fraction,cmd,load,front):
    net=change_supply(net,'setpoint',corner)
    old='Rheater heater 0 1G'
    assert net.count(old)==1
    net=net.replace(old,f'Rheater heater 0 {6.3/WARM_HEATER_A}')
    net,_=add_heater_feed(net.rstrip()+'\n',selector,False,1.,bank_F=.010,cap_factor=1.2,
                          series_ohm=.68,turns_factor=1.02,dcr_factor=.8)
    hot=6.3/(3+.15+.0315)
    net=net.replace(f'Rheater heater 0 {hot}\n',f'Rheater heater 0 {hot*heater_fraction}\n')
    net=net.replace('(time-.1)/.1','(time-.225)/.1')
    source=f'R35 screen feed {680*(1+.05*corner)}'
    assert net.splitlines().count(source)==1
    stage=f'''Vcmd cutcmd 0 {cmd}
Scut screen aftercut cutcmd 0 switch_pre
.model switch_pre SW(Ron=12.5 Roff=1T Vt=.5 Vh=.02)
Dbody aftercut screen cut_body
.model cut_body D(Is=1n Rs=.5)
Bdark screen aftercut I=.0001*tanh(V(screen,aftercut)/.5)
Cstray screen aftercut 1n
R35 aftercut feed {100+680*(1+.05*corner)}
Bbias1 aftercut pre I=max(0,V(aftercut,pre)-18)/149700
Bbias2 aftercut pre I=max(0,V(aftercut,pre)-18)/149700
Rpreload pre 0 {load:g}
Rprogram pre 0 42400
Rold pre 0 1186100
Rindependent pre 0 1186200
Bmon screen 0 I=max(0,V(screen)-8)/{front:g}
Rscreenbase screen 0 246k
Rscreenemit screen 0 330k
Bfallback screen 0 I=max(0,V(screen)-10)/86100
Bscreen screen screenreg V=max(min(6,max(0,V(screen))),V(screen)-374.44)
Bpull screen 0 I=max(0,V(screen,screenreg))/150k
RscreenDiv screenreg 0 150704.99
RscreenCap screenreg localcap 47
CscreenCap localcap 0 100n
RscreenFeedA screenreg screenA 1874
RscreenFeedB screenreg screenB 1874
DscreenA screenA screenmon DI_US1M
DscreenB screenB screenmon DI_US1M
CscreenMon screenmon 0 330n
RscreenSense screenmon 0 4.0249meg
RdumpOff screenmon scr_off 3300
BscreenLeak scr_off 0 I=100u*min(1,max(0,V(scr_off)))
'''
    return net.replace(source+'\n',stage)


def eligibility(t,raw,pre,bounds,when,frequency):
    # Conservative lower trajectory while demand stays inside the CB-353
    # complete load allocation. Ignore all charge until input current is available.
    r=85050.
    dt=float(t[1]-t[0])
    alpha=1-exp(-dt/(r*1.2e-6))
    mon=np.zeros(len(t))
    for k in range(1,len(t)):
        equilibrium=min(raw[k-1],raw[k])-r*bounds['draw']
        mon[k]=max(0.,min(8.,mon[k-1]+alpha*(equilibrium-mon[k-1])))
    before=t<when
    valid=(mon>bounds['mon'])&(pre<bounds['pre'])
    invalid=np.flatnonzero(before&~valid)
    last_invalid=(int(invalid[-1])+1) if invalid.size else 0
    since=float(t[last_invalid]) if last_invalid<len(t) else float(t[-1])
    # Worst alignment: two heater clocks for CB-356, then one extra clock
    # to establish the first sampled complete period. Both time tests must pass.
    required=3/frequency+max(256/frequency,144000/(32000*.99))
    return dict(first_continuously_available_s=since,dwell_needed_s=required,
                conditional_margin_to_request_s=when-since-required,
                monitor_lower_before_request_V=float(mon[np.flatnonzero(before)[-1]]),
                pre_max_while_disabled_V=float(max(pre[before])),
                monitor_floor_criterion_V=bounds['mon'],first_raw_300V_s=next(
                    (float(t[i]) for i in np.flatnonzero(raw>=300)[:1]),None))


def replay(case,model,params,step=100e-6,actions=(True,True,True)):
    selector,line,phase,corner,heater_fraction=case
    frequency=60 if selector==120 else 50
    load=params['loads'][0 if corner<0 else 1]
    source_resistance=params['ballast'][0 if corner>0 else 1]
    cmd=f'PWL(0 0 {REQUEST} 0 {REQUEST+.00001} 1)' if actions[2] else '0'
    def rails(t,raw,pre,early,href):
        row=eligibility(t,raw,pre,params,REQUEST,frequency)
        row.update(raw_max_V=float(max(raw)),pre_max_V=float(max(pre)),
                   final_pre_V=float(pre[-1]),early_max_V=float(max(early)),final_early_V=float(early[-1]))
        return row
    stages=[(TIMES[0]+.006,180*(1+.01*corner))] if actions[0] else []
    power=simulate((selector,phase,680*(1+.01*corner),TIMES[1]+.006,'timed' if actions[1] else 'open'),
                   end=END,bank_factor=1+corner*.20,film_factor=1+corner*.1,
                   guard_model=model,contact_ohm=.5,line_scale=line,sample_step_s=step,stages=stages,
                   supply_change=partial(circuit,selector=selector,corner=corner,
                       heater_fraction=heater_fraction,cmd=cmd,load=load,front=source_resistance),
                   charge_probe=partial(sample,TIMES),preamp_probe=rails)
    stages=[]
    for i,mark in enumerate(power['independent_charge']):
        stages.append(dict(**mark,voltage_current=decide(mark,i,1.),half_voltage=decide(mark,i,.5),
            live_margin_A=mark['small_half_A']-params['analogue']['live']['max_A'],
            peak_margin_A=params['analogue'][('first','final')[i]]['min_A']-mark['peak_A']))
    return dict(selector_V=selector,mains_V=round(selector*line),phase_deg=phase,paired_corner=corner,
                heater_resistance_fraction=heater_fraction,preload_ohm=load,ballast_ohm=source_resistance,
                requested_actions=list(actions),step_s=step,stages=stages,rail=power['preamp'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('us1m',type=Path)
    args=parser.parse_args()
    model=read_model(args.us1m)
    names=('preamp-low-sense.json','preamp-monitor-ready.json','preamp-monitor-feed.json','charge-front-end.json')
    low,ready,feed,front=[json.loads((SIM/n).read_text()) for n in names]
    params=dict(loads=low['audio_load_bounds_ohm'],ballast=[feed['minimum_intact_string_ohm'],85050],
                pre=low['falling_rail_V'][0],mon=ready['crossing_bounds_V']['MON']['minimum'][1],
                draw=feed['minimum_all_loads_A']+ready['full_added_draw_A'],analogue=front['thresholds'])
    cases=list(product((120,220),(.9,1.,1.1),(0,90),(-1,1),(1.,)))
    cases.extend(product((120,220),(.9,1.1),(0,),(-1,1),(.1,)))
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(partial(replay,model=model,params=params),cases))
        def margin(row):
            return min(min(s['live_margin_A'],s['peak_margin_A']) for s in row['stages'])
        index=min(range(len(rows)),key=lambda i:margin(rows[i]))
        fine=replay(cases[index],model,params,step=25e-6)
        # If a permissive fails, rerun only the actions which the previous
        # stage authorized. An inhibited sequence cannot count as a successful start.
        rejected=[]
        for case,row in zip(cases,rows,strict=True):
            accepted=[s['voltage_current']['always'] and min(s['live_margin_A'],s['peak_margin_A'])>0
                      for s in row['stages']]
            allowed=[accepted[0],all(accepted),all(accepted) and row['rail']['conditional_margin_to_request_s']>0]
            if not all(allowed):
                rejected.append(replay(case,model,params,actions=allowed))
    result=dict(checkpoint='CB-358',hardware_verified=False,us1m_sha256=SHA,rows=rows,refined=fine,
                denied_replays=rejected,params=params,
                input_sha256={n:sha256((SIM/n).read_bytes()).hexdigest() for n in names},
                scope='Seconds are measured from T1 energization. Empty reservoirs and cold audio valves. '
                      'Test the CB-275 current/voltage and independent CB-276 analogue guards before each '
                      'scheduled bypass. Heater values bracket a warm winding load and a sustained 10% '
                      'resistance stress. The monitor trajectory is a bounded supply calculation; actual '
                      'reference and comparator startup, control-power good and a fresh request are additional '
                      'required inputs. The 7-second pulse is a test stimulus.')
    (SIM/'cold-preamp-sequence.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
