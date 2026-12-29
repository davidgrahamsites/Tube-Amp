"""Charge the empty 5 V doubler reservoirs at several switching phases."""
from concurrent.futures import ProcessPoolExecutor
import json
from math import log, sqrt

import numpy as np

from check_five_volt_heater_feed import AMP, LOADS, add_heater_feed, rectifier_deck, sp


def surge(job, *, precharge=None):
    nominal, line, phase, step = job
    load = json.loads(LOADS.read_text())['rows'][0]
    currents = {key:value['mean_A'] for key,value in load['currents'].items()}
    deck = rectifier_deck(currents,nominal,line,1,16577.1484375,'372JX')
    # Leave the HT bank uncharged too. Magnetic saturation and emission
    # warm-up are outside this rectifier model.
    source = next(r for r in deck.splitlines() if r.startswith('Vline '))
    freq = 60 if nominal == 120 else 50
    deck = deck.replace(source,f'Vline line 0 DC 0 SIN(0 {nominal*line*sqrt(2)} {freq} 0 0 {phase})')
    nvt = 1.05*8.617333262e-5*300.15
    rs = (.14-nvt*log(2))/10
    diode = (.60-nvt*log(2)-5*rs,.60)
    resistance = .033*.99
    deck,_ = add_heater_feed(deck,nominal,True,1.,bank_F=.033,fast_rectifier=diode,
                             leakage_A=.00035+.00217,bank_esr=.003,turns_factor=1.02,
                             dcr_factor=.8,cap_factor=1.2,series_ohm=resistance)
    stop = .30
    extra_nodes = ''
    if precharge:
        ohms, closing_s, stuck = precharge
        original = next(row for row in deck.splitlines() if row.startswith('Rfil '))
        assert ' fwire fac ' in original
        closing = 1 if stuck == 'closed' else 0
        pulse_start = 2 if stuck else closing_s
        insert = (original.replace(' fwire fac ',' fwire pre_switch ')+
                  f'\nRprecharge pre_switch fac {ohms}\n'
                  f'Sbypass pre_switch fac gate 0 preswitch\n'
                  f'.model preswitch SW(Ron=.003 Roff=1e9 Vt=.5 Vh=.1)\n'
                  f'Vgate gate 0 PULSE({closing} 1 {pulse_start} .00001 .00001 1 3)')
        deck = deck.replace(original+'\n',insert+'\n')
        deck = deck.replace('(time-.1)/.1',f'(time-{closing_s+.025})/.1')
        stop = max(.65,closing_s+.45)
        extra_nodes = ' v(pre_switch)'
    sp.load(deck)
    sp.cmd('save i(vsense5) v(raw5) v(centre) v(fac)'+extra_nodes)
    sp.cmd(f'tran {step} {stop} 0 {step} uic')
    t = np.asarray(sp.vector('time'))
    assert len(t) and t[-1]>=stop-1.e-9,sp.logs[-8:]
    i = np.asarray(sp.vector('i(vsense5)'))
    v = np.asarray(sp.vector('v(raw5)'))
    fac = np.asarray(sp.vector('v(fac)'))
    def integrate(stop):
        # Integrate on the nonuniform ngspice grid, including the exact endpoint.
        end = t<stop
        return float(np.trapezoid(np.r_[i[end]**2,np.interp(stop,t,i)**2],np.r_[t[end],stop]))
    span = t<.1
    good = np.flatnonzero(v>=9)
    result = dict(mains_V=nominal*line,phase_deg=phase,step_s=step,
                  max_winding_peak_A=float(max(abs(i[span]))),
                  resistor_peak_W=float(max(i[span]**2)*resistance),
                  first_crossing_9V_ms=float(t[good[0]]*1000) if len(good) else None,
                  diode_reverse_max_V=max(float(max(v-fac)),float(max(fac))),
                  measured_I2t_A2s={str(ms):integrate(ms/1000) for ms in (5,10,20,50,100)},
                  resistor_J_first_100ms=integrate(.1)*resistance)
    if precharge:
        ohms,closing_s,stuck = precharge
        vp = np.asarray(sp.vector('v(pre_switch)'))-fac
        pre_w = vp*vp/ohms
        initial = t < closing_s+.025
        switch = (t>=closing_s) & (t<=closing_s+.020)
        final = t>=stop-.1
        result.update(precharge_ohm=ohms,closing_s=closing_s,stuck=stuck,
                      peak_all_A=float(max(abs(i))),peak_after_command_A=float(max(abs(i[switch]))),
                      always_series_J_to_loading=float(np.trapezoid(i[initial]**2,t[initial])*resistance),
                      precharge_peak_W=float(max(pre_w)),
                      precharge_J_to_loading=float(np.trapezoid(pre_w[initial],t[initial])),
                      final_min_V=float(min(v[final])),
                      final_winding_Arms=float(np.sqrt(np.trapezoid(i[final]**2,t[final])/(t[final][-1]-t[final][0]))))
    sp.cmd('destroy all')
    return result


if __name__ == '__main__':
    jobs = [(m,line,phase,1.e-5) for m,line in ((120,1.1),(220,.9),(220,1.1)) for phase in (0,45,90,135,180,270)]
    jobs.append((120,1.1,90,2.e-6))
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(surge,jobs))
    dest = AMP/'simulation/heater-start-surge.json'
    dest.write_text(json.dumps(dict(checkpoint='CB-243',series_ohm=.033*.99,rows=rows,
                cold_heater_current_modeled=False,core_saturation_modeled=False,hardware_verified=False),indent=1)+'\n')
