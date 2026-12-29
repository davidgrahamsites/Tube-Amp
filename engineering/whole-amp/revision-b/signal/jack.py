"""Model a cable on the plug side of J4. Keep both receiver shunts in the current paths."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import numpy as np
import return_model as rm
from check_return_release_charge import use_terminal_charge
from check_return_jack_transfer import contact_control
from check_return_bridge_mute import circuit as bridge
from unittest.mock import patch
import check_return_bridge_mute as cb

NODES=('fx_return','low','tip','cable','signal','fp','fn','speaker','pi_g1','jack_normal','ret13','ret13b20')
START_US=250.
PLUG_US=750.
END=5000.


def build(original,mode,dc,event):
    d=rm.replace(rm.replace(original,'R41',1874),'R42',1874)
    d=rm.trial.change(d,'VINPUT pedal 0 DC 0 AC 1',f'VINPUT pedal 0 {dc/1000:.9g}')
    d=rm.trial.change(d,'Clead tip 0 500p','Ccable416 cable 0 500p')
    s=['Rpedal pedal cable 1k','Rnormal416 jack_normal 0 100','Snormal jack_normal tip nctl416 0 jack416',
       'Splug cable tip pctl416 0 jack416','Sbad tip 0 failure 0 jack416',
       '.model jack416 SW(Ron=.05 Roff=1e12 Vt=.5 Vh=.05)']
    # Both controlled sources have low impedance to the common return. Change the jack contacts only.
    if event=='insert':
        s.extend([contact_control('nctl416',START_US,1,0),contact_control('pctl416',PLUG_US,0,1),'Vfailure failure 0 0'])
    elif event=='remove':
        s.extend([contact_control('nctl416',PLUG_US,0,1),contact_control('pctl416',START_US,1,0),'Vfailure failure 0 0'])
    elif event=='overlap':
        s.extend([contact_control('nctl416',PLUG_US,1,0),contact_control('pctl416',START_US,0,1),'Vfailure failure 0 0'])
    elif event=='bounce':
        s.extend(['Vnctl416 nctl416 0 PWL(0 1 250u 1 251u 0 380u 0 381u 1 520u 1 521u 0)',
                  'Vpctl416 pctl416 0 PWL(0 0 750u 0 751u 1 810u 1 811u 0 950u 0 951u 1)',
                  'Vfailure failure 0 0'])
    else:
        s.extend(['Vnctl416 nctl416 0 0','Vpctl416 pctl416 0 1'])
        s.append('Vfailure failure 0 PWL(0 0 750u 0 751u 1 1750u 1 1751u 0)' if event=='short' else 'Vfailure failure 0 0')
        source='VINPUT pedal 0 '+str(f'{dc/1000:.9g}')
        if event=='power_loss':
            d=rm.trial.change(d,source,f'VINPUT pedal 0 PWL(0 {dc/1000} 750u {dc/1000} 850u 0)')
        if event in ('burst','quiet_burst'):
            env='0 0 250u 0 350u 1 2300u 1 2350u 0'
            d=rm.trial.change(d,source,f'Vjackenv envj 0 PWL({env})\nBinput pedal 0 V={dc/1000}*sin(6283.185307179586*time)*V(envj)')
    d=rm.trial.change(d,'Rpedal pedal tip 100','\n'.join(s))
    if mode=='both receivers':
        for suffix in ('','B20'):
            key=f'Vctl13{suffix} cmd13{suffix} island13{suffix}'
            d=rm.trial.change(d,key+' -18',key+' PWL(0 -18 100u -18 100.1u 0 1750u 0 1750.1u -18)')
    elif mode=='hold receivers':
        for suffix in ('','B20'):
            key=f'Vctl13{suffix} cmd13{suffix} island13{suffix}'
            d=rm.trial.change(d,key+' -18',key+' 0')
    elif mode=='hold bridge and receivers':
        for suffix in ('','B20'):
            key=f'Vctl13{suffix} cmd13{suffix} island13{suffix}'
            d=rm.trial.change(d,key+' -18',key+' PWL(0 -18 100u -18 100.1u 0)')
    with patch.object(cb,'jack_deck',lambda *args:d):
        return bridge(None,dc,{'bridge cycle':'release_bridge_mute',
                         'hold bridge and receivers':'hold_bridge_mute'}.get(mode,'enabled'))


def observe(d,step):
    sp=rm.m.sp
    sp.load(d)
    try:
        sp.cmd('option itl4=500 method=gear maxord=2')
        sp.cmd('save '+' '.join(f'v({n})' for n in NODES))
        sp.cmd(f'tran {step}u {END}u 0 {step}u')
        t=np.array(sp.vector('time'))*1e6
        assert t[-1]>=END-1e-5 and np.all(np.diff(t)>0),sp.logs[-4:]
        waves={n:np.array(sp.vector('v('+n+')')) for n in NODES}
        assert all(np.isfinite(x).all() for x in waves.values())
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    ranges={}
    for name,start,stop in [('mute',100,250),('gap',250,750),('jack',750,1750),('recover',1750,3000),('tail',4000,5000),('all',100,5000)]:
        grid=np.r_[start,t[(t>start)&(t<stop)],stop]
        w={k:np.interp(grid,t,v)-np.interp(90,t,v) for k,v in waves.items()}
        def peak(n):
            return float(max(abs(w[n])))
        ranges[name]=dict(JR1_V=peak('fx_return'),speaker_V=peak('speaker'),tip_V=peak('tip'),low_V=peak('low'),
                     PI_V=peak('pi_g1'),speaker_J=float(np.trapezoid(w['speaker']**2/8,grid*1e-6)),
                     receiver_change_A=[peak(n)/.47 for n in ('ret13','ret13b20')])
    return dict(samples=len(t),maximum_step_us=float(max(np.diff(t))),ranges=ranges)


def cases():
    for mode in ('active','both receivers','bridge cycle','hold receivers','hold bridge and receivers'):
        for level in (10,0,-10):
            yield mode,level,'insert',.5
    for what in ('remove','overlap','bounce','power_loss','short'):
        for mode in ('active','both receivers'):
            yield mode,10,what,.5
    for v in (100.,1350.):
        for mode in ('active','hold receivers'):
            yield mode,v,'burst',.5
    for mode in ('active','both receivers','bridge cycle','hold receivers'):
        yield mode,10,'insert',.25
    yield 'active',1350.,'burst',.25


def main(folder,limit):
    d,leg,y=rm.make(rm.original(folder))
    rows=[]
    for i,case in enumerate(list(cases())[:limit]):
        mode,dc,event,step=case
        deck=build(d,mode,dc,event)
        key=sha256((rm.fixture_hash(deck)+str(step)+sha256(Path(__file__).read_bytes()).hexdigest()).encode()).hexdigest()
        tmp=folder/f'jack-{i}.json'
        if tmp.exists() and json.loads(tmp.read_text())['key']==key:
            rows.append(json.loads(tmp.read_text()))
            continue
        print('start',i,case,flush=True)
        measurement=observe(deck,step)
        row=dict(key=key,deck=rm.fixture_hash(deck),mode=mode,dc_mV_or_burst_mV=dc,event=event,step=step,**measurement)
        tmp.write_text(json.dumps(row,allow_nan=False))
        rows.append(row)
        print('done',i,row['ranges']['all']['speaker_V'],row['ranges']['tail']['speaker_V'],flush=True)
    if limit:
        return
    out=dict(hardware_verified=False,leg_ohm=leg,source_Vrms=y,rows=rows,
       scope='J4 contact trial, one-stage return and R41/R42 at 1874 ohms. Fit gain with 100 ohm reference. Insert a quiet pedal through 1 k with 500 pF on the cable. Use the two charge models and averaged bridge into the fixed 8 ohm amplifier model. Initial speaker voltage is the 90 us sample. Check the gap and release. Burst source is a separate tone envelope.',
       exclusions='No physical noise, sleeve arc, switching converter, real speaker or acoustic ringing. The shunt and bridge controls use imposed timing. The exercise cannot rate contact current, determine audibility or approve a hot plug.')
    (rm.m.OUT/'jack.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]),int(sys.argv[2]) if len(sys.argv)>2 else None)
