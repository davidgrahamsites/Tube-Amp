"""Load the 372JX rectifier-heater winding with a doubler and isolated DC converter."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json

import numpy as np

from check_main_winding_supply import AMP, LOADS, WARM_HEATER_A, rectifier_deck, sp


def add_heater_feed(deck, nominal, harsh, hot, *, bank_F=.010, fast_rectifier=None,
                    leakage_A=0, bank_esr=.045, turns_factor=None, dcr_factor=None,
                    cap_factor=None, series_ohm=0):
    old = f'Rheater heater 0 {6.3/WARM_HEATER_A}'
    assert deck.count(old+'\n') == 1
    deck = deck.replace(old,f'Rheater heater 0 {6.3/(3+.15+.0315)}')
    # Use Hammond yellow-to-yellow NLV and DCR. The midpoint lead is open.
    ratio = 5.217*((.98 if harsh else 1) if turns_factor is None else turns_factor)/nominal
    dcr = .027*((1.2 if harsh else 1) if dcr_factor is None else dcr_factor)*hot
    cap = bank_F*((.8 if harsh else 1) if cap_factor is None else cap_factor)
    efficiency = .80 if harsh else .885
    power = 12.6*(4*.15+12.6/400)/efficiency
    # Fit two Schottky forward points as in the project's rectifier study.
    # Keep cold forward drop conservative while loading hot transformer copper.
    vf5, vf10 = (.88,1.) if harsh else (.73,.85)
    if fast_rectifier is not None:
        vf5, vf10 = fast_rectifier
    nvt = 1.05*8.617333262e-5*300.15
    rs = (vf10-vf5-nvt*np.log(2))/5
    saturation = 5/np.expm1((vf5-5*rs)/nvt)
    network = f"""Efil fstar centre core 0 {ratio}
Vsense5 fstar fwire 0
Rfil fwire fac {dcr+series_ohm}
Ffil core 0 Vsense5 {ratio}
Dplus fac raw5 filament_d
Dminus 0 fac filament_d
.model filament_d D(Is={saturation} N=1.05 Rs={rs})
Resr1 raw5 cup .045
Cplus cup centre {cap}
Resr2 centre clo .045
Cminus clo 0 {cap}
Rinbleed raw5 0 100k
Bleak raw5 centre I={leakage_A}*min(1,max(0,V(raw5,centre)))
Bleak2 centre 0 I={leakage_A}*min(1,max(0,V(centre)))
Bconverter raw5 0 I={power}*min(1,max(0,(time-.1)/.1))/max(7,V(raw5))
.end
"""
    if bank_esr != .045:
        network = network.replace(' .045\n', f' {bank_esr}\n')
    if leakage_A == 0:
        network = '\n'.join(row for row in network.split('\n') if not row.startswith('Bleak'))
    deck = deck.replace('.end\n',network)
    return deck, dict(input_load_W=power,heater_winding_noload_ratio=ratio,winding_hot_ohm=dcr)


def check(case, *, bank_F=.010, fast_rectifier=None, leakage_A=0,
          bank_esr=.045, output_currents=None, turns_factor=None,
          copper_C=80, dcr_factor=None, cap_factor=None, series_ohm=0):
    nominal, line, load_index, harsh, step = case
    load = json.loads(LOADS.read_text())['rows'][load_index]
    currents = {key: value['mean_A'] for key,value in load['currents'].items()}
    if output_currents:
        currents.update(output_currents)
    hot = 1 + .00393 * (copper_C-20)
    deck = rectifier_deck(currents,nominal,line,hot,16577.1484375,'372JX')
    deck, feed = add_heater_feed(deck,nominal,harsh,hot,bank_F=bank_F,fast_rectifier=fast_rectifier,
                                 leakage_A=leakage_A,bank_esr=bank_esr,turns_factor=turns_factor,
                                 dcr_factor=dcr_factor,cap_factor=cap_factor,series_ohm=series_ohm)
    sp.load(deck)
    nodes = ['v(raw5)','v(centre)','v(cup)','v(clo)','v(heater)','i(vsense5)','i(va)','i(vb)']
    sp.cmd('save '+' '.join(nodes))
    sp.cmd(f'tran {step} 1.2 0.99 {step}')
    t = np.asarray(sp.vector('time'))
    assert len(t) and t[-1] >= 1.2-1.e-8, sp.logs[-10:]
    ts = 1.1+np.arange(20000)/200000
    waves = {node:np.interp(ts,t,sp.vector(node)) for node in nodes}
    rms = lambda a:float(np.sqrt(np.mean(a*a)))
    raw = waves['v(raw5)']
    prior = np.interp(ts-.1,t,sp.vector('v(raw5)'))
    answer = dict(mains_V=nominal*line,load_index=load_index,harsh=harsh,step_s=step,
                  **feed,
                  converter_raw_min_V=float(min(raw)),converter_raw_max_V=float(max(raw)),
                  winding_rms_A=rms(waves['i(vsense5)']),winding_pk_A=float(max(abs(waves['i(vsense5)']))),
                  cap_ripple_Arms=[rms((raw-waves['v(cup)'])/bank_esr),
                                   rms((waves['v(centre)']-waves['v(clo)'])/bank_esr)],
                  cap_max_V=[float(max(waves['v(cup)']-waves['v(centre)'])),float(max(waves['v(clo)']))],
                  power_heater_rms_V=rms(waves['v(heater)']),
                  ht_max_half_Arms=max(rms(waves['i(va)']),rms(waves['i(vb)'])),
                  prior_trough_delta_V=float(abs(min(prior)-min(raw))),deck_sha256=sha256(deck.encode()).hexdigest())
    sp.cmd('destroy all')
    return answer


if __name__ == '__main__':
    cases = [(n,line,idx,h,2.e-5) for n in (120,220) for line in (.9,1.1)
             for idx in (0,1,2) for h in (False,True)]
    cases.append((220,.9,2,True,5.e-6))
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(check,cases))
    dest = AMP/'simulation/five-volt-heater-feed.json'
    dest.write_text(json.dumps(dict(checkpoint='CB-237',converter='THM 15-2412WI',
            half_bank_nominal_uF=10000,capacitor_ESR_ohm=.045,rows=rows,hardware_verified=False),indent=1)+'\n')
