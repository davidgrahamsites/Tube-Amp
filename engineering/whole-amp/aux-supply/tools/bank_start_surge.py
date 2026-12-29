"""Check capacitor charging when auxiliary AC is connected at different phases."""
from concurrent.futures import ProcessPoolExecutor
import hashlib
from itertools import product
import json
from math import sqrt
import numpy as np

from bridge_trace_drop import insert
from guard_transformer import TRANSFORMERS, surrogate
from loaded_bridge_feed import ACTUAL
from main_audio_load import RESULTS
from schottky_bridge import model
from screen_envelope import spice


def calculate(args, *, bridge_arms=None, charge_common=(0., 0.), winding_scale=1., forward_points=(.45,.55), report_charge=False, report_primary=False):
    index, mode, reg, phase, esr, wire_trial, step = args
    part = TRANSFORMERS[index]
    wiring = wire_trial if wire_trial else (.005 if index==0 else .010)
    mains, primary, hz = mode
    w = surrogate(part,reg)
    vpk = sqrt(2)*w['open_circuit_half_rms_V']*mains/primary
    r = w['series_ohm_per_half']*winding_scale
    # All capacitors start empty. UIC suppresses the DC operating point, which
    # otherwise precharges the bank when AC is connected away from its zero.
    deck = f'''Auxiliary transformer capacitor inrush
VA s1 0 SIN(0 {vpk} {hz} 0 0 {phase})
VB s2 0 SIN(0 {vpk} {hz} 0 0 {phase+180})
RA s1 ac1 {r}
RB s2 ac2 {r}
D201 ac1 rawp rect
D202 ac2 rawp rect
D203 rawn ac1 rect
D204 rawn ac2 rect
RP rawp cp {esr}
RN rawn cn {esr}
CP cp 0 56400u IC=0
CN 0 cn 56400u IC=0
{model(*forward_points)}
.options method=gear reltol=1e-7 abstol=1e-10
.save @D201[id] @D202[id] @D203[id] @D204[id] v(cp) v(cn)
.tran {step} .1 0 {step} uic
.end
'''
    deck = insert(deck,json.loads(ACTUAL.read_text()),wiring+charge_common[0],70,wiring,wiring,
                  arms_override=bridge_arms, negative_lead_ohm=wiring+charge_common[1])
    if report_primary:
        deck=deck.replace('.save @D201[id]','.save i(VA) i(VB) @D201[id]')
    spice.cmd('destroy all')
    spice.logs.clear()
    spice.load(deck)
    spice.cmd('run')
    t = np.array(spice.vector('time'))
    assert abs(t[-1]-.1)<1e-8 and t[0]<1e-6
    assert max(abs(spice.vector(n)[0]) for n in ('v(cp)','v(cn)')) < .001
    four = np.array([spice.vector('@d'+str(n)+'[id]') for n in range(201,205)])
    # Integrate every rising 10 ms window from time zero. Include the actual
    # first sample as the t=0 value to bound loss in the initial sub-microsecond.
    t = np.r_[0,t]
    four = np.column_stack((four[:,0],four))
    dt = np.diff(t)
    starts = t[t<=.09]
    def maximum_i2t(current):
        integral = np.r_[0,np.cumsum(.5*(current[:-1]**2+current[1:]**2)*dt)]
        return float(max(np.interp(starts+.01,t,integral)-integral[:len(starts)]))
    charge = {}
    if report_charge:
        # Each bank terminal carries two diode currents. Sum first, then square.
        pairs=(four[0]+four[1],four[2]+four[3])
        charge = dict(charge_peak_A=max(np.max(abs(i)) for i in pairs),
                      charge_max_10ms_A2s=max(map(maximum_i2t,pairs)),
                      charge_first_100ms_A2s=max(np.trapezoid(i**2,t) for i in pairs),
                      charge_last_10ms_A2s=max(np.trapezoid(i[t>=.09]**2,t[t>=.09]) for i in pairs))
    if report_primary:
        # The two half-secondary sources have opposite phase relative to CT.
        # Reflect their currents with the matching signed turns ratio.
        ratio=w['open_circuit_half_rms_V']/primary
        reflected=ratio*(np.asarray(spice.vector('i(vb)'))-np.asarray(spice.vector('i(va)')))
        reflected=np.r_[reflected[0],reflected]
        via_diodes=ratio*(four[0]-four[2]-four[1]+four[3])
        charge.update(primary_capacitor_peak_A=float(np.max(abs(reflected))),
                      primary_capacitor_100ms_A2s=float(np.trapezoid(reflected**2,t)),
                      peak_kcl_referred_error_A=float(np.max(abs(reflected-via_diodes))))
    return dict(**charge,transformer=part['mpn'],mains_V=mains,frequency_Hz=hz,regulation_factor=reg,
                phase_deg=phase,bank_esr_ohm=esr,each_charge_wire_ohm=wiring,step_s=step,
                peak_diode_A=float(four.max()),max_10ms_A2s=max(map(maximum_i2t,four)),
                deck_sha256=hashlib.sha256(deck.encode()).hexdigest())


def main():
    jobs=list(product((0,1),((132,115,60),(242,230,50)),(.75,1.25),
                      range(0,181,15),(.001,.012),(0.,.001),(5e-6,)))
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(calculate,jobs))
        hot=max(range(len(rows)),key=lambda i:rows[i]['peak_diode_A'])
        fine=calculate((*jobs[hot][:-1],1e-6))
    assert abs(fine['peak_diode_A']-rows[hot]['peak_diode_A'])<.05
    assert abs(fine['max_10ms_A2s']-rows[hot]['max_10ms_A2s'])<.02
    report=dict(checkpoint='CB-140',source='https://www.st.com/resource/en/datasheet/stps5h100.pdf',
                scope='Empty 56,400 uF per rail, zero load at turn-on, low-drop diode curve, 1 or 12 mOhm ESR and 1 mOhm or nominal wiring sensitivity. Winding resistive surrogate; no core saturation, leakage inductance, switch bounce, or hot restart. Datasheet 75 A is a non-repetitive 10 ms sinusoid at its specified conditions. Neither the peak nor a matching I²t independently qualifies a different pulse shape or repeated starts.',
                manufacturer_10ms_sine_peak_A=75,reference_half_sine_A2s=75**2*.010/2,
                runs=rows,peak_refinement=fine)
    (RESULTS/'bank-start-surge.json').write_text(json.dumps(report,indent=2)+'\n')
    for part in TRANSFORMERS:
        group=[r for r in rows if r['transformer']==part['mpn']]
        print(part['mpn'],max(r['peak_diode_A'] for r in group),max(r['max_10ms_A2s'] for r in group))


if __name__=='__main__':
    main()
