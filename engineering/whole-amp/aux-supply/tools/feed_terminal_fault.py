"""Short the input after the U4 feed pair with the bank charged and the winding connected."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import json
from math import sqrt

import numpy as np
from guard_transformer import TRANSFORMERS, surrogate
from reservoir_delivery import RESULTS
from schottky_bridge import model
from screen_envelope import spice
from trench_bridge_feed import CURVES
from winding_connector_feed import TOL

FAULT_S=.50


def evaluate(args):
    mains, hz, state, supply, tol, step = args
    primary = 115 if hz==60 else 230
    part = TRANSFORMERS[1]
    w=surrogate(part,.75)
    peak=sqrt(2)*w['open_circuit_half_rms_V']*mains/primary
    r=w['series_ohm_per_half']*(1+.00393*(0-25))
    r1,r2=(5.6*(1+tol),3.3*(1+tol))
    # Failed parts have a small explicit shunt resistance. Opens are covered by
    # DC continuity at the pair and independently modeled shutdown elsewhere.
    if state=='R801_short':r1=.001
    if state=='R802_short':r2=.001
    gate = 'DC 1' if supply=='connected' else 'PWL(0 1 .499999 1 .500001 0)'
    deck=f'''U4 filtered input hard short, charged reservoir
Bva va 0 V={peak}*sin(2*pi*{hz}*time)*v(on)
Bvb vb 0 V=-{peak}*sin(2*pi*{hz}*time)*v(on)
RA va ac1 {r+.001}
RB vb ac2 {r+.001}
Von on 0 {gate}
D1 ac1 rawp rect
D2 ac2 rawp rect
D3 rawn ac1 rect
D4 rawn ac2 rect
{model(*CURVES['light_drop_sensitivity'])}
Rp rawp cp .001
Rn rawn cn .001
Cp cp 0 56400u ic={peak-.45}
Cn cn 0 56400u ic={-peak+.45}
Rneg rawn 0 600
Rother rawp 0 600
Rdelivery rawp feed .012
R801 feed mid {r1}
R802 mid filtered {r2}
Rnormal filtered 0 60
Cinput filtered 0 330n ic={.86*(peak-.45)}
Sfault filtered 0 fault 0 sw
Vfault fault 0 PWL(0 0 .499999 0 .500001 1)
.model sw SW(Ron=.001 Roff=1e10 Vt=.5 Vh=.02)
.options method=gear reltol=1e-6
.save v(cp) v(feed) v(mid) v(filtered)
.tran {step} 5.51 0 {step} uic
.end
'''
    spice.cmd('destroy all');spice.logs.clear();spice.load(deck);spice.cmd('run')
    t=np.array(spice.vector('time'))
    assert abs(t[-1]-5.51)<1e-8,(args,t[-1],spice.logs[-10:])
    v=lambda name: np.array(spice.vector('v('+name+')'))
    i=(v('feed')-v('mid'))/r1
    assert np.max(np.abs(i-(v('mid')-v('filtered'))/r2))<1e-7
    during=t>=FAULT_S
    steady=t>=5.30
    energy={}
    for end in (.01,.05,.1,1.,5.):
        ts=np.r_[FAULT_S,t[(t>FAULT_S)&(t<FAULT_S+end)],FAULT_S+end]
        i2=np.interp(ts,t,i)**2
        energy[str(end)]=dict(R801_J=float(r1*np.trapezoid(i2,ts)),R802_J=float(r2*np.trapezoid(i2,ts)))
    before=np.flatnonzero(t<FAULT_S)[-1]
    rms=float(np.sqrt(np.trapezoid(i[steady]**2,t[steady])/(t[-1]-t[steady][0])))
    return dict(mains_V=mains, frequency_Hz=hz, state=state,source=supply,tolerance=tol,
                step_s=step,deck_sha256=sha256(deck.encode()).hexdigest(),bank_pre_fault_V=v('cp')[before],
                bank_pre_fault_J=.5*.0564*v('cp')[before]**2,max_current_A=float(i[during].max()),
                ending_rms_A=rms, steady_R801_W=r1*rms**2, steady_R802_W=r2*rms**2,
                peak_R801_W=r1*float(i[during].max())**2,peak_R802_W=r2*float(i[during].max())**2,
                energy=energy)


def main():
    jobs=[(m,h,state,source,tol,.0001) for (m,h),state,source,tol in
          product(((132,60),(242,50),(108,60),(198,50)),('intact','R801_short','R802_short'),
                  ('connected','AC_removed_at_fault'),(-TOL,TOL))]
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(evaluate,jobs))
    index=max(range(len(rows)),key=lambda i:max(rows[i]['steady_R801_W'],rows[i]['steady_R802_W']))
    fine=evaluate((*jobs[index][:-1],.00005))
    report=dict(checkpoint='CB-145',cases=rows,refined=fine,
                scope='Filtered-input short occurs 0.5 s after startup. 330 nF C202 at the native feed output. 12 mOhm positive delivery; source resistance and 60/600 ohm prefault loads are imposed. The AC-removed case collapses both winding voltages at the fault while retaining their impedance and the charged capacitors. Includes two additional pre-existing resistor-short stress cases. No current-limiting device or fuse ahead of the pair in this fixture. Negative bank and the local C202 are retained. Positive capacitor ESR 1 mOhm high-current sensitivity, 56,400 µF max. Not a model of a short on the regulator output.')
    (RESULTS/'feed-terminal-fault.json').write_text(json.dumps(report,indent=2)+'\n')
    for state in ('intact','R801_short','R802_short'):
        group=[v for v in rows if v['source']=='connected' and v['state']==state]
        print(state,max(v['max_current_A'] for v in group),max(v['steady_R801_W'] for v in group),max(v['steady_R802_W'] for v in group))


if __name__=='__main__':
    main()
