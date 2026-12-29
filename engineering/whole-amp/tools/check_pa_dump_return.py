"""Return stored PA340 rail energy through healthy and failed steering paths."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
import json

from check_screen_dump_energy import END, SIM, read_model, simulate


def reservoir(mode, volts, cap, feed):
    delta='max(0,V(pabank,main))'
    leak=f'min(50u,{delta})'
    if mode=='main_blocker_shorted':
        # Keep the bypass diode leakage as a parallel allowance. Ignoring the
        # shared drop from that leakage slightly overestimates reverse current.
        current=f'{delta}/{feed+6800*.93}+{leak}'
    elif mode=='both_blockers_shorted':
        current=f'{delta}/{feed}'
    else:
        assert mode=='blockers_healthy'
        current=leak
    branch=(f'Cpa pabank 0 {cap} IC={volts}\nBreturn pabank back I={current}\n'
            'Vback back main 0\n')
    return dict(branch=branch,cap_F=cap,initial_V=volts)


def trial(job, model, cap, feed, *, step=2e-4):
    legs,pre,choke,opening,mode,volts=job
    args=(legs,pre,choke,opening,model)
    opts=dict(step=step,raw_V=505,pa=reservoir(mode,volts,cap,feed))
    held=simulate(*args,**opts)
    released=simulate(*args,release=held['falls_below_5mA_s'],**opts)
    for trace in (held,released):
        assert 0<=trace['pa_into_main_J']<=trace['pa_drawn_J']+.001
        if mode=='blockers_healthy':
            assert trace['pa_drawn_J']<=volts*50e-6*END+.001
    return dict(feeds=legs,preamp_returns=pre,initial_choke_A=choke,opening_s=opening,
                mode=mode,initial_PA_V=volts,held=held,released=released)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('us1m')
    model=read_model(parser.parse_args().us1m)
    path=SIM.parent/'effects-loop/common-buffer/results/feed-interruption-margin.json'
    settings=json.loads(path.read_text())
    feed=min(settings['resistance_range_ohm'])
    cap=max(x['cap_uF'] for x in settings['steps'])*1e-6
    cases=list(product((1,2),(False,True),(0,.288),(.026,.040),
                 ('blockers_healthy','main_blocker_shorted','both_blockers_shorted'),(320,350)))
    solve=partial(trial,model=model,cap=cap,feed=feed)
    with ProcessPoolExecutor(max_workers=3) as workers:
        rows=list(workers.map(solve,cases))
        worst={max(range(len(rows)),key=lambda i:rows[i]['held'][k]) for k in ('dump_J_hot_half','feed_J_each')}
        fine=list(workers.map(partial(solve,step=5e-5),[cases[i] for i in sorted(worst)]))
    for i,r in zip(sorted(worst),fine):
        for k in ('dump_J_hot_half','feed_J_each'):
            assert abs(r['held'][k]-rows[i]['held'][k])<.01
    (SIM/'pa-dump-return.json').write_text(json.dumps(dict(checkpoint='CB-314',hardware_verified=False,
        PA_cap_F=cap,fixed_feed_min_ohm=feed,precharge_min_ohm=6800*.93,source_V=505,
        scope='No PA or valve load and no PA bleeders. Initially charged separate bank. No new forward charging after the fault. Model assumes all remaining active series devices conduct in reverse. The 350 V starting case is a stress input.',
        rows=rows,refined_indices=sorted(worst),refined=fine),indent=1,allow_nan=False)+'\n')
