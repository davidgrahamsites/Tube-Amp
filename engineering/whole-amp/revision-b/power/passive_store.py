"""Use the actual 180 ms samples to start a separate passive energy calculation."""
from pathlib import Path
from itertools import product
import sys
import json
import numpy as np
import screen_drain as drain
import energy_sample as points
from energy_sample import j,read,sha,E,close

NOMINAL=(56.e-6,50.e-6,100.e-6,50.e-6,330.e-9)
HIGH=(drain.CANS[0],drain.C26,drain.PRE,drain.EARLY,drain.CG)
FEEDS=(1726,1726)
DUMPS=(1620,1944)
STEPS=(.0002,.00005)
CASES=tuple(product(('nominal','high'),(False,True)))
CARD_NAMES=('C29','C30','C26','Cpre','Cearly','Cguard')
MAXIMUM=13.76


def location(spec):
    return E/('passive-'+spec.replace(':','-')+'.json')


def state(q,group):
    c,screen,pre,early,mon={'nominal':NOMINAL,'high':HIGH}[group]
    v=q['voltage_V']
    charge=dict(C29=(c,v['b_main']),C30=(c,v['b_main']),C26=(screen,v['b_screen']),
        Cpre=(pre,v['b_pre']),Cearly=(early,v['b_early']),Cguard=(mon,v['screen_mon']))
    energy={name:.5*cap*u*u for name,(cap,u) in charge.items()}
    energy['Lch']=.5*8.*q['choke_A']**2
    assert min(energy.values())>0
    return charge,energy


def inputs(folder,spec):
    f=points.path(spec)
    q=read(f)
    d,_,meta,original=points.prepare(folder,spec)
    assert all(q[k]==v for k,v in meta.items()) and q['samples']==original['observed']['samples']
    v=q['voltage_V']
    close(v['b_main'],original['observed']['B_end_V'])
    close(v['b_screen'],original['cutoff']['screen_end_V'])
    assert 0<=q['branch_error_A']<1.e-5 and q['primary_peak_last_100ms_A']<1.e-5
    assert abs((v['b_main']-v['choke'])/75-q['choke_A'])<1.e-5
    assert original['screen_ms']==2 and original['contact_ms']==40
    assert j.scr.TIMES['slow'][1:3]==DUMPS
    previous=original['dump']
    b=previous['dump_2']['signed_J']+previous['edge']['second_resistor_J']
    assert b>0
    paths=[Path(__file__),Path(points.__file__),Path(drain.__file__),f,points.base.output(spec),folder/'us1m',
           E/'grid-contact.json',E/'screen-drain.json']
    diode=drain.m.bank.read_model(folder/'us1m')
    return q,diode,dict(hardware_verified=False,release=False,spec=spec,source_s=q['end_s'],
        line_V=q['line_V'],fault=q['fault'],dump_B_to_endpoint_J=b,
        hashes={p.name:sha(p) for p in paths},
        scope='Independent 12 s passive model. Initialize six capacitors and one choke at the saved 180 ms endpoint. Disconnect external power. Bypass the screen pass element. Remove valve and active loads. Hold a 0.1 ohm discharge path. Compare open and 100 ohm preamp return paths. This is not a continuation of the complete circuit or an SCR model.')


def circuit(q,diode,group,back):
    src,rb=drain.build(diode,FEEDS,DUMPS,q['choke_A'],back,None,2)
    charge,energy=state(q,group)
    # Disconnect the input. Keep Vline as a zero-current monitor for the shared recorder.
    lines=[]
    for s in src.splitlines():
        name=s.split(' ')[0]
        if name=='Vgate':
            # Control stays high. Force a 1 ns breakpoint to observe the starting charge.
            assert s=='Vgate gate 0 1'
            s='Vgate gate 0 PWL(0 1 1n 1 1u 1)'
        if name=='Vline':
            lines+=['Vline line 0 0','Ridle line 0 1meg']
            continue
        if name in ('Vcmd','Bcut','Dac'):continue
        if name in charge:
            cap,v=charge[name]
            s=' '.join(s.split()[:3])+f' {cap:.16g} ic={v:.16g}'
        lines.append(s)
    assert all(sum(s.startswith(k+' ') for s in lines)==1 for k in CARD_NAMES)
    assert not any(s.startswith(('Dac ','Bcut ','Vcmd ')) for s in lines)
    return '\n'.join(lines)+'\n',rb,energy


def integrate(q,diode,group,back,step):
    src,rback,stored=circuit(q,diode,group,back)
    t,v,i=drain.solve(src,2,step)
    charge,_=state(q,group)
    initial=dict(zip(('a','b','screen','pre','early','mon'),[charge[name][1] for name in CARD_NAMES],strict=True))
    assert t[0]<1.e-9 and max(abs(v[k][0]-u) for k,u in initial.items())<.01
    assert abs(i['lch'][0]-q['choke_A'])<.0001 and max(abs(i['vline']))<1.e-10
    def store(k):
        return .5*sum(charge[n][0]*v[x][k]**2 for n,x in zip(CARD_NAMES,initial,strict=True))+4.*i['lch'][k]**2
    dt=np.diff(t)
    def energy(x,y):
        return float(np.sum(dt/6.*((2*x[:-1]+x[1:])*y[:-1]+(x[:-1]+2*x[1:])*y[1:])))
    def loss(x,r):return energy(x,x)/r
    bus,rail,pre,early,mon=[v[k] for k in ('main','screen','pre','early','mon')]
    amps,coil,catch=[i[k] for k in ('vdump','lch','vsense')]
    branches=dict(plate=loss(v['a']-bus,drain.ESR[0])+loss(v['b']-bus,drain.ESR[1])+loss(bus,drain.BLEED),
        choke=energy(coil,coil)*75.+energy(rail-bus,catch),screen=loss(rail,246000.)+loss(rail,330000.)+loss(mon,drain.UPPER),
        preamp=loss(pre-early,10000.)+loss(pre,66666.6666666667)+loss(pre,96900.),
        returning=energy(pre-rail,(pre-v['rev'])/rback),dump=energy(mon,amps))
    feeds=[]
    transfer=0.
    for k,r in enumerate(FEEDS):
        f=rail-v[f'pin{k}']
        transfer+=energy(rail-mon,f/r)
        feeds.append(loss(f,r))
    branches['feeds']=transfer
    dumps=[energy(amps,amps)*r for r in DUMPS]
    # Voltage sources used by the switch and current meters do not supply power to this network.
    close(sum(dumps)+energy(amps,amps)*.1,branches['dump'],.00001)
    loaded=sum(stored.values())
    close(float(store(0)),loaded,.002)
    end=float(store(-1))
    residual=loaded-end-sum(branches.values())
    assert min(branches.values())>-.0001 and abs(residual)<.03
    below=np.flatnonzero(amps<.005)
    assert len(below)>0
    return dict(group=group,return_on=back,max_step_s=step,samples=len(t),deck=drain.sha256(src.encode()).hexdigest(),
      stored_J=stored,total_J=loaded,losses_J=branches,feed_J=feeds,dump_J=dumps,
      dump_peak_W=[float(max(amps**2)*r) for r in DUMPS],
      balance_J=residual,final_J=end,first_under_5mA_s=float(t[below[0]]),
      bank_at_4s_V=float(np.interp(4.,t,bus)),pre_at_12s_V=float(pre[-1]),bank_at_12s_V=float(bus[-1]))


def run(folder,spec,preview=False):
    q,diode,meta=inputs(folder,spec)
    if preview:return circuit(q,diode,'high',True)[2]
    f=location(spec)
    if f.exists():
        old=read(f)
        assert all(old[k]==v for k,v in meta.items())
        return old
    rows=[]
    for group,back in CASES:
        for step in STEPS:
            print('passive_store.py',spec,group,back,step,flush=True)
            rows.append(integrate(q,diode,group,back,step))
    z=dict(**meta,rows=rows)
    temp=f.with_suffix('.pending')
    temp.write_text(json.dumps(z,allow_nan=False,indent=1)+'\n')
    temp.replace(f)
    return z


if __name__=='__main__':
    for item in sys.argv[2:]:
        result=run(Path(sys.argv[1]),item.rstrip('P'),item.endswith('P'))
        if 'rows' in result:print(item,len(result['rows']),max(z['dump_J'][1] for z in result['rows']))
        else:print(item,result)
