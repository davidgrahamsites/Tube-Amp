"""Measure both K3 clamp currents at the same instant, including the wire to PowerControl."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
import sys
import numpy as np
import k3 as k
import spice_runtime as sp


def branch(label,fr,to,count,r,d,short):
    # Bounds replace each diode by a piecewise linear forward drop.
    priv=label+'i'
    if not count:
        return f'R{label} {fr} {priv} 1'
    if short:
        card=f'R{label}d {priv} {to} .01'
    else:
        card=f'B{label} {priv} {to} I=max(0,V({priv},{to})-{d})/.1'
    return f'R{label} {fr} {priv} {count*r if count else 1e12}\n'+card


def simulate(inputs):
    index,spec=inputs
    ref=k.BASE[spec['case']]
    label=spec['path']
    a,b=k.DAMPNET.get(label,(2,2))
    step=spec.get('step',2e-6)
    l=spec['uH']*1e-6
    slow=spec['variant']=='slow'
    rail=spec.get('rail_V',ref['rail_V'])
    # Keep DC power until after the command. Q2 remains saturated for its allocated storage interval.
    driver=k.pull(k.R342,spec.get('charge_nC',100)*1e-9)
    command=k.COMMAND+driver['tail_s']
    last=command+1e-6
    knee=spec.get('lower_V',14.4) if slow else spec.get('upper_V',28.6)
    r=820*(.98 if slow else 1.02)
    d=0.0 if slow else 1.1
    tvs=1e12 if label.startswith('suppressor') else .2
    if label=='TVS short':
        knee=0
    # Differential harness inductance. Split total loop R and L equally.
    deck=f'''K3 harness and independent local / remote flyback
Vp feed 0 {rail}
Rlead feed plus .1
Llead plus p {l/2}
Rcoil p c {ref['coil_ohm']}
Lfield c q {ref['L_H']}
Lother q z {l/2}
Rother z collector .1
Cnear collector 0 100p
Cfar p q 100p
{branch('near','collector','feed',b,r,d,label=='D342 short')}
{branch('far','q','p',a,r,d,label=='D341 short')}
Vctl ctl 0 PWL(0 1 {command} 1 {last} 0)
Bq collector 0 I=V(collector)*V(ctl)*100
Bprotect collector 0 I=max(0,V(collector)-{knee})/{tvs}
Bleak collector feed I=max(0,min(50u,V(collector,feed)/10))
.options method=gear reltol=2e-5 maxord=2 itl4=200
.end'''
    sense='i(lfield) i(llead) i(lother) v(p) v(q) v(collector) v(fari) v(neari) v(ctl)'
    sp.load(deck)
    try:
        sp.cmd('save '+sense)
        sp.cmd(f'tran {step} .031 0 {step}')
        t=np.array(sp.vector('time'))
        assert t.size and t[-1]>.030999 and np.all(np.diff(t)>0), (label,t[-1],sp.logs[-2:])
        vec=[np.array(sp.vector(n)) for n in sense.split()]
        assert all(np.isfinite(x).all() for x in vec)
        field,wire,back,p,q,v,p_far,p_near,ctrl=vec
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    coil=float(field[0])
    expected=rail/(ref['coil_ohm']+.21)
    assert abs(coil-expected)<2e-5,(index,coil,expected)
    # No equal sharing assumption. Calculate actual branch currents and each resistor's energy.
    local=(q-p_far)/(a*r if a else 1e12)
    remote=(v-p_near)/(b*r if b else 1e12)
    tvs_i=np.maximum(v-knee,0)/tvs
    cq=v*ctrl*100
    indices=np.flatnonzero((t>last)&(field<ref['dropout_trial_A']))
    end=None
    if len(indices):
        j=indices[0]
        end=float(np.interp(ref['dropout_trial_A'],field[j-1:j+1][::-1],t[j-1:j+1][::-1])+.005)
    def loss(arr):
        return dict(peak_A=float(max(abs(arr))),peak_per_resistor_W=float(max(arr**2)*r),
                    per_resistor_J=float(np.trapezoid(r*arr**2,t)))
    row=dict(index=index,scope=spec,deck_sha256=sha256(deck.encode()).hexdigest(),stored_s=driver['tail_s'],
       coil_A=coil,coil_J=.5*ref['L_H']*coil*coil,held_due_to_fault=end is None,
       settled_trial_s=end,collector_peak_V=float(max(v)),collector_min_V=float(min(v)),
       local=loss(local),remote=loss(remote),conductor_peak_A=float(max(abs(wire))),
       switch_peak_A=float(max(cq)),switch_event_J=float(np.trapezoid(cq*v,t)),TVS_peak_A=float(max(tvs_i)),
       TVS_event_J=float(np.trapezoid(tvs_i*v,t)),raw_samples=len(t))
    if label=='TVS short':
        assert end is None
    else:
        assert end is not None
    return row


def groups(matrix):
    # Worst armature and temperature corners from the analytic model, plus hot coil at low feed.
    worst=min(matrix,key=lambda z:z['margin_s'])
    hot=max(range(len(k.BASE)),key=lambda i:(k.BASE[i]['coil_ohm'],-k.BASE[i]['rail_V'],k.BASE[i]['L_H']))
    for i in (worst['row'],hot):
        for case in list(k.DAMPNET)+['D341 short','D342 short','TVS short']:
            for us in (1,10,100):
                for variant in ('slow','voltage'):
                    yield dict(case=i,path=case,uH=us,variant=variant)
    for label in ('local resistor short','suppressor and D342 open','both open','both'):
        for var in ('slow','voltage'):
            yield dict(case=worst['row'],path=label,uH=100,variant=var,step=.5e-6)


def main(ids):
    selection,dc,matrix,fault=k.analytic()
    jobs=[(i,c) for i,c in enumerate(groups(matrix)) if not ids or i in ids]
    with ProcessPoolExecutor(max_workers=2) as pool:
        cases=list(pool.map(simulate,jobs,chunksize=3))
    if ids:
        print([(c['index'],c['settled_trial_s'],c['collector_peak_V']) for c in cases])
        return
    good=[s for s in cases if s['settled_trial_s'] is not None]
    extreme=max(good,key=lambda r:r['settled_trial_s'])
    each=max(q[b]['peak_per_resistor_W'] for q in cases for b in ('local','remote'))
    margin=min(c['margin_s'] for c in matrix)
    max_V=max(q['collector_peak_V'] for q in cases)
    refined=[c for c in good if c['scope'].get('step')]
    nominal={tuple(c['scope'].items()):c for c in good if 'step' not in c['scope']}
    diffs=[]
    for q in refined:
        a=nominal[tuple((kk,v) for kk,v in q['scope'].items() if kk!='step')]
        diffs.append(dict(pair=[q['index'],a['index']],peak_change_V=abs(q['collector_peak_V']-a['collector_peak_V']),
                          time_change_s=abs(q['settled_trial_s']-a['settled_trial_s'])))
    report=dict(hardware_verified=False,assembly='REV_Q AND held permit through R341 to MMBT5551LT1G pin 1. R342 to pin 2, emitter. Pin 3 to harness. Both 1N4007 cathodes face +12 V through two 820 ohm resistors per branch. SMBJ16A cathode to collector.',
       R341=k.R341,R342=k.R342,dc=dc,pull_screen=selection,diode_short=fault,
       thermal_notes='CRCW1210820RFKEA 0.5 W reference at 70 C. Check mounting, repetition, ambient temperature and voltage. 10 events per second is a stress assumption.',
       old_sha256=sha256((k.W/'simulation/reverb-flyback.json').read_bytes()).hexdigest(),
       baseline_cases=k.BASE,timing=matrix,min_analytic_room_s=margin,charge_200nC_room_s=margin-k.QBOUND/k.pull(k.R342)['extraction_A'],
       inductive_energy_J=.5*(max(r['L_H'] for r in k.BASE)+.0001)*k.PEAK**2,
       max_pulse_all_current_in_one_branch_W=k.PEAK**2*820*1.02,max_per_resistor_W=each,
       repetition_W=10*max(q[b]['per_resistor_J'] for q in cases for b in ('local','remote')),
       peak_collector_V=max_V,refinements=diffs,longest_finite_trial=extreme['index'],raw=cases,
       method='Bounded base extraction and Q2 saturation. Storage charge is an input. Separate ngspice deck for harness current, not a manufacturer transistor model. 0.01 ohm saturated path. Abrupt 1 us conductance fall, 100 pF at each end, fixed +12 V, 0 to 1.1 V diode and separate TVS envelopes. 3 ms travel plus 2 ms bounce. No contact or cable measurements. A collector short has the same latch consequence as a TVS short. Remove independent wet permission.',
       exclude='Open leads, moving armature, arcing and a simultaneous loss of both return paths and suppressor require separate treatment. The actual suppressor knee at milliamps is unqualified.')
    print(len(matrix),margin,len(good),len(cases),round(max_V,3),extreme['settled_trial_s'],each,flush=True)
    (k.REV/'evidence/k3.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main([int(i) for i in sys.argv[1:]])
