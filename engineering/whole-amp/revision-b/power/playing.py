"""Solve the playing circuit with the revised bias source, pickup monitors and clean channel."""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json
import sys
import re
import numpy as np
import warm_net as wn
import check_mable_parallel_108 as meters
from warm_net import rated,parallel,m,fixture_hash

LATE=('hold_cap','cl_p1','tone_feed','bias_grid','screen_limited','screen_mon','pass_heat',
      'ot_pa','ot_pb','el34_sa','el34_sb','k_a','k_b','pa_w','pb_w','el34_ga','el34_gb',
      'drivecap','tankin','ti','mix_out','wet_ac','loop_n89')
CORNERS=(108,235.4,198,242,120,220,132)


def starting(line):
    file=m.SIM/('mable-parallel-108-rating.json' if line<150 else 'mable-parallel-rated-speaker.json')
    r=json.loads(file.read_text())['runs'][-1]
    base=r['final_slow_nodes_V'].copy()
    ratio=line/(108 if line<150 else 198)
    for n in ('bias_raw','bias_filter'):
        base[n]*=ratio
    for n in ('b_main','b_screen','mid'):
        base[n]*=ratio
    # Limit the initial bias estimate. Require measured convergence in the final windows.
    base.update(bias_out=base['bias_out']*min(ratio,1.025))
    base.update(bias_grid=base['bias_out']+.85,hold_cap=base['bias_out']+1.25)
    return r['input_mVpk'],base


def capture(t,w,end,frequency):
    assert np.all(np.diff(t)>0) and all(np.isfinite(v).all() for v in w.values())
    with patch.object(meters,'HZ',frequency):
        sensor=meters.winding_sensor(t,w,end)
    sensor['frequency_Hz']=frequency
    blocks=[]
    for stop in (end-.1,end):
        x=np.r_[stop-.1,t[(t>stop-.1)&(t<stop)],stop]
        a={name:np.interp(x,t,w[name]) for name in w}
        def stats(y):
            mean=float(np.trapezoid(y,x)*10)
            square=float(np.sum(np.diff(x)*(y[:-1]**2+y[:-1]*y[1:]+y[1:]**2))*10/3)
            return dict(mean=mean,rms=square**.5,min=float(min(y)),max=float(max(y)))
        one={n:stats(a[n]) for n in ('external_send','jack_tip','low','fx_return','mix_out','speaker',
                            'tone_feed','cl_p1','bias_out','bias_grid','hold_cap','screen_mon','pass_heat','wet_ac')}
        for which in 'ab':
            p=a['ot_p'+which]
            c=a['k_'+which]
            s=a['el34_s'+which]
            i=(a['p'+which+'_w']-p)/RPA
            j=(a['screen_limited']-s)/1874
            one[which]=dict(plate_W=stats(i*(p-c)),plate_V=stats(p-c),gk_V=stats(a['el34_g'+which]-c),
                            screen_feed_W=stats(j*(s-c)),screen_R_W=stats(j*j*1874),screen_V=stats(s-c))
        one['tank_A']=stats((a['tankin']-a['ti'])/76)
        one['highest_timestep_s']=float(max(np.diff(x)))
        blocks.append(one)
    sensor['stress']=blocks
    sensor['tail']={k:float(w[k][-1]) for k in ('bias_grid','hold_cap','tone_feed','cl_p1')}
    return sensor


def net(folder,line,loop=None):
    src=(folder/f'basis-{line}.cir').read_text()
    d=wn.protected(src)
    assert (folder/f'warm-{line}.cir').read_text()==d
    for card in ('R41 screen_limited EL34_SA 1874','R42 screen_limited EL34_SB 1874',
                 'R616 OUT_BUF OUT_AC 560.0','Rloop_909 0 loop_n89 7851.1092544078',
                 'R31 OT_4 NFB_NODE 100000.0','RLOAD SPEAKER 0 8.0','Rtrim bias_out bias_min 21000',
                 'Cblock CL_P1 tone_feed 680n'):
        assert card in d,card
    if loop:
        d=parallel.change(d,'C22 PI_P1 PI_P2 4.7e-11',f'C22 PI_P1 PI_P2 {loop[0]}p')
        if loop[1]:
            d=parallel.change(d,'.end',f'Cnfb OT_4 NFB_NODE {loop[1]}p\n.end')
    return d


def analyze(folder,line,drive,seed,n,end=.9,loop=None):
    global RPA
    d=net(folder,line,loop)
    RPA=float(rated.one_line(d,'RPA ').split()[-1])
    assert float(rated.one_line(d,'RPB ').split()[-1])==RPA
    def warm(deck,volts):
        ic=rated.one_line(deck,'.ic ')
        new='.ic '+' '.join(f'v({node})={value:.15g}' for node,value in volts.items())
        deck=parallel.change(deck,ic,new)
        return parallel.change(deck,'Vdrive_env envelope 0 PWL(0.00000000 0 0.40000000 0 0.50000000 1)',
                                'Vdrive_env envelope 0 PWL(0 0 .004 1)')
    def instrument(t,w,stop):
        return capture(t,w,stop,60 if line<150 else 50)
    key=sha256((fixture_hash(d)+json.dumps([line,drive,seed,n,end,loop],sort_keys=True)+
           sha256(Path(__file__).read_bytes()).hexdigest()).encode()).hexdigest()
    file=folder/(f'rated-{line}-{n}-'+key[:18]+'.json')
    if file.exists() and (r:=json.loads(file.read_text()))['key']==key:
        return r
    print('run',line,drive,n,end,loop,flush=True)
    with ExitStack() as p:
        p.enter_context(patch.object(rated,'NODES',rated.NODES+LATE))
        p.enter_context(patch.object(rated,'warm_source',warm))
        record=parallel.evolve(d,drive,seed,end,n,winding_sensor=instrument)
    record.update(key=key,line_V=line,loop_pF=loop or [47,0],RPA_ohm=RPA)
    last=record['last_four_100ms'][-1]
    print('done',line,n,drive,last['power_W'],last['distortion_pct'],record['steady_winding_sensor']['final'],flush=True)
    file.write_text(json.dumps(record,allow_nan=False))
    return record


def next_seed(run):
    return {**run['final_slow_nodes_V'],**run['steady_winding_sensor']['tail']}


def first(folder,line):
    x,s=starting(line)
    return analyze(folder,line,x,s,128)


if __name__=='__main__':
    for line in (float(v) if '.' in v else int(v) for v in sys.argv[2:]):
        first(Path(sys.argv[1]),line)
