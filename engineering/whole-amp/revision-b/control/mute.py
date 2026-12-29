"""Measure separate shunt paths. Cross-check the DC results, then inject a gate command."""
import json
import sys
from pathlib import Path
import numpy as np
from itertools import product

REV=Path(__file__).resolve().parents[1]
AUX=REV.parent/'aux-supply'
sys.path[:0]=[str(REV/'signal'),str(AUX/'tools')]
import return_model as rm
import check_return_mute_witness as dc
from check_return_release_charge import use_terminal_charge

REF=json.loads((AUX/'results/return-mute-witness.json').read_text())
TIMER=json.loads((AUX/'results/return-gate-timer-replay.json').read_text())
WINDOW=10.


def applied(parts,polarity,reserve,profile,temp,pf,step):
    a=parts.copy()
    a['Vhold18']=f'Vhold18 minus18 rail18 {reserve:.8g}'
    a['Vctl13']='Vctl13 cmd13 island13 PWL(0 -18 5u -18 5.1u 0)'
    if profile=='open':
        a['X13A']=a['X13A'].replace('plus18 ','testopen ')
    if profile=='fail_hold':
        a['Vctl13']='Vctl13 cmd13 island13 PWL(0 -18 5u -18 5.1u 0 22u 0 22.1u -18)'
    deck='\n'.join(['Revision B | separate shunt branch',*a.values(),
        'Vpos15 pos15 0 15','Vneg15 neg15 0 -15',f'Vw source 0 {3*polarity}',
        'Rw source FX_RETURN 1000','Rprobe FX_RETURN 0 10meg',f'Cprobe FX_RETURN 0 {pf}p',
        f'.temp {temp}', '.options method=gear itl4=300 maxord=2 reltol=0.0001 gmin=1e-12','.end'])
    sp=dc.sp
    sp.load(deck)
    try:
        sp.cmd('save v(fx_return) vw#branch vhold18#branch')
        sp.cmd(f'tran {step}n 40u 0 {step}n')
        t=np.array(sp.vector('time'))*1e6
        v=np.array(sp.vector('v(fx_return)'))
        a=-np.array(sp.vector('vw#branch'))*1e3
        r=-np.array(sp.vector('vhold18#branch'))*1e3
        assert t[-1]>39.99 and np.all(np.diff(t)>0) and np.all(np.isfinite([v,a,r]))
        assert max(abs(a-3*polarity+v))<1e-6
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    # Use signed current. Bound probe displacement by the larger adjacent slope.
    # 1 pF * 1 V/us = 1 uA. Stress 0.05 mA of feed error and 20 mV of voltage error.
    slope=np.abs(np.diff(v)/np.diff(t))
    burden=pf*1e-3*np.maximum(np.r_[0,slope],np.r_[slope,0])
    current=(a-v/10000)*polarity
    safe=(current-burden-.05>=2.4)&(abs(v)+.020<=.50)&(t>=5.)
    final=np.logical_and.accumulate(safe[::-1])[::-1]
    candidates=t[final & (t<=t[-1]-WINDOW)]
    latency=float(candidates[0]-5) if candidates.size else None
    assert not safe[t<5].any()
    return dict(sign=polarity,reserve_V=reserve,condition=profile,probe_pF=pf,deg_C=temp,
        step_ns=step,deck=rm.fixture_hash(deck),observation_us=40,hold_until_end=latency is not None,
        delay_us=latency,tail_mA=float(current[-1]),tail_V=float(v[-1]),initial_V=float(v[0]),
        reserve_peak_mA=float(max(abs(r))),reserve_end_mA=float(r[-1]),first_peak_V=float(max(abs(v[t>=5]))))


def run(folder):
    source=rm.original(folder)
    original=dc.subcircuit(source)
    for old in REF['rows']:
        actual=dc.solve(original,old['polarity'],old['condition'])
        for x in ('source_to_branch_current_mA','branch_voltage_V','held_source_delivered_mA'):
            assert abs(actual[x]-old[x])<1e-6,(old[x],actual[x])
    circuit=dc.subcircuit(use_terminal_charge(source))
    cases=[]
    for sign,temp,pf in product((1,-1),(-10,27,70),(12,100)):
        for reserve in (0.,1.2,1.8,2.16):
            cases.append((sign,reserve,'normal',temp,pf,10))
        for mode in ('fail_hold','open'):
            cases.append((sign,2.16,mode,temp,pf,10))
    cases.extend((sign,2.16,'normal',temp,pf,5) for sign,temp,pf in product((1,-1),(-10,27,70),(12,100)))
    rows=[]
    for i,case in enumerate(cases):
        r=applied(circuit,*case)
        rows.append(r)
        if not i%12:print(i,case,r['delay_us'],r['tail_V'],flush=True)
    summary={}
    for c in sorted(set(r['condition']+' '+str(r['reserve_V']) for r in rows)):
        hits=[r for r in rows if r['condition']+' '+str(r['reserve_V'])==c]
        good=[r['delay_us'] for r in hits if r['hold_until_end']]
        summary[c]=dict(total=len(hits),passed=len(good),latest_us=max(good,default=None),
                           max_terminal_V=max(abs(r['tail_V']) for r in hits),max_hold_mA=max(abs(r['reserve_end_mA']) for r in hits))
    for x in ('fail_hold 2.16','open 2.16','normal 0.0'):
        assert not summary[x]['passed']
    assert summary['normal 2.16']['passed']==24
    worst=summary['normal 2.16']['latest_us']
    pairs=[]
    for fast in rows[-12:]:
        norm,=[r for r in rows[:-12] if all(r[k]==fast[k] for k in ('sign','condition','deg_C','probe_pF','reserve_V'))]
        pairs.append(abs(norm['delay_us']-fast['delay_us']))
    report=dict(hardware_verified=False,dc_crosschecks=len(REF['rows']),summary=summary,
           conditions='Recreate CB504 in both directions. Change the floating gate command from -18 to 0 V in 100 ns. Keep the actual modeled diode network but impose the reserve voltage. Subtract 0.05 mA and the 10 Mohm plus capacitive probe load. Add 20 mV to the absolute node voltage. Require 2.4 mA and 0.50 V continuously for at least 10 us through the end of the record.',
           exclusions='No driver propagation, clock or ground error. Results time only the shunt under the assumed gate source. Neither branch proves the other. The 40 us run cannot show latching through rearming.',
           slowest_us=worst,refinement_us=max(pairs),rows=rows)
    print(summary,max(pairs),flush=True)
    (REV/'evidence/mute.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    run(Path(sys.argv[1]))
