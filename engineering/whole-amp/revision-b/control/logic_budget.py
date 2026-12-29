"""Reconcile the 5 V steady allowance and the actual preload before checking normal load steps."""
from pathlib import Path
from itertools import product
from hashlib import sha256
from math import isclose
import sys
import json
import numpy as np

import logic_rail as logic
from logic_rail import nd
import check_preload

E=logic.OUTPUT
CONTRACT=nd.AUX/'preload-contract.json'
REFERENCE=E/'pickup-budget-120.json'
ARCHIVE=E/'local-only.json'
GROUND=.0095
SERVICE=.15277


def allowance():
    c=json.loads(CONTRACT.read_text())
    s=json.loads(REFERENCE.read_text())['selection']
    assert c['value_ohm']==820 and c['reference']=='R215'
    assert s['installed_U5_ohm']==[logic.LO,logic.HI] and s['extra_series_ohm']==.25
    r=check_preload.load_bounds(c)
    peak=s['peak_U5_A']
    available=peak-GROUND-r['maximum_current_A']
    assert isclose(available,SERVICE,abs_tol=1.e-10)
    assert isclose(s['minimum_U5_V'],11.4-(logic.HI+.25)*peak)
    return dict(preload=r,peak_feed_A=peak,ground_A=GROUND,max_service_A=available,
          extra_if_159mA_A=.159-available,at_full_allocation_V=11.4-(logic.HI+.25)*peak,
          legacy_envelope_A=.159+.005+5.25/820,at_159mA_A=.159+GROUND+r['maximum_current_A'],
          at_159mA_V=11.4-(logic.HI+.25)*(.159+GROUND+r['maximum_current_A']))


def run_case(card,record,high,low,preload,iq,step=.25,stop=.00055):
    kw=dict(record['inputs'])
    direction=kw['load']>kw['load2']
    assert set(round(v,6) for v in (kw['load'],kw['load2']))=={.010,.159}
    # Keep the old floating-point literals intact on the exact replay.
    if iq==.005:
        assert (high,low,preload)==(.159,.010,820)
    else:
        kw.update(load=high if direction else low,load2=low if direction else high)
    assert kw['feed']==logic.HI and kw['drop']==.25 and kw['bus']==11.4 and not kw['upstream']
    d=logic.net(card,'step',record['local_uF'],**kw)
    assert d.count('Biq inp 0 I=5m*')==1 and d.count('R215 logic 0 820')==1
    if iq!=.005:d=d.replace('Biq inp 0 I=5m*',f'Biq inp 0 I={iq}*')
    if preload!=820:d=d.replace('R215 logic 0 820',f'R215 logic 0 {preload}')
    t,w,h=nd.solve(d,['logic','out','b','d','inp','branch','mid'],stop=stop,step=step*1.e-6,compact=True)
    logic_V=w['logic']
    far=w['b']-w['d']
    feed=(w['branch']-w['mid'])/(logic.HI/2)
    settled=(t>=stop-50.e-6)|(t<=90.e-6)
    assert np.all((w['inp'][settled]>3)&(logic_V[settled]>2.5)&(far[settled]>2.5))
    # A residual can include capacitor current. Check both time endpoints. Keep remote return voltage in the signal.
    errors=[]
    for offset,i in ((0,kw['load']),(-1,kw['load2'])):
        errors.append(abs(feed[offset]-(i+iq+logic_V[offset]/preload)))
    lo=min(min(logic_V),min(far))
    hi=max(max(logic_V),max(far))
    return dict(source=record['deck'],deck=h,source_V=kw['voltage'],series_ohm=kw['dc'],
        local_uF=record['local_uF'],remote_uF=kw['bulk'],remote_load=kw['remote'],
        slew_us=kw['slew_us'],filter_nH=kw['filter_nH'],preload_ohm=preload,ground_A=iq,
        start_A=kw['load'],end_A=kw['load2'],step_us=step,minimum_V=lo,maximum_V=hi,
        input_low_V=min(w['inp']),input_end_windows_low_V=min(w['inp'][settled]),pin_low_V=min(w['out']),
        max_feed_A=max(feed),endpoint_feed_A=max(feed[0],feed[-1]),endpoint_error_A=errors,
        meets_voltage=bool(lo>=4.75 and hi<=5.25 and min(w['inp'])>=8.))


def summary(rows):
    return dict(count=len(rows),passed=sum(t['meets_voltage'] for t in rows),
       minimum_V=min(x['minimum_V'] for x in rows),maximum_V=max(x['maximum_V'] for x in rows),
       min_U5_input_V=min(x['input_low_V'] for x in rows),max_feed_A=max(x['max_feed_A'] for x in rows),
       max_endpoint_feed_A=max(x['endpoint_feed_A'] for x in rows),
       max_endpoint_residual_A=max(max(x['endpoint_error_A']) for x in rows))


def run(folder):
    budget=allowance()
    trials=json.loads(ARCHIVE.read_text())['steps']
    assert len(trials)==128 and len({t['deck'] for t in trials})==128
    card=nd.card(folder)
    limits=budget['preload']
    cases={}
    for leg,minimum in [('previous',.01),('allocated',.01),('preload_only',0.),('overload',.01)]:
        rows=[]
        for j,z in enumerate(trials):
            loads=[820] if leg=='previous' else [limits['resistance_min_ohm'],limits['resistance_max_ohm']]
            for resistor in loads:
                q=run_case(card,z,.159 if leg in ('previous','overload') else SERVICE,
                      minimum,resistor,.005 if leg=='previous' else GROUND)
                if leg=='previous':
                    assert q['deck']==z['deck']
                    assert abs(q['minimum_V']-min(z['minimum_V'],z['far_min_V']))<2e-5
                    assert abs(q['maximum_V']-max(z['peak_V'],z['far_peak_V']))<2e-5
                rows.append(dict(q,index=j))
            if j%64==0:print(leg,j,flush=True)
        cases[leg]=dict(summary=summary(rows),rows=rows)
        print(leg,cases[leg]['summary'],flush=True)
    references=[Path(__file__),REFERENCE,CONTRACT,ARCHIVE,Path(check_preload.__file__),Path(logic.__file__),
          Path(nd.__file__),Path(nd.old.__file__),folder/'b340']
    data=dict(hardware_verified=False,release=False,budget=budget,cases=cases,
         hashes={q.name:sha256(q.read_bytes()).hexdigest() for q in references},
         scope='Imposed 11.4 V supply. Repeat the exact earlier 128 changes. Apply 9.5 mA at U5 ground, both installed R215 limits, and service currents excluding R215. Service includes sensing, steady remote electronics and all controller loads. Zero service is a test of preload alone. The 159 mA test exceeds this allocation. Check transient and final currents separately. No regulator, wiring or breaker qualification.')
    (E/'logic-budget.json').write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
