"""Replay the 1.8 kΩ screen feeds with center-tap sensing and the two EL34 cathode trips."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from check_fast_cathode_trip import limits
from check_loaded_screen_supply import SIM, amp, read_model, with_terminal_supply
from check_output_shutdown import STEP, evaluate, rolling
from check_sampled_trip import digitized

START = .40
THERMAL = (.260, .268)
SENSE = ('i(va)','i(vb)','i(vt)','v(htct)','v(heater)','v(sense_a)','v(sense_b)',
         'v(b_main)','v(screen_mon)','i(vline)','v(speaker)')


def envelope(width, period, count, sustained):
    ramp = .100 if sustained else .005
    points=[(0,0)]
    for i in range(count):
        start=START+i*period
        points.extend(((start,0),(start+ramp,1)))
        if not sustained:
            points.extend(((start+width-ramp,1),(start+width,0)))
    return ' '.join(f'{t:.8f} {v}' for t,v in points)


def attach(deck, params, diode, *, supply=None):
    deck=with_terminal_supply(deck,diode,6) if supply is None else supply(deck)
    for winding in ('Et p_tap 0 core', 'Eb p_low 0 core'):
        assert deck.count(winding) == 1
        deck=deck.replace(winding,winding.replace(' 0 core',' htct core'))
    if params['rectifier'] != 'intact':
        ref,ends=('D3','hv_a da') if params['rectifier']=='upper_open' else ('D5','hv_b db')
        assert deck.count(f'{ref} {ends} hvrect')==1
        deck=deck.replace(f'{ref} {ends} hvrect',f'Rfailed {ends} 1G')
    source='min(1,max(0,(time-0.6)/.1))*sin(6283.185307179586*time)'
    assert deck.count(source)==1
    deck=deck.replace(source,f'V(envelope)*sin({2*np.pi*params["tone_Hz"]}*time)')
    signal=envelope(params['width'],params['period'],params['count'],params['sustained'])
    return deck.replace('.end\n',f'Vdrive_env envelope 0 PWL({signal})\nRctsense htct 0 .1\n.end\n')


def one_pole(x, step, tau, initial):
    # Closed form of y[k] = a*y[k-1] + (1-a)*x[k], exact for a held input.
    # Keep each block short relative to tau so the exponential remains finite.
    scale=np.exp(np.arange(1,len(x)+1)*step/tau)
    return (initial-np.expm1(-step/tau)*np.cumsum(scale*x))/scale


def rc_voltage(x, step, tau):
    # Local re-scaling keeps the fast tube filter well conditioned.
    count=max(1,round(.05/step))
    out=np.empty_like(x)
    initial=x[0]
    for start in range(0,len(x),count):
        data=x[start:start+count]
        out[start:start+len(data)]=one_pole(data,step,tau,initial)
        initial=out[start+len(data)-1]
    return out


def first(t, above):
    crossings=np.flatnonzero(above)
    return float(t[crossings[0]]) if len(crossings) else None


def winding_metrics(t, waves, hz, extend):
    step=t[1]-t[0]
    n=round(1/(hz*step))
    on=round(.300/step)
    block=round(.100/step)
    fast=np.maximum.reduce([np.sqrt(np.maximum(rolling(w*w,n),0)) for w in waves])
    slow=[]
    for w in waves:
        square=w*w
        signal=square[on:]
        if extend:
            # In a settled 100 ms block there are 5/6 complete mains periods
            # and 100 complete audio periods. Extrapolate only the detector.
            signal=np.r_[signal,np.tile(square[-block:],120)]
        slow.append(one_pole(signal,step,1,float(np.mean(square[on-block:on]))))
    slow=np.sqrt(np.maximum(np.maximum.reduce(slow),0))
    slow_t=t[on]+step*np.arange(len(slow))
    in_sim=slow_t<=t[-1]+step*.1
    result=dict(cycle_s=n*step,fast_peak_A=float(fast.max()),slow_peak_in_run_A=float(slow[in_sim].max()),
                slow_peak_last_block_A=float(slow[-block:].max()),extended_s=12 if extend else 0,limits=[])
    for nominal in THERMAL:
        for fraction in (.95,1.05):
            result['limits'].append(dict(slow_nominal_A=nominal,factor=fraction,
                fast_s=first(t[n-1:],fast>=.45*fraction),slow_s=first(slow_t,slow>=nominal*fraction)))
    return result


def capture(deck, end, params, opening, tube_divider=17400., *, extra_vectors=(), extra_metrics=None, integration_step=STEP):
    sp=amp.sp
    keys=(*SENSE,*extra_vectors)
    sp.load(deck);sp.cmd('option itl4=300');sp.cmd('save '+' '.join(keys))
    sp.cmd(f'tran {integration_step} {end} 0 {integration_step}')
    t=np.asarray(sp.vector('time'))
    if not len(t) or t[-1]<end-1e-8:
        raise ValueError(f'Truncated at {t[-1] if len(t) else 0:.6f} s')
    grid=np.arange(round(end/STEP)+1)*STEP
    w={k:np.interp(grid,t,sp.vector(k)) for k in keys}
    sp.cmd('destroy all')
    if not all(np.isfinite(a).all() for a in w.values()):
        raise ValueError('Nonfinite protection waveform')
    hz=60 if params['selector_V']==120 else 50
    extended=params['name']=='rated' and opening is None
    wind=winding_metrics(grid,[w[k] for k in SENSE[:3]],hz,extended)
    sense,heater=w['v(htct)'],w['v(heater)']/12
    sampled=[]
    for offset,times,(ct,phase) in digitized(grid,(sense,heater),(.3,1.2)):
        currents=(ct/.1*(phase>=0),ct/.1*(phase<0))
        sampled.append(dict(offset=offset,**winding_metrics(times,currents,hz,extended)))
    temp=[]
    cath=[w['v(sense_a)'],w['v(sense_b)']]
    low,high=limits(tube_divider)
    for tau in (.022*.891,.022*1.111):
        filt=np.maximum.reduce([rc_voltage(a,STEP,tau) for a in cath])
        temp.append(dict(tau_s=tau,peak_A=float(filt.max()),early_s=first(grid,filt>=low),
                         late_s=first(grid,filt>=high)))
    block=round(.1/STEP)
    rms=lambda a:float(np.sqrt(np.mean(a*a)))
    cath100=np.maximum.reduce([rolling(a,block) for a in cath])
    t100=grid[block-1:]
    i=w['i(vline)']
    final_power=rms(w['v(speaker)'][-block:])**2/8
    vpk=2*abs(np.fft.rfft(w['v(speaker)'][-block:]))[round(params['tone_Hz']*.1)]/block
    htlast=[rms(w[k][-block:]) for k in SENSE[:3]]
    return dict(winding_truth=wind,sensed=sampled,analog_tube=temp,
        adc_peak_V=[float(np.max(abs(a))) for a in (sense,heater)],
        adc_clipped=bool(np.max(abs(sense))>.3 or np.max(abs(heater))>1.2),
        ct_kcl_A=float(np.max(abs(sense/.1+w['i(vt)']+w['i(vb)']))),
        primary_final_A=rms(i[-block:]),primary_preceding_A=rms(i[-2*block:-block]),
        ht_final_A=max(htlast),ht_prior_A=max(rms(w[k][-2*block:-block]) for k in SENSE[:3]),
        final_load_W=final_power,final_1k_fundamental_W=float(vpk*vpk/16) if params['tone_Hz']==1000 else None,
        max_100ms_cathode_A=float(cath100.max()),post_open_100ms_cathode_A=None if opening is None else float(cath100[t100>=opening].max()),
        end_main_V=float(w['v(b_main)'][-1]),max_monitor_V=float(w['v(screen_mon)'].max()),
        **(extra_metrics(grid,w) if extra_metrics else {}))


def run(params, models, xml, diode, *, trip=None, disable_mute=False, disable_primary=False, tube_divider=17400.):
    hz=60 if params['selector_V']==120 else 50
    opening=None if trip is None or disable_primary else trip+.016+.5/hz
    mute=None if trip is None or disable_mute else trip+.005
    end=params['end_s'] if trip is None else max(START+.65,trip+.4)
    job=(models[:2],xml,models[2],params['name'],params['selector_V'],params['line'],params['drive_mVpk'],
         params['short_B'],opening)
    row=evaluate(job,duration=end,mute_s=mute,mute_rise_s=50e-6,screen_resistance=1800,
                 extra_network=partial(attach,params=params,diode=diode),
                 probe=partial(capture,params=params,opening=opening,tube_divider=tube_divider))
    result=dict(params=params,trip_s=trip,opening_s=opening,mute_s=mute,
                disable_mute=disable_mute,disable_primary=disable_primary,**row)
    print(params['name'],params['selector_V'],trip,'trace' in row,row.get('unresolved',''),flush=True)
    return result


def cases():
    rated=json.loads((SIM/'screen-feed-recovery.json').read_text())['rows']
    result=[]
    for selector in (120,220):
        drive=next(r['attempts'][-1]['input_mVpk'] for r in rated if r['selector_V']==selector and r['line']<1)
        for name,line,level,cnt,width,period,sustained,end,rect,short,hz in (
            ('rated',.9,drive,1,2,.01,True,2.4,'intact',False,1000),
            ('strum',1.1,100,1,.20,1,False,1.1,'intact',False,1000),
            ('six_notes',1.1,100,6,.10,.20,False,1.85,'intact',False,1000),
            ('sustain',1.1,100,1,1.2,2,True,1.85,'intact',False,1000),
            ('upper_open',1.1,100,1,.20,1,False,1.1,'upper_open',False,1000),
            ('lower_open',1.1,100,1,.20,1,False,1.1,'lower_open',False,1000)):
            result.append(dict(name=name,selector_V=selector,line=line,drive_mVpk=level,count=cnt,
                width=width,period=period,sustained=sustained,end_s=end,rectifier=rect,short_B=short,tone_Hz=hz))
    for name,selector,drive,short,hz in [('short_1k',220,1000,True,1000),('short_low_E',220,1000,True,82.4),
                                        ('healthy_low_E',120,100,False,82.4)]:
        result.append(dict(name=name,selector_V=selector,line=1.1,drive_mVpk=drive,count=1,width=1,period=2,
            sustained=True,end_s=1.3,rectifier='intact',short_B=short,tone_Hz=hz))
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('sic','us1g','bav','us1m'):p.add_argument(arg)
    args=p.parse_args()
    with TemporaryDirectory() as temp:
        xml=str(Path(temp)/'amp.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        solve=partial(run,models=(args.sic,args.us1g,args.bav),xml=xml,diode=read_model(args.us1m))
        with ProcessPoolExecutor(max_workers=4) as pool:
            rows=list(pool.map(solve,cases()))
    (SIM/'loaded-trip-response.json').write_text(json.dumps(dict(checkpoint='CB-310',hardware_verified=False,
        slow_nominal_A=THERMAL,one_cycle_A=.450,transformer_rating_A=.288,tube_threshold_A=limits(),
        step_s=STEP,rows=rows),indent=1,allow_nan=False)+'\n')
