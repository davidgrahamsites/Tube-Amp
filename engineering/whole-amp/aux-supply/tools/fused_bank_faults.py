"""Separate fuse interruption demand, capacitor-only melting and the local current-limiter duty."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from math import log1p

from protected_input_short import BANK_V, LIMIT_A, fault
from reservoir_delivery import RESULTS
from bank_start_surge import calculate
from trench_bridge_feed import CURVES


def bank_case(args):
    amps, voltage, capacitance, esr, wire = args
    # Littelfuse, 29 May 2025; nominal average melting integral, not total clearing.
    cold_r, melt = {2:(.129,2.4), 5:(.0363,34.), 10:(.0128,278.)}[amps]
    link = .0005
    contact = .003
    prospective = voltage/(esr+link+wire)
    actual_r = esr+link+wire+cold_r+contact
    amp2s = capacitance*voltage**2/(2*actual_r)
    melt_time = -actual_r*capacitance/2*log1p(-melt/amp2s) if melt<amp2s else None
    return dict(rating_A=amps,initial_V=voltage,bank_F=capacitance,assumed_esr_ohm=esr,lead_ohm=wire,
                prospective_A_excluding_fuse_and_holder=prospective,first_current_A=voltage/actual_r,
                stored_J=.5*capacitance*voltage**2,capacitor_only_A2s=amp2s,
                nominal_adiabatic_melt_s=melt_time)


def charging_pulse(args):
    mode, phase, fuse_resistance, step = args
    zero = ({'RA':0.,'RB':0.},{f'D{n}':0. for n in range(201,205)})
    trial = calculate((1,mode,.75,phase,.001,.00001,step),bridge_arms=zero,
                      charge_common=(fuse_resistance,)*2,winding_scale=1-.00393*25,
                      forward_points=CURVES['light_drop_sensitivity'],report_charge=True)
    return dict(**trial,charge_fuse_ohm=fuse_resistance)


def main():
    bank = [bank_case(args) for args in product((2,5,10),(16.,27.),(.0376,.0564),
                                                 (.001,.012,.024,.180),(0.,.0075,.025))]
    feed = [fault(v,i,state,signs,pair=(3.9,3.9)) for v,i,state,signs in
            product(BANK_V,LIMIT_A,('intact','R801_short','R802_short'),product((-1,1),repeat=2))]
    # Zero fuse resistance and nominal cold resistance are separate turn-on sensitivities.
    jobs=list(product(((132,115,60),(242,230,50)),range(0,181,15),(0.,.0128),(2e-6,)))
    with ProcessPoolExecutor(max_workers=3) as workers:
        pulses=list(workers.map(charging_pulse,jobs))
    worst=max(range(len(pulses)),key=lambda n:pulses[n]['charge_first_100ms_A2s'])
    pulses.append(charging_pulse((*jobs[worst][:-1],1e-6)))
    pulse100=max(r['charge_first_100ms_A2s'] for r in pulses)
    ten_ms=max(r['charge_max_10ms_A2s'] for r in pulses)
    report=dict(checkpoint='CB-147', roles='2 A load fuses. 10 A charging fuses. 5 A delivery comparator. Rated 600 V DC. 50 kA rating under UL 248-14. Compare the installed holder and assembly rating separately.',
                scope='Capacitor-only exponential discharge into a bolted short with constant cold fuse resistance. Zero loop inductance, constant temperature. Excludes winding follow-on, arc, holder interpolation and partial shorts. ESR and 0.5 mOhm terminal link are imposed; no maker minimum ESR. Melting integral is average, not a clearing-time guarantee.',
                turn_on_maximum_10ms_A2s=ten_ms, turn_on_maximum_100ms_A2s=pulse100, fraction_of_10A_nominal_melting_first_100ms=pulse100/278,
                charging_turn_on=pulses,
                highest_prospective_A=max(c['prospective_A_excluding_fuse_and_holder'] for c in bank),
                minimum_total_source_ohm_for_10kA_at_27V=.0027,
                minimum_total_source_ohm_for_50kA_at_27V=.00054,
                worst_local_limited_resistor_W=max(max(c['resistor_limited_W']) for c in feed),
                worst_local_resistor_J=max(max(c['resistor_energy_J']) for c in feed),
                worst_limiter_W=max(c['maximum_eFuse_W'] for c in feed),
                worst_limiter_J=max(c['eFuse_limit_J'] for c in feed), bank=bank, local_faults=feed)
    (RESULTS/'fused-bank-faults.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
