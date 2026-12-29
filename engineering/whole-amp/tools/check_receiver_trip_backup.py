"""Test the fitted receiver-shunt circuit as backup if the mixer mute stays open."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from check_loaded_trip_response import SIM, START, STEP, amp, attach, capture, evaluate, read_model
from check_loaded_trip_actions import TOP


R951_HIGH = 4.7*1.05
VECTORS=('i(vrx)','v(fx_return)','v(rx_switch)','v(mix_out)','v(out_buf)','v(pa_lin)')


def test(case,models,xml,diode,*,series_delay=None,receiver_works=True,integration_step=STEP,
         terminal_network=None,terminal_vectors=(),terminal_metrics=None,duration=None):
    params,at,relay,delay,wet,phase,primary=case
    n=params['selector_V']
    hz=60 if n==120 else 50
    opening=at+.016+.5/hz if primary else None
    close=at+delay
    end=max(START+.65,at+.4) if duration is None else duration
    def network(deck):
        deck=attach(deck,params,diode)
        # PA_RETURN_TO_MIX is FX_RETURN in the six-tube fixture. R951 returns
        # the other U905 output pin to ground. U903 remains conducting here.
        assert deck.count('R612 FX_RETURN MIX_OUT')==deck.count('VWET OUT_BUF 0 0')==1
        source=f'Bwet out_buf 0 V={wet}*min(1,max(0,(time-{at})/.001))*sin({2*np.pi*params["tone_Hz"]}*time+{np.deg2rad(phase)})'
        deck=deck.replace('VWET OUT_BUF 0 0',source)
        gate=f'PWL(0 0 {close} 0 {close+.00005} 1)' if receiver_works else '0'
        branch=f"""Vrx fx_return rx_switch 0
Brx rx_switch r951 I=V(rx_switch,r951)*(1e-11+V(rx_gate)/{relay})
R951 r951 0 {R951_HIGH}
Vgate rx_gate 0 {gate}
"""
        if series_delay is not None:
            assert deck.count('Rout_pa pa_ac fx_return 2724')==1
            deck=deck.replace('Rout_pa pa_ac fx_return 2724','Rout_pa pa_ac series_lead 2694')
            opened=at+series_delay
            branch+=f"""Vu903 series_lead series_in 0
Bu903_gate series_in fx_return I=(1-V(series_open))*V(series_in,fx_return)/30+V(series_open)*1u*tanh(V(series_in,fx_return)/.2)
Cu903_off series_in fx_return 150p
Vu903_open series_open 0 PWL(0 0 {opened} 0 {opened+.00005} 1)
"""
        deck=deck.replace('.end\n',branch+'.end\n')
        return terminal_network(deck) if terminal_network else deck
    def metrics(t,w):
        i=w['i(vrx)']
        on=t>=close+.00005
        power=i*(w['v(rx_switch)']-R951_HIGH*i)
        observed=dict(receiver=dict(peak_switch_A=float(np.max(abs(i))),
            off_peak_V=float(np.max(abs(w['v(rx_switch)'][t<close]))),
            source_peak_V=float(np.max(abs(w['v(pa_lin)']))),on_peak_V=float(np.max(abs(w['v(fx_return)'][on]))) if on.any() else None,
            mixer_peak_while_shunted_V=float(np.max(abs(w['v(mix_out)'][on]))) if on.any() else None,
            peak_switch_W=float(np.max(power)),switch_J=float(np.trapezoid(power,t)),
            last_100ms_switch_W=float(np.mean(power[t>=end-.1]))))
        if series_delay is not None:
            volts=w['v(series_in)']-w['v(fx_return)']
            observed['series_contact']=dict(peak_V=float(np.max(abs(volts))),
                peak_terminal_A=float(np.max(abs(w['i(vu903)']))),opens_at_s=at+series_delay)
        if terminal_metrics:
            observed.update(terminal_metrics(t,w))
        return observed
    job=(models[:2],xml,models[2],params['name'],n,params['line'],params['drive_mVpk'],params['short_B'],opening)
    vectors=VECTORS if series_delay is None else VECTORS+('v(series_in)','i(vu903)')
    row=evaluate(job,duration=end,extra_network=network,screen_resistance=1800,
        probe=partial(capture,params=params,opening=opening,tube_divider=TOP,extra_vectors=(*vectors,*terminal_vectors),
                      extra_metrics=metrics,integration_step=integration_step))
    print(params['name'],delay,wet,phase,primary,'trace' in row,row.get('unresolved',''),flush=True)
    result=dict(params=params,trigger_s=at,opening_s=opening,relay_on_ohm=relay,close_delay_s=delay,
                wet_peak_V=wet,wet_phase_deg=phase,primary_opens=primary,**row)
    if series_delay is not None:
        result.update(series_open_delay_s=series_delay,receiver_works=receiver_works)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav','us1m'):
        parser.add_argument(name)
    args=parser.parse_args()
    previous=json.loads((SIM/'loaded-trip-actions.json').read_text())
    jobs=[]
    for r in previous['actuated']:
        f=r['params']['name']
        if f not in ('short_1k','short_low_E') or r['disable_mute'] or r['disable_primary']:
            continue
        for delay,res,wet,phase,primary in (
            (.005,50,0,0,True),(.005,100,16,0,True),(.010,100,16,180,True),
            (.020,100,16,90,True),(.010,100,16,90,False)):
            jobs.append((r['params'],r['trip_s'],res,delay,wet,phase,primary))
    with TemporaryDirectory() as tmp, ProcessPoolExecutor(max_workers=4) as pool:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        solve=partial(test,models=(args.sic,args.us1g,args.bav),xml=xml,diode=read_model(args.us1m))
        rows=list(pool.map(solve,jobs))
    (SIM/'receiver-trip-backup.json').write_text(json.dumps(dict(checkpoint='CB-315',hardware_verified=False,
        nominal_switch='U905 Panasonic AQV414EH, normally closed, with R951 in series',R951_ohm=R951_HIGH,
        scope='Mixer shunt failed open. Dry source remains connected throughout. Wet signal starts at the trip so the established detector event is unchanged. Receiver is the 2724 ohm, 1.1 uF PA terminal equivalent, with the coil filter and semiconductor dynamics omitted.',
        rows=rows),indent=1,allow_nan=False)+'\n')
