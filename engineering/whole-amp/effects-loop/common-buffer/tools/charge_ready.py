"""CB-028. Check a charged-before-PLAY threshold, its sensing load and fault sensitivity."""
from contextlib import contextmanager
from functools import partial
from itertools import product
import json
import multiprocessing
import sys
from unittest.mock import patch

import fixed_gain as gain
import live_bias_short
from bridge_reservoir import trial
from burst_memory import burst
import qualify_dual_bridge
from selected_bridge import circuit
from vendor_bridge import DIODE_SHA
from sic_shunt import MODEL_SHA


def window(top_ohm=39400):
    # Open collector INA+ senses the divided bridge voltage relative to that bridge's rail.
    values={}
    for mode,thresholds in [('rising',(.396,.404)),('falling',(.387,.400))]:
        v=[th*(1+rt/rb)+current*rt for th,rt,rb,current in product(
            thresholds, (top_ohm*.999,top_ohm*1.001),(10000*.999,10000*1.001),(-25e-9,25e-9))]
        values[mode]=[min(v),max(v)]
    return values


@contextmanager
def ready(diode,temp,cap,bleed,*args,solver='',top_ohm=39400,**kw):
    original=gain._load
    def insert(deck):
        extra=[solver] if solver else []
        for suf in ('','B20'):
            extra.extend([f'Rtop28{suf} minus18{suf} sense28{suf} {top_ohm}',
                          f'Rbottom28{suf} sense28{suf} rail18{suf} 10k',
                          f'Csense28{suf} sense28{suf} rail18{suf} 10p',
                          f'Cready28{suf} rail18{suf} 0 2p'])
        original(deck.rsplit('\n.end',1)[0]+'\n'+'\n'.join(extra)+'\n.end')
    with patch.object(gain,'_load',insert),circuit(diode,temp,3.3,cap,bleed,*args,**kw):
        yield


def measure(spec, solver='', top_ohm=39400, finite_start=1.9, charged_start=2.1, charger_pf=(10,10)):
    sic,diode,kind,temp,cap,bleed,data=spec
    ctx=partial(ready,diode,temp,cap,bleed,solver=solver,top_ohm=top_ohm,charger_pf=charger_pf)
    if kind=='charged':
        with patch.object(live_bias_short,'dual_bridge',ctx):
            row=live_bias_short.case((sic,*data),storage_resistance=.15,charge_voltage=charged_start)
    elif kind=='finite':
        sign,phase=data
        row=trial((sic,1,8,.25,sign,phase,1,finite_start),shunt_context=partial(
            ctx,bias_a=1.8,bias_b=0,second_diode=(45,50,.8)),storage_resistance=.15)
    elif kind=='burst':
        amp,q,a,b=data
        row=burst((sic,amp,q,None,False,-10,1),partial(ctx,bias_a=a,bias_b=b,second_diode=(45,50,.8)),'plus18')
        row.update(bias_A_V=a,bias_B_V=b)
    else:
        with patch.object(qualify_dual_bridge,'dual_bridge',ctx):
            row=qualify_dual_bridge.case((sic,*data))
        for key in ('Cjo_pF','transit_ns','ratio'):
            row.pop(key,None)
    return dict(row,extra_solver_options=solver,fixture=kind,forced_temp_C=temp,terminal_pF=cap,bleed_kohm=bleed)


def cases(sic,diode):
    for a,h in product((.135,4.27,13.5,22,42.7,85,135),(False,True)):
        for cap,bleed in ((554.4,4653),(565.6,4747)):
            yield sic,diode,'audio',None,cap,bleed,('tone',a,h,2.1,2.1,None,0,False)
    for a,b in ((2.1,2.1),(0,2.1),(2.1,0)):
        for q in (100,1000,10000):
            yield sic,diode,'burst',None,554.4,4747,(135,q,a,b)
    for t,leg,s,p in product((-25,85),'AB',(-1,1),(0,90,180,270)):
        a,b=(1.9,0) if leg=='A' else (0,1.9)
        yield sic,diode,'playing',t,565.6,4653,('playing',p,s,a,b,leg,20,False)
    for t,leg,s,k in product((-25,85),'AB',(-1,1),(-.25,.25)):
        yield sic,diode,'charged',t,554.4,4747,(leg,'quiet',s,None,30,k,1)
    for t,s,p in product((-25,85),(-1,1),(90,270)):
        yield sic,diode,'finite',t,560,4700,(s,p)


OPTIONS = '.options itl4=250 gmin=1e-11 reltol=.0005 trtol=3 chgtol=1e-15'


def simulate(work, solver):
    with multiprocessing.get_context('spawn').Pool(5, maxtasksperchild=1) as pool:
        return pool.map(partial(measure, solver=solver), work, chunksize=1)


if __name__=='__main__':
    work = list(cases(*sys.argv[1:3]))
    output = gain.MODULE/'results/charge-ready.json'
    if '--resume' in sys.argv:
        rows = json.loads(output.read_text())['rows']
        assert len(rows) == len(work)
    else:
        rows = simulate(work, OPTIONS)
    alternatives = ('', '.options itl4=180 gmin=3e-12', '.options itl4=220 gmin=3e-13')
    for settings in alternatives:
        missing = [i for i, row in enumerate(rows) if not row['completed']
                   and row.get('extra_solver_options', OPTIONS) != settings]
        if not missing:
            continue
        for i, retry in zip(missing, simulate([work[i] for i in missing], settings)):
            previous = rows[i]
            retry['prior_attempt'] = previous.get('prior_attempt', []) + previous.get('stopped', [])
            rows[i] = retry
    output.write_text(json.dumps(dict(
        diode_sha256=DIODE_SHA,sic_sha256=MODEL_SHA,window_V=window(),assumed_extra_isolation_pF=2,
        storage_arm_resistance_ohm=.15,initial_solver_options=OPTIONS,rows=rows),indent=1,default=float)+'\n')
